import base64
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest
from google.api_core import exceptions
from google.genai import types
from google.genai.errors import ClientError, ServerError

from backend.image import (
  AspectRatio,
  CloudStorageConfig,
  ImageEditRequest,
  ImageFormat,
  ImageGenerationRequest,
  ImageGenerationType,
  ImageResolution,
  ImageService,
  ImageServiceConfig,
)
from backend.image.service import (
  _is_storage_retryable_error,
  _is_vertex_retryable_error,
)


@pytest.fixture
def mock_config():
  return ImageServiceConfig()


@pytest.fixture
def mock_image_service(mock_config):
  with patch("backend.image.service.settings") as mock_settings:
    with patch("backend.image.service.genai.Client") as mock_genai:
      with patch("backend.image.service.StorageClient") as mock_storage:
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
  # Mock inline_data attribute used by genai SDK
  inline_data = Mock()
  inline_data.data = b"fake_image_data"
  inline_data.mime_type = "image/jpeg"
  image_part.inline_data = inline_data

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
  inline_data1 = Mock()
  inline_data1.data = b"image_data_1"
  inline_data1.mime_type = "image/jpeg"
  image_part1.inline_data = inline_data1

  image_part2 = Mock(spec=types.Part)
  inline_data2 = Mock()
  inline_data2.data = b"image_data_2"
  inline_data2.mime_type = "image/png"
  image_part2.inline_data = inline_data2

  parts = [text_part, image_part1, image_part2]

  result = mock_image_service._extract_images(parts)
  assert len(result) == 2
  assert result[0] == (b"image_data_1", "image/jpeg")
  assert result[1] == (b"image_data_2", "image/png")


@pytest.mark.asyncio
async def test_generate_from_request_text_to_image(mock_image_service):
  request = ImageGenerationRequest(
    prompt="A beautiful sunset",
    aspect_ratio=AspectRatio.LANDSCAPE,
    number_of_images=2,
    output_format=ImageFormat.PNG,
  )

  # Mock the generate_images response
  from google.genai.types import Image

  mock_image1 = MagicMock()
  mock_image1.image = Image(image_bytes=b"fake_image_data1", mime_type="image/jpeg")
  mock_image2 = MagicMock()
  mock_image2.image = Image(image_bytes=b"fake_image_data2", mime_type="image/jpeg")

  mock_response = MagicMock()
  mock_response.generated_images = [mock_image1, mock_image2]

  # Mock the actual async API call
  mock_image_service.imagen_client.aio.models.generate_images = AsyncMock(
    return_value=mock_response
  )

  response = await mock_image_service.generate_from_request(request)

  assert response.generation_type == ImageGenerationType.TEXT_TO_IMAGE
  assert len(response.images) == 2
  assert all(isinstance(img, Image) for img in response.images)


@pytest.mark.asyncio
async def test_save_to_cloud_storage(mock_image_service):
  config = CloudStorageConfig(
    bucket_name="test-bucket", folder_path="images", make_public=False
  )

  image_data = base64.b64encode(b"fake_image_data").decode()

  mock_bucket = MagicMock()
  mock_blob = MagicMock()
  mock_image_service.storage_client.bucket.return_value = mock_bucket
  mock_bucket.blob.return_value = mock_blob

  # Mock the executor run
  with patch("asyncio.get_event_loop") as mock_loop:
    mock_loop.return_value.run_in_executor = AsyncMock(
      return_value="gs://test-bucket/images/test_image.png"
    )

    result = await mock_image_service.save_to_cloud_storage(
      image_data, config, "test_image.png"
    )

  assert result == "gs://test-bucket/images/test_image.png"


@pytest.mark.asyncio
async def test_edit_image_request(mock_image_service):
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
  # Use inline_data structure to match actual Gemini response
  mock_part.inline_data = MagicMock()
  mock_part.inline_data.data = b"edited_image_data"
  mock_part.inline_data.mime_type = "image/png"

  mock_candidate.content.parts = [mock_part]
  mock_response.candidates = [mock_candidate]

  with patch("backend.image.service.PILImage.open") as mock_pil_open:
    with patch("backend.image.service.io.BytesIO") as mock_bytesio:
      mock_img = MagicMock()
      mock_pil_open.return_value = mock_img
      mock_buffer = MagicMock()
      mock_buffer.read.return_value = b"edited_image_data"
      mock_bytesio.return_value = mock_buffer

      mock_image_service.gemini_client.aio.models.generate_content = AsyncMock(
        return_value=mock_response
      )

      response = await mock_image_service.edit_image(request)

  assert response.generation_type == ImageGenerationType.IMAGE_TO_IMAGE
  assert len(response.images) == 1
  assert response.metadata["maintain_content"] is True


