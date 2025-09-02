from datetime import UTC, datetime
from enum import Enum
from typing import Any
import uuid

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
  guideline_id: str = Field(default_factory=lambda: f"guide_{uuid.uuid4().hex[:10]}", description="Unique identifier for the guideline")
  guideline_version_id: str = Field(default_factory=lambda: f"guide_ver_{uuid.uuid4().hex[:10]}")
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
  campaign_status: CampaignStatus = Field(default_factory=lambda: CampaignStatus.DRAFT)
  additional_guidance: str
  name: str
  description: str
  assets: list[AssetGroup]
  guidelines: list[Guideline]
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CampaignCreateRequest(BaseModel):
  name: str
  description: str
  additional_guidance: str | None = None
  assets: list[AssetGroup] = []
  guidelines: list[Guideline] = []


class CampaignUpdateRequest(BaseModel):
  name: str | None = None
  description: str | None = None
  additional_guidance: str | None = None
  assets: list[AssetGroup] | None = None
  guidelines: list[Guideline] | None = None


class CriterionRubric(BaseModel):
  """A record for storing a question, its choices, the ground truth answer, and justification."""

  criterion_id: str
  question: str
  gt_answer: str
  answer_choices: list[str]
  justification: str


class CriterionVerdict(CriterionRubric):
  """A criterion rubric extended with the model's verdict."""

  verdict: str


class GuidelineVerdict(BaseModel):
  """The verdict for a specific guideline."""

  guideline_id: str
  mean_score: float
  verdicts: list[CriterionVerdict]


class AssetEvaluation(BaseModel):
  """Detailed evaluation result for a single asset."""

  asset_id: str
  description: str
  guideline_verdicts: list[GuidelineVerdict]
  final_score: float


class CampaignEvaluationResult(BaseModel):
  """The final response body from the evaluation service."""

  campaign_id: str
  mean_score: float
  results: list[AssetEvaluation]


class Report(BaseModel):
  report_id: str = Field(..., description="Unique identifier for the report")
  status: ReportStatus
  result: CampaignEvaluationResult | None = None
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
