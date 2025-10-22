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

"""Utility functions for video processing and handling."""

import mimetypes
from pathlib import Path

from google.genai import types


def make_part_from_file(file_path: str | Path, mime_type: str | None = None) -> types.Part:
  """
  Create a Part object from a local video file.
  """
  file_path = Path(file_path)

  if not file_path.exists():
    raise FileNotFoundError(f"Video file not found: {file_path}")

  if not file_path.is_file():
    raise ValueError(f"Path is not a file: {file_path}")

  if mime_type is None:
    mime_type, _ = mimetypes.guess_type(str(file_path))
    if mime_type is None:
      extension_to_mime = {
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".mov": "video/quicktime",
        ".avi": "video/x-msvideo",
      }
      file_extension = file_path.suffix.lower()
      mime_type = extension_to_mime.get(file_extension)

      if mime_type is None:
        raise ValueError(f"Could not determine MIME type for file: {file_path}. Please provide mime_type explicitly.")

  with open(file_path, "rb") as f:
    video_bytes = f.read()

  return types.Part.from_bytes(data=video_bytes, mime_type=mime_type)


def make_part_from_gcs_uri(gcs_uri: str, mime_type: str | None = None) -> types.Part:
  """
  Create a Part object from a Google Cloud Storage URI for a video.
  """
  if not gcs_uri.startswith("gs://"):
    raise ValueError(f"Invalid GCS URI format: {gcs_uri}. GCS URIs must start with 'gs://'")

  if mime_type is None:
    file_path = Path(gcs_uri)
    mime_type, _ = mimetypes.guess_type(str(file_path))

    if mime_type is None:
      extension_to_mime = {
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".mov": "video/quicktime",
        ".avi": "video/x-msvideo",
      }
      file_extension = file_path.suffix.lower()
      mime_type = extension_to_mime.get(file_extension)

      if mime_type is None:
        raise ValueError(f"Could not determine MIME type for GCS URI: {gcs_uri}. Please provide mime_type explicitly.")

  return types.Part.from_uri(file_uri=gcs_uri, mime_type=mime_type)


def validate_video_mime_type(mime_type: str) -> bool:
  """
  Validate if a MIME type is a supported video format.
  """
  supported_video_types = {
    "video/mp4",
    "video/webm",
    "video/quicktime",
    "video/x-msvideo",
    "video/mpeg",
  }
  return mime_type.lower() in supported_video_types


def get_video_format_from_mime_type(mime_type: str) -> str:
  """
  Get a standardized video format string from a MIME type.
  """
  mime_to_format = {
    "video/mp4": "MP4",
    "video/webm": "WEBM",
    "video/quicktime": "MOV",
    "video/x-msvideo": "AVI",
    "video/mpeg": "MPEG",
  }

  format_string = mime_to_format.get(mime_type.lower())
  if format_string is None:
    raise ValueError(f"Unrecognized video MIME type: {mime_type}")

  return format_string
