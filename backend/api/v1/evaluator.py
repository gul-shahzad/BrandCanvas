# Gecko multomodal eval module. Adapted from:
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_images_with_gecko.ipynb
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_videos_with_gecko.ipynb

import json
import logging
import mimetypes
import re
from typing import Any

import numpy as np
import vertexai
from vertexai.generative_models import GenerativeModel, Part

from backend.core.models import (
  AssetEvaluation,
  Campaign,
  CampaignEvaluationResult,
  Criterion,
  GuidelineRubric,
  GuidelineVerdict,
)

logger = logging.getLogger(__name__)

_QUESTION_REGEX = re.compile(r"Question:(.*?)Verdict:", re.DOTALL)
_VERDICT_REGEX = re.compile("Verdict:(.*)")
_QUESTION_BLOCK_REGEX = re.compile("<question>(.*?)</question>", re.DOTALL)

RUBRIC_GENERATION_PROMPT_TEMPLATE = """
Given a description of a visual asset (image or video) and a set of brand guidelines, generate precise multiple-choice questions that verify if the asset complies with the guidelines based on its description.

Your output must be a JSON object in the exact format shown in the example below. The `answer` must always be the lowercase letter of the correct choice.

===
BRAND GUIDELINES TO ENFORCE:
{guidelines}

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


class CampaignEvaluator:
  def __init__(self, project_id: str, location: str, model_name: str):
    self.model_name = model_name
    vertexai.init(project=project_id, location=location)
    self.model = GenerativeModel(self.model_name)

  def evaluate(self, campaign: Campaign) -> CampaignEvaluationResult:
    """
    Evaluates a list of visual assets against a dynamic set of guidelines.
    """
    logger.info("Starting asset evaluation...")
    all_results: list[AssetEvaluation] = []

    for asset_group in campaign.assets:
      asset_version = asset_group.active_version
      asset_id = asset_group.id
      asset_uri = asset_version.gcs_path
      logger.info(f"Processing asset: {asset_id} ({asset_uri})")

      asset_part = Part.from_uri(
        uri=asset_uri,
        mime_type=get_mime_type(asset_uri),
      )

      # Step 1: Generate a description of the asset (once per asset)
      description = self._generate_asset_description(asset_part)
      if "Error" in description:
        logger.error(f"Could not generate description for {asset_uri}")
        continue

      # Step 2: Generate questions for each guideline associated with the asset
      all_rubrics_for_asset = []
      for guideline in campaign.guidelines:
        guideline_rubrics = self._generate_guideline_rubrics(
          description=description,
          criteria=guideline.criteria,
          additional_guidance=campaign.additional_guidance,
          guideline_id=guideline.guideline_id,
        )
        if guideline_rubrics and guideline_rubrics.get("rubrics"):
          all_rubrics_for_asset.extend(guideline_rubrics["rubrics"])
        else:
          logger.warning(
            f"Could not generate rubrics for asset {asset_id} and guideline {guideline.guideline_id}"
          )

      if not all_rubrics_for_asset:
        logger.error(f"No rubrics generated for asset {asset_id}. Skipping.")
        continue

      # Step 3: Get verdicts for all generated questions for the asset
      verdicts = self._get_verdicts_for_asset(asset_part, all_rubrics_for_asset)

      # Step 4: Compute the score and results
      final_score, guideline_verdicts = self._compute_score_for_asset(
        all_rubrics_for_asset, verdicts
      )

      asset_evaluation = AssetEvaluation(
        asset_id=asset_id,
        description=description,
        guideline_verdicts=guideline_verdicts,
        final_score=final_score,
      )
      all_results.append(asset_evaluation)

    mean_score = np.mean([res.final_score for res in all_results]) if all_results else 0
    logger.info(f"Mean final score: {mean_score}")

    return CampaignEvaluationResult(
      campaign_id=campaign.campaign_id, mean_score=mean_score, results=all_results
    )

  def _generate_asset_description(self, asset_part: Part) -> str:
    """Generates a text description for a visual asset."""
    prompt = """
        Provide a detailed, single-paragraph description of this asset.
        Focus on the main subjects, composition, depicted actions, the setting,
        lighting, color palette, style, and overall mood. This description will
        be used as a prompt to evaluate quality, so be specific and capture
        key visual details.
        """
    try:
      response = self.model.generate_content([asset_part, prompt])
      return response.text.strip()
    except Exception as e:
      logger.error(f"Error in _generate_asset_description: {e}")
      return "Error generating description."

  def _generate_guideline_rubrics(
    self,
    description: str,
    criteria: list[Criterion],
    additional_guidance: str,
    guideline_id: str,
  ) -> dict:
    """Generates questions and answers from description for a specific guideline."""
    guidelines_str = "\n".join(
      [f"- {c.criterion_value} (Severity: {c.severity.value})" for c in criteria]
    )
    prompt = RUBRIC_GENERATION_PROMPT_TEMPLATE.format(
      guidelines=guidelines_str,
      additional_guidance=additional_guidance or "None",
      prompt=description,
    )
    try:
      response = self.model.generate_content(prompt)
      return self._parse_json_to_guideline_rubrics(
        response.text, guideline_id=guideline_id
      )
    except Exception as e:
      logger.error(f"Error in _generate_guideline_rubrics: {e}")
      return {}

  def _get_verdicts_for_asset(
    self,
    asset_part: Part,
    guideline_rubrics: list[GuidelineRubric],
  ) -> dict[str, str]:
    """Gets the AI's answers to the questions based on the visual asset."""
    rubrics_str = "\n".join(
      [
        f"<question>{rubric.question}<choices>{','.join(rubric.answer_choices)}</question>"
        for rubric in guideline_rubrics
      ]
    )
    prompt = RUBRIC_VALIDATOR_PROMPT_TEMPLATE.format(rubrics=rubrics_str)
    try:
      response = self.model.generate_content([asset_part, prompt])
      logger.debug(f"Raw verdict response from model:\n{response.text}")
      return self._parse_rubric_results(response.text)
    except Exception as e:
      logger.error(f"Error in _get_verdicts_for_asset: {e}")
      return {}

  def _compute_score_for_asset(
    self, guideline_rubrics: list[GuidelineRubric], verdicts: dict
  ) -> tuple[float, list[GuidelineVerdict]]:
    """Compares ground truth with verdicts to calculate a score."""
    scores = []
    guideline_verdicts = []
    for rubric in guideline_rubrics:
      q_lower = rubric.question.lower()
      verdict = verdicts.get(q_lower)
      if verdict and rubric.gt_answer.lower() in verdict:
        scores.append(1)
        result_text = f"{verdict} ✓"
      else:
        scores.append(0)
        result_text = f"{verdict or 'No verdict'} 🗴"

      guideline_verdicts.append(
        GuidelineVerdict(**rubric.model_dump(), verdict=result_text)
      )

    final_score = np.mean(scores) if scores else 0
    return final_score, guideline_verdicts

  @staticmethod
  def _parse_json_to_guideline_rubrics(
    json_response: str, guideline_id: str
  ) -> dict[str, Any]:
    if "```json" in json_response:
      json_response = json_response.split("```json")[1].split("```")[0]
    try:
      data = json.loads(json_response)
      guideline_rubrics = [
        GuidelineRubric(
          guideline_id=guideline_id,
          question=qa["question"],
          gt_answer=qa["answer"],
          answer_choices=qa["choices"],
          justification=qa["justification"],
        )
        for qa in data.get("qas", [])
      ]
      return {"rubrics": guideline_rubrics}
    except (json.JSONDecodeError, KeyError) as e:
      logger.error(
        f"Error parsing JSON to rubrics: {e}\nResponse was:\n{json_response}"
      )
      return {"rubrics": []}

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
