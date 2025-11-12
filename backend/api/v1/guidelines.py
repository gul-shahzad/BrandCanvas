# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import asyncio
import logging
from typing import Optional
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from google import genai
from google.cloud import storage
from google.genai import types

from backend.core.auth import get_current_user_multi
from backend.core.config import settings
from backend.core.models import (
  Category,
  Criterion,
  Guideline,
  GuidelineStatus,
)
from backend.core.storage import firestore_db
from pydantic import BaseModel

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


async def _upload_file_to_gcs(file_content: bytes, file_content_type: str, filename: str) -> str:
  """Uploads a file to GCS and returns the GCS URI."""
  try:
    storage_client = storage.Client(project=settings.PROJECT_ID)
    bucket = storage_client.bucket(settings.GCS_BUCKET_NAME)
    blob_name = f"guidelines/{uuid.uuid4()}/{filename}"
    blob = bucket.blob(blob_name)
    blob.upload_from_string(file_content, content_type=file_content_type, timeout=300)
    file_uri = f"gs://{bucket.name}/{blob.name}"
    logger.debug(f"Uploaded guideline file to GCS: {file_uri}")
    return file_uri
  except Exception as e:
    logger.error(f"Failed to upload file to GCS: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Failed to upload file to GCS: {str(e)}",
    ) from e


async def _extract_guideline_from_doc(file_uri: str, mime_type: str) -> Guideline:
  """Extracts structured guideline data from a document using Gemini."""
  try:
    client = genai.Client(
      vertexai=True,
      project=settings.PROJECT_ID,
      location=settings.LOCATION,
    )
    category_enums = [cat.value for cat in Category]
    prompt = GUIDELINE_EXTRACTION_PROMPT.format(categories=", ".join(category_enums))
    guideline_file = types.Part.from_uri(file_uri=file_uri, mime_type=mime_type)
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

    parsed_guideline = Guideline.model_validate(response.parsed)
    logger.debug("Successfully extracted guideline data from Gemini.")
    return parsed_guideline
  except Exception as e:
    logger.error(f"Error during Gemini processing: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Failed to process document with AI: {str(e)}",
    ) from e


async def _process_guideline_async(
  guideline_id: str,
  file_uri: str,
  mime_type: str,
  name: str,
  description: str,
  applicable_categories: list[Category],
) -> None:
  """
  Background task to process guideline document with AI.
  Updates the guideline status in Firestore as it progresses.
  """
  guideline_ref = firestore_db.collection("guidelines").document(guideline_id)

  try:
    # Update status to IN_PROGRESS
    await guideline_ref.update(
      {
        "status": GuidelineStatus.IN_PROGRESS.value,
        "progress": 10,
        "current_step": "Analyzing document with AI...",
        "last_updated": datetime.now(UTC),
      }
    )
    logger.debug(f"Started processing guideline {guideline_id}")

    # Extract guideline data using AI
    parsed_guideline = await _extract_guideline_from_doc(file_uri, mime_type)

    # Update progress
    await guideline_ref.update(
      {
        "progress": 80,
        "current_step": "Saving extracted criteria...",
        "last_updated": datetime.now(UTC),
      }
    )

    # Update guideline with extracted data
    await guideline_ref.update(
      {
        "criteria": [criterion.model_dump(mode="json") for criterion in parsed_guideline.criteria],
        "status": GuidelineStatus.COMPLETED.value,
        "progress": 100,
        "current_step": "Processing complete",
        "last_updated": datetime.now(UTC),
      }
    )

    logger.info(f"Successfully processed guideline {guideline_id}")

  except Exception as e:
    logger.error(f"Error processing guideline {guideline_id}: {e}")
    await guideline_ref.update(
      {
        "status": GuidelineStatus.FAILED.value,
        "error_message": str(e),
        "current_step": "Processing failed",
        "last_updated": datetime.now(UTC),
      }
    )


