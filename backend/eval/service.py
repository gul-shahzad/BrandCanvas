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

"""Provides a service for the multimodal evaluation of generated media.

This module assesses how well generated images and videos adhere to source
prompts and brand guidelines. Its core methodology relies on a compliance-based,
Yes/No questioning framework, using Google's "Gecko" model on the Vertex AI Eval
Service as a rubric-based, interpretable auto-rater.

For more background, refer to:
- https://arxiv.org/abs/2404.16820
- https://cloud.google.com/blog/products/ai-machine-learning/evaluate-your-gen-media-models-on-vertex-ai

The core evaluation techniques include:

-   **Davidsonian Scene Graph (DSG) Analysis:** Evaluates prompt fidelity by
    decomposing a text prompt into a structured set of semantic components
    (e.g., objects, attributes, actions, spatial relationships). This serves as
    a verifiable checklist to measure how accurately the media's content
    reflects the prompt.
    -   **General Quality & Mistakes (GQM) Evaluation:** In addition to
        prompt fidelity, this analysis also assesses the general technical and
        aesthetic quality of the media. It generates rubrics to check for
        common AI artifacts and errors like unnatural movement, object
        permanence issues, and visual glitches.
    Refer to https://arxiv.org/abs/2310.18235 and https://google.github.io/dsg/
    for additional information.

-   **Brand Alignment Scorecard (BAS):** A novel methodology that adapts the
    principle of semantic prompt decomposition for brand compliance evaluation.
    In a manner analogous to how DSG analyzes creative prompts, BAS deconstructs
    high-level brand guidelines into a granular rubric of specific, weighted
    criteria, enabling a systematic and objective assessment of brand alignment.

"""

#  pylint: disable=logging-fstring-interpolation
#  pylint: disable=broad-exception-caught

import asyncio
import concurrent.futures
import functools
import hashlib
import json
import logging
import mimetypes
import re
import time
from typing import Literal

import numpy as np
import pandas as pd
import vertexai
from google.api_core import exceptions
from vertexai.generative_models import GenerativeModel
from vertexai.preview.evaluation import (
  CustomOutputConfig,
  EvalTask,
  PointwiseMetric,
  RubricBasedMetric,
  RubricGenerationConfig,
)

from backend.core.config import settings
from backend.core.database import AsyncSessionLocal
from backend.core.models import (
  AssetEvaluation,
  Campaign,
  CampaignEvaluationResult,
  Criterion,
  CriterionRubric,
  CriterionVerdict,
  Guideline,
  GuidelineVerdict,
  Severity,
)
from backend.core.repositories import GeneratedRubricRepository

logger = logging.getLogger(__name__)

CRITERIA_FILTERING_PROMPT = """
You are an expert at interpreting brand guidelines for media assets.
Your task is to filter a list of brand criteria and only keep the ones that are relevant to the specific asset type provided.

**Instructions:**
1.  Review the asset type (e.g., "image", "video").
2.  Analyze the list of all available brand criteria.
3.  Identify which criteria are applicable to the given asset type. For example, criteria about "voiceover" or "pacing" are only relevant for "video", not "image". Criteria about "color palette" or "logo placement" could be relevant for both.
4.  Return a JSON object containing a single key, "relevant_criterion_ids", which is a list of the `criterion_id` strings for only the relevant criteria.

**Asset Type:**
{asset_type}

**All Brand Criteria:**
```json
{criteria_json}
```

**Output:**
"""

