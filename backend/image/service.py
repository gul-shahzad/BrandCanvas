import base64
import io
import logging
import uuid
from datetime import datetime

from google import genai
from google.cloud import storage
from google.genai import types
from google.genai.errors import ServerError
from PIL import Image as PILImage

from backend.core.config import settings
from backend.image.config import ImageServiceConfig
from backend.image.models import (
    AspectRatio,
    CloudStorageConfig,
    ImageEditRequest,
    ImageGenerationRequest,
    ImageGenerationResponse,
    ImageGenerationType,
    ImageResolution,
)
from backend.image.prompts import (
    ImageEditingPrompts,
    ImageGenerationPrompts,
)

logger = logging.getLogger(__name__)


class ImageService:
    def __init__(self, config: ImageServiceConfig):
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
        parts: list[types.Part],
        aspect_ratio: AspectRatio = AspectRatio.SQUARE,
        resolution: ImageResolution = ImageResolution.RESOLUTION_1K,
    ) -> ImageGenerationResponse:
        generation_type = self._determine_generation_type(parts)

        if generation_type == ImageGenerationType.TEXT_TO_IMAGE:
            return self._generate_text_to_image(parts, aspect_ratio, resolution)
        else:
            # Gemini doesn't support custom resolution/aspect ratio
            return self._generate_image_to_image(parts)

    def _determine_generation_type(
        self, parts: list[types.Part]
    ) -> ImageGenerationType:
        has_image = any(
            hasattr(part, "data")
            and hasattr(part, "mime_type")
            and "image" in getattr(part, "mime_type", "")
            for part in parts
        )

        if has_image:
            return ImageGenerationType.IMAGE_TO_IMAGE
        return ImageGenerationType.TEXT_TO_IMAGE

    def _extract_text_prompt(self, parts: list[types.Part]) -> str:
        text_parts = []
        for part in parts:
            if hasattr(part, "text"):
                text_parts.append(part.text)
        return " ".join(text_parts)

    def _extract_images(self, parts: list[types.Part]) -> list[tuple[bytes, str]]:
        images = []
        for part in parts:
            if hasattr(part, "data") and hasattr(part, "mime_type"):
                mime_type = getattr(part, "mime_type", "")
                if "image" in mime_type:
                    images.append((part.data, mime_type))
        return images

    def _generate_text_to_image(
        self,
        parts: list[types.Part],
        aspect_ratio: AspectRatio = AspectRatio.SQUARE,
        resolution: ImageResolution = ImageResolution.RESOLUTION_1K,
    ) -> ImageGenerationResponse:
        prompt = self._extract_text_prompt(parts)

        try:
            contents = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=f"{ImageGenerationPrompts.TEXT_TO_IMAGE_PREFIX}{prompt}"
                        )
                    ],
                )
            ]

            generate_content_config = types.GenerateContentConfig(
                temperature=self.model_config.gemini_temperature,
                top_p=self.model_config.gemini_top_p,
                max_output_tokens=self.model_config.gemini_max_output_tokens,
                response_modalities=["IMAGE"],
                safety_settings=self._get_safety_settings(),
            )

            response = self.genai_client.models.generate_content(
                model=self.model_config.imagen_model,
                contents=contents,
                config=generate_content_config,
            )

            image_data_list = []
            for candidate in response.candidates:
                for part in candidate.content.parts:
                    if hasattr(part, "data") and hasattr(part, "mime_type"):
                        if "image" in part.mime_type:
                            image_data_list.append(base64.b64encode(part.data).decode())

            return ImageGenerationResponse(
                generation_type=ImageGenerationType.TEXT_TO_IMAGE,
                images=image_data_list,
                image_formats=["image/png"] * len(image_data_list),
                metadata={
                    "model": self.model_config.imagen_model,
                    "prompt": prompt,
                    "aspect_ratio": aspect_ratio.value,
                    "resolution": resolution.value,
                },
            )

        except Exception as e:
            logger.error(f"Error generating image with Imagen: {e}")
            raise

    def _generate_image_to_image(
        self, parts: list[types.Part]
    ) -> ImageGenerationResponse:
        text_prompt = self._extract_text_prompt(parts)
        images = self._extract_images(parts)

        if not images:
            raise ValueError("No images found in parts for image-to-image generation")

        contents = self._build_gemini_contents(text_prompt, images)

        generate_content_config = types.GenerateContentConfig(
            temperature=self.model_config.gemini_temperature,
            top_p=self.model_config.gemini_top_p,
            max_output_tokens=self.model_config.gemini_max_output_tokens,
            response_modalities=["TEXT", "IMAGE"],
            safety_settings=self._get_safety_settings(),
        )

        try:
            response = self.genai_client.models.generate_content(
                model=self.model_config.gemini_model,
                contents=contents,
                config=generate_content_config,
            )

            image_data_list = []
            for candidate in response.candidates:
                for part in candidate.content.parts:
                    if hasattr(part, "data") and hasattr(part, "mime_type"):
                        if "image" in part.mime_type:
                            image_data_list.append(base64.b64encode(part.data).decode())

            if not image_data_list:
                logger.warning("No images returned from Gemini model")
                image_data_list = []

            return ImageGenerationResponse(
                generation_type=ImageGenerationType.IMAGE_TO_IMAGE,
                images=image_data_list,
                image_formats=["image/png"] * len(image_data_list),
                metadata={
                    "model": self.model_config.gemini_model,
                    "prompt": text_prompt,
                    "input_images_count": len(images),
                },
            )

        except ServerError as e:
            logger.error(f"Server error from Gemini: {e}")
            raise
        except Exception as e:
            logger.error(f"Error generating image with Gemini: {e}")
            raise

    def _build_gemini_contents(
        self, text_prompt: str, images: list[tuple[bytes, str]]
    ) -> list[types.Content]:
        parts = []

        preamble = types.Part.from_text(
            text="""You are an expert image editor and generator.
            Your goal is to generate or edit images based on the user's instructions.
            When editing, preserve the original composition unless explicitly asked
            to change it. Focus on style, lighting, colors, and artistic improvements
            while maintaining the core elements of the image."""
        )
        parts.append(preamble)

        for idx, (image_data, mime_type) in enumerate(images):
            image_part = types.Part.from_bytes(data=image_data, mime_type=mime_type)
            parts.append(image_part)

            if idx == 0 and len(images) > 1:
                parts.append(
                    types.Part.from_text(
                        text="This is the reference image for style or context."
                    )
                )

        parts.append(types.Part.from_text(text=text_prompt))

        return [types.Content(role="user", parts=parts)]

    def _get_safety_settings(self) -> list[types.SafetySetting]:
        if not self.safety_config.enable_safety_filters:
            categories = [
                "HARM_CATEGORY_HATE_SPEECH",
                "HARM_CATEGORY_DANGEROUS_CONTENT",
                "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "HARM_CATEGORY_HARASSMENT",
            ]
            return [
                types.SafetySetting(category=cat, threshold="OFF") for cat in categories
            ]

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

    def generate_from_request(
        self, request: ImageGenerationRequest
    ) -> ImageGenerationResponse:
        parts = []

        if request.images:
            for idx, image_b64 in enumerate(request.images):
                mime_type = (
                    request.image_mime_types[idx]
                    if request.image_mime_types and idx < len(request.image_mime_types)
                    else "image/jpeg"
                )
                image_data = base64.b64decode(image_b64)
                parts.append(
                    types.Part.from_bytes(data=image_data, mime_type=mime_type)
                )

        parts.append(types.Part.from_text(text=request.prompt))

        if request.negative_prompt:
            parts.append(
                types.Part.from_text(
                    text=f"{ImageGenerationPrompts.NEGATIVE_PROMPT_PREFIX}{request.negative_prompt}"
                )
            )

        if not request.images:
            return self._generate_text_to_image(
                parts, request.aspect_ratio, request.resolution
            )
        else:
            # For image-to-image, aspect ratio and resolution are not customizable
            return self.generate(parts)

    def edit_image(self, request: ImageEditRequest) -> ImageGenerationResponse:
        parts = []

        if request.maintain_content:
            preamble = types.Part.from_text(
                text=ImageEditingPrompts.CONTENT_PRESERVING_EDITOR
            )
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
            parts.append(
                types.Part.from_text(
                    text="The first image is the original/reference image."
                )
            )

        source_image_data = base64.b64decode(request.source_image)
        parts.append(
            types.Part.from_bytes(
                data=source_image_data, mime_type=request.source_mime_type
            )
        )

        if request.reference_image:
            parts.append(
                types.Part.from_text(
                    text="The second image is the current image you should work with."
                )
            )

        parts.append(types.Part.from_text(text=request.instruction))

        contents = [types.Content(role="user", parts=parts)]

        generate_content_config = types.GenerateContentConfig(
            temperature=self.model_config.gemini_temperature,
            top_p=self.model_config.gemini_top_p,
            max_output_tokens=self.model_config.gemini_max_output_tokens,
            response_modalities=["TEXT", "IMAGE"],
            safety_settings=self._get_safety_settings(),
        )

        try:
            response = self.genai_client.models.generate_content(
                model=self.model_config.gemini_model,
                contents=contents,
                config=generate_content_config,
            )

            image_data_list = []
            for candidate in response.candidates:
                for part in candidate.content.parts:
                    if hasattr(part, "data") and hasattr(part, "mime_type"):
                        if "image" in part.mime_type:
                            img = PILImage.open(io.BytesIO(part.data))
                            img_bytes = io.BytesIO()
                            format_str = request.output_format.value.split("/")[
                                -1
                            ].upper()
                            if format_str == "JPEG":
                                format_str = "JPEG"
                            img.save(img_bytes, format=format_str)
                            img_bytes.seek(0)
                            image_data_list.append(
                                base64.b64encode(img_bytes.read()).decode()
                            )

            return ImageGenerationResponse(
                generation_type=ImageGenerationType.IMAGE_TO_IMAGE,
                images=image_data_list,
                image_formats=[request.output_format.value] * len(image_data_list),
                metadata={
                    "model": self.model_config.gemini_model,
                    "instruction": request.instruction,
                    "maintain_content": request.maintain_content,
                },
            )

        except Exception as e:
            logger.error(f"Error editing image: {e}")
            raise

    def save_to_cloud_storage(
        self,
        image_data: str,
        config: CloudStorageConfig,
        filename: str | None = None,
    ) -> str:
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            unique_id = str(uuid.uuid4())[:8]
            filename = f"image_{timestamp}_{unique_id}.png"

        if config.folder_path:
            blob_name = f"{config.folder_path}/{filename}"
        else:
            blob_name = filename

        try:
            bucket = self.storage_client.bucket(config.bucket_name)
            blob = bucket.blob(blob_name)

            image_bytes = base64.b64decode(image_data)

            blob.upload_from_string(image_bytes, content_type="image/png")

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
        response: ImageGenerationResponse,
        config: CloudStorageConfig,
        filename_prefix: str | None = None,
    ) -> ImageGenerationResponse:
        if not filename_prefix:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename_prefix = f"batch_{timestamp}"

        gcs_uris = []
        for idx, image_data in enumerate(response.images):
            filename = f"{filename_prefix}_{idx:03d}.png"
            gcs_uri = self.save_to_cloud_storage(image_data, config, filename)
            gcs_uris.append(gcs_uri)

        response.gcs_uris = gcs_uris
        return response
