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

"""Natural language prompts for the Video Service."""

# Context prompts for video generation
START_FRAME_CONTEXT = "This is the start frame for the video."
END_FRAME_CONTEXT = "This is the end frame for the video."


class VideoGenerationPrompts:
  """Prompts for video generation operations."""

  TEXT_TO_VIDEO_PREFIX = "Generate a video: "
  NEGATIVE_PROMPT_PREFIX = "Avoid the following in the video: "


class BrandAlignmentPrompts:
  """Prompts specific to brand alignment operations for video."""

  BRAND_ASSESSMENT = """Analyze this video for brand guideline compliance.
Check for:
- Color palette and grading adherence
- Logo usage, placement, and animation
- Typography and motion graphics consistency
- Visual style, pacing, and editing alignment
- Overall brand representation and narrative"""


# Utility functions for prompt construction
def build_generation_prompt(text: str, negative_prompt: str = None) -> list:
  """Build prompts for video generation."""
  prompts = [f"{VideoGenerationPrompts.TEXT_TO_VIDEO_PREFIX}{text}"]
  if negative_prompt:
    prompts.append(f"{VideoGenerationPrompts.NEGATIVE_PROMPT_PREFIX}{negative_prompt}")
  return prompts
