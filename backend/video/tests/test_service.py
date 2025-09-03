"""Unit tests for video service functionality."""

import base64
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from google.genai import types

from backend.video.config import ModelConfig, SafetyConfig, StorageConfig, VideoServiceConfig
from backend.video.models import (
    AspectRatio,
    CloudStorageConfig,
    VideoEditRequest,
    VideoFormat,
    VideoGenerationRequest,
    VideoGenerationType,
    VideoOperationStatus,
    VideoResolution,
)
from backend.video.service import VideoService


@pytest.fixture
def video_service_config():
    """Create a test video service configuration."""
    return VideoServiceConfig(
        model_config=ModelConfig(
            veo_model="veo-3.0-generate-001",
            gemini_model="gemini-2.5-pro",
            gemini_temperature=0.0,
            gemini_top_p=0.95,
            gemini_max_output_tokens=8192,
        ),
        safety_config=SafetyConfig(
            enable_safety_filters=True,
        ),
        storage_config=StorageConfig(
            default_bucket_name="test-bucket",
            default_folder_path="test-videos",
        ),
    )


@pytest.fixture
def mock_genai_client():
    """Create a mock genai client."""
    with patch("backend.video.service.genai.Client") as mock_client:
        mock_instance = MagicMock()
        mock_client.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_storage_client():
    """Create a mock storage client."""
    with patch("backend.video.service.storage.Client") as mock_client:
        mock_instance = MagicMock()
        mock_client.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def video_service(video_service_config, mock_genai_client, mock_storage_client):
    """Create a video service instance with mocked dependencies."""
    with patch.dict("os.environ", {
        "GOOGLE_CLOUD_PROJECT": "test-project",
        "GOOGLE_API_KEY": "test-api-key",
    }):
        service = VideoService(video_service_config)
        service.genai_client = mock_genai_client
        service.storage_client = mock_storage_client
        return service


@pytest.fixture
def sample_image_bytes():
    """Create sample image bytes."""
    # Simple PNG header bytes
    return b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde'


