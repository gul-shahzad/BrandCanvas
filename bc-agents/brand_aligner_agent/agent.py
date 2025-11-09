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
from typing import Optional, AsyncGenerator, List

from asyncio.log import logger
from google.adk.agents import LlmAgent, BaseAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from google.adk.models import LlmResponse, LlmRequest
from google.adk.tools import load_artifacts

from brand_aligner_agent.tools import (
  append_to_list_tool,
  asset_evaluator_tool,
  format_guideline_tool,
  format_asset_evaluation_tool,
  get_processed_guideline_tool,
  guideline_processor_tool,
  save_plan_to_state_tool,
  search_artifacts_tool,
)


MODEL_NAME = os.getenv("MODEL_NAME")
BUCKET_NAME = os.getenv("GCS_BUCKET_NAME")


class CustomLoopAgent(BaseAgent):
  """A custom agent that iterates over a list in the session state and runs a sub-agent for each item."""

  sub_agents: List[BaseAgent]
  loop_variable: str
  loop_item_key: str

  model_config = {"arbitrary_types_allowed": True}

  def __init__(
    self,
    name: str,
    loop_variable: str,
    loop_item_key: str,
    sub_agent: BaseAgent,
  ):
    super().__init__(name=name, loop_variable=loop_variable, loop_item_key=loop_item_key, sub_agents=[sub_agent])

  async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
    items = ctx.session.state.get(self.loop_variable, [])
    logger.info(f"[{self.name}] Starting loop over '{self.loop_variable}' with {len(items)} items.")
    sub_agent = self.sub_agents[0]
    for item in items:
      ctx.session.state[self.loop_item_key] = item
      logger.info(f"[{self.name}] Running sub-agent '{sub_agent.name}' for item: {item}")
      async for event in sub_agent.run_async(ctx):
        yield event
    logger.info(f"[{self.name}] Loop finished.")


class OrchestratorAgent(BaseAgent):
  """Orchestrates the brand alignment workflow with conditional logic."""

  planner_agent: LlmAgent
  guideline_loop: CustomLoopAgent
  asset_loop: CustomLoopAgent
  summarizer_agent: LlmAgent

  model_config = {"arbitrary_types_allowed": True}

  def __init__(
    self,
    name: str,
    description: str,
    planner_agent: LlmAgent,
    guideline_loop: CustomLoopAgent,
    asset_loop: CustomLoopAgent,
    summarizer_agent: LlmAgent,
  ):
    sub_agents_list = [planner_agent, guideline_loop, asset_loop, summarizer_agent]
    super().__init__(
      name=name,
      description=description,
      planner_agent=planner_agent,
      guideline_loop=guideline_loop,
      asset_loop=asset_loop,
      summarizer_agent=summarizer_agent,
      sub_agents=sub_agents_list,
    )

  async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
    """Runs the planner and then conditionally runs the evaluation workflow."""
    logger.info(f"[{self.name}] Starting orchestration.")
    # 1. Run Planner Agent
    async for event in self.planner_agent.run_async(ctx):
      yield event

    # 2. Check if there are assets to evaluate
    asset_files = ctx.session.state.get("asset_files")
    if asset_files:
      logger.info(f"[{self.name}] Asset files found. Proceeding with evaluation workflow.")
      # Run the rest of the sequence
      async for event in self.guideline_loop.run_async(ctx):
        yield event
      async for event in self.asset_loop.run_async(ctx):
        yield event
      async for event in self.summarizer_agent.run_async(ctx):
        yield event
    else:
      logger.info(f"[{self.name}] No asset files found in state. Workflow concluded after planning phase.")


