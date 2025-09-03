import logging
import uuid
from fastapi import APIRouter, HTTPException, status, File, UploadFile, Form, Depends
from pydantic import BaseModel

from backend.core.models import AssetGroup, AssetVersion
from backend.core import storage
from backend.core.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/assets",
  tags=["assets"],
)


# --- Request Models ---
class GenerateAssetRequest(BaseModel):
  name: str
  category: str
  prompt: str


class CreateAssetVersionRequest(BaseModel):
  source_prompt: str
  source_version_id: str


class UpdateAssetGroupRequest(BaseModel):
  name: str
  category: str


# --- API Endpoints ---
@router.post("/upload", response_model=AssetGroup, status_code=status.HTTP_201_CREATED)
async def upload_asset(
  file: UploadFile = File(...),
  name: str = Form(...),
  category: str = Form(...),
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

  # Create the asset group structure
  new_group = AssetGroup(
    id=group_id,
    name=name,
    category=category,
    active_version=first_version,
    versions=[first_version],
  )

  # Save the group's metadata
  await storage.save_asset_group(new_group)

  return new_group


@router.post(
  "/generate", response_model=AssetGroup, status_code=status.HTTP_201_CREATED
)
async def generate_asset(
  request: GenerateAssetRequest, current_user: dict = Depends(get_current_user)
):
  """
  Creates a new AssetGroup and its first AssetVersion in Google Cloud Storage.
  """
  group_id = f"asset_grp_{uuid.uuid4().hex[:10]}"

  # Create the first version in GCS
  first_version = storage.create_asset_version_in_gcs(
    asset_group_id=group_id, source_prompt=request.prompt
  )

  # Create the asset group structure
  new_group = AssetGroup(
    id=group_id,
    name=request.name,
    category=request.category,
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


@router.post(
  "/create-from-gcs", response_model=AssetGroup, status_code=status.HTTP_201_CREATED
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
  )

  # Create the asset group structure
  new_group = AssetGroup(
    id=group_id,
    name=request.name,
    category=request.category,
    active_version=first_version,
    versions=[first_version],
  )

  # Save the group's metadata
  await storage.save_asset_group(new_group)

  return new_group


@router.get("/groups", response_model=list[AssetGroup])
async def list_asset_groups(current_user: dict = Depends(get_current_user)):
  """
  Lists all AssetGroups with their active versions from Firestore.
  """
  return await storage.list_asset_groups()


@router.put("/groups/{asset_group_id}", response_model=AssetGroup)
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

  await storage.save_asset_group(asset_group)
  return asset_group


@router.delete("/groups/{asset_group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset_group(
  asset_group_id: str, current_user: dict = Depends(get_current_user)
):
  """
  Deletes an asset group and all its associated files.
  """
  await storage.delete_asset_group(asset_group_id)
  return


@router.get("/groups/{asset_group_id}/versions", response_model=list[AssetVersion])
async def list_asset_versions(
  asset_group_id: str, current_user: dict = Depends(get_current_user)
):
  """
  Lists all AssetVersions for a given asset group from Firestore.
  """
  asset_group = await storage.get_asset_group(asset_group_id)
  if not asset_group:
    raise HTTPException(status_code=404, detail="Asset group not found")
  return asset_group.versions
