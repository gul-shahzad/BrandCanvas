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


class CampaignStatus(str, Enum):
  DRAFT = "DRAFT"
  PENDING_APPROVAL = "PENDING_APPROVAL"
  APPROVED = "APPROVED"
  REJECTED = "REJECTED"


class ReportStatus(str, Enum):
  PENDING = "PENDING"
  IN_PROGRESS = "IN_PROGRESS"
  COMPLETED = "COMPLETED"
  FAILED = "FAILED"


class GuidelineStatus(str, Enum):
  PENDING = "PENDING"
  IN_PROGRESS = "IN_PROGRESS"
  COMPLETED = "COMPLETED"
  FAILED = "FAILED"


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


class AssetVersion(BaseModel):
  id: str = Field(..., description="Unique identifier for the asset version")
  source_prompt: str
  gcs_path: str  # Permanent path to the object in GCS
  thumbnail_gcs_path: str | None = None  # Permanent path to the thumbnail in GCS
  url: str  # Temporary signed URL for client access
  thumbnail_url: str  # Temporary signed URL for client access
  source_version_id: str | None = None
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AssetGroup(BaseModel):
  id: str = Field(..., description="Unique identifier for the asset group")
  name: str
  category: str
  tags: list[str] = Field(default_factory=list, description="Tags associated with the asset")
  active_version: AssetVersion
  versions: list[AssetVersion] = []
  campaign_id: str | None = Field(default=None, description="ID of the campaign this asset is assigned to")
  evaluation_score: AssetEvaluation | None = None
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Criterion(BaseModel):
  criterion_id: str = Field(..., description="Unique identifier for the criterion")
  name: str
  criterion_value: str
  severity: Severity


class Guideline(BaseModel):
  guideline_id: str = Field(
    default_factory=lambda: f"guide_{uuid.uuid4().hex[:10]}",
    description="Unique identifier for the guideline",
  )
  guideline_version_id: str
  name: str
  description: str
  file_uri: str
  applicable_categories: list[Category]
  criteria: list[Criterion] = Field(default_factory=list)
  status: GuidelineStatus = Field(default=GuidelineStatus.PENDING, description="Processing status of the guideline")
  progress: int = Field(default=0, description="Progress percentage (0-100)")
  current_step: str = Field(default="", description="Description of current processing step")
  error_message: str | None = Field(default=None, description="Error message if processing failed")
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Campaign(BaseModel):
  campaign_id: str = Field(..., description="Unique identifier for the campaign")
  campaign_version_id: str
  campaign_status: CampaignStatus = Field(default_factory=lambda: CampaignStatus.DRAFT)
  additional_guidance: str
  name: str
  description: str
  asset_ids: list[str] = Field(default=[], description="List of asset group IDs")
  assets: list[AssetGroup] = Field(default=[], description="Populated asset data (not stored)")
  guidelines: list[Guideline]
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  last_updated: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CampaignCreateRequest(BaseModel):
  name: str
  description: str
  additional_guidance: str | None = None
  asset_ids: list[str] = []
  guidelines: list[Guideline] = []


class CampaignUpdateRequest(BaseModel):
  name: str | None = None
  description: str | None = None
  additional_guidance: str | None = None
  asset_ids: list[str] | None = None
  guidelines: list[Guideline] | None = None


class CampaignStatusUpdateRequest(BaseModel):
  campaign_status: CampaignStatus


class CampaignEvaluationResult(BaseModel):
  """The final response body from the evaluation service."""

  campaign_id: str
  mean_score: float
  results: list[AssetEvaluation]


class Report(BaseModel):
  """An evaluation report."""

  report_id: str = Field(..., description="Unique identifier for the report")
  campaign_id: str = Field(..., description="ID of the campaign being evaluated")
  status: ReportStatus
  progress: int = Field(default=0, description="Progress percentage (0-100)")
  current_step: str = Field(default="", description="Description of current evaluation step")
  total_assets: int = Field(default=0, description="Total number of assets to evaluate")
  completed_assets: int = Field(default=0, description="Number of assets evaluated")
  result: CampaignEvaluationResult | None = None
  error_message: str | None = Field(default=None, description="Error message if evaluation failed")
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
  updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


