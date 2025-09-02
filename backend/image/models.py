from enum import Enum
from typing import Any

from google.genai.types import Image
from pydantic import BaseModel, Field, field_validator


class ImageGenerationType(str, Enum):
  TEXT_TO_IMAGE = "text_to_image"
  IMAGE_TO_IMAGE = "image_to_image"


class AspectRatio(str, Enum):
  """Aspect ratio options for Imagen text-to-image generation."""

  SQUARE = "1:1"
  PORTRAIT = "9:16"
  LANDSCAPE = "16:9"
  THREE_FOUR = "3:4"
  FOUR_THREE = "4:3"


class SafetyFilterLevel(str, Enum):
  BLOCK_NONE = "block_none"
  BLOCK_FEW = "block_few"
  BLOCK_SOME = "block_some"
  BLOCK_MOST = "block_most"


class PersonGeneration(str, Enum):
  DONT_ALLOW = "dont_allow"
  ALLOW_ADULT = "allow_adult"
  ALLOW_ALL = "allow_all"


class ImageResolution(str, Enum):
  """Output resolution options for Imagen text-to-image generation."""

  RESOLUTION_1K = "1024x1024"  # 1K resolution
  RESOLUTION_2K = "2048x2048"  # 2K resolution


class ImageFormat(str, Enum):
  JPEG = "image/jpeg"
  PNG = "image/png"
  WEBP = "image/webp"


class ImageGenerationRequest(BaseModel):
  prompt: str = Field(..., description="Text prompt for image generation")
  images: list[str] | None = Field(
    None, description="Base64 encoded images for image-to-image generation"
  )
  image_mime_types: list[str] | None = Field(
    None, description="MIME types for the input images"
  )
  aspect_ratio: AspectRatio = Field(
    AspectRatio.SQUARE,
    description="Aspect ratio for generated image (only for Imagen text-to-image)",
  )
  resolution: ImageResolution = Field(
    ImageResolution.RESOLUTION_1K,
    description="Output resolution (only for Imagen text-to-image)",
  )
  number_of_images: int = Field(
    1, ge=1, le=8, description="Number of images to generate (1-8)"
  )
  negative_prompt: str | None = Field(
    None, description="What to avoid in the generated image"
  )
  output_mime_type: str = Field(
    "image/jpeg", description="MIME type of generated image (for Imagen)"
  )
  person_generation: PersonGeneration = Field(
    PersonGeneration.ALLOW_ALL, description="Person generation policy"
  )
  safety_filter_level: SafetyFilterLevel = Field(
    SafetyFilterLevel.BLOCK_FEW, description="Safety filter level"
  )
  add_watermark: bool = Field(True, description="Add watermark to generated images")
  guidance_scale: float | None = Field(
    None,
    ge=0.0,
    le=100.0,
    description="Controls prompt adherence (higher = more adherence)",
  )
  seed: int | None = Field(None, description="Random seed for reproducible generation")
  language: str | None = Field(
    None, description="Language of the text prompt (e.g., 'en', 'es')"
  )
  output_compression_quality: int | None = Field(
    None,
    ge=1,
    le=100,
    description="JPEG compression quality (1-100, only for JPEG output)",
  )
  enhance_prompt: bool = Field(
    False, description="Whether to use prompt rewriting logic"
  )
  output_format: ImageFormat = Field(
    ImageFormat.PNG, description="Output format for generated images (for Gemini edits)"
  )
  guideline_ids: list[str] | None = Field(
    None, description="Guideline identifiers for aligned image generation"
  )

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
  images: list[Image] = Field(..., description="List of generated images")
  gcs_uris: list[str] | None = Field(
    None, description="Google Cloud Storage URIs if images were saved"
  )
  metadata: dict[str, Any] = Field(
    default_factory=dict, description="Additional metadata about the generation"
  )


class CloudStorageConfig(BaseModel):
  bucket_name: str = Field(..., description="GCS bucket name")
  folder_path: str | None = Field(
    "generated-images", description="Folder path within the bucket"
  )
  make_public: bool = Field(False, description="Make the uploaded image public")


class ImageEditRequest(BaseModel):
  instruction: str = Field(..., description="Editing instruction")
  source_image: str = Field(..., description="Base64 encoded source image")
  source_mime_type: str = Field(
    ImageFormat.JPEG, description="MIME type of source image"
  )
  reference_image: str | None = Field(
    None, description="Base64 encoded reference image for multi-step edits"
  )
  reference_mime_type: str | None = Field(
    None, description="MIME type of reference image"
  )
  maintain_content: bool = Field(
    True,
    description="Preserve original objects, only modify style/lighting/colors",
  )
  output_format: ImageFormat = Field(
    ImageFormat.PNG, description="Output format for edited image"
  )
  guideline_ids: list[str] | None = Field(
    None, description="Guideline identifiers for aligned image editing"
  )


class ImageServiceConfig(BaseModel):
  project_id: str = Field(..., description="Google Cloud project ID")
  location: str = Field("us-central1", description="Vertex AI location")
  imagen_model: str = Field(
    "imagen-4.0-generate-001", description="Imagen model version"
  )
  gemini_model: str = Field(
    "gemini-2.5-flash-image-preview", description="Gemini model version"
  )
  default_temperature: float = Field(0.0, ge=0.0, le=1.0)
  default_top_p: float = Field(0.95, ge=0.0, le=1.0)
  max_output_tokens: int = Field(8192, gt=0)
  enable_safety_filters: bool = Field(True, description="Enable safety filters")
