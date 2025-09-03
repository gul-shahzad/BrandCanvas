"""Unit tests for video models and configuration."""

import base64
import pytest
from pydantic import ValidationError

from backend.video.models import (
    AspectRatio,
    CloudStorageConfig,
    VideoEditRequest,
    VideoFormat,
    VideoGenerationRequest,
    VideoGenerationResponse,
    VideoGenerationType,
    VideoOperationStatus,
    VideoResolution,
)
from backend.video.config import (
    ModelConfig,
    SafetyConfig,
    StorageConfig,
    VideoServiceConfig,
)


class TestVideoModels:
    """Test suite for video models."""

    def test_video_generation_request_minimal(self):
        """Test creating minimal video generation request."""
        request = VideoGenerationRequest(
            prompt="A beautiful sunset"
        )
        
        assert request.prompt == "A beautiful sunset"
        assert request.aspect_ratio == AspectRatio.LANDSCAPE
        assert request.duration_seconds == 10  # Default is 10, not 8
        assert request.resolution == VideoResolution.RESOLUTION_HD  # Default is HD, not SD
        assert request.start_frame is None
        assert request.end_frame is None
        assert request.negative_prompt is None
        assert request.guideline_ids is None

    def test_video_generation_request_full(self):
        """Test creating full video generation request."""
        request = VideoGenerationRequest(
            prompt="Corporate office scene",
            aspect_ratio=AspectRatio.PORTRAIT,
            duration_seconds=5,
            resolution=VideoResolution.RESOLUTION_HD,
            start_frame="base64imagedata",
            start_frame_mime_type="image/jpeg",
            end_frame="base64imagedata2",
            end_frame_mime_type="image/png",
            negative_prompt="people, cars",
            guideline_ids=["guideline1", "guideline2"],
        )
        
        assert request.prompt == "Corporate office scene"
        assert request.aspect_ratio == AspectRatio.PORTRAIT
        assert request.duration_seconds == 5
        assert request.resolution == VideoResolution.RESOLUTION_HD
        assert request.start_frame == "base64imagedata"
        assert request.end_frame == "base64imagedata2"
        assert request.negative_prompt == "people, cars"
        assert len(request.guideline_ids) == 2

    def test_video_generation_request_invalid_duration(self):
        """Test video generation request with invalid duration."""
        with pytest.raises(ValidationError) as exc_info:
            VideoGenerationRequest(
                prompt="Test video",
                duration_seconds=100  # Too long
            )
        
        errors = exc_info.value.errors()
        assert any("duration_seconds" in str(error) for error in errors)

    def test_video_generation_request_invalid_aspect_ratio(self):
        """Test video generation request with invalid aspect ratio."""
        with pytest.raises(ValidationError):
            VideoGenerationRequest(
                prompt="Test video",
                aspect_ratio="invalid"  # Invalid enum value
            )

    def test_video_edit_request(self):
        """Test creating video edit request."""
        request = VideoEditRequest(
            source_video="base64videodata",
            source_mime_type="video/mp4",
            instruction="Add slow motion effect",
            output_format=VideoFormat.MP4,
            guideline_ids=["guideline1"],
        )
        
        assert request.source_video == "base64videodata"
        assert request.instruction == "Add slow motion effect"
        assert request.output_format == VideoFormat.MP4
        assert len(request.guideline_ids) == 1

    def test_video_edit_request_defaults(self):
        """Test video edit request default values."""
        request = VideoEditRequest(
            source_video="base64videodata",
            instruction="Edit this video",
        )
        
        assert request.source_mime_type == "video/mp4"
        assert request.output_format == VideoFormat.MP4
        assert request.guideline_ids is None

    def test_video_generation_response(self):
        """Test creating video generation response."""
        response = VideoGenerationResponse(
            generation_type=VideoGenerationType.TEXT_TO_VIDEO,
            videos=["base64video1", "base64video2"],
            video_formats=["mp4", "mp4"],
            operation_id="operation-123",
            metadata={"status": "completed"},
        )
        
        assert response.generation_type == VideoGenerationType.TEXT_TO_VIDEO
        assert len(response.videos) == 2
        assert response.operation_id == "operation-123"
        assert response.metadata["status"] == "completed"
        assert response.gcs_uris is None

    def test_video_operation_status_processing(self):
        """Test video operation status for processing state."""
        status = VideoOperationStatus(
            operation_id="operation-123",
            done=False,
            metadata={"status": "processing"},
        )
        
        assert status.operation_id == "operation-123"
        assert status.done is False
        assert status.error is None
        assert status.video_uris is None
        assert status.metadata["status"] == "processing"

    def test_video_operation_status_completed(self):
        """Test video operation status for completed state."""
        status = VideoOperationStatus(
            operation_id="operation-123",
            done=True,
            video_uris=["https://example.com/video.mp4"],
            metadata={"status": "completed"},
        )
        
        assert status.operation_id == "operation-123"
        assert status.done is True
        assert status.error is None
        assert len(status.video_uris) == 1
        assert status.metadata["status"] == "completed"

    def test_video_operation_status_failed(self):
        """Test video operation status for failed state."""
        status = VideoOperationStatus(
            operation_id="operation-123",
            done=True,
            error="Generation failed",
            metadata={"status": "failed"},
        )
        
        assert status.operation_id == "operation-123"
        assert status.done is True
        assert status.error == "Generation failed"
        assert status.video_uris is None
        assert status.metadata["status"] == "failed"

    def test_cloud_storage_config(self):
        """Test cloud storage configuration."""
        config = CloudStorageConfig(
            bucket_name="my-bucket",
            folder_path="videos/generated",
            make_public=True,
        )
        
        assert config.bucket_name == "my-bucket"
        assert config.folder_path == "videos/generated"
        assert config.make_public is True

    def test_cloud_storage_config_defaults(self):
        """Test cloud storage configuration defaults."""
        config = CloudStorageConfig(
            bucket_name="my-bucket",
        )
        
        assert config.bucket_name == "my-bucket"
        assert config.folder_path == "generated-videos"  # Has default value
        assert config.make_public is False

    def test_aspect_ratio_enum(self):
        """Test aspect ratio enum values."""
        assert AspectRatio.LANDSCAPE.value == "16:9"
        assert AspectRatio.PORTRAIT.value == "9:16"
        assert AspectRatio.SQUARE.value == "1:1"

    def test_video_resolution_enum(self):
        """Test video resolution enum values."""
        assert VideoResolution.RESOLUTION_SD.value == "960x540"
        assert VideoResolution.RESOLUTION_HD.value == "1920x1080"

    def test_video_format_enum(self):
        """Test video format enum values."""
        assert VideoFormat.MP4.value == "video/mp4"
        assert VideoFormat.WEBM.value == "video/webm"

    def test_video_generation_type_enum(self):
        """Test video generation type enum values."""
        assert VideoGenerationType.TEXT_TO_VIDEO.value == "text_to_video"
        assert VideoGenerationType.IMAGE_TO_VIDEO.value == "image_to_video"
        assert VideoGenerationType.VIDEO_TO_VIDEO.value == "video_to_video"


