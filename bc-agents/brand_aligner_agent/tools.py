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
import httpx
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Optional, List
from google.adk.tools import ToolContext
from google.cloud import storage
from google.genai.types import Part

from brand_aligner_agent.models import (
  Asset,
  AssetEvaluation,
  Category,
  EvaluationRequest,
  Guideline,
  Severity,
)

EVAL_MCP_SERVER_URL = os.getenv("EVAL_MCP_SERVER_URL")
GCS_BUCKET = os.getenv("GCS_BUCKET_NAME")


async def append_to_list_tool(key: str, value: Any, tool_context: ToolContext) -> str:
  """Appends a value to a list in the session state."""
  if key not in tool_context.state:
    tool_context.state[key] = []
  if not isinstance(tool_context.state[key], list):
    raise TypeError(f"State entry for key '{key}' is not a list.")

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
  logging.info("Saved plan to state: %d guidelines, %d assets.", len(guideline_files), len(asset_files))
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
  user_artifacts = []
  for name in all_artifacts:
    if name.startswith("user:") and not name.startswith("user:processed_guideline_"):
      user_artifacts.append(name.replace("user:", ""))

  logging.info("Found %d user-level artifacts.", len(user_artifacts))
  return {"user_artifacts": user_artifacts}


async def get_processed_guideline_tool(file_name: str, tool_context: ToolContext) -> Optional[Guideline]:
  """
  Retrieves the latest processed guideline output for a given guideline filename.
  Returns the Guideline object if found, otherwise None.
  """
  all_artifacts = await tool_context.list_artifacts()

  processed_guidelines = []
  prefix_to_find = f"user:processed_guideline_{file_name}_"

  for name in all_artifacts:
    if name.startswith(prefix_to_find):
      processed_guidelines.append(name)

  if not processed_guidelines:
    return None

  # Find the latest one by string sorting on the name
  latest_guideline_name = max(processed_guidelines)

  logging.info("Found latest processed guideline: %s", latest_guideline_name)

  # Load the artifact content
  guideline_part = await tool_context.load_artifact(latest_guideline_name)
  if guideline_part:
    guideline_json = guideline_part.inline_data.data
    guideline_data = json.loads(guideline_json)
    return Guideline.model_validate(guideline_data)

  return None


async def guideline_processor_tool(file_name: str, tool_context: ToolContext) -> Guideline:
  """
  Processes a guideline file, saves it to GCS, saves the result as an artifact,
  and returns a structured Guideline object.
  """
  if not GCS_BUCKET:
    raise ValueError("GCS_BUCKET environment variable is not set.")

  storage_client = storage.Client()
  bucket = storage_client.bucket(GCS_BUCKET)

  gcs_uri, mime_type = await _get_latest_gcs_uri(file_name, tool_context, bucket, is_user_level=True)

  logging.info("Processing guideline file: %s with MIME type: %s", gcs_uri, mime_type)

  # Process the file by calling the MCP server
  response = httpx.post(
    f"{EVAL_MCP_SERVER_URL}/process_guideline",
    json={"file_uri": gcs_uri, "mime_type": mime_type},
    timeout=300,
  )
  response.raise_for_status()
  guideline = Guideline.model_validate(response.json())

  # Save the JSON result to GCS
  timestamp = datetime.now(timezone.utc).isoformat()
  output_artifact_name = f"processed_guideline_{file_name}_{timestamp}.json"
  json_part = Part.from_bytes(
    data=json.dumps(guideline.model_dump(), indent=2).encode("utf-8"),
    mime_type="application/json",
  )
  await tool_context.save_artifact(filename=f"user:{output_artifact_name}", artifact=json_part)

  return guideline