DSG_RUBRIC_GENERATION_PROMPT = """
You are an expert quality assurance tester for AI-generated media.
Given a source prompt, your task is to create a set of precise Yes/No questions to check for two things:
1.  **Prompt Fidelity (DSG):** Is each key component of the source prompt present in the asset? This is for a Davidsonian Scene Graph (DSG) analysis.
2.  **General Quality (GQM):** Is the asset technically and aesthetically well-made, and free of common AI mistakes? This is for a General Quality & Mistakes (GQM) evaluation.

**Instructions:**

**Part 1: Prompt Fidelity Questions (DSG)**
IMPORTANT: Skip this step if the prompt is "Uploaded by user", "Visual asset without source prompt" or similar generic text.
- Analyze the source prompt and break it down into its key components.
- In the JSON output, create a "keywords" string where each component is enclosed in numbered brackets, like `{{1}}[component]`.
- Generate multiple Yes/No questions for each identified component.

**Part 2: General Quality Questions (GQM)**
- Generate additional Yes/No questions that address the following general quality dimensions:
  - **Object Permanence & Consistency:** Do objects or characters maintain a consistent appearance, position, and presence? Crucially, do characters or key objects unnaturally disappear, reappear, or teleport within what should be a continuous scene?
  - **Plausibility & Realism:** Do interactions like lighting, shadows, and basic physics appear natural? Do people and objects interact plausibly (e.g., not passing through solid items)?
  - **Aesthetic Quality:** Is the asset free of obvious visual glitches, artifacts, or excessive blur? Is the scene free of unnatural "morphing" (e.g., one object distorting into another, or one person's features blending into a different person)?
  - **Natural Movement (for video):** Is movement fluid and not distorted? If people are present, do they move naturally? Specifically, are transitions between actions (e.g., from walking to sitting, or standing to interacting) shown completely and plausibly? Or do characters "pop" or "snap" instantly from one pose or location to another (e.g., appearing suddenly in a chair instead of the action of sitting down)?

**Formatting Rules:**
- All questions must be phrased so that a "Yes" answer indicates compliance or high quality.
- The "answer" for all questions must be "yes" as this reflects the ground truth of what was requested in the prompt and the expected level of quality.
- Your output must be a single JSON object in the exact format shown in the example.

===
**EXAMPLE:**

**Source Prompt:** A close-up of a luxurious gold watch with a leather strap on a man's wrist.

**Answer:**
{{
  "keywords": "A {{1}}[close-up] of a {{2}}[luxurious] {{3}}[gold] watch with a {{4}}[leather strap] on a {{5}}[man's wrist].",
  "qas": [
    {{
      "criterion_id": "prompt-component-1",
      "question": "Is the image a close-up shot?",
      "justification": "DSG: The source prompt explicitly states a 'close-up' ({{1}}).",
      "answer": "yes"
    }},
    {{
      "criterion_id": "prompt-component-3",
      "question": "Is the watch case made of gold?",
      "justification": "DSG: The source prompt explicitly states the watch is 'gold' ({{3}}).",
      "answer": "yes"
    }},
    {{
      "criterion_id": "prompt-component-5",
      "question": "Is the watch displayed on a man's wrist?",
      "justification": "DSG: The source prompt specifies a 'man's wrist' ({{5}}).",
      "answer": "yes"
    }},
    {{
      "criterion_id": "gqm-artifacts",
      "question": "Is the image free of noticeable visual artifacts, distortions, or glitches?",
      "justification": "GQM: Checks for general aesthetic quality and common AI generation errors.",
      "answer": "yes"
    }},
    {{
      "criterion_id": "gqm-lighting",
      "question": "Are the lighting and shadows on the watch and wrist plausible and consistent?",
      "justification": "GQM: Checks for physical realism and plausibility.",
      "answer": "yes"
    }}
  ]
}}
===

**Source Prompt:**
{source_prompt}

**Answer:**
"""

