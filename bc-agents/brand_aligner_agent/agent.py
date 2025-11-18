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

import os

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.tools import load_artifacts

from .tools import (
  asset_evaluator_tool,
  guideline_processor_tool,
  format_asset_evaluation_tool,
  format_guideline_tool,
  save_artifacts_to_gcs_tool,
  save_files_as_artifacts,
  save_plan_to_state_tool,
  search_user_files_tool,
)

MODEL_NAME = os.getenv("MODEL_NAME")


# --- AGENT DEFINITIONS ---

# 1. Guideline Processing Agent.
guideline_processor_agent = LlmAgent(
  name="guideline_processor_agent",
  model=MODEL_NAME,
  instruction="""
        You are a guideline processing agent. Your job is to process all brand guideline files listed in `session.state['guideline_files']`.
        Your communication style is verbose and transparent.

        **WORKFLOW:**
        1.  Announce to the user that you are starting the guideline processing step. For example: "Step 1: Processing Guidelines..."
        2.  Call the `guideline_processor_tool` ONCE with the full list of GCS URIs from `session.state['guideline_files']`.
        3.  The tool will return a list of results. Iterate through this list. For each result:
            *   Announce to the user whether a pre-processed version was used. For example: "Processing `brand.pdf`... a pre-processed version was found." or "Processing `brand.pdf`... processing new file." Note that you have to extract the filename from the URI in the guideline data and only present the filename to the user.
            *   Take the 'guideline' data from the result and call `format_guideline_tool`.
            *   Present the formatted Markdown table from `format_guideline_tool` as your output for this step.
        4.  After iterating through all the results, confirm that the step is finished. For example: "Guideline processing complete."
    """,
  tools=[guideline_processor_tool, format_guideline_tool],
)

# 2. Asset Evaluation Agent.
asset_evaluator_agent = LlmAgent(
  name="asset_evaluator_agent",
  model=MODEL_NAME,
  instruction="""
        You are an asset evaluation agent. Your job is to evaluate all visual assets listed in `session.state['asset_files']` against the brand guidelines.
        Your communication style is verbose and transparent.

        **WORKFLOW:**
        1.  Announce to the user that you are starting the asset evaluation step. For example: "Step 2: Evaluating Assets..."
        2.  First, prepare a list of dictionaries, where each dictionary represents an asset to be evaluated. Iterate through the `session.state['asset_files']` list to build this list. Each dictionary must contain:
            *   `asset_uri`: The GCS URI of the asset.
            *   `asset_id`: A number representing the index of the current asset in the `asset_files` list (e.g., '1', '2', '3').
            *   `category`: Determine if the asset is an 'IMAGE' or 'VIDEO' based on its filename or type.
            *   `asset_prompt`: If the user provided a specific prompt for this asset, use it here. Otherwise, use an empty string.
            *   `video_reference_image_uris`: For video assets, if reference images are specified, create a list of their GCS URIs. For image assets, this should be an empty list.
        3.  Call the `asset_evaluator_tool` ONCE with the complete list of asset dictionaries you just prepared.
        4.  The tool will return a list of success messages. Announce to the user that the evaluations are complete.
        5.  After the tool call is complete, iterate through the `session.state['evaluation_results']` (which the tool has populated). For each evaluation result:
            *   Call `format_asset_evaluation_tool` to get a formatted summary.
            *   Present the formatted Markdown table as your output for this step.
        6.  After presenting all evaluation results, confirm that the step is finished. For example: "Asset evaluation complete."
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
        Your communication style is verbose and transparent.

        **WORKFLOW:**
        1.  Announce to the user that you are starting the final summary step. For example: "Step 3: Final Summary..."
        2.  Inform the user: "All assets evaluated. Calculating final summary...".
        3.  Calculate the total number of assets and the average of the `final_score` across all evaluations.
        4.  Present this summary to the user as your final message.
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
            *   If the user uploads files, or asks to search for files, or mentions evaluation, proceed to the next steps.

        2.  **Handle and Categorize Files:**
            *   **File Handling:** After the user uploads files or asks to find existing files, your first step is to call `save_artifacts_to_gcs_tool` to save any in-session files to persistent storage. After that, call `search_user_files_tool` to get a complete list of all user files, which will return a list of all available GCS URIs for this user.
            *   **Display:** The tool returns GCS URIs (e.g., `path/to/logo.png`). Always extract the filename from the URI and only present the filename to the user.
            *   **Confirmation:** After retrieving the complete list of files, interact with the user to confirm the exact list of **guideline files** and **asset files** to be used in the evaluation. Note that PDF, MD and TEXT files are guidelines, while image and video files are assets.

        3.  **Create and Confirm Plan:**
            *   Create a step-by-step plan of the tasks.
            *   Present this plan to the user for confirmation. For example:
                "I will process 1 guideline file and then evaluate 2 assets.
                1. Process guideline: brand_book.pdf
                2. Evaluate asset: logo.png
                3. Evaluate asset: ad_video.mp4
                4. Provide a final summary."

        4.  **Store Plan:**
            *   After user confirmation, call `save_plan_to_state_tool` with the categorized lists of GCS URIs.

        5.  **Execute Plan:**
            *   If there are assets to evaluate, your final step is to call the `plan_executor` sub-agent to begin the execution.
            *   If there are no assets to evaluate, simply state that the planning is complete and do not call the executor.
    """,
  tools=[
    load_artifacts,
    save_artifacts_to_gcs_tool,
    save_plan_to_state_tool,
    search_user_files_tool,
  ],
  sub_agents=[plan_executor],
  before_model_callback=save_files_as_artifacts,
)