async def asset_evaluator_tool(
  tool_context: ToolContext,
  asset_id: str,
  category: str,
  asset_prompt: Optional[str] = "",
  video_reference_image_uris: Optional[List[str]] = [],
) -> str:
  """
  Evaluates a single asset, appends the result to the state,
  and returns a confirmation message.
  """
  if not GCS_BUCKET:
    raise ValueError("GCS_BUCKET environment variable is not set.")

  # Construct the EvaluationRequest from state and arguments
  asset_filename = tool_context.state.get("loop_item")
  if not asset_filename:
    raise ValueError("Asset filename not found in state ('loop_item').")

  processed_guidelines = [Guideline.model_validate(g) for g in tool_context.state.get("processed_guidelines", [])]
  additional_guidance = tool_context.state.get("additional_guidance", "")

  asset = Asset(
    asset_uri=asset_filename,
    asset_id=asset_id,
    category=Category(category.upper()),
    asset_prompt=asset_prompt or "",
    video_reference_image_uris=video_reference_image_uris or [],
  )

  evaluationRequest = EvaluationRequest(
    guidelines=processed_guidelines,
    assets=[asset],
    additional_guidance=additional_guidance,
  )

  storage_client = storage.Client()
  bucket = storage_client.bucket(GCS_BUCKET)

  logging.info("Evaluating request: %r", evaluationRequest)

  # Resolve the main asset URI
  asset.asset_uri, _ = await _get_latest_gcs_uri(asset.asset_uri, tool_context, bucket, is_user_level=True)

  # Resolve all reference image URIs concurrently
  if asset.video_reference_image_uris:
    ref_tasks = [
      _get_latest_gcs_uri(ref_filename, tool_context, bucket, is_user_level=True)
      for ref_filename in asset.video_reference_image_uris
    ]
    resolved_refs = await asyncio.gather(*ref_tasks)
    asset.video_reference_image_uris = [uri for uri, _ in resolved_refs]

  logging.info(
    "Evaluating asset {%s} using guidelines {%s} and additional guidance {%s}",
    asset.model_dump_json(),
    "".join([g.model_dump_json() for g in evaluationRequest.guidelines]),
    evaluationRequest.additional_guidance,
  )

  # Call the MCP server with the now-resolved GCS URIs for a single asset
  response = httpx.post(
    f"{EVAL_MCP_SERVER_URL}/evaluate_asset",
    json=evaluationRequest.model_dump(),
    timeout=300,
  )
  response.raise_for_status()
  evaluation = AssetEvaluation.model_validate(response.json())

  logging.info(
    "Received evaluation result for asset {%s}: %s",
    asset.asset_id,
    evaluation.model_dump_json(),
  )

  # Save the final evaluation result as a new artifact
  timestamp = datetime.now(timezone.utc).isoformat()
  eval_artifact_name = f"eval_{asset.asset_id}_{timestamp}.json"
  eval_part = Part.from_bytes(
    data=json.dumps(evaluation.model_dump(), indent=2).encode("utf-8"),
    mime_type="application/json",
  )
  await tool_context.save_artifact(filename=eval_artifact_name, artifact=eval_part)

  # Append the result to the state
  if "evaluation_results" not in tool_context.state:
    tool_context.state["evaluation_results"] = []
  tool_context.state["evaluation_results"].append(evaluation)
  logging.info("Appended evaluation result to state key 'evaluation_results'")

  return "Asset evaluation completed and result saved."


async def format_guideline_tool(guideline: Guideline) -> str:
  """Formats a Guideline object into a Markdown table."""
  headers = ["Severity", "Criterion ID", "Criterion Value"]
  table = [f"| {' | '.join(headers)} |", f"| {' | '.join(['---'] * len(headers))} |"]

  for criterion in guideline.criteria:
    severity = criterion.severity

    severity_icon = ""
    if severity == Severity.BLOCKER:
      severity_icon = "🛑 "
    elif severity == Severity.WARNING:
      severity_icon = "⚠️ "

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
  asset_evaluation = (
    AssetEvaluation.model_validate(latest_evaluation)
    if not isinstance(latest_evaluation, AssetEvaluation)
    else latest_evaluation
  )

  headers = ["Guideline", "Criterion", "Question", "Verdict", "Justification"]
  table = [f"| {' | '.join(headers)} |", f"| {' | '.join(['---'] * len(headers))} |"]

  verdict_icons = {
    "yes": "✅",
    "no": "❌",
    "n/a": "➖",
  }

  for gv in asset_evaluation.guideline_verdicts:
    guideline_id = gv.guideline_id

    for verdict in gv.verdicts:
      criterion = verdict.criterion_id
      question = verdict.question
      v = verdict.verdict
      justification = verdict.justification
      verdict_str = f"{verdict_icons.get(v, '')} {v}"
      row = [guideline_id, criterion, question, verdict_str, justification]
      table.append(f"| {' | '.join(row)} |")

  return "\n".join(table)
