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

"""Unit tests for video generation prompts."""

from backend.video.prompts import (
  BrandAlignmentPrompts,
  # build_edit_prompt,
  VideoGenerationPrompts,
)


class TestVideoGenerationPrompts:
  """Test suite for video generation prompts."""

  def test_negative_prompt_prefix(self):
    """Test negative prompt prefix constant."""
    assert VideoGenerationPrompts.NEGATIVE_PROMPT_PREFIX == "Avoid the following in the video: "

  def test_text_to_video_prefix(self):
    """Test text-to-video prefix."""
    prefix = VideoGenerationPrompts.TEXT_TO_VIDEO_PREFIX

    assert "Generate a video:" in prefix
    assert isinstance(prefix, str)
    assert len(prefix) > 0

  # def test_video_editing_prompts(self):
  #   """Test video editing prompts."""
  #   from backend.video.prompts import VideoEditingPrompts

  #   prompt = VideoEditingPrompts.CONTENT_PRESERVING_EDITOR
  #   assert "video" in prompt.lower()
  #   assert "editor" in prompt.lower()
  #   assert isinstance(prompt, str)
  #   assert len(prompt) > 0

  # def test_simple_editor_prompt(self):
  #   """Test simple editor prompt."""
  #   from backend.video.prompts import VideoEditingPrompts

  #   prompt = VideoEditingPrompts.SIMPLE_EDITOR
  #   assert "edit" in prompt.lower() or "video" in prompt.lower()
  #   assert isinstance(prompt, str)
  #   assert len(prompt) > 0


class TestBrandAlignmentPrompts:
  """Test suite for brand alignment prompts."""

  # def test_brand_compliance_editor_prompt(self):
  #   """Test brand compliance editor prompt."""
  #   prompt = BrandAlignmentPrompts.BRAND_COMPLIANCE_EDITOR

  #   assert "brand" in prompt.lower()
  #   assert isinstance(prompt, str)
  #   assert len(prompt) > 0

  def test_brand_assessment_prompt(self):
    """Test brand assessment prompt."""
    prompt = BrandAlignmentPrompts.BRAND_ASSESSMENT

    assert "brand" in prompt.lower() or "guideline" in prompt.lower()
    assert isinstance(prompt, str)
    assert len(prompt) > 0

  # def test_brand_compliance_editor_context(self):
  #   """Test brand compliance editor prompt has key elements."""
  #   prompt = BrandAlignmentPrompts.BRAND_COMPLIANCE_EDITOR

  #   assert "brand" in prompt.lower()
  #   assert "compliance" in prompt.lower() or "align" in prompt.lower()
  #   assert isinstance(prompt, str)
  #   assert len(prompt) > 0


# class TestBuildEditPrompt:
#   """Test suite for build_edit_prompt function."""

#   def test_build_edit_prompt_basic(self):
#     """Test building basic edit prompt."""
#     instruction = "Add slow motion effect"
#     prompt = build_edit_prompt(instruction)

#     assert instruction in prompt
#     assert "edit" in prompt.lower() or "modify" in prompt.lower()
#     assert isinstance(prompt, str)

#   def test_build_edit_prompt_with_brand_alignment(self):
#     """Test building edit prompt with brand alignment."""
#     instruction = "Add company logo"
#     prompt = build_edit_prompt(instruction, is_brand_alignment=True)

#     assert instruction in prompt
#     assert "brand" in prompt.lower()
#     assert len(prompt) > len(instruction)

#   def test_build_edit_prompt_complex_instruction(self):
#     """Test building edit prompt with complex instruction."""
#     instruction = (
#       "Apply color correction to match brand palette, "
#       "add smooth transitions between scenes, "
#       "and include background music"
#     )
#     prompt = build_edit_prompt(instruction)

#     assert instruction in prompt
#     assert isinstance(prompt, str)

#   def test_build_edit_prompt_empty_instruction(self):
#     """Test building edit prompt with empty instruction."""
#     instruction = ""
#     prompt = build_edit_prompt(instruction)

#     # Should still return a valid prompt template
#     assert isinstance(prompt, str)
#     assert len(prompt) > 0

#   def test_build_edit_prompt_special_characters(self):
#     """Test building edit prompt with special characters."""
#     instruction = "Add text: 'Company © 2024' & logo™"
#     prompt = build_edit_prompt(instruction)

#     assert instruction in prompt
#     assert "©" in prompt
#     assert "™" in prompt

#   def test_build_edit_prompt_multiline_instruction(self):
#     """Test building edit prompt with multiline instruction."""
#     instruction = """
#         1. Add fade-in effect at the beginning
#         2. Apply color grading
#         3. Add fade-out at the end
#         """
#     prompt = build_edit_prompt(instruction)

#     assert "fade-in" in prompt
#     assert "color grading" in prompt
#     assert "fade-out" in prompt


class TestPromptIntegration:
  """Test suite for prompt integration scenarios."""

  def test_combining_prompts(self):
    """Test combining different prompt types."""
    base_prefix = VideoGenerationPrompts.TEXT_TO_VIDEO_PREFIX
    brand_prompt = BrandAlignmentPrompts.BRAND_ASSESSMENT

    combined = f"{base_prefix}\n\n{brand_prompt}"

    assert "video" in combined.lower()
    assert "brand" in combined.lower()
    assert len(combined) > len(base_prefix)
    assert len(combined) > len(brand_prompt)

  def test_negative_prompt_integration(self):
    """Test integrating negative prompt with main prompt."""
    main_prompt = "Create a serene landscape video"
    negative_items = "people, cars, buildings"

    full_prompt = f"{main_prompt}\n{VideoGenerationPrompts.NEGATIVE_PROMPT_PREFIX}{negative_items}"

    assert main_prompt in full_prompt
    assert negative_items in full_prompt
    assert VideoGenerationPrompts.NEGATIVE_PROMPT_PREFIX in full_prompt

  # def test_edit_prompt_with_guidelines(self):
  #   """Test edit prompt with brand guidelines."""
  #   instruction = "Adjust colors to match brand"
  #   assessment_prompt = BrandAlignmentPrompts.BRAND_ASSESSMENT

  #   edit_prompt = build_edit_prompt(instruction, is_brand_alignment=True)
  #   full_prompt = f"{edit_prompt}\n\n{assessment_prompt}"

  #   assert instruction in full_prompt
  #   assert "brand" in full_prompt.lower()
  #   # Assessment prompt should have 'brand' or related terms
  #   assert (
  #     "brand" in assessment_prompt.lower() or "guideline" in assessment_prompt.lower()
  #   )
