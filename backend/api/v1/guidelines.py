import logging
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, status, UploadFile
from google import genai
from google.cloud import storage
from google.genai import types

from backend.core.auth import get_current_user
from backend.core.config import settings
from backend.core.models import Category, Criterion, Guideline
from backend.core.storage import firestore_db

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/guidelines",
  tags=["guidelines"],
)

GUIDELINE_EXTRACTION_PROMPT = """
You are an expert in brand marketing and identity. Your task is to analyze the provided
brand guideline document and extract its core components into a structured JSON format.

The document is provided as a file.

Analyze the document and generate a JSON object containing:
1.  `name`: A concise and descriptive name for the guideline document
     (e.g., "Acme Corp Visual Identity Guide 2024").
2.  `description`: A brief, one-sentence summary of the guideline's purpose.
3.  `applicable_categories`: A list of categories where this guideline applies.
     Choose from: {categories}.
4.  `criteria`: A list of specific, actionable rules from the document.
    For each criterion, provide:
    - `name`: A short title for the rule (e.g., "Logo Clear Space").
    - `criterion_value`: The exact rule or instruction from the document.
    - `severity`: The importance of the rule. Assign 'BLOCKER' if the rule is a "must"
    or "always" and 'WARNING' if it is a "should" or a recommendation.

Your output MUST be a single JSON object. Do not include any other text or explanations
before or after the JSON.

Example Output Format:
{{
  "name": "Example Brand Guide",
  "description": "Guidelines for visual and written content.",
  "applicable_categories": ["IMAGE", "VIDEO"],
  "criteria": [
    {{
      "name": "Logo Usage",
      "criterion_value": "The company logo must always be displayed in the top-left
      corner and should not be altered.",
      "severity": "BLOCKER"
    }},
    {{
      "name": "Primary Color Palette",
      "criterion_value": "Use primarily blue (#0000FF) and white (#FFFFFF) for all
      marketing materials.",
      "severity": "WARNING"
    }}
  ]
}}

Now, analyze the provided document and generate the JSON.
"""

@router.get(
  "",
  status_code=status.HTTP_200_OK,
  response_model=list[Guideline],
)
async def list_guidelines(
  current_user: dict = Depends(get_current_user),
) -> list[Guideline]:
  """
  Retrieves all guideline documents from the Firestore database, sorted by newest first.

  This function queries the `guidelines` collection, fetches all
  documents, validates them against the `Guideline` model, and returns them
  as a list sorted by created_at in descending order.

  Returns:
      A list of `Guideline` model instances sorted by newest first.
  """
  logger.debug("Fetching all guidelines from Firestore")
  guidelines = []
  async for doc in firestore_db.collection("guidelines").stream():
    guideline = Guideline.model_validate(doc.to_dict())
    guidelines.append(guideline)

  # Sort by created_at in descending order (newest first)
  guidelines.sort(key=lambda x: x.created_at, reverse=True)

  logger.debug(f"Successfully fetched {len(guidelines)} guidelines")
  return guidelines


