from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class VideoGenerationType(str, Enum):
  TEXT_TO_VIDEO = "text_to_video"
  IMAGE_TO_VIDEO = "image_to_video"
  VIDEO_TO_VIDEO = "video_to_video"


class AspectRatio(str, Enum):
  """Aspect ratio options for Veo text-to-video generation."""

  SQUARE = "1:1"
  PORTRAIT = "9:16"
  LANDSCAPE = "16:9"


class VideoResolution(str, Enum):
  """Output resolution options for Veo text-to-video generation."""

  RESOLUTION_SD = "960x540"  # SD resolution
  RESOLUTION_HD = "1920x1080"  # HD resolution


class VideoFormat(str, Enum):
  MP4 = "video/mp4"
  WEBM = "video/webm"


class VideoGenerationRequest(BaseModel):
  prompt: str = Field(..., description="Text prompt for video generation")
  start_frame: str | None = Field(None, description="Base64 encoded start frame image")
  start_frame_mime_type: str | None = Field(
    None, description="MIME type for the start frame image"
  )
  end_frame: str | None = Field(None, description="Base64 encoded end frame image")
  end_frame_mime_type: str | None = Field(
    None, description="MIME type for the end frame image"
  )
  aspect_ratio: AspectRatio = Field(
    AspectRatio.LANDSCAPE,
    description="Aspect ratio for generated video",
  )
  resolution: VideoResolution = Field(
    VideoResolution.RESOLUTION_HD,
    description="Output resolution for the video",
  )
  duration_seconds: int = Field(
    10, ge=1, le=60, description="Duration of the generated video in seconds (1-60)"
  )
  negative_prompt: str | None = Field(
    None, description="What to avoid in the generated video"
  )
  add_watermark: bool = Field(True, description="Add watermark to generated video")
  include_audio: bool = Field(True, description="Include audio in the generated video")
  output_format: VideoFormat = Field(
    VideoFormat.MP4, description="Output format for generated video"
  )
  guideline_ids: list[str] | None = Field(
    None, description="Guideline identifiers for aligned video generation"
  )


class VideoGenerationResponse(BaseModel):
  generation_type: VideoGenerationType
  operation_id: str | None = Field(None, description="Operation ID for polling status")
  videos: list[str] = Field(
    default_factory=list, description="Base64 encoded generated videos"
  )
  video_formats: list[str] = Field(
    default_factory=list, description="Format of each generated video"
  )
  gcs_uris: list[str] | None = Field(
    None, description="Google Cloud Storage URIs if videos were saved"
  )
  metadata: dict[str, Any] = Field(
    default_factory=dict, description="Additional metadata about the generation"
  )


class VideoOperationStatus(BaseModel):
  operation_id: str = Field(..., description="Operation ID")
  done: bool = Field(..., description="Whether the operation is complete")
  video_uris: list[str] | None = Field(
    None, description="Video URIs if operation is complete"
  )
  error: str | None = Field(None, description="Error message if operation failed")
  metadata: dict[str, Any] = Field(
    default_factory=dict, description="Additional metadata about the operation"
  )


class CloudStorageConfig(BaseModel):
  bucket_name: str = Field(..., description="GCS bucket name")
  folder_path: str | None = Field(
    "generated-videos", description="Folder path within the bucket"
  )
  make_public: bool = Field(False, description="Make the uploaded video public")


class VideoEditRequest(BaseModel):
  instruction: str = Field(..., description="Editing instruction for the video")
  source_video: str = Field(..., description="Base64 encoded source video")
  source_mime_type: str = Field(
    VideoFormat.MP4, description="MIME type of source video"
  )
  output_format: VideoFormat = Field(
    VideoFormat.MP4, description="Output format for edited video"
  )
  guideline_ids: list[str] | None = Field(
    None, description="Guideline identifiers for aligned video editing"
  )


class VideoServiceConfig(BaseModel):
  project_id: str = Field(..., description="Google Cloud project ID")
  location: str = Field("us-central1", description="Vertex AI location")
  veo_model: str = Field("veo-3.0-generate-001", description="Veo model version")
  gemini_model: str = Field("gemini-2.5-pro", description="Gemini model version")
  default_temperature: float = Field(0.0, ge=0.0, le=1.0)
  default_top_p: float = Field(0.95, ge=0.0, le=1.0)
  max_output_tokens: int = Field(8192, gt=0)
  enable_safety_filters: bool = Field(True, description="Enable safety filters")
