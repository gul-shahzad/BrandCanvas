"""Integration tests for the video module that test actual functionality."""

import base64
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.video.config import VideoServiceConfig, ModelConfig, SafetyConfig, StorageConfig
from backend.video.models import (
    VideoGenerationRequest,
    VideoEditRequest,
    VideoGenerationType,
    AspectRatio,
    VideoResolution,
    VideoFormat,
)
from backend.video.service import VideoService


@pytest.fixture
def mock_genai_client():
    """Create a mock genai client."""
    with patch("backend.video.service.genai.Client") as mock_client:
        mock_instance = MagicMock()
        
        # Mock the models.generate_videos method
        mock_operation = MagicMock()
        mock_operation.name = "test-operation-123"
        mock_instance.models.generate_videos.return_value = mock_operation
        
        # Mock the operations.get method
        mock_instance.operations.get.return_value = mock_operation
        
        # Mock generate_content for Gemini
        mock_response = MagicMock()
        mock_response.candidates = [MagicMock()]
        mock_response.candidates[0].content.parts = [MagicMock()]
        mock_response.candidates[0].content.parts[0].text = "Analyzed image content"
        mock_response.text = "Edit plan generated"
        mock_instance.models.generate_content.return_value = mock_response
        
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
def video_service(mock_genai_client, mock_storage_client):
    """Create a video service with mocked dependencies."""
    with patch.dict("os.environ", {
        "GOOGLE_CLOUD_PROJECT": "test-project",
        "GOOGLE_API_KEY": "test-api-key",
    }):
        with patch("backend.video.service.settings") as mock_settings:
            mock_settings.PROJECT_ID = "test-project"
            mock_settings.GCS_BUCKET_NAME = "test-bucket"
            
            config = VideoServiceConfig()
            service = VideoService(config)
            service.genai_client = mock_genai_client
            service.storage_client = mock_storage_client
            return service


