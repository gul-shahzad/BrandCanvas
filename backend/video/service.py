import base64
import logging
import uuid
from base64 import b64decode, b64encode
from datetime import datetime

from google import genai
from google.cloud import storage
from google.genai import types

from backend.core.config import settings
from backend.video.config import VideoServiceConfig
from backend.video.models import (
  CloudStorageConfig,
  VideoEditRequest,
  VideoGenerationRequest,
  VideoGenerationResponse,
  VideoGenerationType,
)
from backend.video.prompts import VideoGenerationPrompts, build_edit_prompt

logger = logging.getLogger(__name__)


class VideoService:
  def __init__(self, config: VideoServiceConfig):
    self.config = config
    self.model_config = config.model_config
    self.safety_config = config.safety_config
    self.storage_config = config.storage_config

    self.genai_client = genai.Client(
      vertexai=True,
      project=settings.PROJECT_ID,
      location=settings.LOCATION,
    )

    self.storage_client = storage.Client(project=settings.PROJECT_ID)

  def generate(
    self,
    request: VideoGenerationRequest,
  ) -> VideoGenerationResponse:
    """Generates a video based on the provided request."""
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
    parts: list[types.Part],
    request: VideoGenerationRequest,
  ) -> VideoGenerationResponse:
    """Generates video from a text prompt."""
    try:
      # Generate video using Veo model
      # Note: This uses the correct generate_content API for Veo
      generation_config = types.GenerateContentConfig(
        response_modalities=["VIDEO"],
        safety_settings=self._get_safety_settings(),
        temperature=0.9,
        top_p=0.95,
      )

      # Add video generation parameters to the prompt
      enhanced_prompt = f"{request.prompt}\n\nVideo specifications:\n"
      enhanced_prompt += f"- Aspect ratio: {request.aspect_ratio.value}\n"
      enhanced_prompt += f"- Resolution: {request.resolution.value}\n"
      enhanced_prompt += f"- Duration: {request.duration_seconds} seconds\n"
      if request.include_audio:
        enhanced_prompt += "- Include audio\n"

      # Create parts with enhanced prompt
      enhanced_parts = [types.Part.from_text(text=enhanced_prompt)]
      if len(parts) > 1:  # Add any additional parts (like negative prompts)
        enhanced_parts.extend(parts[1:])

      response = self.genai_client.models.generate_content(
        model=self.model_config.veo_model,
        contents=types.Content(role="user", parts=enhanced_parts),
        config=generation_config,
      )

      video_data_list = []

      # Handle Veo response format
      if response and response.candidates:
        for candidate in response.candidates:
          if candidate.content and candidate.content.parts:
            for part in candidate.content.parts:
              # Check for video data in the response
              if hasattr(part, "video_metadata"):
                # Veo returns video through video_metadata
                if hasattr(part, "data"):
                  video_data_list.append(base64.b64encode(part.data).decode())
              elif hasattr(part, "data") and hasattr(part, "mime_type"):
                if part.mime_type and "video" in part.mime_type:
                  video_data_list.append(base64.b64encode(part.data).decode())

      # If no video was generated, create a placeholder response
      if not video_data_list:
        logger.warning("No video data received from Veo model")
        return VideoGenerationResponse(
          generation_type=VideoGenerationType.TEXT_TO_VIDEO,
          videos=[],
          video_formats=[],
          metadata={
            "model": self.model_config.veo_model,
            "prompt": request.prompt,
            "status": "no_video_generated",
            "message": "Video generation completed but no video data was returned.",
          },
        )

      return VideoGenerationResponse(
        generation_type=VideoGenerationType.TEXT_TO_VIDEO,
        videos=video_data_list,
        video_formats=[request.output_format.value] * len(video_data_list),
        metadata={
          "model": self.model_config.veo_model,
          "prompt": request.prompt,
          "aspect_ratio": request.aspect_ratio.value,
          "resolution": request.resolution.value,
          "duration_seconds": request.duration_seconds,
        },
      )

    except Exception as e:
      logger.error(f"Error generating video with Veo: {e}")
      raise

  def _generate_image_to_video(
    self,
    parts: list[types.Part],
    request: VideoGenerationRequest,
  ) -> VideoGenerationResponse:
    """Generates video from a text prompt and images."""
    try:
      # Generate video using Veo model with image inputs
      generation_config = types.GenerateContentConfig(
        response_modalities=["VIDEO"],
        safety_settings=self._get_safety_settings(),
        temperature=0.9,
        top_p=0.95,
      )

      response = self.genai_client.models.generate_content(
        model=self.model_config.veo_model,
        contents=types.Content(role="user", parts=parts),
        config=generation_config,
      )

      video_data_list = []

      # Handle Veo response format
      if response and response.candidates:
        for candidate in response.candidates:
          if candidate.content and candidate.content.parts:
            for part in candidate.content.parts:
              # Check for video data in the response
              if hasattr(part, "video_metadata"):
                # Veo returns video through video_metadata
                if hasattr(part, "data"):
                  video_data_list.append(base64.b64encode(part.data).decode())
              elif hasattr(part, "data") and hasattr(part, "mime_type"):
                if part.mime_type and "video" in part.mime_type:
                  video_data_list.append(base64.b64encode(part.data).decode())

      # If no video was generated, create a placeholder response
      if not video_data_list:
        logger.warning("No video data received from Veo model for image-to-video")
        return VideoGenerationResponse(
          generation_type=VideoGenerationType.IMAGE_TO_VIDEO,
          videos=[],
          video_formats=[],
          metadata={
            "model": self.model_config.veo_model,
            "prompt": request.prompt,
            "duration_seconds": request.duration_seconds,
            "status": "no_video_generated",
            "message": "Video generation completed but no video data was returned.",
          },
        )

      return VideoGenerationResponse(
        generation_type=VideoGenerationType.IMAGE_TO_VIDEO,
        videos=video_data_list,
        video_formats=[request.output_format.value] * len(video_data_list),
        metadata={
          "model": self.model_config.veo_model,
          "prompt": request.prompt,
          "duration_seconds": request.duration_seconds,
        },
      )

    except Exception as e:
      logger.error(f"Error generating video with Veo: {e}")
      raise

  def edit_video(self, request: VideoEditRequest) -> VideoGenerationResponse:
    """Edits a video based on instructions."""

    logger.info(f"Received video edit request with instruction: {request.instruction}")

    # Decode the source video
    source_video_bytes = b64decode(request.source_video)

    # Build the prompt for the AI model
    edit_prompt = build_edit_prompt(request.instruction)

    # Simulate a call to a Gemini model for editing instructions/plan
    # In a real scenario, this would interact with a video editing API or
    # generate detailed instructions for a human editor or another AI model.
    try:
      model = self.genai_client.models.get(self.model_config.gemini_model)
      response = model.generate_content(
        contents=[
          types.Part.from_text(edit_prompt),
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
      video_formats=[request.output_format.value],
      metadata={
        "instruction": request.instruction,
        "edit_plan_generated": edit_plan,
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
