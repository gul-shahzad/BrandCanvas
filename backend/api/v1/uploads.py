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

"""API endpoints for handling file uploads."""

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.core import storage
from backend.core.auth import get_current_user_multi
from backend.core.config import settings

router = APIRouter(
  prefix="/uploads",
  tags=["uploads"],
)

logger = logging.getLogger(__name__)


class SignedURLRequest(BaseModel):
  file_name: str
  content_type: str


class SignedURLResponse(BaseModel):
  signed_url: str
  gcs_url: str


@router.post("/signed-url", response_model=SignedURLResponse)
def get_signed_url(
  request: SignedURLRequest,
  user: dict = Depends(get_current_user_multi),
):
  """
  Get a signed URL for uploading a file to Google Cloud Storage.
  """
  logger.info(f"Generating signed URL for user {user.get('email')} and file {request.file_name}")
  if not settings.GCS_BUCKET_NAME:
    logger.error("GCS_BUCKET_NAME is not configured.")
    raise HTTPException(status_code=500, detail="GCS bucket name is not configured.")

  # Construct the full GCS path
  gcs_path = f"uploads/{user['email']}/{request.file_name}"

  try:
    signed_url = storage.generate_signed_url(
      bucket_name=settings.GCS_BUCKET_NAME,
      file_name=gcs_path,
      content_type=request.content_type,
    )

    gcs_url = f"gs://{settings.GCS_BUCKET_NAME}/{gcs_path}"

    logger.info(f"Successfully generated signed URL for {gcs_path}")
    return SignedURLResponse(signed_url=signed_url, gcs_url=gcs_url)
  except Exception as e:
    logger.error(f"Failed to generate signed URL: {e}", exc_info=True)
    raise HTTPException(status_code=500, detail=f"Failed to generate signed URL: {e}")
