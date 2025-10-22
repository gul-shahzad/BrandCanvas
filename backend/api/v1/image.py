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

"""Image generation API endpoints."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from google.cloud import storage

from backend.core.auth import get_current_user_multi
from backend.core.config import settings
from backend.core.models import (
  ImageGenerationRequest,
  ImageGenerationResponse,
)
from backend.guideline.service import GuidelineService
from backend.image.config import ImageServiceConfig
from backend.image.models import (
  AspectRatio,
  CloudStorageConfig,
  ImageFormat,
  ImageResolution,
)
from backend.image.service import ImageService

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/images",
  tags=["images"],
)

# Initialize services
guideline_service = GuidelineService()
config = ImageServiceConfig()
image_service = ImageService(config, guideline_service)


# API Endpoints
@router.post(
  "",
  response_model=ImageGenerationResponse,
  status_code=status.HTTP_201_CREATED,
)
async def create_image(request: ImageGenerationRequest, current_user: dict = Depends(get_current_user_multi)):
  """
  Generate a new image based on text prompt and optional images.

  - If only prompt is provided: Text-to-image generation
  - If prompt + images: Image-to-image generation (editing)
  """
  try:
    # Map string values to enums for service layer
    # Map aspect ratio string to enum
    aspect_ratio_map = {
      "1:1": AspectRatio.SQUARE,
      "9:16": AspectRatio.PORTRAIT,
      "16:9": AspectRatio.LANDSCAPE,
      "3:4": AspectRatio.THREE_FOUR,
      "4:3": AspectRatio.FOUR_THREE,
    }
    aspect_ratio = aspect_ratio_map.get(request.aspect_ratio, AspectRatio.SQUARE)

    # Map resolution string to enum
    resolution_map = {
      "1024x1024": ImageResolution.RESOLUTION_1K,
      "2048x2048": ImageResolution.RESOLUTION_2K,
      "1K": ImageResolution.RESOLUTION_1K,
      "2K": ImageResolution.RESOLUTION_2K,
    }
    resolution = resolution_map.get(request.resolution, ImageResolution.RESOLUTION_1K)

    # Map format string to enum
    format_map = {
      "image/png": ImageFormat.PNG,
      "image/jpeg": ImageFormat.JPEG,
      "image/webp": ImageFormat.WEBP,
      "PNG": ImageFormat.PNG,
      "JPEG": ImageFormat.JPEG,
      "WEBP": ImageFormat.WEBP,
    }
    if request.output_format.startswith("image/"):
      output_key = request.output_format
    else:
      output_key = request.output_format.upper()
    output_format = format_map.get(output_key, ImageFormat.PNG)

    # Process input images if provided (for image-to-image/editing)
    images = None
    image_mime_types = None
    if request.images:
      images = []
      image_mime_types = []
      for image_str in request.images:
        # Handle data URL format (data:image/jpeg;base64,xxxxx)
        if image_str.startswith("data:"):
          header, data = image_str.split(",", 1)
          mime_type = header.split(":")[1].split(";")[0]
          images.append(data)
          image_mime_types.append(mime_type)
        else:
          # Already base64 encoded
          images.append(image_str)
          image_mime_types.append("image/jpeg")  # Default mime type

    # Always use watermark (required for production)

    # Create service request with all parameters
    service_request = ImageGenerationRequest(
      prompt=request.prompt,
      negative_prompt=request.negative_prompt,
      images=images,
      image_mime_types=image_mime_types,
      aspect_ratio=aspect_ratio.value,
      resolution=resolution.value,
      number_of_images=request.number_of_images,
      output_format=output_format.value,
      guideline_ids=request.guideline_ids,
      output_mime_type=output_format.value,
      person_generation=request.person_generation,
      safety_filter_level=request.safety_filter_level,
      add_watermark=request.add_watermark,  # Always True by default
      enhance_prompt=request.enhance_prompt,
      guidance_scale=request.guidance_scale,
      language=request.language,
      output_compression_quality=request.output_compression_quality,
    )

    # Log generation type
    if images:
      logger.info(f"Image-to-image generation with {len(images)} input images")
    else:
      logger.info("Text-to-image generation")

    # Generate image using the service
    response = await image_service.generate(service_request)

    logger.info(f"Image generation completed. Type: {response.generation_type.value}")
    return response

  except Exception as e:
    logger.error(f"Error generating image: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Failed to generate image: {str(e)}",
    ) from e


@router.post(
  "/batch",
  response_model=ImageGenerationResponse,
  status_code=status.HTTP_201_CREATED,
)
async def save_image_batch(
  response: ImageGenerationResponse,
  folder_path: str = "generated-images",
  make_public: bool = False,
  filename_prefix: str | None = None,
  current_user: dict = Depends(get_current_user_multi),
):
  """
  Save multiple images from a generation response to Cloud Storage.

  Returns the updated response with GCS URIs.
  """
  try:
    # Create storage configuration
    storage_config = CloudStorageConfig(
      bucket_name=settings.GCS_BUCKET_NAME,
      folder_path=folder_path,
      make_public=make_public,
    )

    # Save all images using the service
    updated_response = await image_service.save_batch_to_cloud_storage(
      response,
      storage_config,
      filename_prefix,
    )

    logger.info(f"Saved {len(updated_response.gcs_uris)} images to Cloud Storage")
    return updated_response

  except Exception as e:
    logger.error(f"Error saving image batch: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Failed to save image batch: {str(e)}",
    ) from e


@router.get("/{image_path:path}")
async def get_image(image_path: str, current_user: dict = Depends(get_current_user_multi)):
  """
  Stream an image from GCS.

  Acts as a proxy to serve images from GCS without requiring public access.
  """
  try:
    # Parse the image path to get bucket and blob path
    # Expected format: bucket-name/path/to/file.jpg
    parts = image_path.split("/", 1)
    if len(parts) != 2:
      raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid image path format",
      )

    bucket_name, blob_path = parts

    # Get the image from GCS
    storage_client = storage.Client(project=settings.PROJECT_ID)
    bucket = storage_client.bucket(bucket_name)
    blob = bucket.blob(blob_path)

    # Download the image content
    image_content = blob.download_as_bytes()

    # Determine content type from blob metadata or file extension
    content_type = blob.content_type or "image/jpeg"

    # Return the image with appropriate headers
    from fastapi.responses import Response

    return Response(
      content=image_content,
      media_type=content_type,
      headers={
        "Content-Disposition": f"inline; filename={blob_path.split('/')[-1]}",
        "Cache-Control": "public, max-age=3600",
      },
    )

  except Exception as e:
    logger.error(f"Error streaming image: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Failed to stream image: {str(e)}",
    ) from e
