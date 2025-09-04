# Gecko multomodal eval module. Adapted from:
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_images_with_gecko.ipynb
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_videos_with_gecko.ipynb

import json
import logging
import mimetypes
import re
from collections import defaultdict
from typing import Any

import numpy as np
import vertexai
from vertexai.generative_models import GenerativeModel, Part

from backend.core.models import (
  AssetEvaluation,
  Campaign,
  CampaignEvaluationResult,
  Criterion,
  CriterionRubric,
  CriterionVerdict,
  GuidelineVerdict,
)

logger = logging.getLogger(__name__)

_QUESTION_REGEX = re.compile(r"Question:(.*?)Verdict:", re.DOTALL)
_VERDICT_REGEX = re.compile("Verdict:(.*)")
_QUESTION_BLOCK_REGEX = re.compile("<question>(.*?)</question>", re.DOTALL)

RUBRIC_GENERATION_PROMPT_TEMPLATE = """
Given a description of a visual asset (image or video) and a specific brand criterion, generate precise multiple-choice questions that verify if the asset complies with the criterion based on its description.

Your output must be a JSON object in the exact format shown in the example below. The `answer` must always be the lowercase letter of the correct choice.

===
BRAND CRITERION TO ENFORCE:
{criterion}

ADDITIONAL GUIDANCE (e.g., negative prompts):
{additional_guidance}
===

EXAMPLE:
Description: A close-up of a luxurious gold watch with a leather strap on a man's wrist.
Answer:
{{
  "keywords": "A {{1}}[close-up] of a {{2}}[luxurious] {{3}}[gold] {{4}}[watch] with a {{5}}[leather strap] on a {{6}}[man's wrist].",
  "qas": [
    {{
      "question_id": 1,
      "question": "What is the material of the watch case?",
      "choices": ["a) silver", "b) titanium", "c) gold", "d) ceramic"],
      "justification": "The watch is specified as being 'gold' ({{3}}).",
      "answer": "c"
    }},
    {{
      "question_id": 2,
      "question": "What is the strap made of?",
      "choices": ["a) metal links", "b) rubber", "c) nylon", "d) leather"],
      "justification": "The description states the watch has a 'leather strap' ({{5}}).",
      "answer": "d"
    }}
  ]
}}
===

Description:
{prompt}

Answer:
"""


RUBRIC_VALIDATOR_PROMPT_TEMPLATE = """
# Instructions
Analyze the visual asset (image or video) below carefully. For each question,
provide the letter (a, b, c, or d) that corresponds to the best answer based
on the visual content.

{rubrics}

# Output Format
<question>
Question: repeat the original question
Verdict: a|b|c|d
</question>
"""


