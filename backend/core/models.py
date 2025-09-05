"""
Core data models for the Brand Alignment API.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum

from pydantic import BaseModel, Field


class Rubric(BaseModel):
  question: str
  answer_options: list[str]
  weight: int = 1


class GuidelineRule(BaseModel):
  id: str
  name: str
  description: str
  rubrics: list[Rubric] = []


class Guideline(BaseModel):
  guideline_id: str = Field(..., description="Unique identifier for the guideline")
  name: str
  description: str
  rules: list[GuidelineRule] = []
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AssetViolation(BaseModel):
  guideline_id: str
  rule_id: str
  severity: str
  justification: str


class AssetMetadata(BaseModel):
  """
  Example structure for extending asset data.
  """

  file_size: int | None = None
  file_type: str | None = None
  dimensions: tuple[int, int] | None = None  # width, height


class RubricVerdict(BaseModel):
  question: str
  verdict: str
  justification: str


class GuidelineRuleVerdict(BaseModel):
  rule_id: str
  verdicts: list[RubricVerdict] = []
  mean_score: float


class GuidelineVerdict(BaseModel):
  guideline_id: str
  verdicts: list[GuidelineRuleVerdict] = []
  mean_score: float


class AssetEvaluation(BaseModel):
  guideline_verdicts: list[GuidelineVerdict] = []
  final_score: float


class AssetVersion(BaseModel):
  id: str = Field(..., description="Unique identifier for this asset version")
  gcs_path: str
  url: str
  thumbnail_url: str | None = None
  source_prompt: str | None = None
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AssetGroup(BaseModel):
  id: str = Field(..., description="Unique identifier for the asset group")
  name: str
  category: str
  tags: list[str] = Field(
    default_factory=list, description="Tags for organizing and searching assets"
  )
  active_version: AssetVersion
  versions: list[AssetVersion] = []
  campaign_id: str | None = Field(
    default=None, description="ID of the campaign this asset is assigned to"
  )
  evaluation_score: AssetEvaluation | None = None
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Campaign(BaseModel):
  campaign_id: str = Field(..., description="Unique identifier for the campaign")
  name: str
  description: str
  platform: str
  objective: str
  target_audience: str
  asset_ids: list[str] = Field(default_factory=list, description="Asset IDs in this campaign")
  guideline_ids: list[str] = Field(default_factory=list, description="Guideline IDs for this campaign")
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))