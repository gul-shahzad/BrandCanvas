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

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from google.adk.tools import ToolContext
from google.cloud import storage
from google.genai.types import Part

from .models import (
  Asset,
  AssetEvaluation,
  Category,
  Guideline,
  Severity,
)
from .services import EvalService, GuidelineService

# --- Environment Variables ---
GCS_BUCKET = os.getenv("GCS_BUCKET_NAME")
PROJECT_ID = os.getenv("PROJECT_ID") or os.getenv("GOOGLE_CLOUD_PROJECT")
LOCATION = os.getenv("LOCATION") or os.getenv("GOOGLE_CLOUD_LOCATION")
MODEL_NAME = os.getenv("MODEL_NAME")

# --- Service Initialization ---
# Ensure required environment variables are set before initializing services
if not all([PROJECT_ID, LOCATION, MODEL_NAME]):
  raise EnvironmentError(
    "Required environment variables for services are not set. Please set PROJECT_ID, LOCATION, and MODEL_NAME."
  )

guideline_service = GuidelineService(project_id=PROJECT_ID, location=LOCATION, model_name=MODEL_NAME)
eval_service = EvalService(project_id=PROJECT_ID, location=LOCATION, model_name=MODEL_NAME)


# --- Tool Definitions ---
async def append_to_list_tool(key: str, value: Any, tool_context: ToolContext) -> str:
  """Appends a value to a list in the session state."""
  if key not in tool_context.state:
    tool_context.state[key] = []
  if not isinstance(tool_context.state[key], list):
    raise TypeError(f"State entry for key '{key}' is not a list.")

  # If the value is a Pydantic model, convert it to a dict for JSON serialization
  if hasattr(value, "model_dump"):
    value = value.model_dump()

  tool_context.state[key].append(value)
  logging.info("Appended to state key %s", key)
  return f"Successfully appended to {key}."


async def save_plan_to_state_tool(
  guideline_files: List[str],
  asset_files: List[str],
  tool_context: ToolContext,
  additional_guidance: Optional[str] = None,
) -> str:
  """Saves the evaluation plan to the session state."""
  tool_context.state["guideline_files"] = guideline_files
  tool_context.state["asset_files"] = asset_files
  tool_context.state["additional_guidance"] = additional_guidance or ""
  logging.info(
    "Saved plan to state: %d guidelines, %d assets.",
    len(guideline_files),
    len(asset_files),
  )
  return "Plan saved successfully."


async def _get_latest_gcs_uri(
  filename: str,
  tool_context: ToolContext,
  bucket: storage.Bucket,
  is_user_level: bool = False,
) -> tuple[str, str]:
  """Infers the GCS URI for the latest version of a saved artifact."""
  if is_user_level:
    prefix = (
      f"{tool_context.session.app_name}/{tool_context.session.user_id}/{tool_context.session.user_id}/user:{filename}/"
    )
  else:
    prefix = f"{tool_context.session.app_name}/{tool_context.session.user_id}/{tool_context.session.id}/{filename}/"
  blobs = list(bucket.list_blobs(prefix=prefix))

  if not blobs:
    raise ValueError(f"No artifact found in GCS for filename: {filename} at prefix: {prefix}")

  latest_blob = max(blobs, key=lambda b: int(os.path.basename(b.name)))

  return f"gs://{GCS_BUCKET}/{latest_blob.name}", latest_blob.content_type


async def search_artifacts_tool(tool_context: ToolContext) -> dict[str, list[str]]:
  """Lists all available user-level artifacts (guidelines and assets)."""
  all_artifacts = await tool_context.list_artifacts()
  user_artifacts = [
    name.replace("user:", "")
    for name in all_artifacts
    if name.startswith("user:") and not name.startswith("user:processed_guideline_")
  ]

  logging.info("Found %d user-level artifacts.", len(user_artifacts))
  return {"user_artifacts": user_artifacts}


async def get_processed_guideline(file_name: str, tool_context: ToolContext) -> Optional[Guideline]:
  """
  Retrieves the latest processed guideline output for a given guideline filename.
  Returns the Guideline object if found, otherwise None.
  """
  all_artifacts = await tool_context.list_artifacts()

  prefix_to_find = f"user:processed_guideline_{file_name}_"
  processed_guidelines = [name for name in all_artifacts if name.startswith(prefix_to_find)]

  if not processed_guidelines:
    return None

  latest_guideline_name = max(processed_guidelines)
  logging.info("Found latest processed guideline: %s", latest_guideline_name)

  guideline_part = await tool_context.load_artifact(latest_guideline_name)
  if guideline_part and guideline_part.inline_data:
    guideline_json = guideline_part.inline_data.data
    guideline_data = json.loads(guideline_json)
    return Guideline.model_validate(guideline_data)

  return None


async def guideline_processor_tool(file_name: str, tool_context: ToolContext) -> Dict[str, Any]:
  """
  Processes a single guideline file, checking for a pre-processed version first.
  Returns a dictionary containing the guideline data and a flag indicating if it was pre-processed.
  """
  logging.info(f"Processing guideline: {file_name}")
  was_preprocessed = False

  # 1. Check for a pre-processed version
  guideline = await get_processed_guideline(file_name, tool_context)

  if guideline:
    was_preprocessed = True
    logging.info(f"Found pre-processed version for {file_name}.")
  else:
    # 2. If not found, process from scratch
    logging.info(f"No pre-processed version found for {file_name}. Processing from scratch.")
    if not GCS_BUCKET:
      raise ValueError("GCS_BUCKET environment variable is not set.")

    storage_client = storage.Client()
    bucket = storage_client.bucket(GCS_BUCKET)
    gcs_uri, mime_type = await _get_latest_gcs_uri(file_name, tool_context, bucket, is_user_level=True)

    logging.info("Processing guideline file: %s with MIME type: %s", gcs_uri, mime_type)

    guideline_response = await guideline_service.extract_guideline_from_doc(file_uri=gcs_uri, mime_type=mime_type)
    guideline = Guideline(
      name=guideline_response.name,
      description=guideline_response.description,
      criteria=guideline_response.criteria,
      file_uri=gcs_uri,
    )

    # Save the new result as an artifact
    timestamp = guideline_response.created_at.isoformat()
    output_artifact_name = f"processed_guideline_{file_name}_{timestamp}.json"
    json_part = Part.from_bytes(
      data=guideline.model_dump_json(indent=2).encode("utf-8"),
      mime_type="application/json",
    )
    await tool_context.save_artifact(filename=f"user:{output_artifact_name}", artifact=json_part)

  # 3. Append the result to the state list
  await append_to_list_tool("processed_guidelines", guideline, tool_context)

  return {"was_preprocessed": was_preprocessed, "guideline": guideline.model_dump()}


