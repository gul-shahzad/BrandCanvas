#!/usr/bin/env python3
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

"""Test to verify the audio flag is properly passed to Veo API."""

import asyncio
from unittest.mock import MagicMock, patch

from backend.video.config import (
  ModelConfig,
  SafetyConfig,
  StorageConfig,
  VideoServiceConfig,
)
from backend.video.models import (
  AspectRatio,
  VideoFormat,
  VideoGenerationRequest,
  VideoResolution,
)
from backend.video.service import VideoService


async def test_audio_flag_in_config():
  """Test that generate_audio is properly set in GenerateVideosConfig."""

  # Create a video service
  config = VideoServiceConfig(
    model_config=ModelConfig(),
    safety_config=SafetyConfig(),
    storage_config=StorageConfig(),
  )
  service = VideoService(config)

  # Mock the genai client
  with patch.object(service, "genai_client") as mock_client:
    mock_operation = MagicMock()
    mock_operation.name = "test-operation-123"
    mock_operation.done = False
    mock_operation.result = None

    mock_client.models.generate_videos.return_value = mock_operation

    # Test 1: Audio DISABLED (False)
    print("\n🧪 Test 1: Audio DISABLED")
    request_no_audio = VideoGenerationRequest(
      prompt="Test video without audio",
      aspect_ratio=AspectRatio.LANDSCAPE,
      resolution=VideoResolution.RESOLUTION_HD,
      duration_seconds=5,
      include_audio=False,  # Audio disabled
      output_format=VideoFormat.MP4,
    )

    response = await service.generate(request_no_audio)

    # Check the call to generate_videos
    call_args = mock_client.models.generate_videos.call_args
    config_arg = call_args.kwargs["config"]

    # Verify generate_audio is False
    assert hasattr(config_arg, "generate_audio"), "Config should have generate_audio attribute"
    assert config_arg.generate_audio == False, f"generate_audio should be False, got {config_arg.generate_audio}"
    print("✅ Audio correctly set to False in config")

    # Test 2: Audio ENABLED (True)
    print("\n🧪 Test 2: Audio ENABLED")
    mock_client.reset_mock()  # Reset the mock for the next test

    request_with_audio = VideoGenerationRequest(
      prompt="Test video with audio",
      aspect_ratio=AspectRatio.LANDSCAPE,
      resolution=VideoResolution.RESOLUTION_HD,
      duration_seconds=5,
      include_audio=True,  # Audio enabled
      output_format=VideoFormat.MP4,
    )

    response = await service.generate(request_with_audio)

    # Check the call to generate_videos
    call_args = mock_client.models.generate_videos.call_args
    config_arg = call_args.kwargs["config"]

    # Verify generate_audio is True
    assert hasattr(config_arg, "generate_audio"), "Config should have generate_audio attribute"
    assert config_arg.generate_audio == True, f"generate_audio should be True, got {config_arg.generate_audio}"
    print("✅ Audio correctly set to True in config")

    # Test 3: Default value (should be True per model definition)
    print("\n🧪 Test 3: Default audio value")
    from backend.video.models import VideoGenerationRequest as VGR

    default_request = VGR(prompt="Test")
    assert default_request.include_audio == True, "Default include_audio should be True"
    print("✅ Default audio value is True")

    print("\n✨ All audio flag tests passed!")
    print("\n📝 Summary:")
    print("  • Audio flag is correctly passed to GenerateVideosConfig")
    print("  • generate_audio=False when toggle is OFF")
    print("  • generate_audio=True when toggle is ON")
    print("  • Default is True (audio enabled by default)")


if __name__ == "__main__":
  import os
  import sys

  sys.path.insert(0, "/Users/tanvisinghal/Documents/brand-aligner-2")
  os.environ["GOOGLE_CLOUD_PROJECT"] = "test-project"
  os.environ["GOOGLE_CLOUD_LOCATION"] = "global"

  asyncio.run(test_audio_flag_in_config())
