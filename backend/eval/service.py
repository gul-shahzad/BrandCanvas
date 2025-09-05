"""Eval service for multimdal evaluation using Gecko."""

# Gecko multomodal eval module. Adapted from:
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_images_with_gecko.ipynb
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_videos_with_gecko.ipynb

import json
import logging
import mimetypes
import re
from collections import defaultdict

import numpy as np
import vertexai
from vertexai.generative_models import (
  GenerationConfig,
  GenerativeModel,
  HarmBlockThreshold,
  HarmCategory,
  Part,
  SafetySetting,
)

from backend.core.models import (
  AssetEvaluation,
  AssetGroup,
  Campaign,
  CampaignEvaluationResult,
  CriterionRubric,
  CriterionVerdict,
  Guideline,
  GuidelineVerdict,
)

logger = logging.getLogger(__name__)


_VERDICT_REGEX = re.compile(r"Verdict:\s*(Yes|No|N/A)", re.IGNORECASE)
_QUESTION_REGEX = re.compile(r"Question:(.*?)Verdict:", re.DOTALL)
_QUESTION_BLOCK_REGEX = re.compile("<question>(.*?)</question>", re.DOTALL)

RUBRIC_GENERATION_PROMPT_TEMPLATE = """
Given a source prompt used to generate a visual asset and a brand guideline, your task is to create a set of precise Yes/No questions to verify compliance.

Follow these two steps:
1.  First, analyze the source prompt and break it down into its key components. In the JSON output, create a "keywords" string where each component is enclosed in numbered brackets, like `{{1}}[component]`.
2.  Second, generate a list of Yes/No questions based on both the keywords and the brand criteria. The "answer" for each question must be the ground truth derived *only* from the prompt and guidelines. "Yes" must mean the asset is compliant. For any question derived from a BLOCKER severity criterion, the "answer" MUST be "yes".

Your output must be a JSON object in the exact format shown in the example.

===
BRAND GUIDELINE CRITERIA TO ENFORCE:
{criteria}

ADDITIONAL GUIDANCE (e.g., negative prompts):
{additional_guidance}
===

EXAMPLE:
Source Prompt: A close-up of a luxurious gold watch with a leather strap on a man's wrist.
Brand Guideline Criteria to Enforce:
- cr-logo-visible (Severity: BLOCKER): When a logo is present, it must be clearly visible and unobscured.
- cr-background-style (Severity: WARNING): The background should be simple and not distracting.
Additional Guidance:
Avoid showing any text other than the brand logo.
Answer:
{{
  "keywords": "A {{1}}[close-up] of a {{2}}[luxurious] {{3}}[gold] watch with a {{4}}[leather strap] on a {{5}}[man's wrist].",
  "qas": [
    {{
      "criterion_id": "prompt-component-1",
      "question": "Is the image a close-up shot?",
      "justification": "The source prompt explicitly states a 'close-up' ({{1}}).",
      "answer": "yes"
    }},
    {{
      "criterion_id": "prompt-component-3",
      "question": "Is the watch case made of gold?",
      "justification": "The source prompt explicitly states the watch is 'gold' ({{3}}).",
      "answer": "yes"
    }},
    {{
      "criterion_id": "prompt-component-5",
      "question": "Is the watch displayed on a man's wrist?",
      "justification": "The source prompt specifies a 'man's wrist' ({{5}}).",
      "answer": "yes"
    }},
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
    }}
  ]
}}
===

Source Prompt:
{source_prompt}

Answer:
"""

RUBRIC_VALIDATOR_PROMPT_TEMPLATE = """
# Instructions
Analyze the visual asset (image or video) below carefully. For each question, provide a verdict of "Yes", "No", or "N/A" (Not Applicable) based on the visual content.

- "Yes" means the asset complies with the question's statement.
- "No" means the asset does not comply.
- "N/A" means the question is not applicable to the asset (e.g., a question about logo visibility for an image with no logo).

{rubrics}

# Output Format
<question>
Question: repeat the original question
Verdict: Yes|No|N/A
</question>
"""

DEFAULT_GENERATION_CONFIG = GenerationConfig(
  temperature=0.1,
)

