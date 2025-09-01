import logging

import uuid
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from backend.core.models import AssetGroup, AssetVersion

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/assets",
    tags=["assets"],
)


# --- Mock Database ---
# In a real application, this would be a database (e.g., PostgreSQL, MongoDB)
DB: dict[str, AssetGroup] = {}


# --- Helper Functions ---
def _generate_mock_urls() -> tuple[str, str]:
    """Generates placeholder image URLs."""
    seed = uuid.uuid4().hex
    url = f"https://picsum.photos/seed/{seed}/600/400"
    thumbnail_url = f"https://picsum.photos/seed/{seed}/300/200"
    return url, thumbnail_url


# --- MOCK DATA POPULATION ---
def _populate_mock_db():
    """Clears and populates the mock DB with sample data."""
    DB.clear()

    # Asset Group 1: Product Shots - Headphones
    url1, thumb1 = _generate_mock_urls()
    ver1 = AssetVersion(
        id="asset_ver_abc123",
        source_prompt="A professional photo of our new wireless headphones on a clean white background.",
        url=url1,
        thumbnail_url=thumb1,
    )
    group1 = AssetGroup(
        id="asset_grp_headphones",
        name="Wireless Headphones",
        category="Product Shots",
        active_version=ver1,
        versions=[ver1],
    )
    DB[group1.id] = group1

    # Asset Group 2: Lifestyle Images - Shoes
    url2, thumb2 = _generate_mock_urls()
    ver2 = AssetVersion(
        id="asset_ver_def456",
        source_prompt="A person happily jogging in the park wearing our new running shoes.",
        url=url2,
        thumbnail_url=thumb2,
    )
    url3, thumb3 = _generate_mock_urls()
    ver3 = AssetVersion(
        id="asset_ver_ghi789",
        source_prompt="A close-up of the running shoes, showing the new sole design, with a blurred park background.",
        source_version_id=ver2.id,
        url=url3,
        thumbnail_url=thumb3,
    )
    group2 = AssetGroup(
        id="asset_grp_runningshoes",
        name="Running Shoes",
        category="Lifestyle",
        active_version=ver3,
        versions=[ver2, ver3],
    )
    DB[group2.id] = group2

    # Asset Group 3: Social Media Ads - Summer Sale
    url4, thumb4 = _generate_mock_urls()
    ver4 = AssetVersion(
        id="asset_ver_jkl012",
        source_prompt="A vibrant and eye-catching graphic for a summer sale social media post.",
        url=url4,
        thumbnail_url=thumb4,
    )
    group3 = AssetGroup(
        id="asset_grp_summersale",
        name="Summer Sale Campaign",
        category="Social Media",
        active_version=ver4,
        versions=[ver4],
    )
    DB[group3.id] = group3

# Populate the DB when the module is loaded
_populate_mock_db()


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
    Creates a new AssetGroup and its first AssetVersion.
    Simulates generating an image and storing it in a cloud bucket.
    """
    url, thumbnail_url = _generate_mock_urls()

    first_version = AssetVersion(
        id=f"asset_ver_{uuid.uuid4().hex[:10]}",
        source_prompt=request.prompt,
        url=url,
        thumbnail_url=thumbnail_url,
    )

    new_group = AssetGroup(
        id=f"asset_grp_{uuid.uuid4().hex[:10]}",
        name=request.name,
        category=request.category,
        active_version=first_version,
        versions=[first_version],
    )

    DB[new_group.id] = new_group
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
    Creates a new AssetVersion for an existing asset group.
    This represents an "edit" or "variation" flow.
    """
    asset_group = DB.get(asset_group_id)
    if not asset_group:
        raise HTTPException(status_code=404, detail="Asset group not found")

    url, thumbnail_url = _generate_mock_urls()

    new_version = AssetVersion(
        id=f"asset_ver_{uuid.uuid4().hex[:10]}",
        source_prompt=request.source_prompt,
        source_version_id=request.source_version_id,
        url=url,
        thumbnail_url=thumbnail_url,
    )

    asset_group.versions.append(new_version)
    # Optionally, set the new version as the active one
    asset_group.active_version = new_version

    return new_version


@router.get("/groups", response_model=list[AssetGroup])
async def list_asset_groups():
    """
    Lists all AssetGroups with their active versions.
    """
    return list(DB.values())


@router.get(
    "/groups/{asset_group_id}/versions", response_model=list[AssetVersion]
)
async def list_asset_versions(asset_group_id: str):
    """
    Lists all AssetVersions for a given asset group.
    """
    asset_group = DB.get(asset_group_id)
    if not asset_group:
        raise HTTPException(status_code=404, detail="Asset group not found")
    return asset_group.versions