@router.post(
  "",
  status_code=status.HTTP_201_CREATED,
  response_model=Guideline,
)
async def create_guideline(
    name: str = Form(...),
    description: str = Form(...),
    applicable_categories: list[Category] = Form(...),
    uploadedFile: UploadFile = File(...),
    #current_user: dict = Depends(get_current_user),
) -> Guideline:
  """
  Uploads a guideline document, parses it using AI, creates a Guideline object,
  and persists it in the Firestore database.

  This function takes a file upload, saves it to GCS, then uses a generative
  model to extract structured data from the document, constructs a Guideline
  object, and saves it to Firestore.

  The client should send this request as `multipart/form-data`.

  Returns:
      The created `Guideline` object after successfully saving it.
  """
  logger.debug(f"Received request to create guideline: {name}")

  # 1. Upload file to GCS
  try:
    storage_client = storage.Client(project=settings.PROJECT_ID)
    bucket = storage_client.bucket(settings.GCS_BUCKET_NAME)

    # Read the content of the uploaded file directly.
    file_content = await uploadedFile.read()

    blob_name = f"guidelines/{uuid.uuid4()}/{uploadedFile.filename}"

    blob = bucket.blob(blob_name)
    blob.upload_from_string(file_content)

    file_uri = f"gs://{bucket.name}/{blob.name}"
    logger.debug(f"Uploaded guideline file to GCS: {file_uri}")
  except Exception as e:
    logger.error(f"Failed to upload file to GCS: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Failed to upload file to GCS: {str(e)}",
    ) from e

  # 2. Use Gemini to extract structured data
  try:
    client = genai.Client(
        vertexai=True,
        project=settings.PROJECT_ID,
        location=settings.LOCATION,
    )

    category_enums = [cat.value for cat in Category]
    prompt = GUIDELINE_EXTRACTION_PROMPT.format(categories=", ".join(category_enums))
    guideline_file = types.Part.from_uri(
        file_uri=file_uri, mime_type=uploadedFile.content_type
    )
    contents = types.Content(
        role="user",
        parts=[types.Part.from_text(text=prompt), guideline_file],
    )

    logger.debug("Sending document to Gemini for extraction...")
    response = await client.aio.models.generate_content(
        model="gemini-2.5-flash",
        contents=contents,
        config={
            "response_mime_type": "application/json",
            "response_schema": Guideline,
        },
    )
    if not response.parsed:
      raise HTTPException(
          status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
          detail="Failed to extract guideline criteria from document.",
      )

    # Use AI-extracted data but override with user-provided metadata
    guideline: Guideline = Guideline.model_validate(response.parsed)
    guideline.name = name
    guideline.description = description
    guideline.applicable_categories = applicable_categories
    guideline.file_uri = file_uri
    guideline.guideline_version_id = "1"
    logger.debug("Successfully extracted guideline data from Gemini.")
  except Exception as e:
    logger.error(f"Error during Gemini processing: {e}")
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"Failed to process document with AI: {str(e)}",
    ) from e

  # 3. Persist to Firestore
  logger.debug(f"Creating guideline with id: {guideline.guideline_id}")
  guideline_ref = firestore_db.collection("guidelines").document(guideline.guideline_id)
  await guideline_ref.set(guideline.model_dump(mode="json"))
  logger.debug(f"Successfully created guideline: {guideline.guideline_id}")
  return guideline


@router.get(
  "/{guideline_id}/criteria",
  status_code=status.HTTP_200_OK,
  response_model=list[Criterion],
)
async def get_guideline_criteria(
  guideline_id: str, current_user: dict = Depends(get_current_user)
) -> list[Criterion]:
  """
  Retrieves all criteria for a specific guideline.

  Args:
      guideline_id (str): The ID of the guideline to retrieve criteria from.

  Returns:
      A list of `Criterion` model instances for the given guideline.

  Raises:
      HTTPException: If the guideline is not found or if there's an error
                     processing the data.
  """
  logger.debug(f"Fetching criteria for guideline ID: {guideline_id}")
  doc_ref = firestore_db.collection("guidelines").document(guideline_id)
  doc = await doc_ref.get()

  if not doc.exists:
    logger.warning(f"Guideline with ID '{guideline_id}' not found.")
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND, detail="Guideline not found"
    )

  try:
    guideline = Guideline.model_validate(doc.to_dict())
    logger.debug(
      f"Found {len(guideline.criteria)} criteria for guideline '{guideline_id}'."
    )
    return guideline.criteria
  except Exception as e:
    logger.error(f"Error validating guideline data for ID '{guideline_id}': {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail="Error processing guideline data.",
    ) from e


@router.delete(
  "/{guideline_id}",
  status_code=status.HTTP_200_OK,
)
async def delete_guideline(
  guideline_id: str, current_user: dict = Depends(get_current_user)
):
  """
  Deletes a guideline document from the Firestore database.

  Args:
      guideline_id: The ID of the guideline to delete.
  """
  logger.debug(f"Deleting guideline with id: {guideline_id}")
  guideline_ref = firestore_db.collection("guidelines").document(guideline_id)
  await guideline_ref.delete()
  logger.info(f"Successfully deleted guideline: {guideline_id}")
  return
