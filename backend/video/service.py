import base64
import io
import logging
import os
import subprocess
import tempfile
import uuid
from base64 import b64decode, b64encode
from datetime import datetime
from PIL import Image as PILImage

from google import genai
from google.cloud import storage
from google.genai import types
from google.genai.types import GenerateVideosConfig

from backend.core.config import settings
from backend.video.config import VideoServiceConfig
from backend.video.models import (
  AspectRatio,
  CloudStorageConfig,
  VideoEditRequest,
  VideoGenerationRequest,
  VideoGenerationResponse,
  VideoGenerationType,
  VideoOperationStatus,
  VideoResolution,
)
from backend.video.prompts import (
  VideoGenerationPrompts,
  BrandAlignmentPrompts,
  build_edit_prompt,
)

logger = logging.getLogger(__name__)


class VideoService:
  def __init__(self, config: VideoServiceConfig):
    self.config = config
    self.model_config = config.model_config
    self.safety_config = config.safety_config
    self.storage_config = config.storage_config

    # Store active operations for polling
    self.active_operations = {}

    # For video generation, we need Vertex AI (Veo model)
    # Set environment variables for Vertex AI
    os.environ["GOOGLE_CLOUD_PROJECT"] = settings.PROJECT_ID
    os.environ["GOOGLE_CLOUD_LOCATION"] = "global"  # Veo uses global location
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"

    self.genai_client = genai.Client(
      vertexai=True,
      project=settings.PROJECT_ID,
      location="global",  # Veo models use global location
    )

    # Store API key for potential Gemini-only operations
    self.api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")

    self.storage_client = storage.Client(project=settings.PROJECT_ID)

  def _extract_video_thumbnail(self, video_bytes: bytes, time_offset: float = 1.0) -> bytes:
    """
    Extract a thumbnail from a video at a specified time offset.
    
    Args:
        video_bytes: Video file bytes
        time_offset: Time in seconds to extract the frame (default 1 second)
    
    Returns:
        Thumbnail image bytes in JPEG format
    """
    try:
      # Use ffmpeg to extract a frame from the video
      # Save video to temp file
      with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as temp_video:
        temp_video.write(video_bytes)
        temp_video_path = temp_video.name
      
      # Extract frame to temp image file
      with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as temp_thumb:
        temp_thumb_path = temp_thumb.name
      
      try:
        # Use ffmpeg to extract a frame at the specified time
        cmd = [
          'ffmpeg',
          '-i', temp_video_path,
          '-ss', str(time_offset),  # Seek to time offset
          '-vframes', '1',  # Extract 1 frame
          '-vf', 'scale=300:-1',  # Scale to 300px width, maintain aspect ratio
          '-q:v', '2',  # High quality JPEG
          temp_thumb_path,
          '-y'  # Overwrite output file
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
          logger.error(f"ffmpeg error: {result.stderr}")
          # Fallback: create a placeholder thumbnail
          return self._create_placeholder_thumbnail()
        
        # Read the extracted thumbnail
        with open(temp_thumb_path, 'rb') as f:
          thumbnail_bytes = f.read()
        
        return thumbnail_bytes
        
      finally:
        # Clean up temp files
        if os.path.exists(temp_video_path):
          os.unlink(temp_video_path)
        if os.path.exists(temp_thumb_path):
          os.unlink(temp_thumb_path)
      
    except Exception as e:
      logger.error(f"Error extracting video thumbnail: {e}")
      # Return a placeholder thumbnail on error
      return self._create_placeholder_thumbnail()

  def _create_placeholder_thumbnail(self) -> bytes:
    """Create a placeholder thumbnail image."""
    try:
      # Create a simple gray placeholder image
      img = PILImage.new('RGB', (300, 169), color=(128, 128, 128))
      img_io = io.BytesIO()
      img.save(img_io, format='JPEG', quality=85)
      img_io.seek(0)
      return img_io.read()
    except Exception as e:
      logger.error(f"Error creating placeholder thumbnail: {e}")
      # Return empty bytes as last resort
      return b''

  async def get_guideline_criteria(self, guideline_id: str) -> list[dict]:
    """
    Placeholder method for fetching guideline criteria.
    Will be implemented by an external service.

    Args:
        guideline_id: Identifier for the brand guideline

    Returns:
        List of criteria dictionaries with evaluation prompts
    """
    # TODO: Invoke actual method here when ready.
    # For now, return sample criteria for demo purposes
    return []

  async def _build_brand_aligned_prompt(
    self, base_prompt: str, guideline_ids: list[str] | None
  ) -> str:
    """
    Enhance prompt with brand guideline constraints for video generation.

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
      criteria = await self.get_guideline_criteria(guideline_id)
      all_criteria.extend(criteria)

    if not all_criteria:
      return base_prompt

    # Build enhanced prompt with brand constraints
    enhanced_prompt = f"{BrandAlignmentPrompts.BRAND_COMPLIANCE_EDITOR}\n\n"
    enhanced_prompt += f"Original request: {base_prompt}\n\n"
    enhanced_prompt += "Brand Guidelines to follow:\n"

    for idx, criterion in enumerate(all_criteria, 1):
      if isinstance(criterion, dict):
        # Handle criterion as dictionary
        name = criterion.get("name", f"Criterion {idx}")
        description = criterion.get("description", "")
        enhanced_prompt += f"{idx}. {name}: {description}\n"
      else:
        # Handle as string
        enhanced_prompt += f"{idx}. {criterion}\n"

    enhanced_prompt += "\n\nEnsure the generated video adheres to these brand guidelines throughout all frames."

    return enhanced_prompt

  async def generate(
    self,
    request: VideoGenerationRequest,
  ) -> VideoGenerationResponse:
    """Generates a video based on the provided request."""
    # Enhance prompt with brand guidelines if provided
    if request.guideline_ids:
      request.prompt = await self._build_brand_aligned_prompt(
        request.prompt, request.guideline_ids
      )

    parts = self._build_parts_from_request(request)
    generation_type = self._determine_generation_type(request)

    if generation_type == VideoGenerationType.TEXT_TO_VIDEO:
      return self._generate_text_to_video(parts, request)
    else:
      return self._generate_image_to_video(parts, request)

  def _determine_generation_type(
    self, request: VideoGenerationRequest
  ) -> VideoGenerationType:
    if request.start_frame or request.end_frame:
      return VideoGenerationType.IMAGE_TO_VIDEO
    return VideoGenerationType.TEXT_TO_VIDEO

  def _build_parts_from_request(
    self, request: VideoGenerationRequest
  ) -> list[types.Part]:
    parts = []
    parts.append(types.Part.from_text(text=request.prompt))
    if request.start_frame:
      parts.append(
        types.Part.from_bytes(
          data=base64.b64decode(request.start_frame),
          mime_type=request.start_frame_mime_type or "image/jpeg",
        )
      )
    if request.end_frame:
      parts.append(
        types.Part.from_bytes(
          data=base64.b64decode(request.end_frame),
          mime_type=request.end_frame_mime_type or "image/jpeg",
        )
      )
    if request.negative_prompt:
      parts.append(
        types.Part.from_text(
          text=f"{VideoGenerationPrompts.NEGATIVE_PROMPT_PREFIX}{request.negative_prompt}"
        )
      )
    return parts

  def _get_safety_settings(self) -> list[types.SafetySetting]:
    if not self.safety_config.enable_safety_filters:
      categories = [
        "HARM_CATEGORY_HATE_SPEECH",
        "HARM_CATEGORY_DANGEROUS_CONTENT",
        "HARM_CATEGORY_SEXUALLY_EXPLICIT",
        "HARM_CATEGORY_HARASSMENT",
      ]
      return [types.SafetySetting(category=cat, threshold="OFF") for cat in categories]

    return [
      types.SafetySetting(
        category="HARM_CATEGORY_HATE_SPEECH", threshold="BLOCK_ONLY_HIGH"
      ),
      types.SafetySetting(
        category="HARM_CATEGORY_DANGEROUS_CONTENT", threshold="BLOCK_ONLY_HIGH"
      ),
      types.SafetySetting(
        category="HARM_CATEGORY_SEXUALLY_EXPLICIT", threshold="BLOCK_ONLY_HIGH"
      ),
      types.SafetySetting(
        category="HARM_CATEGORY_HARASSMENT", threshold="BLOCK_ONLY_HIGH"
      ),
    ]

  def _generate_text_to_video(
    self,
    parts: list[types.Part],  # May be used for future enhancements
    request: VideoGenerationRequest,
  ) -> VideoGenerationResponse:
    """Generates video from a text prompt using Veo 3.0."""
    try:
      # Extract prompt from parts
      prompt = request.prompt
      if request.negative_prompt:
        prompt += f"\n\nAvoid: {request.negative_prompt}"

      # Map aspect ratio to Veo-supported values
      # Veo 3.0 supports 16:9 and 9:16 aspect ratios
      aspect_ratio_mapping = {
        AspectRatio.LANDSCAPE: "16:9",
        AspectRatio.PORTRAIT: "9:16",
        AspectRatio.SQUARE: "16:9",  # Map Square to 16:9 as Veo doesn't support 1:1
      }

      veo_aspect_ratio = aspect_ratio_mapping.get(request.aspect_ratio, "16:9")

      # Log if we're mapping an unsupported aspect ratio
      if request.aspect_ratio == AspectRatio.SQUARE:
        logger.info(
          f"Mapping {request.aspect_ratio.value} aspect ratio to 16:9 as Veo doesn't support square videos"
        )

      # Configure output GCS URI using the same bucket as images
      # Use the actual GCS bucket from settings
      timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
      unique_id = uuid.uuid4().hex[:8]
      output_gcs_uri = (
        f"gs://{settings.GCS_BUCKET_NAME}/generated-videos/{timestamp}_{unique_id}"
      )

      # Generate video using Veo 3.0
      logger.info(
        f"Starting video generation with Veo 3.0 for prompt: {prompt[:100]}..."
      )
      logger.info(f"Output will be saved to: {output_gcs_uri}")

      # Veo 3.0 supports 5-8 seconds duration, but some projects may only allow 8 seconds
      # For now, we'll use 8 seconds as the default for compatibility
      duration = 8  # Currently only 8 seconds is allowed for this project
      if request.duration_seconds:
        # Log the requested duration but use 8 for now
        logger.info(
          f"Requested duration: {request.duration_seconds}s (using 8s due to project limitations)"
        )
        duration = 8

      # Map our resolution enum to Veo's resolution format
      # Veo 3.0 supports "720p" (default) and potentially "1080p"
      resolution = "720p"  # Default
      if request.resolution == VideoResolution.RESOLUTION_HD:
        resolution = "1080p"
      elif request.resolution == VideoResolution.RESOLUTION_SD:
        resolution = "720p"

      logger.info(
        f"Video configuration: duration={duration}s, resolution={resolution}, aspect_ratio={veo_aspect_ratio}, audio={request.include_audio}"
      )

      # Include audio generation based on request parameter
      config = GenerateVideosConfig(
        aspect_ratio=veo_aspect_ratio,
        output_gcs_uri=output_gcs_uri,
        duration_seconds=duration,
        resolution=resolution,  # Veo 3.0 specific parameter
        generate_audio=request.include_audio,  # Control audio generation
        # Note: output_format is not a valid parameter for GenerateVideosConfig
      )

      # Start video generation (returns an operation)
      operation = self.genai_client.models.generate_videos(
        model="veo-3.0-generate-001",  # Using Veo 3.0
        prompt=prompt,
        config=config,
      )

      # Store operation for later polling
      operation_id = operation.name
      self.active_operations[operation_id] = operation

      logger.info(f"Video generation started with operation ID: {operation_id}")

      # Return operation info for polling
      return VideoGenerationResponse(
        generation_type=VideoGenerationType.TEXT_TO_VIDEO,
        operation_id=operation_id,
        videos=[],
        video_formats=[],
        metadata={
          "model": "veo-3.0-generate-001",
          "prompt": request.prompt,
          "guideline_ids": request.guideline_ids,
          "aspect_ratio": veo_aspect_ratio,
          "include_audio": request.include_audio,  # Track audio preference
          "status": "processing",
          "message": "Video generation started. Poll for status updates.",
        },
      )

    except Exception as e:
      logger.error(f"Error generating video with Veo 3.0: {e}")
      raise

  def check_video_operation_status(self, operation_id: str) -> VideoOperationStatus:
    """Check the status of a video generation operation."""
    try:
      # Get operation from cache or fetch it
      if operation_id in self.active_operations:
        operation = self.active_operations[operation_id]
        # Poll for latest status - operations.get expects the operation object itself
        try:
          operation = self.genai_client.operations.get(operation)
          self.active_operations[operation_id] = operation
        except Exception as e:
          logger.warning(f"Could not refresh operation status: {e}")
          # Use cached operation if refresh fails
      else:
        # For operations not in cache, we need to get them differently
        # The first time we check an operation that wasn't created in this session
        # we won't have the operation object, so return a processing status
        logger.info(
          f"Operation {operation_id} not in cache, returning processing status"
        )
        return VideoOperationStatus(
          operation_id=operation_id,
          done=False,
          error=None,
          metadata={
            "status": "processing",
            "message": "Video generation in progress. Please wait 1-2 minutes.",
          },
        )

      # Check if operation has the expected attributes
      if not hasattr(operation, "done"):
        logger.error(f"Operation object missing 'done' attribute: {operation}")
        return VideoOperationStatus(
          operation_id=operation_id,
          done=True,
          error="Invalid operation object returned from API",
          metadata={"status": "error"},
        )

      if operation.done:
        # Operation completed
        if operation.response:
          # Extract video URI from response
          video_uris = []
          gcs_uris = []  # Track original GCS URIs for asset creation
          thumbnail_uris = []  # Track thumbnail URIs
          thumbnail_data_url = None  # Initialize thumbnail data URL
          if (
            hasattr(operation, "result")
            and operation.result
            and hasattr(operation.result, "generated_videos")
            and operation.result.generated_videos is not None
          ):
            logger.info(
              f"Found {len(operation.result.generated_videos)} generated videos"
            )
            for idx, video in enumerate(operation.result.generated_videos):
              if hasattr(video, "video") and hasattr(video.video, "uri"):
                gcs_uri = video.video.uri
                gcs_uris.append(gcs_uri)  # Store original GCS URI

                # Download video and return as base64 data URL
                if gcs_uri.startswith("gs://"):
                  try:
                    # Parse the GCS URI
                    # Format: gs://bucket-name/path/to/file
                    gcs_path = gcs_uri[5:]  # Remove 'gs://'
                    bucket_name, blob_path = gcs_path.split('/', 1)
                    
                    # Download the video from GCS
                    from google.cloud import storage
                    storage_client = storage.Client(project=settings.PROJECT_ID)
                    bucket = storage_client.bucket(bucket_name)
                    blob = bucket.blob(blob_path)
                    video_content = blob.download_as_bytes()
                    
                    # Extract and save thumbnail
                    try:
                      thumbnail_bytes = self._extract_video_thumbnail(video_content)
                      
                      # Save thumbnail to GCS
                      thumbnail_blob_path = blob_path.replace('.mp4', f'_thumbnail_{idx}.jpg')
                      thumbnail_blob_path = thumbnail_blob_path.replace('generated-videos/', 'video-thumbnails/')
                      thumbnail_blob = bucket.blob(thumbnail_blob_path)
                      thumbnail_blob.upload_from_string(
                        thumbnail_bytes,
                        content_type="image/jpeg"
                      )
                      
                      thumbnail_gcs_uri = f"gs://{bucket_name}/{thumbnail_blob_path}"
                      thumbnail_uris.append(thumbnail_gcs_uri)
                      logger.info(f"Thumbnail saved to GCS: {thumbnail_gcs_uri}")
                      
                      # Also create base64 thumbnail for immediate display
                      thumbnail_base64 = base64.b64encode(thumbnail_bytes).decode('utf-8')
                      thumbnail_data_url = f"data:image/jpeg;base64,{thumbnail_base64}"
                    except Exception as e:
                      logger.error(f"Error extracting/saving thumbnail: {e}")
                      # Use placeholder thumbnail if extraction fails
                      placeholder_bytes = self._create_placeholder_thumbnail()
                      thumbnail_base64 = base64.b64encode(placeholder_bytes).decode('utf-8')
                      thumbnail_data_url = f"data:image/jpeg;base64,{thumbnail_base64}"
                      thumbnail_uris.append(None)  # No GCS URI for placeholder
                    
                    # Convert video to base64 data URL
                    video_base64 = base64.b64encode(video_content).decode('utf-8')
                    data_url = f"data:video/mp4;base64,{video_base64}"
                    video_uris.append(data_url)
                    logger.info(f"Video converted to base64 data URL")
                  except Exception as e:
                    logger.error(f"Error downloading video from GCS: {e}")
                    # Fallback to proxy URL if download fails
                    proxy_url = f"/api/v1/videos/{gcs_path}/stream"
                    video_uris.append(proxy_url)
                    thumbnail_uris.append(None)  # No thumbnail for fallback
                    logger.info(f"Fallback to proxy URL: {proxy_url}")
                else:
                  video_uris.append(gcs_uri)
                  thumbnail_uris.append(None)  # No thumbnail for non-GCS URIs
          else:
            logger.warning(
              f"Operation completed but no videos found in result. Result: {operation.result}"
            )

          # Clean up from cache
          del self.active_operations[operation_id]

          return VideoOperationStatus(
            operation_id=operation_id,
            done=True,
            video_uris=video_uris,
            metadata={
              "status": "completed",
              "gcs_uris": gcs_uris,  # Include GCS URIs in metadata for asset creation
              "thumbnail_uris": thumbnail_uris,  # Include thumbnail URIs
              "thumbnail_data_url": thumbnail_data_url  # Include base64 thumbnail for immediate display
            },
          )
        elif operation.error:
          # Operation failed
          del self.active_operations[operation_id]
          return VideoOperationStatus(
            operation_id=operation_id,
            done=True,
            error=str(operation.error),
            metadata={"status": "failed"},
          )

      # Still processing
      return VideoOperationStatus(
        operation_id=operation_id,
        done=False,
        metadata={"status": "processing"},
      )

    except Exception as e:
      logger.error(f"Error checking operation status: {e}")
      return VideoOperationStatus(
        operation_id=operation_id,
        done=True,
        error=str(e),
        metadata={"status": "error"},
      )

  def _generate_image_to_video(
    self,
    parts: list[types.Part],
    request: VideoGenerationRequest,
  ) -> VideoGenerationResponse:
    """Generates video from a text prompt and images using Veo 3.0."""
    try:
      # Extract prompt from request
      prompt = request.prompt
      if request.negative_prompt:
        prompt += f"\n\nAvoid: {request.negative_prompt}"

      # Map aspect ratio to Veo-supported values
      aspect_ratio_mapping = {
        AspectRatio.LANDSCAPE: "16:9",
        AspectRatio.PORTRAIT: "9:16",
        AspectRatio.SQUARE: "16:9",  # Map Square to 16:9 as Veo doesn't support 1:1
      }

      veo_aspect_ratio = aspect_ratio_mapping.get(request.aspect_ratio, "16:9")

      # Log if we're mapping an unsupported aspect ratio
      if request.aspect_ratio == AspectRatio.SQUARE:
        logger.info(
          f"Mapping {request.aspect_ratio.value} aspect ratio to 16:9 for image-to-video"
        )

      # Log frame status
      logger.info(
        f"Image-to-video generation - Start frame: {bool(request.start_frame)}, "
        f"End frame: {bool(request.end_frame)}"
      )

      # Configure output GCS URI
      timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
      unique_id = uuid.uuid4().hex[:8]
      output_gcs_uri = f"gs://{settings.GCS_BUCKET_NAME}/generated-videos/image-to-video/{timestamp}_{unique_id}"

      # Set duration and resolution
      duration = 8  # Currently only 8 seconds is allowed for this project
      if request.duration_seconds:
        logger.info(
          f"Requested duration for image-to-video: {request.duration_seconds}s (using 8s due to project limitations)"
        )
        duration = 8
      resolution = "720p"  # Default
      if request.resolution == VideoResolution.RESOLUTION_HD:
        resolution = "1080p"
      elif request.resolution == VideoResolution.RESOLUTION_SD:
        resolution = "720p"

      logger.info(
        f"Starting image-to-video generation with Veo 3.0 - Start frame: {bool(request.start_frame)}, End frame: {bool(request.end_frame)}"
      )
      logger.info(
        f"Configuration: duration={duration}s, resolution={resolution}, aspect_ratio={veo_aspect_ratio}"
      )
      logger.info(f"Output will be saved to: {output_gcs_uri}")

      # Prepare the image parts for Veo
      # Veo 3.0 expects images to be passed as part of the prompt

      # Include audio generation based on request parameter
      config = GenerateVideosConfig(
        aspect_ratio=veo_aspect_ratio,
        output_gcs_uri=output_gcs_uri,
        duration_seconds=duration,
        resolution=resolution,
        generate_audio=request.include_audio,  # Control audio generation
        # Note: output_format is not a valid parameter for GenerateVideosConfig
      )

      # For image-to-video, we need to pass the image along with the prompt
      # Veo 3.0 supports using an image as the first frame for video generation

      # Import Image type for creating conditioning images
      from google.genai.types import Image

      # Prepare the conditioning image and enhanced prompt
      conditioning_image = None

      if request.start_frame and request.end_frame:
        # When both frames are provided, we need to handle this specially
        # Veo 3.0 currently only accepts one conditioning image
        # We'll use the start frame as the conditioning image and provide detailed instructions

        # Decode both frames
        start_image_bytes = base64.b64decode(request.start_frame)
        end_image_bytes = base64.b64decode(request.end_frame)

        # Use start frame as the primary conditioning image
        conditioning_image = Image(
          image_bytes=start_image_bytes,
          mime_type=request.start_frame_mime_type or "image/jpeg",
        )

        # Optionally, use Gemini to analyze the end frame and enhance the prompt
        try:
          # Create an image object for the end frame
          end_image = Image(
            image_bytes=end_image_bytes,
            mime_type=request.end_frame_mime_type or "image/jpeg",
          )

          # Use Gemini to describe the end frame
          analysis_prompt = (
            "Analyze this image and provide a detailed description of its visual elements, "
            "including colors, objects, composition, lighting, and any notable features. "
            "Be specific and concise."
          )

          # Generate description of end frame using Gemini
          # Gemini expects content in a specific format
          gemini_response = self.genai_client.models.generate_content(
            model=self.model_config.gemini_model,
            contents=types.Content(
              role="user",
              parts=[
                types.Part.from_text(text=analysis_prompt),
                types.Part.from_bytes(
                  data=end_image_bytes,
                  mime_type=request.end_frame_mime_type or "image/jpeg",
                ),
              ],
            ),
          )

          if gemini_response and gemini_response.candidates:
            # Extract text from the first candidate
            end_frame_description = gemini_response.candidates[0].content.parts[0].text
            logger.info(
              f"Gemini analysis of end frame: {end_frame_description[:200]}..."
            )

            # Create an enhanced prompt with the analyzed end frame description
            prompt = (
              f"Create a {duration}-second video that starts EXACTLY from this provided image. "
              f"The video should {prompt}. "
              f"The video must smoothly transition and end with a frame that matches this description: {end_frame_description}. "
              f"Ensure natural progression and visual continuity throughout the entire video, "
              f"with the final frame closely matching the described end state."
            )
          else:
            # Fallback if Gemini analysis fails
            prompt = (
              f"Create a {duration}-second video that starts EXACTLY from this image and "
              f"smoothly transitions based on the following instructions: {prompt}. "
              f"The video must show a natural progression from the starting image to the end state. "
              f"Ensure visual continuity throughout the transition."
            )

        except Exception as e:
          logger.warning(f"Failed to analyze end frame with Gemini: {e}")
          # Fallback prompt without Gemini analysis
          prompt = (
            f"Create a {duration}-second video that starts EXACTLY from this image and "
            f"smoothly transitions based on the following instructions: {prompt}. "
            f"The video must show a natural progression from the starting image to the end state."
          )

        logger.info("Using start frame as conditioning with end frame analysis")

        # Note: In future API updates, we might be able to pass both images
        # For now, we rely on detailed prompt engineering and Gemini analysis

      elif request.start_frame:
        # Only start frame provided
        start_image_bytes = base64.b64decode(request.start_frame)
        conditioning_image = Image(
          image_bytes=start_image_bytes,
          mime_type=request.start_frame_mime_type or "image/jpeg",
        )

        # Enhance prompt to describe the desired motion from the start frame
        prompt = f"Starting from this exact image, create a {duration}-second video that {prompt}"
        logger.info("Using start frame for image-to-video conditioning")

      elif request.end_frame:
        # Only end frame provided - use it as target
        end_image_bytes = base64.b64decode(request.end_frame)
        conditioning_image = Image(
          image_bytes=end_image_bytes,
          mime_type=request.end_frame_mime_type or "image/jpeg",
        )

        # For end-frame-only, we use it as conditioning but instruct to lead TO it
        prompt = (
          f"Create a {duration}-second video that ends at this exact image. "
          f"The video should {prompt} and conclude by matching this final frame."
        )
        logger.info("Using end frame as target for video generation")

      # Start video generation with image conditioning
      # Veo 3.0 accepts an 'image' parameter for the first frame
      if conditioning_image:
        operation = self.genai_client.models.generate_videos(
          model="veo-3.0-generate-001",
          prompt=prompt,
          image=conditioning_image,  # Pass the image for conditioning
          config=config,
        )
        logger.info(
          f"Image-to-video generation with conditioning image and prompt: {prompt[:100]}..."
        )
      else:
        # Fallback to text-only if no valid images
        operation = self.genai_client.models.generate_videos(
          model="veo-3.0-generate-001",
          prompt=prompt,
          config=config,
        )
        logger.warning("No valid conditioning images found, using text-only generation")

      # Store operation for later polling
      operation_id = operation.name
      self.active_operations[operation_id] = operation

      logger.info(
        f"Image-to-video generation started with operation ID: {operation_id}"
      )

      # Return operation info for polling
      return VideoGenerationResponse(
        generation_type=VideoGenerationType.IMAGE_TO_VIDEO,
        operation_id=operation_id,
        videos=[],
        video_formats=[],
        metadata={
          "model": "veo-3.0-generate-001",
          "prompt": request.prompt,
          "guideline_ids": request.guideline_ids,
          "aspect_ratio": veo_aspect_ratio,
          "has_start_frame": bool(request.start_frame),
          "has_end_frame": bool(request.end_frame),
          "duration_seconds": request.duration_seconds,
          "include_audio": request.include_audio,  # Track audio preference
          "status": "processing",
          "message": "Image-to-video generation started. Poll for status updates.",
        },
      )

    except Exception as e:
      logger.error(f"Error generating image-to-video with Veo 3.0: {e}")
      # Fall back to text-to-video if image-to-video fails
      logger.warning("Falling back to text-to-video generation without frame images")
      return self._generate_text_to_video(parts, request)

  async def edit_video(self, request: VideoEditRequest) -> VideoGenerationResponse:
    """Edits a video based on instructions."""

    logger.info(f"Received video edit request with instruction: {request.instruction}")

    # Decode the source video
    source_video_bytes = b64decode(request.source_video)

    # Enhance instruction with brand guidelines if provided
    instruction = request.instruction
    if request.guideline_ids:
      instruction = await self._build_brand_aligned_prompt(
        instruction, request.guideline_ids
      )

    # Build the prompt for the AI model
    edit_prompt = build_edit_prompt(
      instruction, is_brand_alignment=bool(request.guideline_ids)
    )

    # Simulate a call to a Gemini model for editing instructions/plan
    # In a real scenario, this would interact with a video editing API or
    # generate detailed instructions for a human editor or another AI model.
    try:
      # Use the genai client for Gemini model
      response = self.genai_client.models.generate_content(
        model=self.model_config.gemini_model,
        contents=[
          types.Part.from_text(text=edit_prompt),
          types.Part.from_bytes(
            data=source_video_bytes, mime_type=request.source_mime_type
          ),
        ],
        generation_config=types.GenerationConfig(
          temperature=self.model_config.gemini_temperature,
          top_p=self.model_config.gemini_top_p,
          max_output_tokens=self.model_config.gemini_max_output_tokens,
        ),
        safety_settings=self._get_safety_settings(),
      )
      # Assuming the model provides some text response for the "edit plan"
      edit_plan = response.text
      logger.info(f"Generated edit plan: {edit_plan}")
    except Exception as e:
      logger.error(f"Error generating edit plan with Gemini: {e}")
      edit_plan = "Could not generate a detailed edit plan due to an error."

    # For now, we'll return the original video as the "edited" video,
    # and indicate that the editing instructions were processed.
    # A real implementation would involve actual video processing.
    return VideoGenerationResponse(
      generation_type=VideoGenerationType.VIDEO_TO_VIDEO,
      videos=[b64encode(source_video_bytes).decode()],  # Return original video for now
      video_formats=["mp4"],  # Veo generates MP4 format
      metadata={
        "instruction": request.instruction,
        "edit_plan_generated": edit_plan,
        "guideline_ids": request.guideline_ids,
        "message": "Video editing instructions processed.",
      },
    )

  def save_to_cloud_storage(
    self,
    video_data: str,
    config: CloudStorageConfig,
    filename: str | None = None,
  ) -> str:
    if not filename:
      timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
      unique_id = str(uuid.uuid4())[:8]
      filename = f"video_{timestamp}_{unique_id}.mp4"

    if config.folder_path:
      blob_name = f"{config.folder_path}/{filename}"
    else:
      blob_name = filename

    try:
      bucket = self.storage_client.bucket(config.bucket_name)
      blob = bucket.blob(blob_name)

      video_bytes = base64.b64decode(video_data)

      blob.upload_from_string(video_bytes, content_type="video/mp4")

      if config.make_public:
        blob.make_public()
        return blob.public_url
      else:
        return f"gs://{config.bucket_name}/{blob_name}"

    except Exception as e:
      logger.error(f"Error saving to Cloud Storage: {e}")
      raise

  def save_batch_to_cloud_storage(
    self,
    response: VideoGenerationResponse,
    config: CloudStorageConfig,
    filename_prefix: str | None = None,
  ) -> VideoGenerationResponse:
    if not filename_prefix:
      timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
      filename_prefix = f"batch_{timestamp}"

    gcs_uris = []
    for idx, video_data in enumerate(response.videos):
      filename = f"{filename_prefix}_{idx:03d}.mp4"
      gcs_uri = self.save_to_cloud_storage(video_data, config, filename)
      gcs_uris.append(gcs_uri)

    response.gcs_uris = gcs_uris
    return response
