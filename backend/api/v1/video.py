"""Video generation API endpoints."""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from backend.video.config import VideoServiceConfig
from backend.video.models import (
    VideoEditRequest,
    VideoGenerationRequest,
    VideoGenerationResponse,
)
from backend.video.service import VideoService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/video",
    tags=["video"],
)

# Initialize the video service
video_service = VideoService(VideoServiceConfig())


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


class EditVideoRequest(BaseModel):
    """Request model for video editing."""

    source_video: str  # Base64 encoded video
    instruction: str
    output_format: str = "MP4"


# API Endpoints
@router.post(
    "/generate",
    response_model=VideoGenerationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_video(request: GenerateVideoRequest):
    """
    Generate a new video based on text prompt and optional images.
    
    - If only prompt is provided: Text-to-video generation
    - If prompt + start/end frames: Image-to-video generation
    """
    try:
        # Convert API request to service request
        service_request = VideoGenerationRequest(
            prompt=request.prompt,
            negative_prompt=request.negative_prompt,
            aspect_ratio=request.aspect_ratio,
            resolution=request.resolution,
            duration_seconds=request.duration_seconds,
            include_audio=request.include_audio,
            output_format=request.output_format,
            start_frame=request.start_frame,
            end_frame=request.end_frame,
        )
        
        # Generate video using the service
        response = video_service.generate(service_request)
        
        logger.info(
            f"Video generation completed. Type: {response.generation_type.value}"
        )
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
async def edit_video(request: EditVideoRequest):
    """
    Edit an existing video based on instructions.
    """
    try:
        # Convert API request to service request
        service_request = VideoEditRequest(
            source_video=request.source_video,
            instruction=request.instruction,
            output_format=request.output_format,
        )
        
        # Edit video using the service
        response = video_service.edit_video(service_request)
        
        logger.info("Video editing completed")
        return response
        
    except Exception as e:
        logger.error(f"Error editing video: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to edit video: {str(e)}",
        )


@router.get("/health")
async def video_health_check():
    """Check if video service is operational."""
    return {
        "status": "healthy",
        "service": "video",
        "veo_model": video_service.model_config.veo_model,
        "gemini_model": video_service.model_config.gemini_model,
    }