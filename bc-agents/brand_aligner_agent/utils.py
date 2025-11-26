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

import logging
from typing import Optional

from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmResponse
from google.genai import types

logger = logging.getLogger(__name__)
logger.setLevel(level=logging.DEBUG)


def _text_progress_bar(percent: float, length: int = 20) -> str:
  """Generates a compact text-based progress bar."""
  if not (0 <= percent <= 100 and isinstance(length, int) and length > 0):
    logger.error("Invalid percent or length for progress bar")
    if percent < 0:
      percent = 0
    elif percent > 100:
      percent = 100
    length = 20
  filled_len = int(length * percent / 100)
  return f"[{'\u2588' * filled_len}{'\u2591' * (length - filled_len)}]"


def after_model_callback(callback_context: CallbackContext, llm_response: LlmResponse) -> Optional[LlmResponse]:
  """Appends a progress bar to the agent's response."""
  original_text = ""
  if llm_response.content and llm_response.content.parts:
    # We assume text is in the first part or at least one part has text.
    # For simplicity, we grab the first text part.
    for part in llm_response.content.parts:
      if part.text:
        original_text = part.text
        break

    if not original_text:
      return None
  else:
    return None

  # Calculate progress based on processed items
  state = callback_context.session.state

  guideline_files = state.get("guideline_files", [])
  asset_files = state.get("asset_files", [])
  processed_guidelines = state.get("processed_guidelines", [])
  evaluation_results = state.get("evaluation_results", [])

  num_guidelines = len(guideline_files)
  num_assets = len(asset_files)
  num_processed_guidelines = len(processed_guidelines)
  num_evaluated_assets = len(evaluation_results)

  # Weights: Guideline = 1, Asset = 2
  total_weight = (num_guidelines * 1) + (num_assets * 2)
  current_weight = (num_processed_guidelines * 1) + (num_evaluated_assets * 2)

  progress = 0
  if total_weight > 0:
    progress = (current_weight / total_weight) * 100

  # Cap at 100
  if progress > 100:
    progress = 100

  # If summarizer agent is active, we are effectively done or almost done.
  if callback_context.agent_name == "summarizer_agent":
    progress = 100

  prog_bar = _text_progress_bar(progress, 30)

  update = f"""
{prog_bar}

{original_text}
"""

  # Update the first text part found
  for part in llm_response.content.parts:
    if part.text:
      part.text = update
      break

  return None
