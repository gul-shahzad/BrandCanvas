# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class Severity(str, Enum):
  BLOCKER = "BLOCKER"
  WARNING = "WARNING"


class Category(str, Enum):
  IMAGE = "IMAGE"
  VIDEO = "VIDEO"
  LINKEDIN_POST = "LINKEDIN_POST"


class CriterionRubric(BaseModel):
  """A record for storing a question, its ground truth answer, and justification."""

  guideline_id: str = ""  # simplifies testing
  criterion_id: str
  question: str
  gt_answer: str
  gt_justification: str = ""  # simplifies testing


class CriterionVerdict(CriterionRubric):
  """A criterion rubric extended with the model's verdict."""

  verdict: str
  justification: str = ""  # simplifies testing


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


class Criterion(BaseModel):
  criterion_id: str = Field(
    default_factory=lambda: f"criterion_{uuid.uuid4().hex[:10]}",
    description="Unique identifier for the criterion",
  )
  name: str
  criterion_value: str
  severity: Severity


class GuidelineBase(BaseModel):
  guideline_id: str = Field(
    default_factory=lambda: f"guide_{uuid.uuid4().hex[:10]}",
    description="Unique identifier for the guideline",
  )
  name: str
  description: str
  criteria: list[Criterion]


class GuidelineResponse(GuidelineBase):
  applicable_categories: list[Category]
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class EvalGuideline(GuidelineBase):
  file_uri: str

class Guideline(EvalGuideline, GuidelineResponse):
  pass


class Asset(BaseModel):
  asset_id: str
  asset_uri: str
  asset_prompt: str
  category: Category
  video_reference_image_uris: list[str] = Field(default_factory=list)


class EvaluationRequest(BaseModel):
  assets: list[Asset] = Field(default_factory=list)
  guidelines: list[EvalGuideline] = Field(default_factory=list)
  additional_guidance: str = ""


class GuidelineRequest(BaseModel):
  file_uri: str
  mime_type: str