class Evaluator:
  def __init__(self, project_id: str, location: str, model_name: str):
    self.model_name = model_name
    vertexai.init(project=project_id, location=location)
    self.model = GenerativeModel(self.model_name)

  def evaluate_asset(
    self,
    asset_id: str,
    asset_uri: str,
    description: str,
    guidelines: list,
    additional_guidance: str = "",
  ) -> AssetEvaluation:
    """
    Evaluates a single visual asset against a set of guidelines.
    """
    logger.info(f"Processing asset: {asset_id} ({asset_uri})")
    logger.info(f"Description: {description}")
    logger.info(f"Number of guidelines: {len(guidelines)}")

    # Check if description is empty
    if not description:
      logger.warning(
        f"Asset {asset_id} has no description/source_prompt. Using fallback."
      )
      description = "Visual asset without description"

    try:
      asset_part = Part.from_uri(uri=asset_uri, mime_type=get_mime_type(asset_uri))
    except Exception as e:
      logger.error(f"Error loading asset from GCS: {e}")
      raise

    # Step 1: Generate rubrics for every criterion across all guidelines
    rubrics_by_guideline = defaultdict(list)
    all_rubrics_for_asset = []
    for guideline in guidelines:
      logger.info(f"Processing guideline: {guideline.guideline_id} - {guideline.name}")
      logger.info(
        f"Number of criteria: {len(guideline.criteria) if guideline.criteria else 0}"
)
      if not guideline.criteria:
        logger.warning(f"Guideline {guideline.guideline_id} has no criteria, skipping")
        continue

      for criterion in guideline.criteria:
        logger.info(f"Generating rubrics for criterion: {criterion.criterion_id}")
        rubrics = self._generate_rubrics_for_criterion(
          description, criterion, additional_guidance
        )
        logger.info(
          f"Generated {len(rubrics)} rubrics for criterion {criterion.criterion_id}"
)
        # Map rubrics to their parent guideline
        for rubric in rubrics:
          rubric_with_ids = CriterionRubric(
            guideline_id=guideline.guideline_id, **rubric.model_dump()
          )
          rubrics_by_guideline[guideline.guideline_id].append(rubric_with_ids)
          all_rubrics_for_asset.append(rubric_with_ids)

    if not all_rubrics_for_asset:
      logger.error(
        f"No rubrics generated for asset {asset_id}. Returning empty evaluation."
      )
      return AssetEvaluation(
        asset_id=asset_id,
        description=description,
        guideline_verdicts=[],
        final_score=0,
      )

    # Step 2: Get verdicts for all rubrics in a single call
    verdicts = self._get_verdicts_for_rubrics(asset_part, all_rubrics_for_asset)

    # Step 3: Compute scores per guideline and create GuidelineVerdict objects
    guideline_verdicts = []
    guideline_scores = []
    for guideline_id, rubrics in rubrics_by_guideline.items():
      mean_score, criterion_verdicts = self._compute_guideline_verdict(
        rubrics, verdicts
      )
      guideline_verdicts.append(
        GuidelineVerdict(
          guideline_id=guideline_id,
          mean_score=mean_score,
          verdicts=criterion_verdicts,
        )
      )
      guideline_scores.append(mean_score)

    # Step 4: Finalize the evaluation for the asset
    asset_final_score = np.mean(guideline_scores) if guideline_scores else 0
    logger.info(f"Asset {asset_id} final score: {asset_final_score} guidelines_verdicts criterion: {guideline_verdicts}")
    return AssetEvaluation(
      asset_id=asset_id,
      description=description,
      guideline_verdicts=guideline_verdicts,
      final_score=asset_final_score,
    )

  def evaluate(self, campaign: Campaign) -> CampaignEvaluationResult:
    """
    Evaluates a list of visual assets against a dynamic set of guidelines.
    """
    logger.info("Starting campaign evaluation...")
    all_asset_evaluations: list[AssetEvaluation] = []

    for asset_group in campaign.assets:
      asset_version = asset_group.active_version
      asset_evaluation = self.evaluate_asset(
        asset_id=asset_group.id,
        asset_uri=asset_version.gcs_path,
        description=asset_version.source_prompt,
        guidelines=campaign.guidelines,
        additional_guidance=campaign.additional_guidance,
      )
      all_asset_evaluations.append(asset_evaluation)

    # Calculate overall campaign score and return result
    campaign_mean_score = (
      np.mean([res.final_score for res in all_asset_evaluations])
      if all_asset_evaluations
      else 0
    )
    logger.info(f"Overall campaign mean score: {campaign_mean_score}")
    return CampaignEvaluationResult(
      campaign_id=campaign.campaign_id,
      mean_score=campaign_mean_score,
      results=all_asset_evaluations,
    )

  def _generate_rubrics_for_criterion(
    self, description: str, criterion: Criterion, additional_guidance: str
  ) -> list[CriterionRubric]:
    """Generates question rubrics for a single criterion."""
    logger.debug(f"Starting rubric generation for criterion {criterion.criterion_id}")

    criterion_str = (
      f"- {criterion.criterion_value} (Severity: {criterion.severity.value})"
    )
    prompt = RUBRIC_GENERATION_PROMPT_TEMPLATE.format(
      criterion=criterion_str,
      additional_guidance=additional_guidance or "None",
      prompt=description,
    )

    logger.debug(f"Calling Vertex AI model for criterion {criterion.criterion_id}")
    try:
      response = self.model.generate_content(
        prompt, generation_config={"temperature": 0.4, "max_output_tokens": 2048}
      )
      logger.debug(
        f"Received response from model for criterion {criterion.criterion_id}"
      )
      return self._parse_json_to_rubrics(response.text, criterion.criterion_id)
    except Exception as e:
      logger.error(f"Error in _generate_rubrics_for_criterion: {e}")
      logger.error(f"Criterion ID: {criterion.criterion_id}")
      logger.error(f"Description length: {len(description)}")
      return []

  def _get_verdicts_for_rubrics(
    self, asset_part: Part, rubrics: list[CriterionRubric]
  ) -> dict[str, str]:
    """Gets the AI's answers to the questions based on the visual asset."""
    rubrics_str = "\n".join(
      [
        f"<question>{r.question}<choices>{','.join(r.answer_choices)}</question>"
        for r in rubrics
      ]
    )
    prompt = RUBRIC_VALIDATOR_PROMPT_TEMPLATE.format(rubrics=rubrics_str)
    logger.debug(f"Calling Vertex AI model for verdicts with {len(rubrics)} rubrics")
    try:
      response = self.model.generate_content(
        [asset_part, prompt],
        generation_config={"temperature": 0.4, "max_output_tokens": 2048},
      )
      logger.debug(f"Received verdict response from model")
      logger.debug(f"Raw verdict response from model:\n{response.text}")
      return self._parse_rubric_results(response.text)
    except Exception as e:
      logger.error(f"Error in _get_verdicts_for_rubrics: {e}")
      return {}

  def _compute_guideline_verdict(
    self, rubrics: list[CriterionRubric], all_verdicts: dict[str, str]
  ) -> tuple[float, list[CriterionVerdict]]:
    """Compares ground truth with verdicts to calculate a score for a guideline."""
    scores = []
    criterion_verdicts = []
    for rubric in rubrics:
      question_lower = rubric.question.lower()
      verdict = all_verdicts.get(question_lower, "No verdict")
      is_correct = rubric.gt_answer.lower() in verdict
      scores.append(1 if is_correct else 0)
      criterion_verdicts.append(
        CriterionVerdict(**rubric.model_dump(), verdict=verdict)
      )
    mean_score = np.mean(scores) if scores else 0
    return mean_score, criterion_verdicts

  @staticmethod
  def _parse_json_to_rubrics(
    json_response: str, criterion_id: str
  ) -> list[CriterionRubric]:
    """Parses JSON response into CriterionRubrics."""
    if "```json" in json_response:
      json_response = json_response.split("```json")[1].split("```")[0]
    try:
      data = json.loads(json_response)
      return [
        CriterionRubric(
          criterion_id=criterion_id,
          question=qa["question"],
          gt_answer=qa["answer"],
          answer_choices=qa["choices"],
          justification=qa["justification"],
        )
        for qa in data.get("qas", [])
      ]
    except (json.JSONDecodeError, KeyError) as e:
      logger.error(f"Error parsing JSON to Rubrics: {e}\nResponse:\n{json_response}")
      return []

  @staticmethod
  def _parse_rubric_results(response_text: str) -> dict[str, str]:
    """Parses the raw model output for verdicts."""
    verdicts = {}
    question_blocks = _QUESTION_BLOCK_REGEX.findall(response_text)
    for block in question_blocks:
      question_match = _QUESTION_REGEX.search(block)
      verdict_match = _VERDICT_REGEX.search(block)
      if question_match and verdict_match:
        question = question_match.group(1).strip().lower()
        verdict = verdict_match.group(1).strip().lower()
        verdicts[question] = verdict
    return verdicts


def get_mime_type(file_path: str) -> str:
  """Infers the MIME type from a file path."""
  mime_type, _ = mimetypes.guess_type(file_path)
  return mime_type or "application/octet-stream"
