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

"""Shared fixtures and configuration for video module tests."""

import base64
import os
from unittest.mock import MagicMock, patch

import pytest

# Set test environment variables
os.environ["GOOGLE_CLOUD_PROJECT"] = "test-project"
os.environ["GOOGLE_API_KEY"] = "test-api-key"
os.environ["GCS_BUCKET_NAME"] = "test-bucket"


@pytest.fixture(autouse=True)
def mock_settings():
  """Mock application settings."""
  with patch("backend.video.service.settings") as mock_settings:
    mock_settings.PROJECT_ID = "test-project"
    mock_settings.GCS_BUCKET_NAME = "test-bucket"
    yield mock_settings


@pytest.fixture
def sample_png_image():
  """Create a sample PNG image bytes."""
  # Minimal valid PNG file (1x1 pixel, transparent)
  png_data = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x00\x01\x01\x00\x05\x00\x00\x00\x00IEND\xaeB`\x82"
  )
  return png_data


@pytest.fixture
def sample_png_base64(sample_png_image):
  """Create a base64 encoded PNG image."""
  return base64.b64encode(sample_png_image).decode("utf-8")


@pytest.fixture
def sample_video_bytes():
  """Create sample video bytes (fake MP4 header)."""
  # Simplified MP4 file signature
  mp4_header = b"\x00\x00\x00\x20ftypmp42\x00\x00\x00\x00mp42mp41"
  return mp4_header + b"\x00" * 100  # Add some padding


@pytest.fixture
def sample_video_base64(sample_video_bytes):
  """Create a base64 encoded video."""
  return base64.b64encode(sample_video_bytes).decode("utf-8")


@pytest.fixture
def mock_genai_operation():
  """Create a mock Genai operation."""
  operation = MagicMock()
  operation.name = "projects/test-project/operations/test-operation-123"
  operation.done = False
  operation.response = None
  operation.error = None
  return operation


@pytest.fixture
def mock_completed_operation():
  """Create a mock completed operation with video result."""
  operation = MagicMock()
  operation.name = "projects/test-project/operations/test-operation-completed"
  operation.done = True
  operation.response = True
  operation.error = None

  # Mock the result structure
  mock_video = MagicMock()
  mock_video.video.uri = "gs://test-bucket/videos/output.mp4"
  operation.result.generated_videos = [mock_video]

  return operation


@pytest.fixture
def mock_failed_operation():
  """Create a mock failed operation."""
  operation = MagicMock()
  operation.name = "projects/test-project/operations/test-operation-failed"
  operation.done = True
  operation.response = False
  operation.error = "Safety filters blocked the content"
  return operation


@pytest.fixture
def video_generation_request_data():
  """Sample video generation request data."""
  return {
    "prompt": "A beautiful sunset over the ocean with waves",
    "aspect_ratio": "landscape",
    "duration_seconds": 8,
    "resolution": "hd",
    "negative_prompt": "people, buildings, text",
  }


@pytest.fixture
def image_to_video_request_data(sample_png_base64):
  """Sample image-to-video generation request data."""
  return {
    "prompt": "Zoom out from this image showing the surroundings",
    "start_frame": sample_png_base64,
    "start_frame_mime_type": "image/png",
    "aspect_ratio": "landscape",
    "duration_seconds": 8,
  }


@pytest.fixture
def video_edit_request_data(sample_video_base64):
  """Sample video edit request data."""
  return {
    "source_video": sample_video_base64,
    "source_mime_type": "video/mp4",
    "instruction": "Add slow motion effect to the entire video",
    "output_format": "mp4",
  }


@pytest.fixture
def brand_guideline_criteria():
  """Sample brand guideline criteria."""
  return [
    {
      "name": "Color Palette",
      "description": "Use primarily blue and white colors with minimal accent colors",
    },
    {
      "name": "Logo Placement",
      "description": "Company logo should appear in the bottom right corner",
    },
    {
      "name": "Typography",
      "description": "Use clean, modern sans-serif fonts only",
    },
    {
      "name": "Tone",
      "description": "Maintain professional and innovative visual style",
    },
  ]


@pytest.fixture
def mock_gemini_response():
  """Create a mock Gemini API response."""
  response = MagicMock()
  response.candidates = [MagicMock()]
  response.candidates[0].content.parts = [MagicMock()]
  response.candidates[0].content.parts[0].text = (
    "This image shows a modern office space with glass walls, "
    "contemporary furniture, and natural lighting. The color scheme "
    "is predominantly blue and white, creating a professional atmosphere."
  )
  response.text = response.candidates[0].content.parts[0].text
  return response
