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

import logging
import uuid
from datetime import UTC, datetime
from functools import lru_cache

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core import storage
from backend.core.auth import get_current_user_multi
from backend.core.config import settings
from backend.core.database import get_db
from backend.core.models import AssetEvaluation, AssetGroup, Guideline
from backend.core.repositories import AssetGroupRepository
from backend.eval.service import EvalService

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/assets",
  tags=["assets"],
)


class UpdateAssetGroupRequest(BaseModel):
  name: str
  category: str
  tags: list[str] = Field(default_factory=list, description="Tags for organizing and searching assets")


# --- API Endpoints ---
@router.post("", response_model=AssetGroup, status_code=status.HTTP_201_CREATED)
async def upload_asset(
  file: UploadFile = File(...),
  name: str = Form(...),
  category: str = Form(...),
  tags: str = Form(""),  # Comma-separated tags
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
):
  """
  Uploads a new asset and creates its corresponding AssetGroup.
  """
  group_id = f"asset_grp_{uuid.uuid4().hex[:10]}"
  file_content = await file.read()

  # Create the first version from the uploaded file
  first_version = storage.create_asset_version_from_upload(
    asset_group_id=group_id,
    file_name=file.filename,
    file_content=file_content,
    file_content_type=file.content_type,
  )

  # Parse tags from comma-separated string
  parsed_tags = [tag.strip() for tag in tags.split(",") if tag.strip()] if tags else []

  # Create the asset group structure
  new_group = AssetGroup(
    id=group_id,
    name=name,
    category=category,
    tags=parsed_tags,
    active_version=first_version,
    versions=[first_version],
  )

  # Save the group's metadata
  repo = AssetGroupRepository(db)
  await repo.create(new_group)

  return new_group


class CreateAssetFromGCSRequest(BaseModel):
  name: str
  category: str
  prompt: str
  gcs_path: str
  thumbnail_gcs_path: str | None = None
  tags: list[str] = Field(default_factory=list, description="Tags for organizing and searching assets")


@router.post("/from-gcs", response_model=AssetGroup, status_code=status.HTTP_201_CREATED)
async def create_asset_from_gcs(
  request: CreateAssetFromGCSRequest,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
):
  """
  Creates a new AssetGroup from a file already in Google Cloud Storage.
  """
  group_id = f"asset_grp_{uuid.uuid4().hex[:10]}"

  # Create the first version from the GCS path
  first_version = storage.create_asset_version_from_gcs_path(
    asset_group_id=group_id,
    source_prompt=request.prompt,
    gcs_path=request.gcs_path,
    thumbnail_gcs_path=request.thumbnail_gcs_path,
  )

  # Create the asset group structure
  new_group = AssetGroup(
    id=group_id,
    name=request.name,
    category=request.category,
    tags=request.tags,
    active_version=first_version,
    versions=[first_version],
  )

  # Save the group's metadata
  repo = AssetGroupRepository(db)
  await repo.create(new_group)

  return new_group


@router.get("", response_model=list[AssetGroup])
async def list_asset_groups(
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
):
  """
  Lists all AssetGroups with their active versions.
  """
  repo = AssetGroupRepository(db)
  return await repo.list_with_urls()


@router.put("/{asset_group_id}", response_model=AssetGroup)
async def update_asset_group(
  asset_group_id: str,
  request: UpdateAssetGroupRequest,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
):
  """
  Updates an existing AssetGroup's metadata (name, category, tags).
  """
  repo = AssetGroupRepository(db)
  # Get the existing asset group
  asset_group = await repo.get_with_urls(asset_group_id)
  if not asset_group:
    raise HTTPException(status_code=404, detail="Asset group not found")

  # Update fields
  asset_group.name = request.name
  asset_group.category = request.category
  asset_group.tags = request.tags
  asset_group.last_updated = datetime.now(UTC)

  await repo.update(asset_group)
  return asset_group


@router.delete("/{asset_group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset_group(
  asset_group_id: str,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
):
  """
  Deletes an AssetGroup from both Storage and Database.
  """
  repo = AssetGroupRepository(db)
  # Get the asset group first to verify it exists
  asset_group = await repo.get(asset_group_id)
  if not asset_group:
    raise HTTPException(status_code=404, detail="Asset group not found")

  # Delete from DB
  await repo.delete(asset_group_id)

  # Delete from GCS
  await storage.delete_asset_group_files(asset_group_id)


class EvaluateAssetRequest(BaseModel):
  guidelines: list[Guideline]
  additional_guidance: str = ""


@router.post("/{asset_group_id}/evaluate", response_model=AssetEvaluation)
async def evaluate_asset(
  asset_group_id: str,
  request: EvaluateAssetRequest,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
):
  """
  Evaluates an asset against guidelines.
  """
  repo = AssetGroupRepository(db)
  # Get the asset group
  asset_group = await repo.get_with_urls(asset_group_id)
  if not asset_group:
    raise HTTPException(status_code=404, detail="Asset group not found")

  # Validate that we have at least one guideline
  if not request.guidelines:
    raise HTTPException(status_code=400, detail="At least one guideline is required")

  # Evaluate the asset using the eval service
  eval_service = get_eval_service()
  evaluation = await eval_service.evaluate_asset(
    asset_id=asset_group.id,
    asset_uri=asset_group.active_version.gcs_path,
    description=asset_group.active_version.source_prompt or asset_group.name,
    guidelines=request.guidelines,
    additional_guidance=request.additional_guidance,
  )

  # Store the evaluation result
  asset_group.evaluation_score = evaluation
  await repo.update(asset_group)

  return evaluation


class BulkEvaluationUpdate(BaseModel):
  evaluations: dict[str, AssetEvaluation] = Field(
    ...,
    description="Map of asset_id to AssetEvaluation for bulk update",
  )


@router.patch("/evaluations", response_model=dict[str, str])
async def update_asset_evaluations_bulk(
  request: BulkEvaluationUpdate,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
):
  """
  Bulk update evaluation scores for multiple asset groups.
  Used after campaign evaluation to update all assets at once.
  """
  repo = AssetGroupRepository(db)
  success_count = 0
  failed_ids = []

  for asset_id, evaluation in request.evaluations.items():
    try:
      # Get the existing asset group
      asset_group = await repo.get(asset_id)
      if not asset_group:
        failed_ids.append(asset_id)
        continue

      # Update with the evaluation result
      asset_group.evaluation_score = evaluation
      asset_group.last_updated = datetime.now(UTC)

      await repo.update(asset_group)
      success_count += 1
    except Exception as e:
      logger.error(f"Failed to update asset {asset_id}: {e}")
      failed_ids.append(asset_id)

  return {
    "status": "completed",
    "updated": str(success_count),
    "failed": str(len(failed_ids)),
    "failed_ids": ",".join(failed_ids) if failed_ids else "",
  }


@lru_cache(maxsize=1)
def get_eval_service() -> EvalService:
  """Returns a singleton instance of the evaluation service."""
  return EvalService(
    project_id=settings.PROJECT_ID,
    location=settings.LOCATION,
    model_name=settings.MODEL,
  )