@router.get(
  "",
  status_code=status.HTTP_200_OK,
  response_model=list[Guideline],
)
async def list_guidelines(
  current_user: dict = Depends(get_current_user_multi),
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


@router.get(
  "/{guideline_id}",
  status_code=status.HTTP_200_OK,
  response_model=Guideline,
)
async def get_guideline(
  guideline_id: str,
  current_user: dict = Depends(get_current_user_multi),
) -> Guideline:
  """
  Retrieves a specific guideline by ID, including its processing status.
  Used for polling guideline processing progress.

  Args:
      guideline_id: The ID of the guideline to retrieve.

  Returns:
      The Guideline object with current status and progress.

  Raises:
      HTTPException: If the guideline is not found.
  """
  logger.debug(f"Fetching guideline {guideline_id}")
  guideline_ref = firestore_db.collection("guidelines").document(guideline_id)
  doc = await guideline_ref.get()

  if not doc.exists:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guideline not found")

  guideline = Guideline.model_validate(doc.to_dict())
  return guideline


@router.post(
  "",
  status_code=status.HTTP_202_ACCEPTED,
  response_model=Guideline,
)
async def create_guideline(
  file: UploadFile = File(...),
  name: str = Form(...),
  description: str = Form(...),
  applicable_categories: list[str] = Form(...),
  current_user: dict = Depends(get_current_user_multi),
) -> Guideline:
  """
  Uploads a guideline document and starts asynchronous processing.
  Returns immediately with the guideline in PENDING status.
  Use GET /guidelines/{guideline_id} to poll for processing status.
  """
  logger.debug(f"Received request to create guideline: {name}")

  # Upload file to GCS
  file_content = await file.read()
  file_uri = await _upload_file_to_gcs(file_content, file.content_type, file.filename)

  # Create initial guideline with PENDING status
  guideline = Guideline(
    guideline_id=f"guide_{uuid.uuid4().hex[:10]}",
    guideline_version_id="1",
    name=name,
    description=description,
    file_uri=file_uri,
    applicable_categories=[Category[cat] for cat in applicable_categories],
    criteria=[],
    status=GuidelineStatus.PENDING,
    progress=0,
    current_step="Uploading document...",
  )

  # Persist to Firestore
  logger.debug(f"Creating guideline with id: {guideline.guideline_id}")
  guideline_ref = firestore_db.collection("guidelines").document(guideline.guideline_id)
  await guideline_ref.set(guideline.model_dump(mode="json"))

  # Start background processing
  asyncio.create_task(
    _process_guideline_async(
      guideline.guideline_id,
      file_uri,
      file.content_type,
      name,
      description,
      applicable_categories,
    )
  )

  logger.debug(f"Successfully created guideline: {guideline.guideline_id}, processing started")
  return guideline


class CreateGuidelineFromGCSRequest(BaseModel):
  name: str
  description: str
  applicable_categories: list[Category]
  gcs_path: str
  content_type: str


@router.post("/from-gcs", response_model=Guideline, status_code=status.HTTP_202_ACCEPTED)
async def create_guideline_from_gcs(
  request: CreateGuidelineFromGCSRequest, current_user: dict = Depends(get_current_user_multi)
):
  """
  Creates a new guideline from a file already in Google Cloud Storage and starts asynchronous processing.
  """
  logger.debug(f"Received request to create guideline from GCS: {request.name}")

  # Create initial guideline with PENDING status
  guideline = Guideline(
    guideline_id=f"guide_{uuid.uuid4().hex[:10]}",
    guideline_version_id="1",
    name=request.name,
    description=request.description,
    file_uri=request.gcs_path,
    applicable_categories=request.applicable_categories,
    criteria=[],
    status=GuidelineStatus.PENDING,
    progress=0,
    current_step="Uploading document...",
  )

  # Persist to Firestore
  logger.debug(f"Creating guideline with id: {guideline.guideline_id}")
  guideline_ref = firestore_db.collection("guidelines").document(guideline.guideline_id)
  await guideline_ref.set(guideline.model_dump(mode="json"))

  # Start background processing
  asyncio.create_task(
    _process_guideline_async(
      guideline.guideline_id,
      request.gcs_path,
      request.content_type,
      request.name,
      request.description,
      request.applicable_categories,
    )
  )

  logger.debug(f"Successfully created guideline: {guideline.guideline_id}, processing started")
  return guideline


class UpdateGuidelineRequest(BaseModel):
  name: Optional[str] = None
  description: Optional[str] = None
  applicable_categories: Optional[list[Category]] = None
  gcs_path: Optional[str] = None
  content_type: Optional[str] = None


@router.put(
  "/{guideline_id}",
  status_code=status.HTTP_200_OK,
  response_model=Guideline,
)
async def update_guideline(
  guideline_id: str,
  request: UpdateGuidelineRequest,
  current_user: dict = Depends(get_current_user_multi),
) -> Guideline:
  logger.debug(f"Updating guideline with id: {guideline_id}")

  guideline_ref = firestore_db.collection("guidelines").document(guideline_id)
  doc = await guideline_ref.get()

  if not doc.exists:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guideline not found")

  guideline = Guideline.model_validate(doc.to_dict())

  # If a new file is provided, re-process it
  if request.gcs_path and request.content_type:
    parsed_guideline = await _extract_guideline_from_doc(request.gcs_path, request.content_type)

    guideline.criteria = parsed_guideline.criteria
    guideline.file_uri = request.gcs_path
    # Increment version
    try:
      version = int(guideline.guideline_version_id)
      guideline.guideline_version_id = str(version + 1)
    except (ValueError, TypeError):
      guideline.guideline_version_id = "2"

  # Update other fields if provided
  if request.name is not None:
    guideline.name = request.name
  if request.description is not None:
    guideline.description = request.description
  if request.applicable_categories is not None:
    guideline.applicable_categories = request.applicable_categories

  # Persist updated guideline to Firestore
  await guideline_ref.set(guideline.model_dump(mode="json"))
  logger.debug(f"Successfully updated guideline: {guideline.guideline_id}")

  return guideline


@router.get(
  "/{guideline_id}/criteria",
  status_code=status.HTTP_200_OK,
  response_model=list[Criterion],
)
async def get_guideline_criteria(
  guideline_id: str, current_user: dict = Depends(get_current_user_multi)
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
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guideline not found")

  try:
    guideline = Guideline.model_validate(doc.to_dict())
    logger.debug(f"Found {len(guideline.criteria)} criteria for guideline '{guideline_id}'.")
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
async def delete_guideline(guideline_id: str, current_user: dict = Depends(get_current_user_multi)):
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