# Image Generation Models
class ImageGenerationType(str, Enum):
  TEXT_TO_IMAGE = "text_to_image"
  IMAGE_TO_IMAGE = "image_to_image"


class ImageGenerationRequest(BaseModel):
  prompt: str = Field(..., description="Text prompt for image generation")
  images: list[str] | None = Field(None, description="Base64 encoded images for image-to-image generation")
  image_mime_types: list[str] | None = Field(None, description="MIME types for the input images")
  aspect_ratio: str = Field(
    "1:1",
    description="Aspect ratio for generated image (only for Imagen text-to-image)",
  )
  resolution: str = Field(
    "1024x1024",
    description="Output resolution (only for Imagen text-to-image)",
  )
  number_of_images: int = Field(1, ge=1, le=8, description="Number of images to generate (1-8)")
  negative_prompt: str | None = Field(None, description="What to avoid in the generated image")
  output_mime_type: str = Field("image/jpeg", description="MIME type of generated image (for Imagen)")
  person_generation: str = Field("allow_all", description="Person generation policy")
  safety_filter_level: str = Field("block_few", description="Safety filter level")
  add_watermark: bool = Field(True, description="Add watermark to generated images")
  guidance_scale: float | None = Field(
    None,
    ge=0.0,
    le=100.0,
    description="Controls prompt adherence (higher = more adherence)",
  )
  language: str | None = Field(None, description="Language of the text prompt (e.g., 'en', 'es')")
  output_compression_quality: int | None = Field(
    None,
    ge=1,
    le=100,
    description="JPEG compression quality (1-100, only for JPEG output)",
  )
  enhance_prompt: bool = Field(False, description="Whether to use prompt rewriting logic")
  output_format: str = Field("image/png", description="Output format for generated images (for Gemini edits)")
  guideline_ids: list[str] | None = Field(None, description="Guideline identifiers for aligned image generation")

  @field_validator("images")
  @classmethod
  def validate_images(cls, v):
    if v and len(v) > 4:
      raise ValueError("Maximum 4 images allowed for image-to-image generation")
    return v

  @field_validator("image_mime_types")
  @classmethod
  def validate_mime_types(cls, v, info):
    if v and "images" in info.data:
      images = info.data.get("images")
      if images and len(v) != len(images):
        raise ValueError("Number of MIME types must match number of images")
    return v


class ImageGenerationResponse(BaseModel):
  generation_type: ImageGenerationType
  images: list[Any] = Field(..., description="List of generated images")
  gcs_uris: list[str] | None = Field(None, description="Google Cloud Storage URIs if images were saved")
  thumbnail_uris: list[str] | None = Field(None, description="Google Cloud Storage URIs for thumbnails")
  metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata about the generation")


class ImageEditRequest(BaseModel):
  instruction: str = Field(..., description="Editing instruction")
  source_image: str = Field(..., description="Base64 encoded source image")
  source_mime_type: str = Field("image/jpeg", description="MIME type of source image")
  reference_image: str | None = Field(None, description="Base64 encoded reference image for multi-step edits")
  reference_mime_type: str | None = Field(None, description="MIME type of reference image")
  maintain_content: bool = Field(
    True,
    description="Preserve original objects, only modify style/lighting/colors",
  )
  output_format: str = Field("image/png", description="Output format for edited image")
  guideline_ids: list[str] | None = Field(None, description="Guideline identifiers for aligned image editing")


class FilePayload(BaseModel):
  content: str  # base64 content
  mime_type: str
  filename: str


class GuidelineCreatePayload(BaseModel):
  name: str
  description: str
  applicable_categories: list[Category]
  file: FilePayload


class GuidelineUpdatePayload(BaseModel):
  name: str | None = None
  description: str | None = None
  applicable_categories: list[Category] | None = None
  file: FilePayload | None = None


class Feedback(BaseModel):
  """A user feedback entry."""

  email: str | None = None
  message: str
  created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
