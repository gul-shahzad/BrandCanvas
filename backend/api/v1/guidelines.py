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

from fastapi import APIRouter, Depends, File, Form, HTTPException, status
from google import genai
from google.cloud import storage
from google.genai import types
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from backend.core.auth import get_current_user_multi
from backend.core.config import settings
from backend.core.database import get_db, AsyncSessionLocal
from backend.core.models import (
  Category,
  Criterion,
  Guideline,
  GuidelineStatus,
  CreateGuidelineFromGCSRequest,
)
from backend.core.repositories import GuidelineRepository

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
  async with AsyncSessionLocal() as session:
    repo = GuidelineRepository(session)

    try:
      guideline = await repo.get(guideline_id)
      if not guideline:
        logger.error(f"Guideline {guideline_id} not found during async processing")
        return

      # Update status to IN_PROGRESS
      guideline.status = GuidelineStatus.IN_PROGRESS
      guideline.progress = 10
      guideline.current_step = "Analyzing document with AI..."
      guideline.last_updated = datetime.now(UTC)
      await repo.update(guideline)

      logger.debug(f"Started processing guideline {guideline_id}")

      # Extract guideline data using AI
      parsed_guideline = await _extract_guideline_from_doc(file_uri, mime_type)

      # Update progress
      guideline.progress = 80
      guideline.current_step = "Saving extracted criteria..."
      guideline.last_updated = datetime.now(UTC)
      await repo.update(guideline)

      # Update guideline with extracted data
      guideline.criteria = parsed_guideline.criteria
      guideline.status = GuidelineStatus.COMPLETED
      guideline.progress = 100
      guideline.current_step = "Processing complete"
      guideline.last_updated = datetime.now(UTC)
      await repo.update(guideline)

      logger.info(f"Successfully processed guideline {guideline_id}")

    except Exception as e:
      logger.error(f"Error processing guideline {guideline_id}: {e}")
      try:
        # Refresh object from DB in case of stale state or session issues
        guideline = await repo.get(guideline_id)
        if guideline:
          guideline.status = GuidelineStatus.FAILED
          guideline.error_message = str(e)
          guideline.current_step = "Processing failed"
          guideline.last_updated = datetime.now(UTC)
          await repo.update(guideline)
      except Exception as update_error:
        logger.error(f"Failed to update guideline status to FAILED: {update_error}")


@router.get(
  "",
  status_code=status.HTTP_200_OK,
  response_model=list[Guideline],
)
async def list_guidelines(
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
) -> list[Guideline]:
  """
  Retrieves all guideline documents from the database, sorted by newest first.
  """
  logger.debug("Fetching all guidelines")
  repo = GuidelineRepository(db)
  return await repo.list()


@router.get(
  "/{guideline_id}",
  status_code=status.HTTP_200_OK,
  response_model=Guideline,
)
async def get_guideline(
  guideline_id: str,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
) -> Guideline:
  """
  Retrieves a specific guideline by ID, including its processing status.
  """
  logger.debug(f"Fetching guideline {guideline_id}")
  repo = GuidelineRepository(db)
  guideline = await repo.get(guideline_id)

  if not guideline:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guideline not found")

  return guideline


@router.post("/from-gcs", response_model=Guideline, status_code=status.HTTP_202_ACCEPTED)
async def create_guideline_from_gcs(
  request: CreateGuidelineFromGCSRequest,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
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

  # Persist to DB
  logger.debug(f"Creating guideline with id: {guideline.guideline_id}")
  repo = GuidelineRepository(db)
  await repo.create(guideline)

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


class CreateManualGuidelineRequest(BaseModel):
  name: str
  description: str
  applicable_categories: list[Category]
  criteria: list[Criterion] = []


@router.post("/manual", response_model=Guideline, status_code=status.HTTP_201_CREATED)
async def create_manual_guideline(
  request: CreateManualGuidelineRequest,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
):
  """
  Creates a new guideline manually without a source file.
  """
  logger.debug(f"Received request to create manual guideline: {request.name}")

  guideline = Guideline(
    guideline_id=f"guide_{uuid.uuid4().hex[:10]}",
    guideline_version_id="1",
    name=request.name,
    description=request.description,
    file_uri="",  # No file associated
    applicable_categories=request.applicable_categories,
    criteria=request.criteria,
    status=GuidelineStatus.COMPLETED,  # No processing needed
    progress=100,
    current_step="Created manually",
  )

  # Persist to DB
  logger.debug(f"Creating manual guideline with id: {guideline.guideline_id}")
  repo = GuidelineRepository(db)
  await repo.create(guideline)

  logger.debug(f"Successfully created manual guideline: {guideline.guideline_id}")
  return guideline


class UpdateGuidelineRequest(BaseModel):
  name: Optional[str] = None
  description: Optional[str] = None
  applicable_categories: Optional[list[Category]] = None
  gcs_path: Optional[str] = None
  content_type: Optional[str] = None
  criteria: Optional[list[Criterion]] = None


@router.put(
  "/{guideline_id}",
  status_code=status.HTTP_200_OK,
  response_model=Guideline,
)
async def update_guideline(
  guideline_id: str,
  request: UpdateGuidelineRequest,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
) -> Guideline:
  logger.debug(f"Updating guideline with id: {guideline_id}")

  repo = GuidelineRepository(db)
  guideline = await repo.get(guideline_id)

  if not guideline:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guideline not found")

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

  # Allow manual override of criteria (even if file was re-processed, this would overwrite if sent)
  if request.criteria is not None:
    guideline.criteria = request.criteria

  # Update other fields if provided
  if request.name is not None:
    guideline.name = request.name
  if request.description is not None:
    guideline.description = request.description
  if request.applicable_categories is not None:
    guideline.applicable_categories = request.applicable_categories

  # Persist updated guideline
  await repo.update(guideline)
  logger.debug(f"Successfully updated guideline: {guideline.guideline_id}")

  return guideline


@router.get(
  "/{guideline_id}/criteria",
  status_code=status.HTTP_200_OK,
  response_model=list[Criterion],
)
async def get_guideline_criteria(
  guideline_id: str,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
) -> list[Criterion]:
  """
  Retrieves all criteria for a specific guideline.
  """
  logger.debug(f"Fetching criteria for guideline ID: {guideline_id}")
  repo = GuidelineRepository(db)
  guideline = await repo.get(guideline_id)

  if not guideline:
    logger.warning(f"Guideline with ID '{guideline_id}' not found.")
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guideline not found")

  return guideline.criteria


@router.delete(
  "/{guideline_id}",
  status_code=status.HTTP_200_OK,
)
async def delete_guideline(
  guideline_id: str,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
):
  """
  Deletes a guideline document from the database.
  """
  logger.debug(f"Deleting guideline with id: {guideline_id}")
  repo = GuidelineRepository(db)

  # Check if exists first
  guideline = await repo.get(guideline_id)
  if not guideline:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guideline not found")

  await repo.delete(guideline_id)
  logger.info(f"Successfully deleted guideline: {guideline_id}")
  return
