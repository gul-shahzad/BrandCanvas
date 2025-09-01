import base64
from unittest.mock import MagicMock, Mock, patch

import pytest
from google.genai import types

from backend.image import (
    AspectRatio,
    CloudStorageConfig,
    ImageEditRequest,
    ImageFormat,
    ImageGenerationRequest,
    ImageGenerationType,
    ImageService,
    ImageServiceConfig,
)


@pytest.fixture
def mock_config():
    return ImageServiceConfig()


@pytest.fixture
def mock_image_service(mock_config):
    with patch("backend.image.service.settings") as mock_settings:
        with patch("backend.image.service.genai.Client") as mock_genai:
            with patch("backend.image.service.storage.Client") as mock_storage:
                mock_settings.PROJECT_ID = "test-project"
                mock_settings.LOCATION = "us-central1"
                mock_genai.return_value = MagicMock()
                mock_storage.return_value = MagicMock()
                service = ImageService(mock_config)
                return service


def test_determine_generation_type_text_only(mock_image_service):
    text_part = Mock(spec=types.Part)
    text_part.text = "Generate an image of a cat"
    parts = [text_part]

    result = mock_image_service._determine_generation_type(parts)
    assert result == ImageGenerationType.TEXT_TO_IMAGE


def test_determine_generation_type_with_image(mock_image_service):
    text_part = Mock(spec=types.Part)
    text_part.text = "Edit this image"

    image_part = Mock(spec=types.Part)
    image_part.data = b"fake_image_data"
    image_part.mime_type = "image/jpeg"

    parts = [text_part, image_part]

    result = mock_image_service._determine_generation_type(parts)
    assert result == ImageGenerationType.IMAGE_TO_IMAGE


def test_extract_text_prompt(mock_image_service):
    text_part1 = Mock(spec=types.Part)
    text_part1.text = "Generate an image"

    text_part2 = Mock(spec=types.Part)
    text_part2.text = "with a cat"

    image_part = Mock(spec=types.Part)
    image_part.data = b"fake_image_data"

    parts = [text_part1, text_part2, image_part]

    result = mock_image_service._extract_text_prompt(parts)
    assert result == "Generate an image with a cat"


def test_extract_images(mock_image_service):
    text_part = Mock(spec=types.Part)
    text_part.text = "Edit this"

    image_part1 = Mock(spec=types.Part)
    image_part1.data = b"image_data_1"
    image_part1.mime_type = "image/jpeg"

    image_part2 = Mock(spec=types.Part)
    image_part2.data = b"image_data_2"
    image_part2.mime_type = "image/png"

    parts = [text_part, image_part1, image_part2]

    result = mock_image_service._extract_images(parts)
    assert len(result) == 2
    assert result[0] == (b"image_data_1", "image/jpeg")
    assert result[1] == (b"image_data_2", "image/png")


def test_generate_from_request_text_to_image(mock_image_service):
    request = ImageGenerationRequest(
        prompt="A beautiful sunset",
        aspect_ratio=AspectRatio.LANDSCAPE,
        number_of_images=2,
        output_format=ImageFormat.PNG,
    )

    mock_response = MagicMock()
    mock_candidate = MagicMock()
    mock_part = MagicMock()
    mock_part.data = b"fake_image_data"
    mock_part.mime_type = "image/png"

    mock_candidate.content.parts = [mock_part, mock_part]
    mock_response.candidates = [mock_candidate]

    mock_image_service.genai_client.models.generate_content.return_value = mock_response

    response = mock_image_service.generate_from_request(request)

    assert response.generation_type == ImageGenerationType.TEXT_TO_IMAGE
    assert len(response.images) == 2


def test_save_to_cloud_storage(mock_image_service):
    config = CloudStorageConfig(
        bucket_name="test-bucket", folder_path="images", make_public=False
    )

    image_data = base64.b64encode(b"fake_image_data").decode()

    mock_bucket = MagicMock()
    mock_blob = MagicMock()
    mock_image_service.storage_client.bucket.return_value = mock_bucket
    mock_bucket.blob.return_value = mock_blob

    result = mock_image_service.save_to_cloud_storage(
        image_data, config, "test_image.png"
    )

    assert result == "gs://test-bucket/images/test_image.png"
    mock_blob.upload_from_string.assert_called_once()


def test_edit_image_request(mock_image_service):
    request = ImageEditRequest(
        instruction="Make the colors more vibrant",
        source_image=base64.b64encode(b"source_image").decode(),
        source_mime_type="image/jpeg",
        maintain_content=True,
        output_format=ImageFormat.PNG,
    )

    mock_response = MagicMock()
    mock_candidate = MagicMock()
    mock_part = MagicMock()
    mock_part.data = b"edited_image_data"
    mock_part.mime_type = "image/png"

    mock_candidate.content.parts = [mock_part]
    mock_response.candidates = [mock_candidate]

    mock_image_service.genai_client.models.generate_content.return_value = mock_response

    with patch("backend.image.service.PILImage.open") as mock_pil_open:
        with patch("backend.image.service.io.BytesIO") as mock_bytesio:
            mock_img = MagicMock()
            mock_pil_open.return_value = mock_img
            mock_buffer = MagicMock()
            mock_buffer.read.return_value = b"edited_image_data"
            mock_bytesio.return_value = mock_buffer

            response = mock_image_service.edit_image(request)

    assert response.generation_type == ImageGenerationType.IMAGE_TO_IMAGE
    assert len(response.images) == 1
    assert response.metadata["maintain_content"] is True
