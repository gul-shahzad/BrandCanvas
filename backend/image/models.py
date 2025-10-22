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

from enum import Enum

from pydantic import BaseModel, Field


class AspectRatio(str, Enum):
  """Aspect ratio options for Imagen text-to-image generation."""

  SQUARE = "1:1"
  PORTRAIT = "9:16"
  LANDSCAPE = "16:9"
  THREE_FOUR = "3:4"
  FOUR_THREE = "4:3"


class SafetyFilterLevel(str, Enum):
  BLOCK_NONE = "block_none"
  BLOCK_FEW = "block_few"
  BLOCK_SOME = "block_some"
  BLOCK_MOST = "block_most"


class PersonGeneration(str, Enum):
  DONT_ALLOW = "dont_allow"
  ALLOW_ADULT = "allow_adult"
  ALLOW_ALL = "allow_all"


class ImageResolution(str, Enum):
  """Output resolution options for Imagen text-to-image generation."""

  RESOLUTION_1K = "1024x1024"  # 1K resolution
  RESOLUTION_2K = "2048x2048"  # 2K resolution


class ImageFormat(str, Enum):
  JPEG = "image/jpeg"
  PNG = "image/png"
  WEBP = "image/webp"


class CloudStorageConfig(BaseModel):
  bucket_name: str = Field(..., description="GCS bucket name")
  folder_path: str | None = Field("generated-images", description="Folder path within the bucket")
  make_public: bool = Field(False, description="Make the uploaded image public")


class ImageServiceConfig(BaseModel):
  project_id: str = Field(..., description="Google Cloud project ID")
  location: str = Field("us-central1", description="Vertex AI location")
  imagen_model: str = Field("imagen-4.0-generate-001", description="Imagen model version")
  gemini_model: str = Field("gemini-2.5-flash-image-preview", description="Gemini model version")
  default_temperature: float = Field(0.0, ge=0.0, le=1.0)
  default_top_p: float = Field(0.95, ge=0.0, le=1.0)
  max_output_tokens: int = Field(8192, gt=0)
  enable_safety_filters: bool = Field(True, description="Enable safety filters")