class TestVideoService:
    """Test suite for video service."""

    @pytest.mark.asyncio
    async def test_generate_text_to_video(self, video_service, mock_genai_client):
        """Test text-to-video generation."""
        # Setup mock operation
        mock_operation = MagicMock()
        mock_operation.name = "operation-123"
        mock_genai_client.models.generate_videos.return_value = mock_operation

        # Create request
        request = VideoGenerationRequest(
            prompt="A beautiful sunset over the ocean",
            aspect_ratio=AspectRatio.LANDSCAPE,
            duration_seconds=8,
            resolution=VideoResolution.RESOLUTION_HD,
        )

        # Generate video
        response = await video_service.generate(request)

        # Verify
        assert response.generation_type == VideoGenerationType.TEXT_TO_VIDEO
        assert response.operation_id == "operation-123"
        assert response.metadata["status"] == "processing"
        assert response.metadata["model"] == "veo-3.0-generate-001"
        
        # Verify generate_videos was called correctly
        mock_genai_client.models.generate_videos.assert_called_once()
        call_args = mock_genai_client.models.generate_videos.call_args
        assert call_args.kwargs["model"] == "veo-3.0-generate-001"
        assert "A beautiful sunset over the ocean" in call_args.kwargs["prompt"]

    @pytest.mark.asyncio
    async def test_generate_image_to_video_with_start_frame(self, video_service, mock_genai_client, sample_image_bytes):
        """Test image-to-video generation with start frame."""
        # Setup mock operation
        mock_operation = MagicMock()
        mock_operation.name = "operation-456"
        mock_genai_client.models.generate_videos.return_value = mock_operation

        # Create request with start frame
        request = VideoGenerationRequest(
            prompt="Zoom out from this image",
            start_frame=base64.b64encode(sample_image_bytes).decode(),
            start_frame_mime_type="image/png",
            aspect_ratio=AspectRatio.LANDSCAPE,
            duration_seconds=8,
        )

        # Generate video
        response = await video_service.generate(request)

        # Verify
        assert response.generation_type == VideoGenerationType.IMAGE_TO_VIDEO
        assert response.operation_id == "operation-456"
        assert response.metadata["has_start_frame"] is True
        assert response.metadata["has_end_frame"] is False

    @pytest.mark.asyncio
    async def test_generate_with_both_frames(self, video_service, mock_genai_client, sample_image_bytes):
        """Test generation with both start and end frames."""
        # Setup mocks
        mock_operation = MagicMock()
        mock_operation.name = "operation-789"
        mock_genai_client.models.generate_videos.return_value = mock_operation
        
        # Mock Gemini response for end frame analysis
        mock_gemini_response = MagicMock()
        mock_gemini_response.candidates = [MagicMock()]
        mock_gemini_response.candidates[0].content.parts = [MagicMock()]
        mock_gemini_response.candidates[0].content.parts[0].text = "A detailed description of the end frame"
        mock_genai_client.models.generate_content.return_value = mock_gemini_response

        # Create request with both frames
        request = VideoGenerationRequest(
            prompt="Smooth transition",
            start_frame=base64.b64encode(sample_image_bytes).decode(),
            end_frame=base64.b64encode(sample_image_bytes).decode(),
            start_frame_mime_type="image/png",
            end_frame_mime_type="image/png",
            aspect_ratio=AspectRatio.PORTRAIT,
        )

        # Generate video
        response = await video_service.generate(request)

        # Verify
        assert response.generation_type == VideoGenerationType.IMAGE_TO_VIDEO
        assert response.metadata["has_start_frame"] is True
        assert response.metadata["has_end_frame"] is True
        
        # Verify Gemini was called for end frame analysis
        mock_genai_client.models.generate_content.assert_called()

    @pytest.mark.asyncio
    async def test_generate_with_brand_guidelines(self, video_service, mock_genai_client):
        """Test video generation with brand guidelines."""
        # Setup mock
        mock_operation = MagicMock()
        mock_operation.name = "operation-brand"
        mock_genai_client.models.generate_videos.return_value = mock_operation

        # Mock get_guideline_criteria
        video_service.get_guideline_criteria = AsyncMock(return_value=[
            {"name": "Color Palette", "description": "Use blue and white colors"},
            {"name": "Logo Placement", "description": "Logo in bottom right"},
        ])

        # Create request with guidelines
        request = VideoGenerationRequest(
            prompt="Corporate presentation",
            guideline_ids=["guideline1", "guideline2"],
            aspect_ratio=AspectRatio.LANDSCAPE,
        )

        # Generate video
        response = await video_service.generate(request)

        # Verify
        assert response.metadata["guideline_ids"] == ["guideline1", "guideline2"]
        # Verify brand alignment prompt was built
        video_service.get_guideline_criteria.assert_called()

    @pytest.mark.asyncio
    async def test_generate_with_negative_prompt(self, video_service, mock_genai_client):
        """Test generation with negative prompt."""
        # Setup mock
        mock_operation = MagicMock()
        mock_operation.name = "operation-neg"
        mock_genai_client.models.generate_videos.return_value = mock_operation

        # Create request with negative prompt
        request = VideoGenerationRequest(
            prompt="Nature scene",
            negative_prompt="people, buildings, vehicles",
            aspect_ratio=AspectRatio.SQUARE,
        )

        # Generate video
        response = await video_service.generate(request)

        # Verify negative prompt was included
        call_args = mock_genai_client.models.generate_videos.call_args
        assert "Avoid: people, buildings, vehicles" in call_args.kwargs["prompt"]

    def test_check_operation_status_processing(self, video_service, mock_genai_client):
        """Test checking operation status while processing."""
        # Setup mock operation
        mock_operation = MagicMock()
        mock_operation.done = False
        mock_operation.name = "operation-123"
        video_service.active_operations["operation-123"] = mock_operation
        
        # Mock operations.get
        mock_genai_client.operations.get.return_value = mock_operation

        # Check status
        status = video_service.check_video_operation_status("operation-123")

        # Verify
        assert status.operation_id == "operation-123"
        assert status.done is False
        assert status.metadata["status"] == "processing"

    def test_check_operation_status_completed(self, video_service, mock_genai_client):
        """Test checking operation status when completed."""
        # Setup mock operation
        mock_operation = MagicMock()
        mock_operation.done = True
        mock_operation.response = True
        mock_operation.error = None
        mock_operation.name = "operation-123"
        
        # Mock result with generated videos
        mock_video = MagicMock()
        mock_video.video.uri = "gs://test-bucket/videos/output.mp4"
        mock_operation.result.generated_videos = [mock_video]
        
        video_service.active_operations["operation-123"] = mock_operation
        mock_genai_client.operations.get.return_value = mock_operation

        # Check status
        status = video_service.check_video_operation_status("operation-123")

        # Verify
        assert status.operation_id == "operation-123"
        assert status.done is True
        assert len(status.video_uris) == 1
        assert "/api/v1/video/stream/" in status.video_uris[0]
        assert status.metadata["status"] == "completed"
        
        # Verify operation was removed from cache
        assert "operation-123" not in video_service.active_operations

    def test_check_operation_status_failed(self, video_service, mock_genai_client):
        """Test checking operation status when failed."""
        # Setup mock operation
        mock_operation = MagicMock()
        mock_operation.done = True
        mock_operation.response = False
        mock_operation.error = "Safety filter triggered"
        mock_operation.name = "operation-123"
        
        video_service.active_operations["operation-123"] = mock_operation
        mock_genai_client.operations.get.return_value = mock_operation

        # Check status
        status = video_service.check_video_operation_status("operation-123")

        # Verify
        assert status.operation_id == "operation-123"
        assert status.done is True
        assert status.error == "Safety filter triggered"
        assert status.metadata["status"] == "failed"
        
        # Verify operation was removed from cache
        assert "operation-123" not in video_service.active_operations

    def test_check_operation_status_none_generated_videos(self, video_service, mock_genai_client):
        """Test checking operation status when generated_videos is None."""
        # Setup mock operation
        mock_operation = MagicMock()
        mock_operation.done = True
        mock_operation.response = True
        mock_operation.error = None
        mock_operation.name = "operation-123"
        mock_operation.result.generated_videos = None  # This was causing the error
        
        video_service.active_operations["operation-123"] = mock_operation
        mock_genai_client.operations.get.return_value = mock_operation

        # Check status - should not raise an error
        status = video_service.check_video_operation_status("operation-123")

        # Verify
        assert status.operation_id == "operation-123"
        assert status.done is True
        assert status.video_uris == []
        assert status.metadata["status"] == "completed"

    def test_check_operation_status_not_in_cache(self, video_service):
        """Test checking operation status for operation not in cache."""
        # Check status for unknown operation
        status = video_service.check_video_operation_status("unknown-operation")

        # Verify
        assert status.operation_id == "unknown-operation"
        assert status.done is False
        assert status.metadata["status"] == "processing"

    @pytest.mark.asyncio
    async def test_edit_video(self, video_service, mock_genai_client, sample_image_bytes):
        """Test video editing."""
        # Setup mock response
        mock_response = MagicMock()
        mock_response.text = "Edit plan: Apply slow motion effect at 50% speed"
        mock_model = MagicMock()
        mock_model.generate_content.return_value = mock_response
        mock_genai_client.models.get.return_value = mock_model

        # Create edit request
        request = VideoEditRequest(
            source_video=base64.b64encode(sample_image_bytes).decode(),
            source_mime_type="video/mp4",
            instruction="Add slow motion effect",
            output_format=VideoFormat.MP4,
        )

        # Edit video
        response = await video_service.edit_video(request)

        # Verify
        assert response.generation_type == VideoGenerationType.VIDEO_TO_VIDEO
        assert response.metadata["instruction"] == "Add slow motion effect"
        assert "Edit plan" in response.metadata["edit_plan_generated"]

    def test_save_to_cloud_storage(self, video_service, mock_storage_client, sample_image_bytes):
        """Test saving video to cloud storage."""
        # Setup mock bucket and blob
        mock_bucket = MagicMock()
        mock_blob = MagicMock()
        mock_bucket.blob.return_value = mock_blob
        mock_storage_client.bucket.return_value = mock_bucket

        # Save video
        video_data = base64.b64encode(sample_image_bytes).decode()
        config = CloudStorageConfig(
            bucket_name="test-bucket",
            folder_path="videos",
            make_public=True,
        )
        
        mock_blob.public_url = "https://storage.googleapis.com/test-bucket/videos/test.mp4"
        
        url = video_service.save_to_cloud_storage(video_data, config, "test.mp4")

        # Verify
        assert url == "https://storage.googleapis.com/test-bucket/videos/test.mp4"
        mock_blob.upload_from_string.assert_called_once()
        mock_blob.make_public.assert_called_once()

    def test_save_batch_to_cloud_storage(self, video_service, mock_storage_client, sample_image_bytes):
        """Test saving batch of videos to cloud storage."""
        from backend.video.models import VideoGenerationResponse
        
        # Setup mock
        mock_bucket = MagicMock()
        mock_blob = MagicMock()
        mock_bucket.blob.return_value = mock_blob
        mock_storage_client.bucket.return_value = mock_bucket
        mock_blob.public_url = "https://storage.googleapis.com/test-bucket/batch_001.mp4"

        # Create response with multiple videos
        video_data = base64.b64encode(sample_image_bytes).decode()
        response = VideoGenerationResponse(
            generation_type=VideoGenerationType.TEXT_TO_VIDEO,
            videos=[video_data, video_data],
            video_formats=["mp4", "mp4"],
        )
        
        config = CloudStorageConfig(
            bucket_name="test-bucket",
            folder_path="batch",
            make_public=True,
        )

        # Save batch
        updated_response = video_service.save_batch_to_cloud_storage(
            response, config, "batch"
        )

        # Verify
        assert len(updated_response.gcs_uris) == 2
        assert mock_blob.upload_from_string.call_count == 2

    def test_get_safety_settings_enabled(self, video_service):
        """Test getting safety settings when enabled."""
        video_service.safety_config.enable_safety_filters = True
        
        settings = video_service._get_safety_settings()
        
        # Verify
        assert len(settings) == 4
        for setting in settings:
            assert setting.threshold == "BLOCK_ONLY_HIGH"

    def test_get_safety_settings_disabled(self, video_service):
        """Test getting safety settings when disabled."""
        video_service.safety_config.enable_safety_filters = False
        
        settings = video_service._get_safety_settings()
        
        # Verify
        assert len(settings) == 4
        for setting in settings:
            assert setting.threshold == "OFF"

    def test_determine_generation_type_text_only(self, video_service):
        """Test determining generation type for text-only request."""
        request = VideoGenerationRequest(prompt="Test prompt")
        
        gen_type = video_service._determine_generation_type(request)
        
        assert gen_type == VideoGenerationType.TEXT_TO_VIDEO

    def test_determine_generation_type_with_frames(self, video_service):
        """Test determining generation type with frame images."""
        request = VideoGenerationRequest(
            prompt="Test prompt",
            start_frame="base64data",
        )
        
        gen_type = video_service._determine_generation_type(request)
        
        assert gen_type == VideoGenerationType.IMAGE_TO_VIDEO