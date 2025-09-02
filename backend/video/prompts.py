"""Natural language prompts for the Video Service."""


class VideoEditingPrompts:
  """Prompts for video editing operations."""

  GENERAL_EDITOR_PREAMBLE = """You are an expert video editor and generator.
Your goal is to generate or edit videos based on the user's instructions.
When editing, preserve the original video's narrative and pacing unless
explicitly asked to change it. Focus on style, color grading, and visual
effects while maintaining the core story of the video."""

  CONTENT_PRESERVING_EDITOR = """You are an expert video editor.
Your goal is to generate a new video from the provided video to
precisely incorporate the changes the user is asking for.
Specifically, the user will be asking for color grading or style
changes, and you should apply realistic rendering and effects.
Use the following guidelines:
- Do NOT introduce any new scenes or alter the sequence of shots.
- The video should remain unaltered in terms of its narrative content.
- Only color, lighting, and style should be modified.
- Do NOT alter the pacing or timing of the video unless explicitly requested."""

  SIMPLE_EDITOR = """You are an expert video editor.
Your goal is to generate a new video from the provided video to precisely
incorporate the changes the user is asking for."""

  # Context prompts for video generation
  START_FRAME_CONTEXT = "This is the start frame for the video."
  END_FRAME_CONTEXT = "This is the end frame for the video."


class VideoGenerationPrompts:
  """Prompts for video generation operations."""

  TEXT_TO_VIDEO_PREFIX = "Generate a video: "
  NEGATIVE_PROMPT_PREFIX = "Avoid the following in the video: "


class BrandAlignmentPrompts:
  """Prompts specific to brand alignment operations for video."""

  BRAND_COMPLIANCE_EDITOR = """You are an expert video editor specializing in
brand compliance. Your goal is to modify videos to align with brand guidelines
while preserving the core message and narrative. Focus on:
- Adjusting color grading to match brand palette
- Ensuring proper logo placement and animation
- Maintaining brand-appropriate tone, pacing, and music
- Preserving the marketing message and call-to-action"""

  BRAND_ASSESSMENT = """Analyze this video for brand guideline compliance.
Check for:
- Color palette and grading adherence
- Logo usage, placement, and animation
- Typography and motion graphics consistency
- Visual style, pacing, and editing alignment
- Overall brand representation and narrative"""


# Utility functions for prompt construction
def build_edit_prompt(
  instruction: str, maintain_content: bool = True, is_brand_alignment: bool = False
) -> str:
  """Build an appropriate editing prompt based on the context."""
  if is_brand_alignment:
    return f"{BrandAlignmentPrompts.BRAND_COMPLIANCE_EDITOR}\n\n{instruction}"
  elif maintain_content:
    return f"{VideoEditingPrompts.CONTENT_PRESERVING_EDITOR}\n\n{instruction}"
  else:
    return f"{VideoEditingPrompts.SIMPLE_EDITOR}\n\n{instruction}"


def build_generation_prompt(text: str, negative_prompt: str = None) -> list:
  """Build prompts for video generation."""
  prompts = [f"{VideoGenerationPrompts.TEXT_TO_VIDEO_PREFIX}{text}"]
  if negative_prompt:
    prompts.append(f"{VideoGenerationPrompts.NEGATIVE_PROMPT_PREFIX}{negative_prompt}")
  return prompts