BAS_RUBRIC_GENERATION_PROMPT = """
Given a brand guideline with multiple criteria and additional free-text guidance, your task is to create a set of precise Yes/No questions to check for compliance. This is for a Brand Alignment Scorecard (BAS).

Generate a list of Yes/No questions based on both the brand criteria and the additional guidance provided.
Crucially, all questions must be phrased so that a "Yes" answer indicates compliance. For example, for a negative rule like "Avoid beaches", the question should be "Is the setting something other than a beach?".
The "answer" for each question must be "yes", as it represents the ground truth for compliance. For any question derived from a BLOCKER severity criterion, the "answer" MUST be "yes".

Your output must be a JSON object in the exact format shown in the example.

===
**EXAMPLE:**

**Brand Guideline Criteria to Enforce:**
- cr-logo-visible (Severity: BLOCKER): When a logo is present, it must be clearly visible and unobscured.
- cr-background-style (Severity: WARNING): The background should be simple and not distracting.
**Additional Guidance:**
Avoid showing any text other than the brand logo. Do not show the product in a beach setting.

**Answer:**
{{
  "qas": [
    {{
      "criterion_id": "cr-logo-visible",
      "question": "If a logo is present in the image, is it clearly visible and unobscured?",
      "justification": "This is a BLOCKER requirement from the brand guidelines (cr-logo-visible). An image without a logo is not in violation, but if a logo exists, it must be visible.",
      "answer": "yes"
    }},
    {{
      "criterion_id": "cr-background-style",
      "question": "Is the background simple and not distracting?",
      "justification": "This is a WARNING requirement from the brand guidelines (cr-background-style).",
      "answer": "yes"
    }},
    {{
      "criterion_id": "additional-guidance-text",
      "question": "Is the image free of any text other than the official brand logo?",
      "justification": "This is a requirement from the additional guidance. 'Yes' indicates compliance.",
      "answer": "yes"
    }},
    {{
      "criterion_id": "additional-guidance-setting",
      "question": "Is the product shown in a setting other than a beach?",
      "justification": "This is a requirement from the additional guidance. 'Yes' indicates compliance.",
      "answer": "yes"
    }}
  ]
}}
===

**BRAND GUIDELINE CRITERIA TO ENFORCE:**
{criteria}

**ADDITIONAL GUIDANCE (e.g., negative prompts):**
{additional_guidance}

**Answer:**
"""

RUBRIC_VALIDATOR_PROMPT = """
# Instructions
Analyze the visual asset (image or video) below carefully. For each question, provide a verdict of "Yes", "No", or "N/A" (Not Applicable) and a brief justification for your choice, based on the visual content.

- "Yes" means the asset complies with the question's statement.
- "No" means the asset does not comply.
- "N/A" means the question is not applicable to the asset (e.g., a question about logo visibility for an image with no logo).
- "Justification" should be a concise explanation (1-2 sentences) of why you chose the verdict.

Your output MUST be a single JSON object containing a list of "verdicts". Each item in the list should be an object with "question", "verdict", and "justification".

{rubrics}

# Visual Asset
{response}

# Output Format
{{
  "verdicts": [
    {{
      "question": "Question Text",
      "verdict": "Yes|No|N/A",
      "justification": "Brief explanation for the verdict"
    }}
  ]
}}

# Output
"""

_QUESTION_BLOCK_REGEX = re.compile(r"<question>(.*?)</question>", re.DOTALL)
_QUESTION_REGEX = re.compile(r"Question:(.*?)Verdict:", re.DOTALL | re.IGNORECASE)
_VERDICT_REGEX = re.compile(r"Verdict:\s*(Yes|No|N/A)", re.IGNORECASE)
_JUSTIFICATION_REGEX = re.compile(r"Justification:(.*)", re.DOTALL | re.IGNORECASE)


def _parse_json_to_rubrics(json_response: str):
  """Custom parsing function for the rubric generation step (Yes/No)."""
  clean_response = re.sub(r"(.*```json|```.*)", "", json_response.strip(), flags=re.DOTALL)
  try:
    data = json.loads(clean_response)
    rubrics = []
    rubrics_for_validator = []
    for qa in data.get("qas", []):
      record = CriterionRubric(
        criterion_id=qa.get("criterion_id", "unknown"),
        question=qa["question"],
        gt_answer=qa.get("answer", "yes").lower(),
        gt_justification=qa.get("justification", ""),
        guideline_id="",  # Will be populated later
      )
      rubrics.append(record)
      rubrics_for_validator.append(f"<question>{record.question}</question>")
    return {
      "questions": "\n".join(rubrics_for_validator),
      "rubrics_internal": rubrics,
    }
  except (json.JSONDecodeError, KeyError) as e:
    logger.exception(f"Error parsing rubric generation JSON: {clean_response}")
    return {"questions": f"Error: {e}", "rubrics_internal": []}


