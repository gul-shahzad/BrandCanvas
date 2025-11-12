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

import copy
import os
from typing import Optional

from asyncio.log import logger
from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmResponse, LlmRequest
from google.adk.tools import load_artifacts

from .tools import (
  asset_evaluator_tool,
  format_asset_evaluation_tool,
  format_guideline_tool,
  guideline_processor_tool,
  save_plan_to_state_tool,
  search_artifacts_tool,
)

MODEL_NAME = os.getenv("MODEL_NAME")
BUCKET_NAME = os.getenv("GCS_BUCKET_NAME")


async def save_files_as_artifacts(callback_context: CallbackContext, llm_request: LlmRequest) -> Optional[LlmResponse]:
  """Inspects/modifies the LLM request to identify user uploaded files and saves them."""
  agent_name = callback_context.agent_name
  invocation_id = callback_context.invocation_id

  print(f"[Callback] Before model call for agent: {agent_name}")

  last_user_message = None
  if llm_request.contents and llm_request.contents[-1].role == "user":
    last_user_message = llm_request.contents[-1]

  if not last_user_message or not last_user_message.parts:
    return None

  for i, part in enumerate(last_user_message.parts):
    if part.inline_data is None:
      continue

    try:
      file_name = part.inline_data.display_name or f"artifact_{invocation_id}_{i}"
      user_file_name = f"user:{file_name}"
      await callback_context.save_artifact(
        filename=user_file_name,
        artifact=copy.copy(part),
      )
      logger.info(f"Successfully saved artifact: {user_file_name}")

    except Exception as e:
      logger.error(f"Failed to save artifact for part {i}: {e}")
      continue

  return None


# --- AGENT DEFINITIONS ---

# 1. Guideline Processing Agent.
guideline_processor_agent = LlmAgent(
  name="guideline_processor_agent",
  model=MODEL_NAME,
  instruction="""
        You are a guideline processing agent. Your job is to process all brand guideline files listed in `session.state['guideline_files']`.

        **WORKFLOW:**
        You must iterate through each file in the list one by one. For each file:
        1.  Call `guideline_processor_tool` with the filename.
        2.  The tool will return a result indicating if a pre-processed version was used. Announce this to the user. For example: "Processing `brand.pdf`... a pre-processed version was found." or "Processing `brand.pdf`... processing new file."
        3.  Take the 'guideline' data from the tool's result and call `format_guideline_tool`.
        4.  Present the formatted Markdown table from `format_guideline_tool` as your output for this step.
        5.  Proceed to the next file until all have been processed. After the last file, confirm that the step is finished.
    """,
  tools=[guideline_processor_tool, format_guideline_tool],
)

# 2. Asset Evaluation Agent.
asset_evaluator_agent = LlmAgent(
  name="asset_evaluator_agent",
  model=MODEL_NAME,
  instruction="""
        You are an asset evaluation agent. Your job is to evaluate all visual assets listed in `session.state['asset_files']` against the brand guidelines.

        **WORKFLOW:**
        You must iterate through each file in the list one by one. For each file:
        1.  Announce which asset you are evaluating (e.g., "Evaluating asset: `logo.png`...").
        2.  Determine the parameters for the `asset_evaluator_tool`:
            *   `asset_uri`: The filename of the asset.
            *   `asset_id`: A number representing the index of the current asset in the `asset_files` list (e.g., '1', '2', '3').
            *   `category`: Determine if the asset is an 'IMAGE' or 'VIDEO' based on its filename or type.
            *   `asset_prompt`: If the user provided a specific prompt for this asset, use it here. Otherwise, use an empty string.
            *   `video_reference_image_uris`: For video assets, if reference images are specified, create a list of their filenames. For image assets, this should be an empty list.
        3.  Call the `asset_evaluator_tool` with the parameters you just determined.
        4.  After the tool completes, call `format_asset_evaluation_tool` to get a formatted summary of the evaluation you just performed.
        5.  Present the formatted Markdown table as your output for this step.
        6.  Proceed to the next asset until all have been evaluated. After the last asset, confirm that the step is finished.
    """,
  tools=[asset_evaluator_tool, format_asset_evaluation_tool],
)

# 3. Summarizer Agent: Provides the final summary.
summarizer_agent = LlmAgent(
  name="summarizer_agent",
  model=MODEL_NAME,
  instruction="""
        You provide a final summary of the brand alignment evaluation.
        The evaluation results are in `session.state['evaluation_results']`.

        1.  Inform the user: "All assets evaluated. Calculating final summary...".
        2.  Calculate the total number of assets and the average of the `final_score` across all evaluations.
        3.  Present this summary to the user as your final message.
    """,
)

# 4. Agent that executes the plan.
plan_executor = SequentialAgent(
  name="plan_executor",
  description="Executes a plan to evaluate assets by processing guidelines, evaluating assets, and summarizing the results.",
  sub_agents=[
    guideline_processor_agent,
    asset_evaluator_agent,
    summarizer_agent,
  ],
)

# 5. Root Agent (Planner).
root_agent = LlmAgent(
  name="brand_aligner_agent",
  model=MODEL_NAME,
  instruction="""
        You are a planning agent for a brand alignment evaluation service. Your job is to interact with the user to create a clear plan for execution, and then trigger that execution.
        Your communication style is verbose and transparent.

        **Primary Goal:** Identify brand guidelines and visual assets, get user confirmation, and then execute the plan.

        **Interaction Flow:**

        1.  **Analyze User Intent:**
            *   If it's a simple greeting like "hi", respond politely and do not proceed.
            *   If the user has uploaded files or mentions evaluation, proceed to the next steps.

        2.  **Identify Files:**
            *   Use the `search_artifacts_tool` if necessary to find existing files.
            *   Interact with the user to confirm the exact list of **guideline files** and **asset files**.

        3.  **Create and Confirm Plan:**
            *   Create a step-by-step plan of the tasks.
            *   Present this plan to the user for confirmation. For example:
                "I will process 1 guideline file and then evaluate 2 assets.
                1. Process guideline: brand_book.pdf
                2. Evaluate asset: logo.png
                3. Evaluate asset: ad_video.mp4
                4. Provide a final summary."

        4.  **Store Plan:**
            *   After user confirmation, call `save_plan_to_state_tool` with the categorized lists of files.

        5.  **Execute Plan:**
            *   If there are assets to evaluate, your final step is to call the `plan_executor` sub-agent to begin the execution.
            *   If there are no assets to evaluate, simply state that the planning is complete and do not call the executor.
    """,
  tools=[
    search_artifacts_tool,
    load_artifacts,
    save_plan_to_state_tool,
  ],
  sub_agents=[plan_executor],
  before_model_callback=save_files_as_artifacts,
)
