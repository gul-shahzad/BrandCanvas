
from fastapi import APIRouter
from pydantic import BaseModel

from backend.core.models import AssetGroup, AssetVersion

router = APIRouter()


class GenerateAssetRequest(BaseModel):
    name: str
    category: str
    prompt: str


class CreateAssetVersionRequest(BaseModel):
    source_prompt: str
    source_version_id: str


@router.post("/assets/generate", response_model=AssetGroup)
async def generate_asset(request: GenerateAssetRequest):
    # TODO: Implement asset generation logic
    return {"message": "Asset generation not implemented"}


@router.post("/assets/groups/{asset_group_id}/versions", response_model=AssetVersion)
async def create_asset_version(
    asset_group_id: str, request: CreateAssetVersionRequest
):
    # TODO: Implement asset version creation logic
    return {
        "message": f"Asset version creation for group {asset_group_id} not implemented"
    }


@router.get("/assets/groups", response_model=list[AssetGroup])
async def list_asset_groups():
    # TODO: Implement asset group listing logic
    return {"message": "Asset group listing not implemented"}


@router.get(
    "/assets/groups/{asset_group_id}/versions", response_model=list[AssetVersion]
)
async def list_asset_versions(asset_group_id: str):
    # TODO: Implement asset version listing logic
    return {
        "message": f"Asset version listing for group {asset_group_id} not implemented"
    }
