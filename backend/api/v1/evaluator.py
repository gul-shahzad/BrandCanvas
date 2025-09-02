# Gecko multomodal eval module. Adapted from:
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_images_with_gecko.ipynb
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_videos_with_gecko.ipynb

import json
import logging
import mimetypes
import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd
import vertexai
from fastapi import APIRouter, Depends
from vertexai.generative_models import GenerativeModel, Part

from backend.core.config import settings
from backend.core.models import Criterion, EvaluateRequest

logger = logging.getLogger(__name__)

_QUESTION_REGEX = re.compile(r"Question:(.*?)Verdict:", re.DOTALL)
_VERDICT_REGEX = re.compile("Verdict:(.*)")
_QUESTION_BLOCK_REGEX = re.compile("<question>(.*?)</question>", re.DOTALL)

# This is now a template, with placeholders for dynamic content.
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


@dataclass(kw_only=True, frozen=True)
class QARecord:
    """A basic QA Record for storing question-answer pairs."""

    question: str = ""
    question_type: str = ""
    gt_answer: str = ""
    answer_choices: Sequence[str] = field(default_factory=list)
    justification: str = ""


class QAResult(QARecord):
    """A basic QA Result for storing question-answer results."""

    result: str = ""

    def __init__(self, qa_record: QARecord, result: str):
        super().__init__(
            question=qa_record.question,
            gt_answer=qa_record.gt_answer,
            answer_choices=qa_record.answer_choices,
            justification=qa_record.justification,
        )
        self.result = result


class AssetEvaluator:
    def __init__(self, project_id: str, location: str, model_name: str):
        self.model_name = model_name
        vertexai.init(project=project_id, location=location)
        self.model = GenerativeModel(self.model_name)

    def evaluate(
        self,
        assets: list[dict],
        guidelines: list[Criterion],
        additional_guidance: str,
    ) -> dict:
        """
        Evaluates a list of visual assets against a dynamic set of guidelines.
        """
        logger.info("Starting asset evaluation...")
        all_results = []

        for asset in assets:
            logger.info(f"Processing asset: {asset['file_uri']}")
            asset_part = Part.from_uri(
                uri=asset["file_uri"],
                mime_type=asset["mime_type"],
            )

            # Step 1: Generate a description of the asset
            description = self._generate_asset_description(asset_part)
            if "Error" in description:
                logger.error(f"Could not generate description for {asset['file_uri']}")
                continue

            # Step 2: Generate the questions (rubrics) based on the description
            qa_records_data = self._generate_qa_records(
                description, guidelines, additional_guidance
            )
            if not qa_records_data or not qa_records_data["qa_records"]:
                logger.error(f"Could not generate QA records for {asset['file_uri']}")
                continue
            
            qa_records = qa_records_data["qa_records"]

            # Step 3: Get the AI's verdict by showing it the asset and the questions
            verdicts = self._get_verdicts_for_asset(asset_part, qa_records)

            # Step 4: Compute the score by comparing ground truth to verdicts
            final_score, qa_results = self._compute_score_for_asset(qa_records, verdicts)

            all_results.append({
                "asset_uri": asset["file_uri"],
                "description": description,
                "qa_records": [asdict(qr) for qr in qa_records],
                "verdicts": verdicts,
                "qa_results": [asdict(qr) for qr in qa_results],
                "final_score": final_score,
            })

        mean_score = np.mean([res["final_score"] for res in all_results]) if all_results else 0
        logger.info(f"Mean final score: {mean_score}")

        return {"mean_score": mean_score, "results": all_results}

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

    def _generate_qa_records(
        self,
        description: str,
        guidelines: list[Criterion],
        additional_guidance: str,
    ) -> dict:
        """Generates the questions and ground-truth answers from the description."""
        guidelines_str = "\n".join(
            [f"- {c.criterion_value} (Severity: {c.severity.value})" for c in guidelines]
        )
        prompt = RUBRIC_GENERATION_PROMPT_TEMPLATE.format(
            guidelines=guidelines_str,
            additional_guidance=additional_guidance or "None",
            prompt=description,
        )
        try:
            response = self.model.generate_content(prompt)
            return self._parse_json_to_qa_records(response.text)
        except Exception as e:
            logger.error(f"Error in _generate_qa_records: {e}")
            return {}

    def _get_verdicts_for_asset(
        self,
        asset_part: Part,
        qa_records: list[QARecord],
    ) -> dict[str, str]:
        """Gets the AI's answers to the questions based on the visual asset."""
        rubrics_str = "\n".join(
            [
                f"<question>{qr.question}<choices>{','.join(qr.answer_choices)}</question>"
                for qr in qa_records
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

    def _compute_score_for_asset(self, qa_records: list[QARecord], verdicts: dict) -> tuple[float, list[QAResult]]:
        """Compares ground truth with verdicts to calculate a score."""
        scores = []
        qa_results = []
        for qa in qa_records:
            q_lower = qa.question.lower()
            verdict = verdicts.get(q_lower)
            if verdict and qa.gt_answer.lower() in verdict:
                scores.append(1)
                qa_results.append(QAResult(qa, f"{verdict} ✓"))
            else:
                scores.append(0)
                qa_results.append(QAResult(qa, f"{verdict or 'No verdict'} 🗴"))
        
        final_score = np.mean(scores) if scores else 0
        return final_score, qa_results

    @staticmethod
    def _parse_json_to_qa_records(json_response: str) -> dict[str, Any]:
        """Parses JSON response into QARecords."""
        if "```json" in json_response:
            json_response = json_response.split("```json")[1].split("```")[0]
        try:
            data = json.loads(json_response)
            qa_records = [
                QARecord(
                    question=qa["question"],
                    gt_answer=qa["answer"],
                    answer_choices=qa["choices"],
                    justification=qa["justification"],
                )
                for qa in data.get("qas", [])
            ]
            return {"qa_records": qa_records}
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Error parsing JSON to QA records: {e}\nResponse was:\n{json_response}")
            return {"qa_records": []}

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


router = APIRouter()


def get_mime_type(file_path: str) -> str:
    """Infers the MIME type from a file path."""
    mime_type, _ = mimetypes.guess_type(file_path)
    return mime_type or "application/octet-stream"


@lru_cache
def get_asset_evaluator() -> AssetEvaluator:
    """Dependency function that creates a single, cached instance of the AssetEvaluator."""
    return AssetEvaluator(
        project_id=settings.PROJECT_ID,
        location=settings.LOCATION,
        model_name=settings.MODEL,
    )


@router.post("/evaluate")
def evaluate_assets(
    request: EvaluateRequest,
    evaluator: AssetEvaluator = Depends(get_asset_evaluator),
) -> Any:
    """Runs a brand alignment evaluation on a set of assets against a set of guidelines."""
    assets_to_evaluate = []
    for group in request.asset_groups:
        asset_version = group.active_version
        assets_to_evaluate.append(
            {
                "file_uri": asset_version.gcs_path,
                "mime_type": get_mime_type(asset_version.gcs_path),
            }
        )

    all_criteria = []
    for guideline in request.guidelines:
        all_criteria.extend(guideline.criteria)

    evaluation_results = evaluator.evaluate(
        assets_to_evaluate, all_criteria, request.additional_guidance
    )
    return evaluation_results