"""Video generation API endpoints."""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, status, Depends
from google.cloud import storage
from pydantic import BaseModel

from backend.core.auth import get_current_user
from backend.video.config import (
  VideoServiceConfig,
  ModelConfig,
  SafetyConfig,
  StorageConfig,
)
from backend.video.models import (
  VideoEditRequest,
  VideoGenerationRequest,
  VideoGenerationResponse,
  VideoOperationStatus,
  AspectRatio,
  VideoResolution,
  VideoFormat,
)
from backend.video.service import VideoService
from backend.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/video",
  tags=["video"],
)

# Initialize the video service with proper configuration
model_config = ModelConfig(
  veo_model="veo-3.0-generate-001",
  gemini_model="gemini-2.5-pro",
)

storage_config = StorageConfig(
  default_bucket_name=settings.GCS_BUCKET_NAME,  # Use the actual bucket from settings
  default_folder_path="generated-videos",
)

config = VideoServiceConfig(
  model_config=model_config,
  safety_config=SafetyConfig(),
  storage_config=storage_config,
)
video_service = VideoService(config)


# Request/Response models for the API
class GenerateVideoRequest(BaseModel):
  """Request model for video generation."""

  prompt: str
  negative_prompt: Optional[str] = None
  aspect_ratio: str = "16:9"
  resolution: str = "1080p"
  duration_seconds: int = 5
  include_audio: bool = False
  output_format: str = "MP4"
  start_frame: Optional[str] = None  # Base64 encoded image
  end_frame: Optional[str] = None  # Base64 encoded image
  guideline_ids: Optional[list[str]] = None  # Brand guideline IDs


class EditVideoRequest(BaseModel):
  """Request model for video editing."""

  source_video: str  # Base64 encoded video
  instruction: str
  output_format: str = "MP4"
  guideline_ids: Optional[list[str]] = None  # Brand guideline IDs


# API Endpoints
@router.post(
  "/generate",
  response_model=VideoGenerationResponse,
  status_code=status.HTTP_201_CREATED,
)
async def generate_video(
  request: GenerateVideoRequest, current_user: dict = Depends(get_current_user)
):
  """
  Generate a new video based on text prompt and optional images.

  - If only prompt is provided: Text-to-video generation
  - If prompt + start/end frames: Image-to-video generation
  """
  try:
    # Convert API request to service request with proper enums
    # Map aspect ratio string to enum
    aspect_ratio_map = {
      "16:9": AspectRatio.LANDSCAPE,
      "9:16": AspectRatio.PORTRAIT,
      "1:1": AspectRatio.SQUARE,
      "4:3": AspectRatio.LANDSCAPE,  # Map 4:3 to LANDSCAPE as Veo doesn't support 4:3
    }
    aspect_ratio = aspect_ratio_map.get(request.aspect_ratio, AspectRatio.LANDSCAPE)

    # Map resolution string to enum
    resolution_map = {
      "1080p": VideoResolution.RESOLUTION_HD,
      "720p": VideoResolution.RESOLUTION_SD,
      "HD": VideoResolution.RESOLUTION_HD,
      "SD": VideoResolution.RESOLUTION_SD,
    }
    resolution = resolution_map.get(request.resolution, VideoResolution.RESOLUTION_HD)

    # Map format string to enum
    format_map = {
      "MP4": VideoFormat.MP4,
      "WEBM": VideoFormat.WEBM,
    }
    output_format = format_map.get(request.output_format, VideoFormat.MP4)

    # Process frame images if provided
    start_frame_data = None
    start_frame_mime_type = None
    if request.start_frame:
      # Handle data URL format (data:image/jpeg;base64,xxxxx)
      if request.start_frame.startswith("data:"):
        header, data = request.start_frame.split(",", 1)
        mime_type = header.split(":")[1].split(";")[0]
        start_frame_data = data
        start_frame_mime_type = mime_type
      else:
        # Already base64 encoded
        start_frame_data = request.start_frame
        start_frame_mime_type = "image/jpeg"  # Default mime type

    end_frame_data = None
    end_frame_mime_type = None
    if request.end_frame:
      # Handle data URL format (data:image/jpeg;base64,xxxxx)
      if request.end_frame.startswith("data:"):
        header, data = request.end_frame.split(",", 1)
        mime_type = header.split(":")[1].split(";")[0]
        end_frame_data = data
        end_frame_mime_type = mime_type
      else:
        # Already base64 encoded
        end_frame_data = request.end_frame
        end_frame_mime_type = "image/jpeg"  # Default mime type

    service_request = VideoGenerationRequest(
      prompt=request.prompt,
      negative_prompt=request.negative_prompt,
      aspect_ratio=aspect_ratio,
      resolution=resolution,
      duration_seconds=request.duration_seconds,
      include_audio=request.include_audio,
      output_format=output_format,
      start_frame=start_frame_data,
      end_frame=end_frame_data,
      start_frame_mime_type=start_frame_mime_type,
      end_frame_mime_type=end_frame_mime_type,
      guideline_ids=request.guideline_ids,
    )

    # Log if using frame images
    if start_frame_data or end_frame_data:
      logger.info(
        f"Video generation with frame images - Start: {bool(start_frame_data)}, End: {bool(end_frame_data)}"
      )

    # Generate video using the service
    response = await video_service.generate(service_request)

    logger.info(f"Video generation completed. Type: {response.generation_type.value}")
    return response

  except Exception as e:
    logger.error(f"Error generating video: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Failed to generate video: {str(e)}",
    )