class TestVideoConfig:
    """Test suite for video configuration classes."""

    def test_model_config(self):
        """Test model configuration."""
        config = ModelConfig(
            veo_model="veo-3.0-generate-001",
            gemini_model="gemini-2.5-pro",
            gemini_temperature=0.8,
            gemini_top_p=0.9,
            gemini_max_output_tokens=4096,
        )
        
        assert config.veo_model == "veo-3.0-generate-001"
        assert config.gemini_model == "gemini-2.5-pro"
        assert config.gemini_temperature == 0.8
        assert config.gemini_top_p == 0.9
        assert config.gemini_max_output_tokens == 4096

    def test_model_config_defaults(self):
        """Test model configuration defaults."""
        config = ModelConfig()
        
        assert config.veo_model == "veo-3.0-generate-001"
        assert config.gemini_model == "gemini-2.5-pro"
        assert config.gemini_temperature == 0.0  # Default is 0.0
        assert config.gemini_top_p == 0.95
        assert config.gemini_max_output_tokens == 8192  # Default is 8192

    def test_safety_config(self):
        """Test safety configuration."""
        config = SafetyConfig(
            enable_safety_filters=False,
        )
        
        assert config.enable_safety_filters is False
        # SafetyConfig doesn't have block_threshold, it has safety_threshold_enabled/disabled
        assert config.safety_threshold_disabled == "OFF"

    def test_safety_config_defaults(self):
        """Test safety configuration defaults."""
        config = SafetyConfig()
        
        assert config.enable_safety_filters is True
        assert config.safety_threshold_enabled == "BLOCK_ONLY_HIGH"
        assert config.safety_threshold_disabled == "OFF"

    def test_storage_config(self):
        """Test storage configuration."""
        config = StorageConfig(
            default_bucket_name="video-storage",
            default_folder_path="generated/videos",
        )
        
        assert config.default_bucket_name == "video-storage"
        assert config.default_folder_path == "generated/videos"

    def test_storage_config_defaults(self):
        """Test storage configuration defaults."""
        config = StorageConfig()
        
        assert config.default_bucket_name == "brand-aligner-generated-videos"
        assert config.default_folder_path == "generated-videos"

    def test_video_service_config(self):
        """Test video service configuration."""
        model_config = ModelConfig(gemini_model="gemini-2.5-pro")
        safety_config = SafetyConfig(enable_safety_filters=False)
        storage_config = StorageConfig(default_bucket_name="custom-bucket")
        
        config = VideoServiceConfig(
            model_config=model_config,
            safety_config=safety_config,
            storage_config=storage_config,
        )
        
        assert config.model_config.gemini_model == "gemini-2.5-pro"
        assert config.safety_config.enable_safety_filters is False
        assert config.storage_config.default_bucket_name == "custom-bucket"

    def test_video_service_config_defaults(self):
        """Test video service configuration with defaults."""
        config = VideoServiceConfig()
        
        assert config.model_config.veo_model == "veo-3.0-generate-001"
        assert config.safety_config.enable_safety_filters is True
        assert config.storage_config.default_bucket_name == "brand-aligner-generated-videos"