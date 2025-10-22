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

"""Configuration settings for the Video Service."""

from dataclasses import dataclass, field


@dataclass
class ModelConfig:
  """Model configuration settings."""

  # Veo model settings
  veo_model: str = "veo-3.0-generate-001"
  veo_safety_filter_level: str = "block_few"
  veo_add_watermark: bool = True

  # Gemini model settings (for potential video analysis/editing)
  gemini_model: str = "gemini-2.5-pro"
  gemini_temperature: float = 0.0
  gemini_top_p: float = 0.95
  gemini_max_output_tokens: int = 8192


@dataclass
class SafetyConfig:
  """Safety settings configuration."""

  enable_safety_filters: bool = True

  # Safety categories
  safety_categories: list[str] = field(
    default_factory=lambda: [
      "HARM_CATEGORY_HATE_SPEECH",
      "HARM_CATEGORY_DANGEROUS_CONTENT",
      "HARM_CATEGORY_SEXUALLY_EXPLICIT",
      "HARM_CATEGORY_HARASSMENT",
    ]
  )

  # Thresholds when safety filters are enabled
  safety_threshold_enabled: str = "BLOCK_ONLY_HIGH"

  # Threshold when safety filters are disabled
  safety_threshold_disabled: str = "OFF"


@dataclass
class StorageConfig:
  """Cloud Storage configuration."""

  default_bucket_name: str = "brand-aligner-generated-videos"
  default_folder_path: str = "generated-videos"
  default_video_format: str = "MP4"
  make_public_by_default: bool = False


@dataclass
class VideoServiceConfig:
  """Main configuration for the Video Service."""

  # Sub-configurations
  model_config: ModelConfig = field(default_factory=ModelConfig)
  safety_config: SafetyConfig = field(default_factory=SafetyConfig)
  storage_config: StorageConfig = field(default_factory=StorageConfig)


# Default configuration instance
DEFAULT_CONFIG = VideoServiceConfig()
