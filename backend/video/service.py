import base64
import logging
import uuid
from datetime import datetime

from google import genai
from google.cloud import storage
from google.genai import types
from google.genai.errors import ServerError

from backend.core.config import settings
from backend.video.config import VideoServiceConfig
from backend.video.models import (
    AspectRatio,
    CloudStorageConfig,
    VideoEditRequest,
    VideoGenerationRequest,
    VideoGenerationResponse,
    VideoGenerationType,
    VideoResolution,
)
from backend.video.prompts import (
    VideoGenerationPrompts,
)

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

  def _determine_generation_type(self, request: VideoGenerationRequest) -> VideoGenerationType:
    if request.start_frame or request.end_frame:
      return VideoGenerationType.IMAGE_TO_VIDEO
    return VideoGenerationType.TEXT_TO_VIDEO

  def _build_parts_from_request(self, request: VideoGenerationRequest) -> list[types.Part]:
      parts = []
      parts.append(types.Part.from_text(text=request.prompt))
      if request.start_frame:
          parts.append(types.Part.from_bytes(
              data=base64.b64decode(request.start_frame),
              mime_type=request.start_frame_mime_type or "image/jpeg"
          ))
      if request.end_frame:
          parts.append(types.Part.from_bytes(
              data=base64.b64decode(request.end_frame),
              mime_type=request.end_frame_mime_type or "image/jpeg"
          ))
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
      # This is a placeholder for how the Veo API might work.
      # The actual implementation will depend on the GA SDK.
      response = self.genai_client.models.generate_content(
          model=self.model_config.veo_model,
          contents=[types.Content(role="user", parts=parts)],
          config=types.GenerateContentConfig(
              # Assuming Veo takes these parameters.
              # This will need to be updated with the actual API.
              custom_attributes={
                  "aspect_ratio": request.aspect_ratio.value,
                  "resolution": request.resolution.value,
                  "duration_seconds": request.duration_seconds,
                  "include_audio": request.include_audio,
              },
              response_modalities=["VIDEO"],
              safety_settings=self._get_safety_settings(),
          ),
      )

      video_data_list = []
      for candidate in response.candidates:
        for part in candidate.content.parts:
          if hasattr(part, "data") and hasattr(part, "mime_type"):
            if "video" in part.mime_type:
              video_data_list.append(base64.b64encode(part.data).decode())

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
      # This is a placeholder for how the Veo API might work with images.
      # The actual implementation will depend on the GA SDK.
      response = self.genai_client.models.generate_content(
          model=self.model_config.veo_model,
          contents=[types.Content(role="user", parts=parts)],
          config=types.GenerateContentConfig(
              custom_attributes={
                  "duration_seconds": request.duration_seconds,
                  "include_audio": request.include_audio,
              },
              response_modalities=["VIDEO"],
              safety_settings=self._get_safety_settings(),
          ),
      )

      video_data_list = []
      for candidate in response.candidates:
        for part in candidate.content.parts:
          if hasattr(part, "data") and hasattr(part, "mime_type"):
            if "video" in part.mime_type:
              video_data_list.append(base64.b64encode(part.data).decode())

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
    # Video editing is complex. This is a placeholder.
    # A real implementation might involve breaking the video into frames,
    # editing frames with an image model, and then re-assembling the video.
    logger.warning("Video editing is not fully implemented yet.")
    raise NotImplementedError("Video editing is not yet supported.")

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
