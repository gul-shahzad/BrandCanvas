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

import asyncio
import base64
import io
import logging
import uuid
from datetime import datetime

from google import genai
from google.api_core import exceptions
from google.cloud.storage import Client as StorageClient
from google.genai import types
from google.genai.errors import ClientError, ServerError
from google.genai.types import GenerateImagesConfig, Image
from PIL import Image as PILImage
from tenacity import (
  retry,
  retry_if_exception,
  stop_after_attempt,
  stop_after_delay,
  wait_exponential,
)

from backend.core.config import settings
from backend.core.models import (
  ImageEditRequest,
  ImageGenerationRequest,
  ImageGenerationResponse,
  ImageGenerationType,
)
from backend.guideline.service import GuidelineService
from backend.image.config import ImageServiceConfig
from backend.image.models import CloudStorageConfig
from backend.image.prompts import (
  BrandAlignmentPrompts,
  ImageEditingPrompts,
  ImageGenerationPrompts,
)

logger = logging.getLogger(__name__)
logger.setLevel(settings.LOG_LEVEL)


def _is_vertex_retryable_error(exception):
  """Custom predicate to determine if an error should be retried."""
  # Handle standard Google API Core exceptions
  retryable_exceptions = (
    exceptions.ServiceUnavailable,
    exceptions.DeadlineExceeded,
    exceptions.InternalServerError,
    exceptions.TooManyRequests,
    exceptions.ResourceExhausted,
  )
  if isinstance(exception, retryable_exceptions):
    return True

  # Handle GenAI SDK specific errors
  if isinstance(exception, ClientError):
    # ClientError includes 429 (RESOURCE_EXHAUSTED) status
    # Retry on quota exceeded and rate limiting errors
    if hasattr(exception, "status_code"):
      return exception.status_code in [429, 503, 504] or "Quota exceeded" in str(exception)
    return False

  if isinstance(exception, ServerError):
    return True  # Always retry server errors

  return False


def _is_storage_retryable_error(exception):
  """Custom predicate for storage operation retries."""
  storage_exceptions = (
    exceptions.ServiceUnavailable,
    exceptions.DeadlineExceeded,
    exceptions.InternalServerError,
  )
  return isinstance(exception, storage_exceptions)


def vertex_api_retry(
  initial: float = 2.0,
  maximum: float = 60.0,
  multiplier: float = 2.0,
  timeout: float = 300.0,
):
  """Decorator for retrying GenAI API calls with exponential backoff."""
  return retry(
    retry=retry_if_exception(_is_vertex_retryable_error),
    wait=wait_exponential(multiplier=multiplier, min=initial, max=maximum),
    stop=stop_after_delay(timeout) | stop_after_attempt(10),
    reraise=True,
  )


def storage_retry(
  initial: float = 0.5,
  maximum: float = 30.0,
  multiplier: float = 1.5,
  timeout: float = 120.0,
):
  """Decorator for retrying storage operations with exponential backoff."""
  return retry(
    retry=retry_if_exception(_is_storage_retryable_error),
    wait=wait_exponential(multiplier=multiplier, min=initial, max=maximum),
    stop=stop_after_delay(timeout) | stop_after_attempt(10),
    reraise=True,
  )