def _parse_validator_results(results: list[str]):
  """
  Custom parsing function for the rubric validation step.
  It can handle both JSON and the legacy text format.
  """
  verdicts = {}
  for result in results:
    try:
      # Try parsing as JSON first
      clean_response = re.sub(r"(.*```json|```.*)", "", result.strip(), flags=re.DOTALL)
      data = json.loads(clean_response)
      for verdict_data in data.get("verdicts", []):
        question = verdict_data.get("question", "").strip().lower()
        if question:
          verdicts[question] = {
            "verdict": verdict_data.get("verdict", "no verdict").strip().lower(),
            "justification": verdict_data.get("justification", "").strip(),
          }
    except (json.JSONDecodeError, AttributeError):
      # Fallback to regex parsing for backward compatibility or malformed JSON
      logger.warning(f"Could not parse validator result as JSON, falling back to regex: {result}")
      question_blocks = _QUESTION_BLOCK_REGEX.findall(result)
      for block in question_blocks:
        question_match = _QUESTION_REGEX.search(block)
        verdict_match = _VERDICT_REGEX.search(block)
        justification_match = _JUSTIFICATION_REGEX.search(block)

        if question_match and verdict_match and justification_match:
          question = question_match.group(1).strip().lower()
          verdict = verdict_match.group(1).strip().lower()
          justification = justification_match.group(1).strip()

          verdicts[question] = {
            "verdict": verdict,
            "justification": justification,
          }

  return {"verdicts": verdicts}


def _compute_scores_from_result(df: pd.DataFrame, guideline: Guideline | None = None):
  """Computes final scores and verdicts from the evaluation result table."""
  scores = []
  criterion_verdicts = []

  severity_map = {c.criterion_id: c.severity for c in guideline.criteria} if guideline else {}

  for _, row in df.iterrows():
    verdicts = row.get("gecko_metric/verdicts", {})
    rubrics = row.get("rubrics_internal", [])

    for rubric in rubrics:
      verdict_dict = verdicts.get(rubric.question.lower(), {})
      verdict = verdict_dict.get("verdict", "no verdict")
      justification = verdict_dict.get("justification", rubric.gt_justification)  # backwards compatibility

      gt_answer = rubric.gt_answer
      if severity_map.get(rubric.criterion_id) == Severity.BLOCKER:
        gt_answer = "yes"

      criterion_verdicts.append(
        CriterionVerdict(
          guideline_id=rubric.guideline_id,
          criterion_id=rubric.criterion_id,
          question=rubric.question,
          gt_answer=gt_answer,
          gt_justification=rubric.gt_justification,
          verdict=verdict,
          justification=justification,
        )
      )

      if verdict == "n/a":
        continue

      score = 1.0 if verdict == gt_answer else 0.0
      scores.append(score)

  mean_score = np.mean(scores) if scores else -1.0
  return mean_score, criterion_verdicts