@router.post(
  "/edit",
  response_model=VideoGenerationResponse,
  status_code=status.HTTP_201_CREATED,
)
async def edit_video(
  request: EditVideoRequest, current_user: dict = Depends(get_current_user)
):
  """
  Edit an existing video based on instructions.
  """
  try:
    # Convert API request to service request
    service_request = VideoEditRequest(
      source_video=request.source_video,
      instruction=request.instruction,
      output_format=request.output_format,
      guideline_ids=request.guideline_ids,
    )

    # Edit video using the service
    response = await video_service.edit_video(service_request)

    logger.info("Video editing completed")
    return response

  except Exception as e:
    logger.error(f"Error editing video: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Failed to edit video: {str(e)}",
    )


@router.get("/status/{operation_id:path}", response_model=VideoOperationStatus)
async def check_video_status(
  operation_id: str, current_user: dict = Depends(get_current_user)
):
  """
  Check the status of a video generation operation.

  Returns the current status and video URIs if generation is complete.
  """
  try:
    status = video_service.check_video_operation_status(operation_id)
    return status
  except Exception as e:
    logger.error(f"Error checking video status: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Failed to check video status: {str(e)}",
    )


@router.get("/stream/{video_path:path}")
async def stream_video(video_path: str, current_user: dict = Depends(get_current_user)):
  """
  Stream a video from GCS.

  This endpoint acts as a proxy to serve videos from GCS without requiring public access.
  """
  try:
    # Parse the video path to get bucket and blob path
    # Expected format: bucket-name/path/to/file.mp4
    parts = video_path.split("/", 1)
    if len(parts) != 2:
      raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid video path format",
      )

    bucket_name, blob_path = parts

    # Get the video from GCS
    storage_client = storage.Client(project=settings.PROJECT_ID)
    bucket = storage_client.bucket(bucket_name)
    blob = bucket.blob(blob_path)

    # Download the video content
    video_content = blob.download_as_bytes()

    # Return the video with appropriate headers
    from fastapi.responses import Response

    return Response(
      content=video_content,
      media_type="video/mp4",
      headers={
        "Content-Disposition": f"inline; filename={blob_path.split('/')[-1]}",
        "Accept-Ranges": "bytes",
        "Cache-Control": "public, max-age=3600",
      },
    )

  except Exception as e:
    logger.error(f"Error streaming video: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Failed to stream video: {str(e)}",
    )


@router.get("/health")
async def video_health_check(current_user: dict = Depends(get_current_user)):
  """Check if video service is operational."""
  return {
    "status": "healthy",
    "service": "video",
    "veo_model": video_service.model_config.veo_model,
    "gemini_model": video_service.model_config.gemini_model,
    "project_id": settings.PROJECT_ID,
    "location": "global",
  }
