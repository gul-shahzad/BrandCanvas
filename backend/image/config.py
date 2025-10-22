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

"""Configuration settings for the Image Service."""

from dataclasses import dataclass, field


@dataclass
class ModelConfig:
  """Model configuration settings."""

  # Imagen model settings
  imagen_model: str = "imagen-4.0-fast-generate-001"  # "imagen-4.0-generate-001"
  # Note: All user-configurable parameters are now in ImageGenerationRequest

  # Gemini model settings (no customizable resolution/aspect ratio)
  gemini_model: str = "gemini-2.5-flash-image-preview"
  gemini_temperature: float = 0.3
  gemini_top_p: float = 0.9
  gemini_max_output_tokens: int = 8192
  gemini_response_modalities: list[str] = field(default_factory=lambda: ["TEXT", "IMAGE"])


@dataclass
class SafetyConfig:
  """Safety settings configuration."""

  enable_safety_filters: bool = False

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

  default_bucket_name: str = "brand-aligner-generated-images"
  default_folder_path: str = "generated-images"
  default_image_format: str = "PNG"
  make_public_by_default: bool = False


@dataclass
class ImageServiceConfig:
  """Main configuration for the Image Service."""

  # Sub-configurations
  model_config: ModelConfig = field(default_factory=ModelConfig)
  safety_config: SafetyConfig = field(default_factory=SafetyConfig)
  storage_config: StorageConfig = field(default_factory=StorageConfig)


# Default configuration instance
DEFAULT_CONFIG = ImageServiceConfig()
