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