@pytest.mark.asyncio
async def test_generate_from_request_with_guidelines(mock_image_service):
  """Test image generation with brand guidelines."""
  request = ImageGenerationRequest(
    prompt="Create a product image",
    aspect_ratio=AspectRatio.SQUARE,
    resolution=ImageResolution.RESOLUTION_1K,
    guideline_ids=["guideline_1", "guideline_2"],
  )

  # Mock the guideline criteria retrieval
  mock_image_service.get_guideline_criteria = AsyncMock(
    side_effect=[
      [
        {
          "criterion_id": "crit_logo_usage",
          "name": "Logo Usage",
          "description": "Ensure proper logo placement",
          "severity": "BLOCKER",
        }
      ],
      [
        {
          "criterion_id": "crit_colors",
          "name": "Brand Colors",
          "description": "Use approved brand colors",
          "severity": "WARNING",
        }
      ],
    ]
  )

  # Mock the generate_images response for guidelines test
  from google.genai.types import Image

  mock_image1 = MagicMock()
  mock_image1.image = Image(image_bytes=b"generated_image", mime_type="image/jpeg")

  mock_response = MagicMock()
  mock_response.generated_images = [mock_image1]

  # Mock the actual async API call
  mock_image_service.imagen_client.aio.models.generate_images = AsyncMock(
    return_value=mock_response
  )

  response = await mock_image_service.generate_from_request(request)

  assert response.generation_type == ImageGenerationType.TEXT_TO_IMAGE
  assert len(response.images) == 1
  assert response.metadata["guideline_ids"] == ["guideline_1", "guideline_2"]

  # Verify that get_guideline_criteria was called for each guideline
  assert mock_image_service.get_guideline_criteria.call_count == 2


class TestRetryLogic:
  """Test retry logic functionality with tenacity."""

  def test_is_retryable_error_api_exceptions(self):
    """Test that standard Google API exceptions are retryable."""
    retryable_exceptions = [
      exceptions.ServiceUnavailable("Service unavailable"),
      exceptions.DeadlineExceeded("Deadline exceeded"),
      exceptions.InternalServerError("Internal server error"),
      exceptions.TooManyRequests("Too many requests"),
      exceptions.ResourceExhausted("Resource exhausted"),
    ]

    for exc in retryable_exceptions:
      assert _is_vertex_retryable_error(exc) is True

  def test_is_retryable_error_genai_errors(self):
    """Test that GenAI SDK errors are properly handled."""
    # Mock ClientError with status_code
    client_error_429 = MagicMock(spec=ClientError)
    client_error_429.status_code = 429
    assert _is_vertex_retryable_error(client_error_429) is True

    client_error_503 = MagicMock(spec=ClientError)
    client_error_503.status_code = 503
    assert _is_vertex_retryable_error(client_error_503) is True

    client_error_400 = MagicMock(spec=ClientError)
    client_error_400.status_code = 400
    assert _is_vertex_retryable_error(client_error_400) is False

    # ServerError should always be retryable
    server_error = MagicMock(spec=ServerError)
    assert _is_vertex_retryable_error(server_error) is True

  def test_is_storage_retryable_error(self):
    """Test storage retry logic."""
    retryable_exceptions = [
      exceptions.ServiceUnavailable("Service unavailable"),
      exceptions.DeadlineExceeded("Deadline exceeded"),
      exceptions.InternalServerError("Internal server error"),
    ]

    for exc in retryable_exceptions:
      assert _is_storage_retryable_error(exc) is True

    # Non-retryable exceptions
    non_retryable = [
      exceptions.InvalidArgument("Invalid argument"),
      ValueError("Value error"),
    ]

    for exc in non_retryable:
      assert _is_storage_retryable_error(exc) is False

  @pytest.mark.asyncio
  async def test_retry_on_api_error(self):
    """Test that the retry decorator actually retries on API errors."""
    config = MagicMock(spec=ImageServiceConfig)
    config.model_config = MagicMock()
    config.model_config.imagen_model = "test-model"
    config.model_config.gemini_model = "test-gemini"
    config.model_config.gemini_temperature = 0.7
    config.model_config.gemini_top_p = 0.9
    config.model_config.gemini_max_output_tokens = 1000
    config.model_config.gemini_response_modalities = ["TEXT", "IMAGE"]
    config.safety_config = MagicMock()
    config.storage_config = MagicMock()

    service = ImageService(config)

    # Mock the client's generate_images to fail twice then succeed
    from google.genai.types import Image

    mock_image = MagicMock()
    mock_image.image = Image(image_bytes=b"test_image", mime_type="image/jpeg")

    mock_response = MagicMock()
    mock_response.generated_images = [mock_image]

    with patch.object(
      service.imagen_client.aio.models, "generate_images", new_callable=AsyncMock
    ) as mock_gen:
      mock_gen.side_effect = [
        exceptions.ServiceUnavailable("Service unavailable"),
        exceptions.ServiceUnavailable("Service unavailable"),
        mock_response,
      ]

      part = MagicMock(spec=types.Part)
      part.text = "Test prompt"
      parts = [part]

      # Create a request object for the test
      from backend.image.models import ImageGenerationRequest

      request = ImageGenerationRequest(prompt="Test prompt")

      # This should retry and eventually succeed
      result = await service._generate_text_to_image(parts, request)

      # Verify it was called 3 times (2 failures + 1 success)
      assert mock_gen.call_count == 3
      assert result is not None