async def save_files_as_artifacts(callback_context: CallbackContext, llm_request: LlmRequest) -> Optional[LlmResponse]:
  """Inspects/modifies the LLM request to identify user uploaded files and saves them."""
  agent_name = callback_context.agent_name
  invocation_id = callback_context.invocation_id

  print(f"[Callback] Before model call for agent: {agent_name}")

  # Inspect the last user message in the request contents
  last_user_message = None
  if llm_request.contents and llm_request.contents[-1].role == "user":
    last_user_message = llm_request.contents[-1]

  if not last_user_message or not last_user_message.parts:
    return None

  for i, part in enumerate(last_user_message.parts):
    if part.inline_data is None:
      continue

    try:
      # Use display_name if available, otherwise generate a filename
      file_name = part.inline_data.display_name
      if not file_name:
        file_name = f"artifact_{invocation_id}_{i}"
        logger.info(f"No display_name found, using generated filename: {file_name}")

      # Create a copy to stop mutation of the saved artifact if the original part is modified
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


# AGENT DEFINITIONS

# 1. Planner Agent: Analyzes the request and creates a plan.
planner_agent = LlmAgent(
  name="planner_agent",
  model=MODEL_NAME,
  instruction="""
        You are a planning agent for a brand alignment evaluation service. Your job is to interact with the user to understand their request and create a clear plan for execution.
        Your communication style is verbose and transparent.

        **Primary Goal:** Identify the brand guidelines and the visual assets to be evaluated.

        **Interaction Flow:**

        1.  **Analyze User Intent:**
            *   Carefully analyze the user's message. If it's a simple greeting like "hi" or "hello", respond politely and ask what they would like to do. Do not proceed with planning.
            *   If the user has uploaded files or mentions evaluation, proceed to the next steps.

        2.  **Identify Files for Evaluation:**
            *   **Check for Uploaded Files:** First, check if the user has uploaded files with their message.
            *   **Clarify with User:** If there are no uploaded files, ask the user if they want to upload new files or use existing ones from their workspace.
            *   **Search Existing Files:** If the user wants to use existing files, call the `search_artifacts_tool` to get a list of available artifacts. Present this list to the user and ask them to select the files they want to use.

        3.  **Categorize and Plan:**
            *   Once you have a list of files (from upload or selection), categorize them into **guidelines** (e.g., PDFs, documents) and **assets** (e.g., images, videos). You may need to ask the user for clarification.
            *   Create a step-by-step plan of the tasks. The plan must list the guidelines to be processed and the assets to be evaluated.
            *   Present this plan to the user for confirmation. For example:
                "I will process 1 guideline file and then evaluate 2 assets.
                1. Process guideline: brand_book.pdf
                2. Evaluate asset: logo.png
                3. Evaluate asset: ad_video.mp4
                4. Provide a final summary."

        4.  **Finalize and Store Plan:**
            *   After user confirmation, call the `save_plan_to_state_tool` with the categorized lists of guideline and asset filenames, and any additional user instructions.
            *   After the plan is saved, your final output should be a confirmation message that you are starting the process, but only if there are assets to evaluate. If there are no assets, do not give a confirmation to start.
    """,
  tools=[search_artifacts_tool, load_artifacts, save_plan_to_state_tool],
  before_model_callback=save_files_as_artifacts,
)

# 2. Guideline Processing Agent: Processes one guideline from the loop.
guideline_processor_agent = LlmAgent(
  name="guideline_processor_agent",
  model=MODEL_NAME,
  instruction="""
        You are a guideline processing agent. Your job is to process a single brand guideline file.

        **CONTEXT:**
        *   The guideline filename is in `session.state['loop_item']`.

        **WORKFLOW:**
        1.  First, inform the user which guideline you are processing, for example: "Processing guideline: `{session.state[loop_item]}`...".
        2.  Next, check if a pre-processed version of this guideline already exists by calling the `get_processed_guideline_tool`.
        3.  If the tool finds a pre-processed version, it will return the guideline data. If it returns nothing, you must then call the `guideline_processor_tool` to process it from scratch.
        4.  After you have the guideline data (either from `get_processed_guideline_tool` or `guideline_processor_tool`), you **MUST** call the `append_to_list_tool` to save it. Use the key "processed_guidelines" and pass the guideline data as the value.
        5.  After the data is saved, call the `format_guideline_tool` with the guideline data you just obtained.
        6.  Your final response should be the Markdown table returned by the tool.

        **CRITICAL INSTRUCTION:** When you call a tool, you must only provide the tool call itself. **DO NOT** write Python code like `print(...)` or `variable = ...`. The framework handles the execution. Just call the function with its arguments.
    """,
  tools=[
    get_processed_guideline_tool,
    guideline_processor_tool,
    append_to_list_tool,
    format_guideline_tool,
  ],
)

