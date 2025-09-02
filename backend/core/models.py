from datetime import UTC, datetime

from pydantic import BaseModel, Field


class AssetVersion(BaseModel):
    id: str = Field(..., description="Unique identifier for the asset version")
    source_prompt: str
    gcs_path: str  # Permanent path to the object in GCS
    url: str  # Temporary signed URL for client access
    thumbnail_url: str  # Temporary signed URL for client access
    source_version_id: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AssetGroup(BaseModel):
    id: str = Field(..., description="Unique identifier for the asset group")
    name: str
    category: str
    active_version: AssetVersion
    versions: list[AssetVersion] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