class ImageService:
  """Async service for image generation and editing using Google's Gen AI models."""

  def __init__(self, config: ImageServiceConfig, guideline_service: GuidelineService | None = None):
    self.config = config
    self.model_config = config.model_config
    self.safety_config = config.safety_config
    self.storage_config = config.storage_config

    self.imagen_client = genai.Client(
      vertexai=True,
      project=settings.PROJECT_ID,
      # Imagen does not support `global` region (2025-09-03)
      location=settings.LOCATION,
    )
    self.gemini_client = genai.Client(
      vertexai=True,
      project=settings.PROJECT_ID,
      location="global",
    )

    # Storage client for Cloud Storage operations
    self.storage_client = StorageClient(project=settings.PROJECT_ID)

    # Guideline service for brand alignment (with fallback for backward compatibility)
    self.guideline_service = guideline_service or GuidelineService()

  def _create_thumbnail(self, image_bytes: bytes, max_size: int = 300) -> bytes:
    """
    Create a thumbnail from image bytes.

    Args:
        image_bytes: Original image bytes
        max_size: Maximum width/height for thumbnail (default 300px)

    Returns:
        Thumbnail image bytes
    """
    try:
      # Open image with PIL
      img = PILImage.open(io.BytesIO(image_bytes))

      # Calculate thumbnail size maintaining aspect ratio
      img.thumbnail((max_size, max_size), PILImage.Resampling.LANCZOS)

      # Save thumbnail to bytes
      thumb_io = io.BytesIO()
      # Use JPEG for thumbnails to reduce size
      if img.mode in ("RGBA", "LA", "P"):
        # Convert images with transparency to RGB
        rgb_img = PILImage.new("RGB", img.size, (255, 255, 255))
        rgb_img.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
        img = rgb_img

      img.save(thumb_io, format="JPEG", quality=85, optimize=True)
      thumb_io.seek(0)
      return thumb_io.read()
    except Exception as e:
      logger.error(f"Error creating thumbnail: {e}")
      # Return original if thumbnail creation fails
      return image_bytes

  async def generate(
    self,
    request: ImageGenerationRequest,
  ) -> ImageGenerationResponse:
    """
    Generate images from a structured request.

    Args:
        request: ImageGenerationRequest with generation parameters

    Returns:
        ImageGenerationResponse with generated images
    """
    parts = []

    if request.images:
      logger.debug("ImageGenerationRequest contains image")
      for idx, image_b64 in enumerate(request.images):
        mime_type = (
          request.image_mime_types[idx]
          if request.image_mime_types and idx < len(request.image_mime_types)
          else "image/jpeg"
        )
        image_data = base64.b64decode(image_b64)
        parts.append(types.Part.from_bytes(data=image_data, mime_type=mime_type))

    parts.append(types.Part.from_text(text=request.prompt))

    if request.negative_prompt:
      logger.debug("ImageGenerationRequest contains negative prompt")
      parts.append(
        types.Part.from_text(text=f"{ImageGenerationPrompts.NEGATIVE_PROMPT_PREFIX}{request.negative_prompt}")
      )

    if not request.images:
      logger.info("Text-to-image generation requested")
      return await self._generate_text_to_image(parts, request)
    else:
      logger.info(f"Image-to-image generation with {len(request.images)} input images")
      # For image-to-image, aspect ratio and resolution are not customizable
      return await self._generate_image_to_image(parts, request.guideline_ids)

  def _extract_text_prompt(self, parts: list[types.Part]) -> str:
    """Extract text content from parts."""
    text_parts = []
    for part in parts:
      if hasattr(part, "text") and part.text is not None:
        text_parts.append(part.text)
    return " ".join(text_parts)

  async def _build_brand_aligned_prompt(self, base_prompt: str, guideline_ids: list[str] | None) -> str:
    """
    Enhance prompt with brand guideline constraints.

    Args:
        base_prompt: Original generation prompt
        guideline_ids: List of guideline IDs to incorporate

    Returns:
        Enhanced prompt with brand alignment instructions
    """
    if not guideline_ids:
      return base_prompt

    # Collect all criteria from all guidelines
    all_criteria = []
    for guideline_id in guideline_ids:
      criteria = await self.guideline_service.get_guideline_criteria(guideline_id)
      all_criteria.extend(criteria)

    if not all_criteria:
      return base_prompt

    # Build brand-specific constraints
    blocker_constraints = []
    warning_constraints = []

    for criterion in all_criteria:
      # Example: 'Logo Usage: Images should always have the official...'
      constraint = f"{criterion.get('name', '')}: {criterion.get('criterion_value', '')}"

      if criterion.get("severity") == "BLOCKER":
        blocker_constraints.append(constraint)
      else:
        warning_constraints.append(constraint)

    # Construct the enhanced prompt
    enhanced_prompt = f"{base_prompt}\n\n"
    enhanced_prompt += "BRAND GUIDELINES REQUIREMENTS:\n"

    if blocker_constraints:
      enhanced_prompt += "\nCRITICAL (Must Follow):\n"
      enhanced_prompt += "\n".join(blocker_constraints)

    if warning_constraints:
      enhanced_prompt += "\n\nIMPORTANT (Should Follow):\n"
      enhanced_prompt += "\n".join(warning_constraints)

    enhanced_prompt += "\n\nEnsure the generated image adheres to these brand guidelines and to the user's instructions. Do NOT add text to the image unless you were explicitly instructed to do so in the generation prompt. The guidelines may include guidance around text, for you to apply when text is present in the image. It may also include guidance around things that are not in the image. You're otherwise not supposed to be adding text or any additional content yourself if the generation/edit instruction didn't ask you to. The guidelines are for brand alignment guidance, not instructions on what to generate"

    return enhanced_prompt

  def _extract_images(self, parts: list[types.Part]) -> list[tuple[bytes, str]]:
    """Extract image data and mime types from parts."""
    images = []
    for part in parts:
      # Check for inline_data attribute (used by genai SDK)
      if hasattr(part, "inline_data") and part.inline_data:
        inline_data = part.inline_data
        if hasattr(inline_data, "data") and hasattr(inline_data, "mime_type"):
          mime_type = inline_data.mime_type
          if mime_type and "image" in mime_type:
            logger.debug(f"Extracted image with mime type: {mime_type}")
            images.append((inline_data.data, mime_type))
      # Also check for direct data attribute (for backwards compatibility)
      elif hasattr(part, "data") and hasattr(part, "mime_type"):
        mime_type = getattr(part, "mime_type", "")
        if "image" in mime_type:
          images.append((part.data, mime_type))
    return images

  @vertex_api_retry()
  async def _generate_text_to_image(
    self,
    parts: list[types.Part],
    request: ImageGenerationRequest,
  ) -> ImageGenerationResponse:
    """
    Generate images from text using Imagen model.

    When guidelines are provided, uses a two-step process:
    1. Generate with Imagen (without guideline constraints)
    2. Refine with Gemini for guideline alignment

    Uses async API with configurable retry logic.
    """
    prompt = self._extract_text_prompt(parts)

    # Store original prompt for potential two-step process
    original_prompt = prompt

    # For standard generation (no guidelines), enhance prompt with guidelines
    # For two-step process (with guidelines), we'll use original prompt first
    if not request.guideline_ids:
      # No guidelines - use prompt as-is
      prompt_for_imagen = prompt
    else:
      # Guidelines present - we'll use two-step process
      # Step 1: Generate with Imagen using ONLY original prompt (no guidelines)
      prompt_for_imagen = original_prompt

    try:
      full_prompt = f"{ImageGenerationPrompts.TEXT_TO_IMAGE_PREFIX}{prompt_for_imagen}"

      logger.debug(f"Generating image with prompt: {full_prompt}")

      # Build GenerateImagesConfig from request parameters
      # Note: The Python SDK doesn't support direct GCS saving via outputGcsUri
      # We'll save to GCS manually after generation
      config = GenerateImagesConfig(
        number_of_images=request.number_of_images,
        output_mime_type=request.output_mime_type,
        person_generation=request.person_generation,
        aspect_ratio=request.aspect_ratio,
        safety_filter_level=request.safety_filter_level,
        add_watermark=request.add_watermark,
        negative_prompt=request.negative_prompt,
        guidance_scale=request.guidance_scale,
        language=request.language,
        output_compression_quality=request.output_compression_quality,
        enhance_prompt=request.enhance_prompt,
      )

      # Direct async generation call (retry handled by decorator)
      response = await self.imagen_client.aio.models.generate_images(
        model=self.model_config.imagen_model,
        prompt=full_prompt,
        config=config,
      )

      image_data_list = []
      gcs_uris = []
      thumbnail_uris = []

      if not response.generated_images:
        logger.error("No images generated.")
        return ImageGenerationResponse(
          generation_type=ImageGenerationType.TEXT_TO_IMAGE,
          images=[],
          metadata={
            "model": self.model_config.imagen_model,
            "prompt": prompt_for_imagen,
            "aspect_ratio": request.aspect_ratio,
            "resolution": request.resolution,
            "guideline_ids": request.guideline_ids,
            "status": "no_images_generated",
          },
        )

      if len(response.generated_images) != request.number_of_images:
        logger.warning(f"Generated {len(response.generated_images)} images, requested {request.number_of_images}")

      # Process generated images
      logger.info(f"Response has {len(response.generated_images)} images")

      # Prepare for GCS saving
      timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
      import uuid

      unique_id = str(uuid.uuid4())[:8]

      for i, generated_image in enumerate(response.generated_images):
        # Log the type and attributes for debugging
        logger.info(f"Image {i} type: {type(generated_image)}")

        # The Google GenAI SDK returns images - check what attributes are available
        image_data = None

        # Try to get the image data
        if hasattr(generated_image, "image"):
          image_attr = generated_image.image
          logger.info(f"Image {i} has 'image' attribute, type: {type(image_attr)}")

          # The Google GenAI SDK Image object has image_bytes attribute
          if hasattr(image_attr, "image_bytes"):
            # This is the primary way to get image bytes from the Image object
            image_bytes = image_attr.image_bytes
            image_data = base64.b64encode(image_bytes).decode("utf-8")
            logger.info("Successfully extracted image bytes from image_bytes attribute")
          else:
            # Fallback methods if image_bytes is not available
            logger.warning("Image object doesn't have image_bytes, trying other methods")

            # Check if it's already a string (base64)
            if isinstance(image_attr, str):
              image_data = image_attr
            # Check if it's bytes
            elif isinstance(image_attr, bytes):
              image_data = base64.b64encode(image_attr).decode("utf-8")
            # Try other attributes
            elif hasattr(image_attr, "data"):
              # The data might be base64 string or bytes
              if isinstance(image_attr.data, str):
                image_data = image_attr.data
              elif isinstance(image_attr.data, bytes):
                image_data = base64.b64encode(image_attr.data).decode("utf-8")
            elif hasattr(image_attr, "bytes"):
              # Try bytes attribute
              image_data = base64.b64encode(image_attr.bytes).decode("utf-8")
            else:
              # Last resort: try to convert to dict and check for image data
              try:
                if hasattr(image_attr, "to_json_dict"):
                  img_dict = image_attr.to_json_dict()
                  if "imageBytes" in img_dict:
                    image_data = img_dict["imageBytes"]
                  elif "image_bytes" in img_dict:
                    image_data = img_dict["image_bytes"]
                  elif "data" in img_dict:
                    image_data = img_dict["data"]
                  else:
                    logger.error(f"Could not find image data in Image object dict: {img_dict.keys()}")
                else:
                  logger.error("Image object has no known method to extract data")
              except Exception as e:
                logger.error(f"Could not extract image data from Image object: {e}")

        if image_data:
          # Create data URL for frontend
          if isinstance(image_data, str) and not image_data.startswith("data:"):
            mime_type = request.output_mime_type or "image/png"
            data_url = f"data:{mime_type};base64,{image_data}"
          else:
            data_url = image_data

          image_data_list.append(data_url)

          # Save to GCS manually
          try:
            from google.cloud import storage

            storage_client = storage.Client(project=settings.PROJECT_ID)
            bucket = storage_client.bucket(settings.GCS_BUCKET_NAME)

            # Create blob path
            ext = "png" if "png" in request.output_mime_type else "jpeg"
            blob_path = f"generated-images/text-to-image/{timestamp}_{unique_id}/image_{i}.{ext}"
            blob = bucket.blob(blob_path)

            # Decode base64 and upload
            if isinstance(image_data, str) and image_data.startswith("data:"):
              # Remove data URL prefix
              base64_data = image_data.split(",")[1]
            else:
              base64_data = image_data

            # Convert to bytes for upload
            if isinstance(base64_data, str):
              image_bytes = base64.b64decode(base64_data)
            else:
              image_bytes = base64_data

            blob.upload_from_string(image_bytes, content_type=request.output_mime_type or "image/png")

            gcs_uri = f"gs://{settings.GCS_BUCKET_NAME}/{blob_path}"
            gcs_uris.append(gcs_uri)
            logger.info(f"Image {i} saved to GCS: {gcs_uri}")

            # Create and save thumbnail
            try:
              thumbnail_bytes = self._create_thumbnail(image_bytes)
              thumb_blob_path = f"image-thumbnails/text-to-image/{timestamp}_{unique_id}_thumb_{i}.jpeg"
              thumb_blob = bucket.blob(thumb_blob_path)
              thumb_blob.upload_from_string(thumbnail_bytes, content_type="image/jpeg")

              thumbnail_uri = f"gs://{settings.GCS_BUCKET_NAME}/{thumb_blob_path}"
              thumbnail_uris.append(thumbnail_uri)
              logger.info(f"Thumbnail {i} saved to GCS: {thumbnail_uri}")
            except Exception as thumb_e:
              logger.error(f"Error saving thumbnail {i}: {thumb_e}")
              # If thumbnail fails, use original as fallback
              thumbnail_uris.append(gcs_uri)

          except Exception as e:
            logger.error(f"Error saving image {i} to GCS: {e}")
            # Continue even if GCS saving fails
        else:
          logger.error(f"Image {i} could not extract image data")

      logger.info(f"Successfully generated {len(image_data_list)} images, {len(gcs_uris)} saved to GCS")

      # If guidelines are provided, apply them using Gemini (Step 2)
      if request.guideline_ids and image_data_list:
        logger.info("Applying brand guidelines using Gemini image-to-image generation")

        # Prepare the enhanced prompt with guidelines for Gemini
        enhanced_prompt = await self._build_brand_aligned_prompt(original_prompt, request.guideline_ids)

        # Convert Imagen output to format suitable for Gemini
        # We'll use the first generated image as input (since Imagen may generate multiple)
        # Note: For multiple images, we could process each one, but for now we'll focus on the first
        gemini_parts = []

        # Extract the base64 data from the first image
        first_image = image_data_list[0]
        if first_image.startswith("data:"):
          # Extract mime type and base64 data from data URL
          header, base64_data = first_image.split(",", 1)
          mime_type = header.split(":")[1].split(";")[0]
        else:
          base64_data = first_image
          mime_type = request.output_mime_type or "image/png"

        # Decode base64 to bytes for Gemini
        image_bytes = base64.b64decode(base64_data)
        gemini_parts.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type))
        gemini_parts.append(types.Part.from_text(text=enhanced_prompt))

        # Call Gemini for guideline alignment
        gemini_response = await self._generate_image_to_image(gemini_parts, request.guideline_ids)

        # Return the Gemini-refined response with updated metadata
        gemini_response.metadata.update(
          {
            "two_step_process": True,
            "step1_model": self.model_config.imagen_model,
            "step2_model": self.model_config.gemini_model,
            "original_prompt": original_prompt,
            "aspect_ratio": request.aspect_ratio,
            "resolution": request.resolution,
          }
        )
        return gemini_response

      # No guidelines - return standard Imagen response
      return ImageGenerationResponse(
        generation_type=ImageGenerationType.TEXT_TO_IMAGE,
        images=image_data_list,
        gcs_uris=gcs_uris,  # Include GCS URIs in response
        thumbnail_uris=thumbnail_uris,  # Include thumbnail URIs
        metadata={
          "model": self.model_config.imagen_model,
          "prompt": prompt_for_imagen,
          "aspect_ratio": request.aspect_ratio,
          "resolution": request.resolution,
          "guideline_ids": request.guideline_ids,
        },
      )

    except Exception as e:
      logger.error(f"Error generating image with Imagen: {e}")
      raise

  @vertex_api_retry()
  async def _generate_image_to_image(
    self,
    parts: list[types.Part],
    guideline_ids: list[str] | None = None,
  ) -> ImageGenerationResponse:
    """
    Generate/edit images using Gemini model for image-to-image tasks.

    Uses async API with configurable retry logic.
    """
    text_prompt = self._extract_text_prompt(parts)

    # Enhance prompt with brand guidelines if provided
    text_prompt += "\n"
    text_prompt += await self._build_brand_aligned_prompt(text_prompt, guideline_ids)

    logger.debug(f"Image edit text prompt: {text_prompt}")

    images = self._extract_images(parts)

    if not images:
      raise ValueError("No images found in parts for image-to-image generation")

    contents = self._build_gemini_contents(text_prompt, images, guideline_ids)

    generate_content_config = types.GenerateContentConfig(
      temperature=self.model_config.gemini_temperature,
      top_p=self.model_config.gemini_top_p,
      max_output_tokens=self.model_config.gemini_max_output_tokens,
      response_modalities=self.model_config.gemini_response_modalities,
      safety_settings=self._get_safety_settings(),
    )

    try:
      logger.info(f"Processing image-to-image with {len(images)} input images")

      # Direct async generation call (retry handled by decorator)
      response = await self.gemini_client.aio.models.generate_content(
        model=self.model_config.gemini_model,
        contents=contents,
        config=generate_content_config,
      )

      # Debug: Log response structure
      logger.debug(f"Response candidates count: {len(response.candidates) if response.candidates else 0}")
      if response.candidates:
        for idx, candidate in enumerate(response.candidates):
          logger.debug(
            f"Candidate {idx} parts count: {len(candidate.content.parts) if candidate.content and candidate.content.parts else 0}"
          )
          if candidate.content and candidate.content.parts:
            for part_idx, part in enumerate(candidate.content.parts):
              logger.debug(f"  Part {part_idx} type: {type(part)}, has inline_data: {hasattr(part, 'inline_data')}")
              if hasattr(part, "text"):
                logger.debug(f"  Part {part_idx} has text: {part.text if part.text else 'None'}...")

      # Prepare for GCS saving
      timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

      unique_id = str(uuid.uuid4())[:8]

      image_data_list = []
      gcs_uris = []
      thumbnail_uris = []

      for i, candidate in enumerate(response.candidates):
        for part in candidate.content.parts:
          if hasattr(part, "inline_data") and part.inline_data and hasattr(part.inline_data, "data"):
            # Get image bytes and mime type
            image_bytes = part.inline_data.data
            mime_type = getattr(part.inline_data, "mime_type", "image/png")

            # Convert to base64 data URL for frontend
            image_base64 = base64.b64encode(image_bytes).decode("utf-8")
            data_url = f"data:{mime_type};base64,{image_base64}"
            image_data_list.append(data_url)

            # Save to GCS
            try:
              from google.cloud import storage

              storage_client = storage.Client(project=settings.PROJECT_ID)
              bucket = storage_client.bucket(settings.GCS_BUCKET_NAME)

              # Create blob path
              ext = "png" if "png" in mime_type else "jpeg"
              blob_path = f"generated-images/image-to-image/{timestamp}_{unique_id}/image_{i}.{ext}"
              blob = bucket.blob(blob_path)

              # Upload image bytes
              blob.upload_from_string(image_bytes, content_type=mime_type)

              # Get public URL or GCS URI
              gcs_uri = f"gs://{settings.GCS_BUCKET_NAME}/{blob_path}"
              gcs_uris.append(gcs_uri)
              logger.info(f"Image {i} saved to GCS: {gcs_uri}")

              # Create and save thumbnail
              try:
                thumbnail_bytes = self._create_thumbnail(image_bytes)
                thumb_blob_path = f"image-thumbnails/image-to-image/{timestamp}_{unique_id}_thumb_{i}.jpeg"
                thumb_blob = bucket.blob(thumb_blob_path)
                thumb_blob.upload_from_string(thumbnail_bytes, content_type="image/jpeg")

                thumbnail_uri = f"gs://{settings.GCS_BUCKET_NAME}/{thumb_blob_path}"
                thumbnail_uris.append(thumbnail_uri)
                logger.info(f"Thumbnail {i} saved to GCS: {thumbnail_uri}")
              except Exception as thumb_e:
                logger.error(f"Error saving thumbnail {i}: {thumb_e}")
                thumbnail_uris.append(gcs_uri)
            except Exception as e:
              logger.error(f"Error saving image {i} to GCS: {e}")

      if not image_data_list:
        logger.warning("No images returned from Gemini model")

      logger.info(f"Successfully processed {len(image_data_list)} images, {len(gcs_uris)} saved to GCS")

      return ImageGenerationResponse(
        generation_type=ImageGenerationType.IMAGE_TO_IMAGE,
        images=image_data_list,
        gcs_uris=gcs_uris,
        thumbnail_uris=thumbnail_uris,
        metadata={
          "model": self.model_config.gemini_model,
          "prompt": text_prompt,
          "input_images_count": len(images),
          "guideline_ids": guideline_ids,
        },
      )

    except (ServerError, ClientError) as e:
      logger.error(f"API error from Gemini: {e}")
      raise
    except Exception as e:
      logger.error(f"Error generating image with Gemini: {e}")
      raise

  def _build_gemini_contents(
    self,
    text_prompt: str,
    images: list[tuple[bytes, str]],
    guideline_ids: list[str] | None = None,
  ) -> list[types.Content]:
    """Build content structure for Gemini API."""
    parts = []

    # Use brand compliance editor if guidelines are provided
    if guideline_ids:
      preamble = types.Part.from_text(text=BrandAlignmentPrompts.BRAND_COMPLIANCE_EDITOR)
    else:
      preamble = types.Part.from_text(text=ImageEditingPrompts.GENERAL_EDITOR_PREAMBLE)
    parts.append(preamble)

    for idx, (image_data, mime_type) in enumerate(images):
      # Use from_uri or from_bytes depending on data type
      if isinstance(image_data, str) and image_data.startswith("gs://"):
        image_part = types.Part.from_uri(uri=image_data, mime_type=mime_type)
      else:
        image_part = types.Part.from_bytes(data=image_data, mime_type=mime_type)
      parts.append(image_part)

      if idx == 0 and len(images) > 1:
        parts.append(types.Part.from_text(text=ImageEditingPrompts.REFERENCE_IMAGE_CONTEXT))

    parts.append(types.Part.from_text(text=text_prompt))

    return [types.Content(role="user", parts=parts)]

  def _get_safety_settings(self) -> list[types.SafetySetting]:
    """Get safety settings based on configuration."""
    if not self.safety_config.enable_safety_filters:
      return [
        types.SafetySetting(category=cat, threshold=self.safety_config.safety_threshold_disabled)
        for cat in self.safety_config.safety_categories
      ]

    return [
      types.SafetySetting(category=cat, threshold=self.safety_config.safety_threshold_enabled)
      for cat in self.safety_config.safety_categories
    ]

  # @api_retry()
  async def edit_image(
    self,
    request: ImageEditRequest,
    guideline_ids: list[str] | None = None,
  ) -> ImageGenerationResponse:
    """
    Edit an image based on instructions.

    Args:
        request: ImageEditRequest with editing parameters
        guideline_ids: Optional list of guideline IDs for brand alignment

    Returns:
        ImageGenerationResponse with edited image
    """
    parts = []

    # Use brand compliance editor if guidelines are provided
    if guideline_ids:
      preamble = types.Part.from_text(text=BrandAlignmentPrompts.BRAND_COMPLIANCE_EDITOR)
    elif request.maintain_content:
      preamble = types.Part.from_text(text=ImageEditingPrompts.CONTENT_PRESERVING_EDITOR)
    else:
      preamble = types.Part.from_text(text=ImageEditingPrompts.SIMPLE_EDITOR)

    parts.append(preamble)

    if request.reference_image:
      ref_image_data = base64.b64decode(request.reference_image)
      parts.append(
        types.Part.from_bytes(
          data=ref_image_data,
          mime_type=request.reference_mime_type or "image/jpeg",
        )
      )
      parts.append(types.Part.from_text(text=ImageEditingPrompts.ORIGINAL_IMAGE_CONTEXT))

    source_image_data = base64.b64decode(request.source_image)
    parts.append(types.Part.from_bytes(data=source_image_data, mime_type=request.source_mime_type))

    if request.reference_image:
      parts.append(types.Part.from_text(text=ImageEditingPrompts.CURRENT_IMAGE_CONTEXT))

    # Enhance instruction with brand guidelines if provided
    instruction = request.instruction
    if guideline_ids:
      instruction = await self._build_brand_aligned_prompt(instruction, guideline_ids)

    parts.append(types.Part.from_text(text=instruction))

    contents = [types.Content(role="user", parts=parts)]

    generate_content_config = types.GenerateContentConfig(
      temperature=self.model_config.gemini_temperature,
      top_p=self.model_config.gemini_top_p,
      max_output_tokens=self.model_config.gemini_max_output_tokens,
      response_modalities=self.model_config.gemini_response_modalities,
      safety_settings=self._get_safety_settings(),
    )

    try:
      logger.debug(f"Editing image with instruction: {request.instruction[:100]}...")

      # Direct async generation call (retry handled by decorator)
      response = await self.gemini_client.aio.models.generate_content(
        model=self.model_config.gemini_model,
        contents=contents,
        config=generate_content_config,
      )

      # Prepare for GCS saving
      timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
      import uuid

      unique_id = str(uuid.uuid4())[:8]

      image_data_list = []
      gcs_uris = []
      thumbnail_uris = []

      for i, candidate in enumerate(response.candidates):
        for part in candidate.content.parts:
          # Check for inline_data structure (same as in _generate_image_to_image)
          if hasattr(part, "inline_data") and part.inline_data and hasattr(part.inline_data, "data"):
            image_data = part.inline_data.data
            # Process image format if needed
            img = PILImage.open(io.BytesIO(image_data))
            img_bytes = io.BytesIO()
            # Handle output_format as string
            output_format = request.output_format
            if output_format.startswith("image/"):
              format_str = output_format.split("/")[-1].upper()
            else:
              # Map format names to PIL format strings
              format_map = {"PNG": "PNG", "JPEG": "JPEG", "WEBP": "WEBP"}
              format_str = format_map.get(output_format.upper(), "PNG")
            img.save(img_bytes, format=format_str)
            img_bytes.seek(0)

            # Get the processed bytes and mime type
            processed_bytes = img_bytes.read()
            if not output_format.startswith("image/"):
              mime_type = f"image/{format_str.lower()}"
            else:
              mime_type = output_format

            # Convert to base64 data URL for frontend
            image_base64 = base64.b64encode(processed_bytes).decode("utf-8")
            data_url = f"data:{mime_type};base64,{image_base64}"
            image_data_list.append(data_url)

            # Save to GCS
            try:
              from google.cloud import storage

              storage_client = storage.Client(project=settings.PROJECT_ID)
              bucket = storage_client.bucket(settings.GCS_BUCKET_NAME)

              # Create blob path
              ext = format_str.lower()
              blob_path = f"generated-images/image-edit/{timestamp}_{unique_id}/image_{i}.{ext}"
              blob = bucket.blob(blob_path)

              # Upload processed image bytes
              blob.upload_from_string(processed_bytes, content_type=mime_type)

              # Get public URL or GCS URI
              gcs_uri = f"gs://{settings.GCS_BUCKET_NAME}/{blob_path}"
              gcs_uris.append(gcs_uri)
              logger.info(f"Edited image {i} saved to GCS: {gcs_uri}")

              # Create and save thumbnail
              try:
                thumbnail_bytes = self._create_thumbnail(processed_bytes)
                thumb_blob_path = f"image-thumbnails/image-edit/{timestamp}_{unique_id}_thumb_{i}.jpeg"
                thumb_blob = bucket.blob(thumb_blob_path)
                thumb_blob.upload_from_string(thumbnail_bytes, content_type="image/jpeg")

                thumbnail_uri = f"gs://{settings.GCS_BUCKET_NAME}/{thumb_blob_path}"
                thumbnail_uris.append(thumbnail_uri)
                logger.info(f"Thumbnail {i} saved to GCS: {thumbnail_uri}")
              except Exception as thumb_e:
                logger.error(f"Error saving thumbnail {i}: {thumb_e}")
                thumbnail_uris.append(gcs_uri)
            except Exception as e:
              logger.error(f"Error saving edited image {i} to GCS: {e}")

      if not image_data_list:
        logger.warning("No images returned from Gemini model in edit_image")

      logger.info(f"Successfully edited {len(image_data_list)} image(s), {len(gcs_uris)} saved to GCS")

      return ImageGenerationResponse(
        generation_type=ImageGenerationType.IMAGE_TO_IMAGE,
        images=image_data_list,
        gcs_uris=gcs_uris,
        thumbnail_uris=thumbnail_uris,
        metadata={
          "model": self.model_config.gemini_model,
          "instruction": request.instruction,
          "maintain_content": request.maintain_content,
          "guideline_ids": guideline_ids,
        },
      )

    except Exception as e:
      logger.error(f"Error editing image: {e}")
      raise

  @storage_retry()
  async def save_to_cloud_storage(
    self,
    image_data: Image | str,
    config: CloudStorageConfig,
    filename: str | None = None,
  ) -> str:
    """
    Save an image to Google Cloud Storage with retry logic.

    Args:
        image_data: Image object or Base64 encoded image data (backwards compat)
        config: Cloud Storage configuration
        filename: Optional filename (will be generated if not provided)

    Returns:
        GCS URI or public URL of the saved image
    """
    if not filename:
      timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
      unique_id = str(uuid.uuid4())[:8]
      # Determine extension from mime type if available
      if isinstance(image_data, Image):
        mime = image_data.mime_type or "image/png"
        extension = mime.split("/")[-1]
      else:
        extension = "png"
      filename = f"image_{timestamp}_{unique_id}.{extension}"

    if config.folder_path:
      blob_name = f"{config.folder_path}/{filename}"
    else:
      blob_name = filename

    try:
      # Run storage operations in executor to avoid blocking
      loop = asyncio.get_event_loop()

      def _upload():
        bucket = self.storage_client.bucket(config.bucket_name)
        blob = bucket.blob(blob_name)

        # Handle both Image objects and base64 strings
        if isinstance(image_data, Image):
          image_bytes = image_data.image_bytes
          content_type = image_data.mime_type or "image/png"
        else:
          # Backwards compatibility with base64 strings
          image_bytes = base64.b64decode(image_data)
          content_type = "image/png"

        blob.upload_from_string(image_bytes, content_type=content_type)

        if config.make_public:
          blob.make_public()
          return blob.public_url
        else:
          return f"gs://{config.bucket_name}/{blob_name}"

      # Execute in thread pool (retry handled by decorator)
      result = await loop.run_in_executor(None, _upload)

      logger.info(f"Successfully saved image to {result}")
      return result

    except Exception as e:
      logger.error(f"Error saving to Cloud Storage: {e}")
      raise

  async def save_batch_to_cloud_storage(
    self,
    response: ImageGenerationResponse,
    config: CloudStorageConfig,
    filename_prefix: str | None = None,
  ) -> ImageGenerationResponse:
    """
    Save multiple images to Cloud Storage in parallel.

    Args:
        response: ImageGenerationResponse containing images to save
        config: Cloud Storage configuration
        filename_prefix: Optional prefix for filenames

    Returns:
        Updated ImageGenerationResponse with GCS URIs
    """
    if not filename_prefix:
      timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
      filename_prefix = f"batch_{timestamp}"

    # Save all images in parallel
    tasks = []
    for idx, image_data in enumerate(response.images):
      # Determine extension from Image object if available
      if isinstance(image_data, Image):
        mime = image_data.mime_type or "image/png"
        extension = mime.split("/")[-1]
      else:
        extension = "png"
      filename = f"{filename_prefix}_{idx:03d}.{extension}"
      task = self.save_to_cloud_storage(image_data, config, filename)
      tasks.append(task)

    gcs_uris = await asyncio.gather(*tasks)
    response.gcs_uris = gcs_uris

    logger.info(f"Successfully saved {len(gcs_uris)} images to Cloud Storage")
    return response
