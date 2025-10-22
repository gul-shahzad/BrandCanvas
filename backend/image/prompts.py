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

"""Natural language prompts for the Image Service."""


class ImageEditingPrompts:
  """Prompts for image editing operations."""

  GENERAL_EDITOR_PREAMBLE = """You are an expert image editor and generator.
Your goal is to generate or edit images based on the user's instructions.
When editing, preserve the original composition unless explicitly asked
to change it. Focus on style, lighting, colors, and artistic improvements
while maintaining the core elements of the image.

IMPORTANT: You MUST generate and return an image in your response."""

  CONTENT_PRESERVING_EDITOR = """You are an expert image editor.
Your goal is to generate a new image from the provided image to
precisely incorporate the changes the user is asking for.
Specifically, the user will be asking for lighting or style/color
changes, and you should apply realistic rendering to include
reflections, angles, shadows, etc.
Use the following guidelines:
- Do NOT introduce any new objects in the image or modify existing
  objects.
- The image should remain unaltered in terms of its contents.
- Only lighting and color should be modified.
- Do NOT alter the texture of surfaces unless explicitly requested.
- Do NOT produce images that are too dark.
- Do NOT introduce any new light fixtures or lamps.

IMPORTANT: You MUST generate and return an image as your response, not text."""

  SIMPLE_EDITOR = """You are an expert image editor.
Your goal is to generate a new image from the provided image to precisely
incorporate the changes the user is asking for.

IMPORTANT: You MUST generate and return an image as your response, not text."""

  # Context prompts for multi-image scenarios
  REFERENCE_IMAGE_CONTEXT = "This is the reference image for style or context."
  ORIGINAL_IMAGE_CONTEXT = "The first image is the original/reference image."
  CURRENT_IMAGE_CONTEXT = "The second image is the current image you should work with."
  MULTI_EDIT_CONTEXT = """The first image is the original image.
The second image is the current image you should work with,
obtained after a first round of edits."""


class ImageGenerationPrompts:
  """Prompts for image generation operations."""

  TEXT_TO_IMAGE_PREFIX = "Generate an image: "
  NEGATIVE_PROMPT_PREFIX = "Avoid the following: "


class BrandAlignmentPrompts:
  """Prompts specific to brand alignment operations."""

  BRAND_COMPLIANCE_EDITOR = """You are an expert image editor specializing in
brand compliance. Your goal is to modify images to align with brand guidelines
while preserving the core message and composition. Focus on:
- Adjusting colors to match brand palette
- Ensuring proper logo placement and sizing
- Maintaining brand-appropriate tone and style
- Preserving the marketing message and call-to-action"""

  BRAND_ASSESSMENT = """Analyze this image for brand guideline compliance.
Check for:
- Color palette adherence
- Logo usage and placement
- Typography consistency
- Visual style alignment
- Overall brand representation"""


# Utility functions for prompt construction
def build_edit_prompt(instruction: str, maintain_content: bool = True, is_brand_alignment: bool = False) -> str:
  """Build an appropriate editing prompt based on the context."""
  if is_brand_alignment:
    return f"{BrandAlignmentPrompts.BRAND_COMPLIANCE_EDITOR}\n\n{instruction}"
  elif maintain_content:
    return f"{ImageEditingPrompts.CONTENT_PRESERVING_EDITOR}\n\n{instruction}"
  else:
    return f"{ImageEditingPrompts.SIMPLE_EDITOR}\n\n{instruction}"


def build_generation_prompt(text: str, negative_prompt: str = None) -> list:
  """Build prompts for image generation."""
  prompts = [f"{ImageGenerationPrompts.TEXT_TO_IMAGE_PREFIX}{text}"]
  if negative_prompt:
    prompts.append(f"{ImageGenerationPrompts.NEGATIVE_PROMPT_PREFIX}{negative_prompt}")
  return prompts
