from datetime import UTC, datetime
from enum import Enum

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


class Severity(str, Enum):
  BLOCKER = "BLOCKER"
  WARNING = "WARNING"


class Category(str, Enum):
  IMAGE = "IMAGE"
  VIDEO = "VIDEO"
  LINKEDIN_POST = "LINKEDIN_POST"


class Criterion(BaseModel):
  criterion_id: str
  name: str
  criterion_value: str
  severity: Severity


class Guideline(BaseModel):
  guideline_id: str
  guideline_version_id: str
  name: str
  description: str
  file_uri: str
  applicable_categories: list[Category]
  criteria: list[Criterion]
  created_at: datetime

class Campaign(BaseModel):
  campaign_id: str
  campaign_version_id: str
  additional_guidance: str
  name: str
  description: str
  assets: list[AssetGroup]
  guidelines: list[Guideline]
  created_at: datetime
