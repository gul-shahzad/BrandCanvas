from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Severity(str, Enum):
  BLOCKER = "BLOCKER"
  WARNING = "WARNING"


class Category(str, Enum):
  IMAGE = "IMAGE"
  VIDEO = "VIDEO"
  LINKEDIN_POST = "LINKEDIN_POST"


class CampaignStatus(str, Enum):
  DRAFT = "DRAFT"
  PENDING_APPROVAL = "PENDING_APPROVAL"
  APPROVED = "APPROVED"
  REJECTED = "REJECTED"


class ReportStatus(str, Enum):
  PENDING = "PENDING"
  COMPLETED = "COMPLETED"
  FAILED = "FAILED"


class AssetVersion(BaseModel):
  id: str = Field(..., description="Unique identifier for the asset version")
  source_prompt: str
  gcs_path: str  # Permanent path to the object in GCS
  url: str  # Temporary signed URL for client access
  thumbnail_url: str  # Temporary signed URL for client access
  source_version_id: str | None = None
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AssetGroup(BaseModel):
  id: str = Field(..., description="Unique identifier for the asset group")
  name: str
  category: str
  active_version: AssetVersion
  versions: list[AssetVersion] = []
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Criterion(BaseModel):
  criterion_id: str = Field(..., description="Unique identifier for the criterion")
  name: str
  criterion_value: str
  severity: Severity


class Guideline(BaseModel):
  guideline_id: str = Field(..., description="Unique identifier for the guideline")
  guideline_version_id: str
  name: str
  description: str
  file_uri: str
  applicable_categories: list[Category]
  criteria: list[Criterion]
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Campaign(BaseModel):
  campaign_id: str = Field(..., description="Unique identifier for the campaign")
  campaign_version_id: str
  campaign_status: CampaignStatus
  additional_guidance: str
  name: str
  description: str
  assets: list[AssetGroup]
  guidelines: list[Guideline]
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Report(BaseModel):
  report_id: str = Field(..., description="Unique identifier for the report")
  status: ReportStatus
  result: dict[str, Any] | None = None
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