class TestVideoServiceIntegration:
    """Integration tests for the video service."""

    @pytest.mark.asyncio
    async def test_text_to_video_generation_flow(self, video_service):
        """Test complete text-to-video generation flow."""
        request = VideoGenerationRequest(
            prompt="A beautiful sunset over mountains",
            aspect_ratio=AspectRatio.LANDSCAPE,
            duration_seconds=8,
            resolution=VideoResolution.RESOLUTION_HD,
        )
        
        # Generate video
        response = await video_service.generate(request)
        
        # Verify response
        assert response.generation_type == VideoGenerationType.TEXT_TO_VIDEO
        assert response.operation_id == "test-operation-123"
        assert response.metadata["status"] == "processing"
        assert "test-operation-123" in video_service.active_operations

    @pytest.mark.asyncio
    async def test_image_to_video_generation_flow(self, video_service):
        """Test complete image-to-video generation flow."""
        # Create sample image data
        image_data = b"fake_image_data"
        image_base64 = base64.b64encode(image_data).decode()
        
        request = VideoGenerationRequest(
            prompt="Zoom out from this image",
            start_frame=image_base64,
            start_frame_mime_type="image/png",
            aspect_ratio=AspectRatio.PORTRAIT,
            duration_seconds=8,
        )
        
        # Generate video
        response = await video_service.generate(request)
        
        # Verify response
        assert response.generation_type == VideoGenerationType.IMAGE_TO_VIDEO
        assert response.operation_id == "test-operation-123"
        assert response.metadata["has_start_frame"] is True
        assert response.metadata["has_end_frame"] is False

    @pytest.mark.asyncio
    async def test_video_with_brand_guidelines(self, video_service):
        """Test video generation with brand guidelines."""
        # Mock guideline criteria
        video_service.get_guideline_criteria = AsyncMock(return_value=[
            {"name": "Color", "description": "Use blue tones"},
            {"name": "Style", "description": "Modern and clean"},
        ])
        
        request = VideoGenerationRequest(
            prompt="Corporate presentation",
            guideline_ids=["guideline1"],
            aspect_ratio=AspectRatio.LANDSCAPE,
        )
        
        # Generate video
        response = await video_service.generate(request)
        
        # Verify brand guidelines were applied
        assert response.metadata["guideline_ids"] == ["guideline1"]
        video_service.get_guideline_criteria.assert_called_once()

    def test_check_operation_complete_flow(self, video_service, mock_genai_client):
        """Test checking operation status through complete flow."""
        # Setup initial operation
        operation_id = "test-operation-123"
        mock_operation = MagicMock()
        mock_operation.name = operation_id
        mock_operation.done = False
        video_service.active_operations[operation_id] = mock_operation
        
        # Mock operations.get to return the same operation
        mock_genai_client.operations.get.return_value = mock_operation
        
        # Check status - still processing
        status1 = video_service.check_video_operation_status(operation_id)
        assert status1.done is False
        assert status1.metadata["status"] == "processing"
        
        # Update operation to completed
        mock_operation.done = True
        mock_operation.response = True
        mock_operation.error = None
        mock_video = MagicMock()
        mock_video.video.uri = "gs://test-bucket/video.mp4"
        mock_operation.result.generated_videos = [mock_video]
        
        # Check status - completed
        status2 = video_service.check_video_operation_status(operation_id)
        assert status2.done is True
        assert len(status2.video_uris) == 1
        assert "/api/v1/video/stream/" in status2.video_uris[0]
        assert operation_id not in video_service.active_operations

    def test_operation_with_none_generated_videos(self, video_service, mock_genai_client):
        """Test handling operation with None generated_videos (the bug we fixed)."""
        operation_id = "test-operation-none"
        mock_operation = MagicMock()
        mock_operation.name = operation_id
        mock_operation.done = True
        mock_operation.response = True
        mock_operation.error = None
        mock_operation.result.generated_videos = None  # This was causing the error
        
        video_service.active_operations[operation_id] = mock_operation
        
        # Should not raise an error
        status = video_service.check_video_operation_status(operation_id)
        assert status.done is True
        assert status.video_uris == []
        assert status.metadata["status"] == "completed"

    @pytest.mark.asyncio
    async def test_video_editing_flow(self, video_service, mock_genai_client):
        """Test video editing flow."""
        video_data = b"fake_video_data"
        video_base64 = base64.b64encode(video_data).decode()
        
        # Setup proper mock for generate_content - it's called directly on the model
        mock_model = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "Edit plan: Apply slow motion at 50% speed"
        # The model's generate_content is called directly
        mock_model.generate_content.return_value = mock_response
        mock_genai_client.models.get.return_value = mock_model
        
        # Set gemini_client to None so it uses genai_client
        video_service.gemini_client = None
        
        request = VideoEditRequest(
            source_video=video_base64,
            source_mime_type="video/mp4",
            instruction="Add slow motion",
            output_format=VideoFormat.MP4,
        )
        
        # Edit video
        response = await video_service.edit_video(request)
        
        # Verify response
        assert response.generation_type == VideoGenerationType.VIDEO_TO_VIDEO
        assert response.metadata["instruction"] == "Add slow motion"
        assert "edit_plan_generated" in response.metadata
        # Since we're mocking, we expect the mock's response text
        assert "Edit plan: Apply slow motion" in response.metadata["edit_plan_generated"]

    def test_save_to_cloud_storage_flow(self, video_service, mock_storage_client):
        """Test saving video to cloud storage."""
        from backend.video.models import CloudStorageConfig
        
        # Setup mock bucket and blob
        mock_bucket = MagicMock()
        mock_blob = MagicMock()
        mock_blob.public_url = "https://storage.googleapis.com/test-bucket/video.mp4"
        mock_bucket.blob.return_value = mock_blob
        mock_storage_client.bucket.return_value = mock_bucket
        
        video_data = base64.b64encode(b"video_content").decode()
        config = CloudStorageConfig(
            bucket_name="test-bucket",
            folder_path="videos",
            make_public=True,
        )
        
        # Save video
        url = video_service.save_to_cloud_storage(video_data, config, "test.mp4")
        
        # Verify
        assert url == "https://storage.googleapis.com/test-bucket/video.mp4"
        mock_blob.upload_from_string.assert_called_once()
        mock_blob.make_public.assert_called_once()

    @pytest.mark.asyncio
    async def test_end_to_end_with_both_frames(self, video_service, mock_genai_client):
        """Test complete flow with both start and end frames."""
        image_data = b"fake_image"
        image_base64 = base64.b64encode(image_data).decode()
        
        request = VideoGenerationRequest(
            prompt="Transition between frames",
            start_frame=image_base64,
            end_frame=image_base64,
            aspect_ratio=AspectRatio.LANDSCAPE,
            duration_seconds=8,
        )
        
        # Generate video
        response = await video_service.generate(request)
        
        # Verify both frames were processed
        assert response.generation_type == VideoGenerationType.IMAGE_TO_VIDEO
        assert response.metadata["has_start_frame"] is True
        assert response.metadata["has_end_frame"] is True
        
        # Verify Gemini was called for end frame analysis
        mock_genai_client.models.generate_content.assert_called()

    def test_safety_settings_configuration(self, video_service):
        """Test safety settings configuration."""
        # Enable safety filters
        video_service.safety_config.enable_safety_filters = True
        settings_enabled = video_service._get_safety_settings()
        assert len(settings_enabled) == 4
        for setting in settings_enabled:
            assert setting.threshold == "BLOCK_ONLY_HIGH"
        
        # Disable safety filters
        video_service.safety_config.enable_safety_filters = False
        settings_disabled = video_service._get_safety_settings()
        assert len(settings_disabled) == 4
        for setting in settings_disabled:
            assert setting.threshold == "OFF"