async def asset_evaluator_tool(
  tool_context: ToolContext,
  asset_uri: str,
  asset_id: str,
  category: str,
  asset_prompt: Optional[str] = "",
  video_reference_image_uris: Optional[List[str]] = [],
) -> str:
  """
  Evaluates a single asset against the processed guidelines in the state.
  """
  logging.info(f"Evaluating asset: {asset_uri}")
  if not GCS_BUCKET:
    raise ValueError("GCS_BUCKET environment variable is not set.")

  # The state stores guidelines as dicts, so we need to validate them back into Pydantic models
  processed_guidelines = [Guideline.model_validate(g) for g in tool_context.state.get("processed_guidelines", [])]
  additional_guidance = tool_context.state.get("additional_guidance", "")

  asset = Asset(
    asset_uri=asset_uri,
    asset_id=asset_id,
    category=Category(category.upper()),
    asset_prompt=asset_prompt or "",
    video_reference_image_uris=video_reference_image_uris or [],
  )

  storage_client = storage.Client()
  bucket = storage_client.bucket(GCS_BUCKET)

  # Resolve the main asset URI
  asset.asset_uri, _ = await _get_latest_gcs_uri(asset.asset_uri, tool_context, bucket, is_user_level=True)

  # Resolve all reference image URIs concurrently
  if asset.video_reference_image_uris:
    ref_tasks = [
      _get_latest_gcs_uri(ref, tool_context, bucket, is_user_level=True) for ref in asset.video_reference_image_uris
    ]
    resolved_refs = await asyncio.gather(*ref_tasks)
    asset.video_reference_image_uris = [uri for uri, _ in resolved_refs]

  logging.info(
    "Evaluating asset {%s} using guidelines {%s} and additional guidance {%s}",
    asset.model_dump_json(),
    "".join([g.model_dump_json() for g in processed_guidelines]),
    additional_guidance,
  )

  # Call the evaluation service
  evaluation = await asyncio.to_thread(
    eval_service.evaluate_asset,
    asset=asset,
    guidelines=processed_guidelines,
    additional_guidance=additional_guidance,
  )

  logging.info(
    "Received evaluation result for asset {%s}: %s",
    asset.asset_id,
    evaluation.model_dump_json(),
  )

  # Save the result as an artifact
  timestamp = datetime.now(timezone.utc).isoformat()
  eval_artifact_name = f"eval_{asset.asset_id}_{timestamp}.json"
  eval_part = Part.from_bytes(
    data=evaluation.model_dump_json(indent=2).encode("utf-8"),
    mime_type="application/json",
  )
  await tool_context.save_artifact(filename=eval_artifact_name, artifact=eval_part)

  # Append result to state
  await append_to_list_tool("evaluation_results", evaluation, tool_context)

  return f"Successfully evaluated asset: {asset_uri}"


async def format_guideline_tool(guideline: dict) -> str:
  """Formats a Guideline dictionary into a Markdown table."""
  guideline_obj = Guideline.model_validate(guideline)
  headers = ["Severity", "Criterion ID", "Criterion Value"]
  table = [f"| {' | '.join(headers)} |", f"| {' | '.join(['---'] * len(headers))} |"]

  for criterion in guideline_obj.criteria:
    severity = criterion.severity
    severity_icon = "🛑 " if severity == Severity.BLOCKER else "⚠️ "
    row = [f"{severity_icon} {severity.value}", criterion.name, criterion.criterion_value]
    table.append(f"| {' | '.join(row)} |")

  return "\n".join(table)


async def format_asset_evaluation_tool(tool_context: ToolContext) -> str:
  """
  Formats the latest AssetEvaluation result from the session state into a Markdown table.
  """
  evaluation_results = tool_context.state.get("evaluation_results")
  if not evaluation_results or not isinstance(evaluation_results, list):
    return "No evaluation results found to format."

  latest_evaluation = evaluation_results[-1]
  # The state stores the evaluation as a dict, so validate it back into a model
  asset_evaluation = AssetEvaluation.model_validate(latest_evaluation)

  headers = ["Guideline", "Criterion", "Question", "Verdict", "Justification"]
  table = [f"| {' | '.join(headers)} |", f"| {' | '.join(['---'] * len(headers))} |"]

  verdict_icons = {"yes": "✅", "no": "❌", "n/a": "➖"}

  for gv in asset_evaluation.guideline_verdicts:
    guideline_id = gv.guideline_id
    for verdict in gv.verdicts:
      v_str = f"{verdict_icons.get(verdict.verdict, '')} {verdict.verdict}"
      row = [
        guideline_id,
        verdict.criterion_id,
        verdict.question,
        v_str,
        verdict.justification,
      ]
      table.append(f"| {' | '.join([str(item) for item in row])} |")

  return "\n".join(table)