DEFAULT_SAFETY_CONFIG = [
  SafetySetting(category=HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT, threshold=HarmBlockThreshold.BLOCK_ONLY_HIGH),
  SafetySetting(category=HarmCategory.HARM_CATEGORY_HARASSMENT, threshold=HarmBlockThreshold.BLOCK_ONLY_HIGH),
  SafetySetting(category=HarmCategory.HARM_CATEGORY_HATE_SPEECH, threshold=HarmBlockThreshold.BLOCK_ONLY_HIGH),
  SafetySetting(category=HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT, threshold=HarmBlockThreshold.BLOCK_ONLY_HIGH),
]


class EvalService:
  def __init__(self, project_id: str, location: str, model_name: str):
    self.model_name = model_name
    vertexai.init(project=project_id, location=location)
    self.model = GenerativeModel(self.model_name)

  async def evaluate_asset_simple(self, asset_group: AssetGroup, guideline: Guideline) -> AssetEvaluation:
    """Simple wrapper for evaluating a single asset against a single guideline."""
    # Convert to the format expected by the main evaluate_asset method
    result = self.evaluate_asset(
      asset_id=asset_group.id,
      asset_uri=asset_group.active_version.gcs_path,
      description=asset_group.active_version.source_prompt or asset_group.name,
      guidelines=[guideline],
      additional_guidance="",
    )
    return result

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

    source_prompt = description
    if not source_prompt:
      logger.warning(f"Asset {asset_id} has no source_prompt. Using fallback.")
      source_prompt = "Visual asset without source prompt"

    try:
      asset_part = Part.from_uri(uri=asset_uri, mime_type=get_mime_type(asset_uri))
    except Exception as e:
      logger.error(f"Error loading asset from GCS: {e}")
      raise

    # Step 1: Generate rubrics per guideline
    all_rubrics_for_asset = []
    for guideline in guidelines:
      logger.info(f"Generating rubrics for guideline: {guideline.guideline_id}")
      if not guideline.criteria:
        logger.warning(f"Guideline {guideline.guideline_id} has no criteria, skipping")
        continue

      rubrics = self._generate_rubrics_for_guideline(source_prompt, guideline, additional_guidance)
      logger.info(f"Generated {len(rubrics)} rubrics for guideline {guideline.guideline_id}")
      all_rubrics_for_asset.extend(rubrics)

    if not all_rubrics_for_asset:
      logger.error(f"No rubrics generated for asset {asset_id}. Returning empty evaluation.")
      return AssetEvaluation(
        asset_id=asset_id,
        description=source_prompt,
        guideline_verdicts=[],
        final_score=0,
      )

    rubrics_by_guideline = defaultdict(list)
    for rubric in all_rubrics_for_asset:
      rubrics_by_guideline[rubric.guideline_id].append(rubric)

    # Step 2: Get verdicts for all rubrics in a single call
    verdicts = self._get_verdicts_for_rubrics(asset_part, all_rubrics_for_asset)

    # Step 3: Compute scores per guideline and create GuidelineVerdict objects
    guideline_verdicts = []
    guideline_scores = []
    for guideline_id, rubrics in rubrics_by_guideline.items():
      mean_score, criterion_verdicts = self._compute_guideline_verdict(rubrics, verdicts)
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
    logger.info(f"Asset {asset_id} final score: {asset_final_score} guidelines_verdicts: {guideline_verdicts}")
    return AssetEvaluation(
      asset_id=asset_id,
      description=source_prompt,
      guideline_verdicts=guideline_verdicts,
      final_score=asset_final_score,
    )

  def evaluate(self, campaign: Campaign) -> CampaignEvaluationResult:
    """
    Evaluates a list of visual assets against a dynamic set of guidelines.
    """
    logger.info("Starting campaign evaluation...")
    all_asset_evaluations = [
      self.evaluate_asset(
        asset_id=asset_group.id,
        asset_uri=asset_group.active_version.gcs_path,
        description=asset_group.active_version.source_prompt,
        guidelines=campaign.guidelines,
        additional_guidance=campaign.additional_guidance,
      )
      for asset_group in campaign.assets
    ]

    campaign_mean_score = np.mean([res.final_score for res in all_asset_evaluations]) if all_asset_evaluations else 0
    logger.info(f"Overall campaign mean score: {campaign_mean_score}")
    return CampaignEvaluationResult(
      campaign_id=campaign.campaign_id,
      mean_score=campaign_mean_score,
      results=all_asset_evaluations,
    )

  def _generate_rubrics_for_guideline(
    self, source_prompt: str, guideline: Guideline, additional_guidance: str
  ) -> list[CriterionRubric]:
    """Generates question rubrics for a single guideline and all its criteria."""
    logger.debug(f"Starting rubric generation for guideline {guideline.guideline_id}")

    criteria_str = "\n".join(
      [f"- {c.criterion_id} (Severity: {c.severity.name}): {c.criterion_value}" for c in guideline.criteria]
    )
    prompt = RUBRIC_GENERATION_PROMPT_TEMPLATE.format(
      criteria=criteria_str,
      additional_guidance=additional_guidance or "None",
      source_prompt=source_prompt,
    )

    logger.debug(f"Calling Vertex AI model for guideline {guideline.guideline_id}")
    try:
      response = self.model.generate_content(
        prompt,
        generation_config=DEFAULT_GENERATION_CONFIG,
        safety_settings=DEFAULT_SAFETY_CONFIG,
      )
      logger.debug(f"Received response from model for guideline {guideline.guideline_id}")
      return self._parse_json_to_rubrics(response.text, guideline)
    except Exception as e:
      logger.error(f"Error in _generate_rubrics_for_guideline: {e}")
      return []

  def _get_verdicts_for_rubrics(self, asset_part: Part, rubrics: list[CriterionRubric]) -> dict[str, str]:
    """Gets the AI's answers to the questions based on the visual asset."""
    rubrics_str = "\n".join([f"<question>{r.question}</question>" for r in rubrics])
    prompt = RUBRIC_VALIDATOR_PROMPT_TEMPLATE.format(rubrics=rubrics_str)
    logger.debug(f"Calling Vertex AI model for verdicts with {len(rubrics)} rubrics")
    try:
      response = self.model.generate_content(
        [asset_part, prompt],
        generation_config=DEFAULT_GENERATION_CONFIG,
        safety_settings=DEFAULT_SAFETY_CONFIG,
      )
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
      verdict = all_verdicts.get(question_lower, "No Verdict").lower()
      gt_answer = rubric.gt_answer.lower()

      criterion_verdicts.append(CriterionVerdict(**rubric.model_dump(), verdict=verdict))

      if verdict == "n/a":
        continue

      score = 1.0 if verdict == gt_answer else 0.0
      scores.append(score)

    mean_score = np.mean(scores) if scores else -1.0
    return mean_score, criterion_verdicts

  @staticmethod
  def _parse_json_to_rubrics(json_response: str, guideline: Guideline) -> list[CriterionRubric]:
    """Parses JSON response and enforces BLOCKER logic."""
    clean_json_response = json_response.strip().replace("```json", "").replace("```", "")
    severity_map = {c.criterion_id: c.severity for c in guideline.criteria}

    try:
      data = json.loads(clean_json_response)
      rubrics = []
      for qa in data.get("qas", []):
        criterion_id = qa.get("criterion_id")
        if not criterion_id or "answer" not in qa:
          logger.warning(f"Skipping QA rubric missing 'criterion_id' or 'answer': {qa}")
          continue

        gt_answer = qa["answer"].lower()
        if severity_map.get(criterion_id) == "BLOCKER":
          gt_answer = "yes"

        rubrics.append(
          CriterionRubric(
            guideline_id=guideline.guideline_id,
            criterion_id=criterion_id,
            question=qa["question"],
            gt_answer=gt_answer,
            justification=qa.get("justification", ""),
          )
        )
      return rubrics
    except (json.JSONDecodeError, KeyError) as e:
      logger.error(f"Error parsing JSON to Rubrics: {e}\nResponse:\n{clean_json_response}")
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