class EvalService:
  """Evaluation service."""

  def __init__(self, project_id: str, location: str, model_name: str, batch_size: int = 50):
    vertexai.init(project=project_id, location=location)
    self.model_name = model_name
    self.gecko_metric = RubricBasedMetric(
      generation_config=None,  # Provided dynamically per-run
      critique_metric=PointwiseMetric(
        metric="gecko_metric",
        metric_prompt_template=RUBRIC_VALIDATOR_PROMPT,
        custom_output_config=(
          CustomOutputConfig(
            return_raw_output=True,
            parsing_fn=_parse_validator_results,
          )
        ),
      ),
    )
    self.batch_size = batch_size
    # Use a faster, cheaper model for the filtering step
    self.filtering_model = GenerativeModel(self.model_name)

    self._local_rubric_cache: dict[str, list[CriterionRubric]] = {}

  def _get_asset_type(self, asset_uri: str) -> Literal["video", "image", "unknown"]:
    """Determines if the asset is a video or image based on MIME type."""
    mime_type = get_mime_type(asset_uri)
    if mime_type.startswith("video/"):
      return "video"
    if mime_type.startswith("image/"):
      return "image"
    return "unknown"

  def _filter_relevant_criteria(self, all_criteria: list[Criterion], asset_type: str) -> list[Criterion]:
    """Uses an LLM to filter a list of criteria to only those relevant to the asset type."""
    if not all_criteria or asset_type == "unknown":
      return all_criteria

    # Create a JSON representation of the criteria for the prompt
    criteria_dict_list = [
      {"criterion_id": c.criterion_id, "criterion_value": c.criterion_value, "severity": c.severity.name}
      for c in all_criteria
    ]
    criteria_json = json.dumps(criteria_dict_list, indent=2)

    prompt = CRITERIA_FILTERING_PROMPT.format(asset_type=asset_type, criteria_json=criteria_json)

    try:
      response = self.filtering_model.generate_content(prompt)
      clean_response = re.sub(r"(.*```json|```.*)", "", response.text.strip(), flags=re.DOTALL)
      result_json = json.loads(clean_response)
      relevant_ids = set(result_json.get("relevant_criterion_ids", []))

      if not relevant_ids:
        logger.warning("Criteria filtering returned no relevant IDs. Proceeding with all criteria.")
        return all_criteria

      filtered_criteria = [c for c in all_criteria if c.criterion_id in relevant_ids]
      logger.info(
        f"Filtered criteria for asset type '{asset_type}'. "
        f"Original count: {len(all_criteria)}, New count: {len(filtered_criteria)}"
      )
      return filtered_criteria
    except (json.JSONDecodeError, exceptions.GoogleAPICallError) as e:
      logger.exception(f"Error during criteria filtering LLM call: {e}. Proceeding with all criteria.")
      return all_criteria  # Fallback to using all criteria in case of error

  def _generate_cache_key(self, guideline_id: str, criteria: list[Criterion], additional_guidance: str) -> str:
    """Generates a deterministic hash key for rubrics caching."""
    # Serialize criteria to a stable string
    criteria_dicts = [c.model_dump(mode="json") for c in criteria]
    criteria_dicts.sort(key=lambda x: x["criterion_id"])
    criteria_str = json.dumps(criteria_dicts, sort_keys=True)

    # Combine all factors
    content = f"{guideline_id}|{criteria_str}|{additional_guidance}"
    return hashlib.md5(content.encode()).hexdigest()

  async def _get_cached_rubrics(self, cache_key: str) -> list[CriterionRubric] | None:
    """Retrieves rubrics from local cache or Database."""

    # 1. Check local cache
    if cache_key in self._local_rubric_cache:
      logger.debug(f"Rubric cache hit (local): {cache_key}")
      return self._local_rubric_cache[cache_key]

    # 2. Check Database
    try:
      session = None
      if settings.DATABASE_TYPE == "postgres":
        session = AsyncSessionLocal()

      try:
        repo = GeneratedRubricRepository(session)
        data = await repo.get(cache_key)

        if data:
          rubrics_data = data.get("rubrics", [])
          rubrics = [CriterionRubric(**r) for r in rubrics_data]

          # Update local cache
          self._local_rubric_cache[cache_key] = rubrics
          logger.debug(f"Rubric cache hit (DB): {cache_key}")
          return rubrics
      finally:
        if session:
          await session.close()

    except Exception as e:
      logger.warning(f"Failed to read from DB rubric cache: {e}")

    return None

  async def _save_rubrics_to_cache(
    self,
    cache_key: str,
    rubrics: list[CriterionRubric],
    guideline_id: str,
    criteria: list[Criterion],
    additional_guidance: str,
  ):
    """Saves rubrics to local cache and Database."""

    # 1. Update local cache
    self._local_rubric_cache[cache_key] = rubrics

    # 2. Save to Database
    try:
      session = None
      if settings.DATABASE_TYPE == "postgres":
        session = AsyncSessionLocal()

      try:
        repo = GeneratedRubricRepository(session)
        data = {
          "guideline_id": guideline_id,
          "rubrics": [r.model_dump(mode="json") for r in rubrics],
          "additional_guidance": additional_guidance,
          "criteria_ids": [c.criterion_id for c in criteria],
        }

        await repo.set(cache_key, data)
        logger.debug(f"Saved rubrics to DB cache: {cache_key}")
      finally:
        if session:
          await session.close()

    except Exception as e:
      logger.warning(f"Failed to save rubrics to DB cache: {e}")

  async def _get_bas_rubrics(
    self,
    guideline_id: str,
    criteria: list[Criterion],
    additional_guidance: str,
    prompt_template: str,
    prompt_params: dict,
    asset_uri: str,
  ) -> list[CriterionRubric]:
    """
    Orchestrates retrieving BAS rubrics: checks cache, generates if missing, fills cache.
    Returns (score, rubrics). Note: score is 0.0 if retrieved from cache as no eval happened yet.
    """
    cache_key = self._generate_cache_key(guideline_id, criteria, additional_guidance)

    # Try to get from cache
    cached_rubrics = await self._get_cached_rubrics(cache_key)
    if cached_rubrics:
      return cached_rubrics

    # If missing, generate them using the existing mechanism
    logger.info(f"Generating fresh rubrics for guideline {guideline_id} (cache miss)")
    rubric_gen_config = RubricGenerationConfig(
      prompt_template=prompt_template.format(**prompt_params),
      parsing_fn=_parse_json_to_rubrics,
      model=GenerativeModel(self.model_name),
    )
    self.gecko_metric.generation_config = rubric_gen_config

    try:
      # Create dummy dataset for generation
      generated_video_json_str = create_multimodal_json_string([asset_uri])
      eval_dataset = pd.DataFrame([{"asset": generated_video_json_str}])

      loop = asyncio.get_running_loop()
      eval_dataset_with_rubrics = await loop.run_in_executor(
        None, functools.partial(self.gecko_metric.generate_rubrics, eval_dataset)
      )

      if eval_dataset_with_rubrics.empty or "rubrics_internal" not in eval_dataset_with_rubrics.columns:
        logger.warning("No rubrics were generated.")
        return []

      generated_rubrics = eval_dataset_with_rubrics.at[0, "rubrics_internal"]

      # Tag with guideline_id
      for r in generated_rubrics:
        r.guideline_id = guideline_id

      # Cache them
      await self._save_rubrics_to_cache(cache_key, generated_rubrics, guideline_id, criteria, additional_guidance)

      return generated_rubrics

    except Exception as e:
      logger.exception(f"Error generating rubrics for {guideline_id}: {e}")
      return []

  async def evaluate_asset(
    self,
    asset_id: str,
    asset_uri: str,
    description: str,
    guidelines: list[Guideline],
    additional_guidance: str = "",
  ) -> AssetEvaluation:
    """Evaluates a single visual asset against a set of guidelines using the Vertex AI Eval Service."""
    logger.info(f"Processing asset: {asset_id} ({asset_uri})")
    source_prompt = description or "Visual asset without source prompt"
    guideline_verdicts = []
    guideline_scores = []
    asset_type = self._get_asset_type(asset_uri)
    loop = asyncio.get_running_loop()

    # Step 1: Evaluate for DSG + GQM (Prompt Adherence & Quality)
    dsg_score, dsg_verdicts = await loop.run_in_executor(
      None,
      functools.partial(
        self._run_evaluation_task,
        prompt_template=DSG_RUBRIC_GENERATION_PROMPT,
        prompt_params={"source_prompt": source_prompt},
        asset_uri=asset_uri,
        guideline_id="dsg_prompt_adherence",
      ),
    )
    guideline_verdicts.append(
      GuidelineVerdict(
        guideline_id="dsg_prompt_adherence",
        mean_score=dsg_score,
        verdicts=dsg_verdicts,
      )
    )
    if dsg_score != -1:
      guideline_scores.append(dsg_score)

    # Step 2: Evaluate for BAS (Guideline Compliance) for each guideline
    for guideline in guidelines:
      if not guideline.criteria:
        logger.warning(f"Guideline {guideline.guideline_id} has no criteria, skipping.")
        continue

      # Filter criteria to relevant ones if over self.batch_size
      relevant_criteria = guideline.criteria

      if len(guideline.criteria) > self.batch_size:
        relevant_criteria = self._filter_relevant_criteria(guideline.criteria, asset_type)

      # Create a temporary guideline object with only the relevant criteria for this evaluation run
      filtered_guideline = guideline.model_copy(update={"criteria": relevant_criteria})

      criteria_str = "\n".join(
        [f"- {c.criterion_id} (Severity: {c.severity.name}): {c.criterion_value}" for c in filtered_guideline.criteria]
      )

      # For BAS, we try to get cached rubrics first
      bas_rubrics = await self._get_bas_rubrics(
        guideline_id=filtered_guideline.guideline_id,
        criteria=relevant_criteria,
        additional_guidance=additional_guidance or "None",
        prompt_template=BAS_RUBRIC_GENERATION_PROMPT,
        prompt_params={
          "criteria": criteria_str,
          "additional_guidance": additional_guidance or "None",
        },
        asset_uri=asset_uri,
      )

      if not bas_rubrics:
        logger.warning(f"Failed to get/generate rubrics for {filtered_guideline.guideline_id}")
        guideline_verdicts.append(
          GuidelineVerdict(
            guideline_id=filtered_guideline.guideline_id,
            mean_score=0.0,
            verdicts=[],
          )
        )
        guideline_scores.append(0.0)
        continue

      bas_score, bas_verdicts = await loop.run_in_executor(
        None,
        functools.partial(
          self._run_evaluation_task,
          prompt_template=BAS_RUBRIC_GENERATION_PROMPT,
          prompt_params={
            "criteria": criteria_str,
            "additional_guidance": additional_guidance or "None",
          },
          asset_uri=asset_uri,
          guideline_id=filtered_guideline.guideline_id,
          guideline=filtered_guideline,
          precomputed_rubrics=bas_rubrics,
        ),
      )
      guideline_verdicts.append(
        GuidelineVerdict(
          guideline_id=filtered_guideline.guideline_id,
          mean_score=bas_score,
          verdicts=bas_verdicts,
        )
      )
      if bas_score != -1:
        guideline_scores.append(bas_score)

    # Step 3: Finalize evaluation
    asset_final_score = np.mean(guideline_scores) if guideline_scores else 0
    return AssetEvaluation(
      asset_id=asset_id,
      description=source_prompt,
      guideline_verdicts=guideline_verdicts,
      final_score=asset_final_score,
    )

  def _run_batch_evaluation(self, batch: list, eval_dataset_with_rubrics: pd.DataFrame) -> pd.DataFrame | None:
    """Runs evaluation for a single batch of rubrics with retry logic."""
    max_retries = 2
    backoff_factor = 2
    initial_delay = 2

    batch_dataset = eval_dataset_with_rubrics.copy()
    batch_dataset.at[0, "rubrics_internal"] = batch
    eval_task = EvalTask(dataset=batch_dataset, metrics=[self.gecko_metric])

    for attempt in range(max_retries):
      try:
        eval_result = eval_task.evaluate(response_column_name="asset", retry_timeout=600)
        logger.info(f"Successfully evaluated batch with {len(batch)} rubrics on attempt {attempt + 1}.")
        return eval_result.metrics_table
      except (exceptions.ResourceExhausted, exceptions.DeadlineExceeded) as e:
        if attempt < max_retries - 1:
          delay = initial_delay * (backoff_factor**attempt)
          logger.warning(
            f"Retryable error on batch, attempt {attempt + 1}/{max_retries}. Retrying in {delay} seconds. Error: {e}"
          )
          time.sleep(delay)
        else:
          logger.error(f"Failed to evaluate batch after {max_retries} attempts. Error: {e}")
          return None
      except Exception as e:
        logger.error(f"An unexpected error occurred on batch attempt {attempt + 1}: {e}")
        return None
    return None

  def _run_evaluation_task(
    self,
    prompt_template: str,
    prompt_params: dict,
    asset_uri: str,
    guideline_id: str,
    guideline: Guideline | None = None,
    precomputed_rubrics: list[CriterionRubric] | None = None,
  ):
    """Helper to configure and run a single EvalTask by separating rubric generation from validation."""
    rubric_gen_config = RubricGenerationConfig(
      prompt_template=prompt_template.format(**prompt_params),
      parsing_fn=_parse_json_to_rubrics,
      model=GenerativeModel(self.model_name),
    )
    self.gecko_metric.generation_config = rubric_gen_config

    try:
      generated_video_json_str = create_multimodal_json_string([asset_uri])
      eval_dataset = pd.DataFrame([{"asset": generated_video_json_str}])

      if precomputed_rubrics:
        logging.info("Using precomputed rubrics for evaluation: %r.", precomputed_rubrics)
        eval_dataset_with_rubrics = eval_dataset.copy()
        eval_dataset_with_rubrics["rubrics_internal"] = [precomputed_rubrics]
      else:
        logging.info("Generating rubrics...")
        eval_dataset_with_rubrics = self.gecko_metric.generate_rubrics(eval_dataset)
        logging.info("Rubrics generated: %r", eval_dataset_with_rubrics)

      if eval_dataset_with_rubrics.empty or "rubrics_internal" not in eval_dataset_with_rubrics.columns:
        logger.warning("No rubrics were generated. Skipping evaluation.")
        return 0.0, []

      all_rubrics = eval_dataset_with_rubrics.at[0, "rubrics_internal"]
      if not all_rubrics:
        logger.warning("Rubrics list is empty. Skipping evaluation.")
        return 0.0, []

      rubric_batches = [all_rubrics[i : i + self.batch_size] for i in range(0, len(all_rubrics), self.batch_size)]
      all_metrics_tables = []

      with concurrent.futures.ThreadPoolExecutor() as executor:
        future_to_batch = {
          executor.submit(self._run_batch_evaluation, batch, eval_dataset_with_rubrics): batch
          for batch in rubric_batches
        }
        for future in concurrent.futures.as_completed(future_to_batch):
          try:
            result_table = future.result()
            if result_table is not None:
              all_metrics_tables.append(result_table)
          except Exception as exc:
            logger.error(f"A batch generated an exception: {exc}")

      if not all_metrics_tables:
        metrics_table = pd.DataFrame()
      else:
        metrics_table = pd.concat(all_metrics_tables, ignore_index=True)

      logging.info("Aggregated evaluation results: %r", metrics_table)

      # Post-process results: tag rubrics with the correct guideline_id
      if not metrics_table.empty and "rubrics_internal" in metrics_table.columns:
        for row_index in metrics_table.index:
          new_rubrics = [
            CriterionRubric(
              guideline_id=guideline_id,
              criterion_id=row.criterion_id,
              question=row.question,
              gt_answer=row.gt_answer,
              gt_justification=row.gt_justification,
            )
            for row in metrics_table.loc[row_index, "rubrics_internal"]
          ]
          metrics_table.at[row_index, "rubrics_internal"] = new_rubrics

      return _compute_scores_from_result(metrics_table, guideline)
    except Exception:
      logger.exception(f"Error during EvalTask for guideline '{guideline_id}'")
      return 0.0, []

  async def evaluate(self, campaign: Campaign) -> CampaignEvaluationResult:
    """
    Evaluates a list of visual assets against a dynamic set of guidelines.
    """
    logger.info("Starting campaign evaluation...")
    tasks = [
      self.evaluate_asset(
        asset_id=asset_group.id,
        asset_uri=asset_group.active_version.gcs_path,
        description=asset_group.active_version.source_prompt,
        guidelines=campaign.guidelines,
        additional_guidance=campaign.additional_guidance,
      )
      for asset_group in campaign.assets
    ]
    all_asset_evaluations = await asyncio.gather(*tasks)

    campaign_mean_score = np.mean([res.final_score for res in all_asset_evaluations]) if all_asset_evaluations else 0
    logger.info(f"Overall campaign mean score: {campaign_mean_score}")
    return CampaignEvaluationResult(
      campaign_id=campaign.campaign_id,
      mean_score=campaign_mean_score,
      results=all_asset_evaluations,
    )


def get_mime_type(file_path: str) -> str:
  """Guesses the MIME type of a file based on its extension."""
  mime_type, _ = mimetypes.guess_type(file_path)
  if not mime_type:
    if any(file_path.lower().endswith(ext) for ext in [".png"]):
      return "image/png"
    if any(file_path.lower().endswith(ext) for ext in [".jpg", ".jpeg"]):
      return "image/jpeg"
    if any(file_path.lower().endswith(ext) for ext in [".mp4", ".mov", ".avi"]):
      return "video/mp4"
    return "application/octet-stream"
  return mime_type


def create_multimodal_json_string(file_paths: list[str]) -> str:
  """
  Creates a JSON string conforming to the ContentMap.Contents protobuf
  structure that the EvalTask expects.
  """
  parts_list = []
  for path in file_paths:
    parts_list.append({"file_data": {"file_uri": path, "mime_type": get_mime_type(path)}})

  content_map_contents = {"contents": [{"parts": parts_list}]}

  return json.dumps(content_map_contents)
