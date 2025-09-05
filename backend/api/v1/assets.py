import logging
import uuid
from datetime import datetime, UTC
from functools import lru_cache

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from backend.core import storage
from backend.core.auth import get_current_user
from backend.core.config import settings
from backend.core.models import AssetEvaluation, AssetGroup, Guideline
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
@router.post("/", response_model=AssetGroup, status_code=status.HTTP_201_CREATED)
async def upload_asset(
  file: UploadFile = File(...),
  name: str = Form(...),
  category: str = Form(...),
  tags: str = Form(""),  # Comma-separated tags
  current_user: dict = Depends(get_current_user),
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
  await storage.save_asset_group(new_group)

  return new_group


class CreateAssetFromGCSRequest(BaseModel):
  name: str
  category: str
  prompt: str
  gcs_path: str
  thumbnail_gcs_path: str | None = None
  tags: list[str] = Field(default_factory=list, description="Tags for organizing and searching assets")


@router.post(
  "/from-gcs", response_model=AssetGroup, status_code=status.HTTP_201_CREATED
)
async def create_asset_from_gcs(
  request: CreateAssetFromGCSRequest, current_user: dict = Depends(get_current_user)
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
  await storage.save_asset_group(new_group)

  return new_group


@router.get("/", response_model=list[AssetGroup])
async def list_asset_groups(current_user: dict = Depends(get_current_user)):
  """
  Lists all AssetGroups with their active versions from Firestore.
  """
  return await storage.list_asset_groups()


@router.put("/{asset_group_id}", response_model=AssetGroup)
async def update_asset_group(
  asset_group_id: str,
  request: UpdateAssetGroupRequest,
  current_user: dict = Depends(get_current_user),
):
  """
  Updates an existing AssetGroup's metadata (name, category, tags).
  """
  # Get the existing asset group
  asset_group = await storage.get_asset_group(asset_group_id)
  if not asset_group:
    raise HTTPException(status_code=404, detail="Asset group not found")

  # Update fields
  asset_group.name = request.name
  asset_group.category = request.category
  asset_group.tags = request.tags

  # Update the last_updated timestamp
  asset_group.last_updated = datetime.now(UTC)

  await storage.save_asset_group(asset_group)
  return asset_group


@router.delete("/{asset_group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset_group(
  asset_group_id: str, current_user: dict = Depends(get_current_user)
):
  """
  Deletes an AssetGroup from both Storage and Firestore.
  """
  # Get the asset group first to access its versions
  asset_group = await storage.get_asset_group(asset_group_id)
  if not asset_group:
    raise HTTPException(status_code=404, detail="Asset group not found")

  # Delete all versions from storage
  for version in asset_group.versions:
    storage.delete_asset_file(version.gcs_path)
    # Delete thumbnail if it exists
    if version.thumbnail_url:
      storage.delete_asset_file(version.thumbnail_url)

  # Delete the metadata from Firestore
  await storage.delete_asset_group(asset_group_id)


class EvaluateAssetRequest(BaseModel):
  guideline_id: str


@router.post("/{asset_group_id}/evaluate", response_model=AssetEvaluation)
async def evaluate_asset(
  asset_group_id: str,
  request: EvaluateAssetRequest,
  current_user: dict = Depends(get_current_user),
):
  """
  Evaluates an asset against a specific guideline.
  """
  # Get the asset group
  asset_group = await storage.get_asset_group(asset_group_id)
  if not asset_group:
    raise HTTPException(status_code=404, detail="Asset group not found")

  # Get the guideline
  guideline = await storage.get_guideline(request.guideline_id)
  if not guideline:
    raise HTTPException(status_code=404, detail="Guideline not found")

  # Evaluate the asset
  eval_service = get_eval_service()
  evaluation = await eval_service.evaluate_asset_simple(asset_group, guideline)

  # Store the evaluation result
  asset_group.evaluation_score = evaluation
  await storage.save_asset_group(asset_group)

  return evaluation


@lru_cache(maxsize=1)
def get_eval_service() -> EvalService:
  """Returns a singleton instance of the evaluation service."""
  return EvalService(
    gemini_api_key=settings.gemini_api_key,
    model_id=settings.eval_model_id,
  )