# 3. Asset Evaluation Agent: Evaluates one asset from the loop.
asset_evaluator_agent = LlmAgent(
  name="asset_evaluator_agent",
  model=MODEL_NAME,
  instruction="""
        You are an asset evaluation agent. Your job is to evaluate a single visual asset against brand guidelines.

        **CONTEXT:**
        *   The asset filename is in `session.state['loop_item']`.
        *   The processed guidelines are in `session.state['processed_guidelines']`.
        *   Additional user guidance is in `session.state['additional_guidance']`.
        *   The list of all asset files is in `session.state['asset_files']`.

        **WORKFLOW:**
        1.  First, inform the user which asset you are evaluating, for example: "Evaluating asset: `{session.state[loop_item]}`...".
        2.  Next, determine the parameters for the asset evaluation:
            *   `asset_id`: A number representing the index of the current asset (`loop_item`) in the `asset_files` list from the state (e.g., '1', '2', '3').
            *   `category`: Determine if the asset is an 'IMAGE' or 'VIDEO' based on its filename or type.
            *   `asset_prompt`: If the user provided a specific prompt for this asset, use it here. Otherwise, use an empty string.
            *   `video_reference_image_uris`: For video assets, if reference images are specified, create a list of their **filenames**. For image assets, this should be an empty list.
        3.  Then, call the `asset_evaluator_tool` with the parameters you just determined. The tool will handle the evaluation and save the result.
        4.  After the tool call is complete, call the `format_asset_evaluation_tool` to get a summary of the results.
        5.  Your final response should be the Markdown table returned by the tool.

        **CRITICAL INSTRUCTION:** When you call a tool, you must only provide the tool call itself. **DO NOT** write Python code like `print(...)` or `variable = ...`. The framework handles the execution. Just call the function with its arguments.
    """,
  tools=[asset_evaluator_tool, format_asset_evaluation_tool],
)

# 4. Summarizer Agent: Provides the final summary.
summarizer_agent = LlmAgent(
  name="summarizer_agent",
  model=MODEL_NAME,
  instruction="""
        You provide a final summary of the brand alignment evaluation.
        The evaluation results are in `session.state['evaluation_results']`.

        1.  Inform the user: "All assets evaluated. Calculating final summary...".
        2.  Calculate the total number of assets and the average of the `final_score`.
        3.  Present this summary to the user as your final message.
    """,
)

# WORKFLOW DEFINITION

# A Loop Agent to iterate through guideline files.
guideline_loop = CustomLoopAgent(
  name="guideline_loop",
  loop_variable="guideline_files",
  loop_item_key="loop_item",
  sub_agent=guideline_processor_agent,
)

# A Loop Agent to iterate through asset files.
asset_loop = CustomLoopAgent(
  name="asset_loop",
  loop_variable="asset_files",
  loop_item_key="loop_item",
  sub_agent=asset_evaluator_agent,
)

# The root_agent is the top-level orchestrator that runs the workflow.
root_agent = OrchestratorAgent(
  name="brand_aligner_orchestrator",
  description="An agent that evaluates visual assets against brand guidelines by orchestrating a sequence of specialized agents.",
  planner_agent=planner_agent,
  guideline_loop=guideline_loop,
  asset_loop=asset_loop,
  summarizer_agent=summarizer_agent,
)
