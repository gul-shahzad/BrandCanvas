import logging
import uuid
from datetime import datetime, UTC
from functools import lru_cache

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel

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
  tags: list[str] = []


# --- API Endpoints ---
@router.post("/", response_model=AssetGroup, status_code=status.HTTP_201_CREATED)
async def upload_asset(
  file: UploadFile = File(...),
  name: str = Form(...),
  category: str = Form(...),
  tags: str = Form(""),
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
  tags: list[str] = []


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
  Updates an AssetGroup's mutable fields.
  """
  asset_group = await storage.get_asset_group(asset_group_id)
  if not asset_group:
    raise HTTPException(status_code=404, detail="Asset group not found")

  # Update fields
  asset_group.name = request.name
  asset_group.category = request.category

  # Update the last_updated timestamp
  asset_group.last_updated = datetime.now(UTC)
  asset_group.tags = request.tags

  await storage.save_asset_group(asset_group)
  return asset_group


@router.delete("/{asset_group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset_group(
  asset_group_id: str, current_user: dict = Depends(get_current_user)
):
  """
  Deletes an asset group and all its associated files.
  """
  await storage.delete_asset_group(asset_group_id)
  return


class EvaluateAssetRequest(BaseModel):
  guidelines: list[Guideline]
  additional_guidance: str = ""


@router.post("/{asset_group_id}/evaluate", response_model=AssetEvaluation)
async def evaluate_asset(
  asset_group_id: str,
  request: EvaluateAssetRequest,
):
  """
  Evaluates a single asset against provided guidelines.
  """
  # Get the asset group
  asset_group = await storage.get_asset_group(asset_group_id)

  if asset_group:
    asset_version = asset_group.active_version

    evaluation = get_campaign_evaluator().evaluate_asset(
      asset_id=asset_group_id,
      asset_uri=asset_version.gcs_path,
      description=asset_version.source_prompt,
      guidelines=request.guidelines,
      additional_guidance=request.additional_guidance,
    )

    asset_group.evaluation_score = evaluation
    await storage.save_asset_group(asset_group)

    return evaluation
  else:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")


@lru_cache
def get_campaign_evaluator() -> EvalService:
  """Dependency function that creates a single, cached instance of the Evaluator."""
  return EvalService(
    project_id=settings.PROJECT_ID,
    location=settings.LOCATION,
    model_name=settings.MODEL,
  )
