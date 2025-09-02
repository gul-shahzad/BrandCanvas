import logging
import uuid
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from backend.core.models import AssetGroup, AssetVersion
from backend.core import storage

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


# --- API Endpoints ---
@router.post("/generate", response_model=AssetGroup, status_code=status.HTTP_201_CREATED)
async def generate_asset(request: GenerateAssetRequest):
    """
    Creates a new AssetGroup and its first AssetVersion in Google Cloud Storage.
    """
    group_id = f"asset_grp_{uuid.uuid4().hex[:10]}"

    # Create the first version in GCS
    first_version = storage.create_asset_version_in_gcs(
        asset_group_id=group_id,
        source_prompt=request.prompt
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
    storage.save_asset_group(new_group)

    return new_group


@router.post(
    "/groups/{asset_group_id}/versions",
    response_model=AssetVersion,
    status_code=status.HTTP_201_CREATED,
)
async def create_asset_version(
        asset_group_id: str, request: CreateAssetVersionRequest
):
    """
    Creates a new AssetVersion for an existing asset group in GCS.
    """
    asset_group = storage.get_asset_group(asset_group_id)
    if not asset_group:
        raise HTTPException(status_code=404, detail="Asset group not found")

    new_version = storage.create_asset_version_in_gcs(
        asset_group_id=asset_group_id,
        source_prompt=request.source_prompt,
        source_version_id=request.source_version_id,
    )

    # Update the asset group's metadata
    asset_group.versions.append(new_version)
    asset_group.active_version = new_version
    storage.save_asset_group(asset_group)

    return new_version


@router.get("/groups", response_model=list[AssetGroup])
async def list_asset_groups():
    """
    Lists all AssetGroups with their active versions from GCS.
    """
    return storage.list_asset_groups()


@router.get(
    "/groups/{asset_group_id}/versions", response_model=list[AssetVersion]
)
async def list_asset_versions(asset_group_id: str):
    """
    Lists all AssetVersions for a given asset group from GCS.
    """
    asset_group = storage.get_asset_group(asset_group_id)
    if not asset_group:
        raise HTTPException(status_code=404, detail="Asset group not found")
    return asset_group.versions
