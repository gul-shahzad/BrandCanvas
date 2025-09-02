# Gecko multomodal eval module. Adapted from:
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_images_with_gecko.ipynb
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_videos_with_gecko.ipynb

import json
import logging
import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd
import vertexai
from vertexai.generative_models import GenerativeModel, Part
from vertexai.preview.evaluation import (
  CustomOutputConfig,
  EvalTask,
  PointwiseMetric,
  RubricBasedMetric,
  RubricGenerationConfig,
)

logger = logging.getLogger(__name__)

_QUESTION_REGEX = re.compile(r"Question:(.*?)Verdict:", re.DOTALL)
_VERDICT_REGEX = re.compile("Verdict:(.*)")
_QUESTION_BLOCK_REGEX = re.compile("<question>(.*?)</question>", re.DOTALL)

RUBRIC_GENERATION_PROMPT = """
Given a description of a visual asset (image or video), generate precise multiple-choice questions that verify if the description is correct.

The goal is to test key elements like entities, objects, attributes, actions, colors, materials, spatial relations, temporal relations, styles, and scenes.

Instructions for question generation:
- For each key element in the description, create one corresponding question.
- All multiple-choice options must be substantially different from each other.
- Only one option can be correct based on the provided description.
- The correct answer should not be obvious from common sense alone; it must require analyzing the description.
- For simple checks (e.g., presence of an object), binary choices like "a) Yes, b) No" are acceptable, but for attributes like color or actions, provide distinct and plausible alternatives.

Your output must be a JSON object in the exact format shown in the examples below. The `answer` must always be the lowercase letter of the correct choice.

Given a "description", your answer must respond using this format:
{
  "keywords": "Your {1}[itemized] {2}[keywords]",
  "qas": [
    The list of QAs in the format "{
      \"question_id\": i,
      \"question\": \"the question\",
      \"choices\": [\"a) option 1\", \"b) option 2\", \"c) option 3\", \"d) option 4\"],
      \"justification\": \"why this question is relevant to the keyword\",
      \"answer\": \"the identifier of the right answer (i.e. a, b, c, or d)\" 
      }",
  ]
}

===
Some examples are below.

Description: (Video) A sleek, red sports car races down a winding coastal highway at sunset.
Answer:
{
  "keywords": "A {1}[sleek, attribute, 1.0] {2}[red, color, 1.0] {3}[sports car, object, 1.0] {4}[races, action, 1.0] down a {5}[winding coastal highway, scene, 1.0] at {6}[sunset, temporal relation, 1.0].",
  "qas": [
    {
      "question_id": 1,
      "question": "What color is the car featured in the ad?",
      "choices": ["a) blue", "b) black", "c) red", "d) silver"],
      "justification": "The car is explicitly described as red ({2}). The other options are common car colors to make the question challenging.",
      "answer": "c"
    },
    {
      "question_id": 2,
      "question": "What is the primary action of the vehicle?",
      "choices": ["a) parking", "b) cruising slowly", "c) racing", "d) drifting"],
      "justification": "The description states the car 'races' ({4}), implying high speed and performance.",
      "answer": "c"
    },
    {
      "question_id": 3,
      "question": "What time of day does the ad take place?",
      "choices": ["a) sunrise", "b) midday", "c) afternoon", "d) sunset"],
      "justification": "The ad is set at sunset ({6}), used to create a dramatic and visually appealing mood.",
      "answer": "d"
    }
  ]
}

Description: (Image) A close-up of a luxurious gold watch with a leather strap on a man's wrist.
Answer:
{
  "keywords": "A {1}[close-up] of a {2}[luxurious] {3}[gold] {4}[watch] with a {5}[leather strap] on a {6}[man's wrist].",
  "qas": [
    {
      "question_id": 1,
      "question": "What is the camera perspective in this shot?",
      "choices": ["a) wide shot", "b) close-up", "c) medium shot", "d) aerial view"],
      "justification": "The image is described as a 'close-up' ({1}) to focus on the product's details.",
      "answer": "b"
    },
    {
      "question_id": 2,
      "question": "What is the material of the watch case?",
      "choices": ["a) silver", "b) titanium", "c) gold", "d) ceramic"],
      "justification": "The watch is specified as being 'gold' ({3}).",
      "answer": "c"
    },
    {
      "question_id": 3,
      "question": "What is the strap made of?",
      "choices": ["a) metal links", "b) rubber", "c) nylon", "d) leather"],
      "justification": "The description states the watch has a 'leather strap' ({5}).",
      "answer": "d"
    },
    {
      "question_id": 4,
      "question": "Is there a person visible in the image?",
      "choices": ["a) yes", "b) no"],
      "justification": "The watch is shown on a 'man's wrist' ({6}), confirming a human presence.",
      "answer": "a"
    }
  ]
}

Description:
{prompt}
Answer:
"""

RUBRIC_VALIDATOR_PROMPT = """
# Instructions
Analyze the visual asset (image or video) below carefully. For each question,
provide the letter (a, b, c, or d) that corresponds to the best answer based
on the visual content.

{rubrics}

# Asset
{asset}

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
    self._configure_metrics()

  def _configure_metrics(self):
    """Configures the rubric-based evaluation metric."""
    rubric_generation_config = RubricGenerationConfig(
      prompt_template=RUBRIC_GENERATION_PROMPT,
      parsing_fn=self._parse_json_to_qa_records,
    )
    pointwise_metric = PointwiseMetric(
      metric="gecko_metric",
      metric_prompt_template=RUBRIC_VALIDATOR_PROMPT,
      custom_output_config=CustomOutputConfig(
        return_raw_output=True,
        parsing_fn=self._parse_rubric_results,
      ),
    )
    self.rubric_based_gecko = RubricBasedMetric(
      generation_config=rubric_generation_config,
      critique_metric=pointwise_metric,
    )

  def evaluate(self, assets: list[dict]) -> dict:
    """
    Evaluates a list of visual assets against dynamically generated rubrics.
    """
    logger.info("Starting asset evaluation...")

    prompts, assets_for_df = self._prepare_assets_and_prompts(assets)
    eval_dataset = pd.DataFrame({"prompt": prompts, "asset": assets_for_df})

    logger.info("Generating evaluation rubrics...")
    dataset_with_rubrics = self.rubric_based_gecko.generate_rubrics(eval_dataset)

    logger.info("Evaluating with generated rubrics...")
    eval_task = EvalTask(
      dataset=dataset_with_rubrics,
      metrics=[self.rubric_based_gecko],
    )
    eval_result = eval_task.evaluate(response_column_name="asset")

    logger.info("Evaluation complete. Calculating final scores...")
    dataset_with_final_scores = self._compute_scores(eval_result.metrics_table)
    mean_score = np.mean(dataset_with_final_scores["final_score"])
    logger.info(f"Mean final score: {mean_score}")

    results = self._format_results_for_json(dataset_with_final_scores)
    return {"mean_score": mean_score, "results": results}

  def _prepare_assets_and_prompts(self, assets: list[dict]) -> tuple[list, list]:
    """Generates descriptions and formats assets for the evaluation task."""
    logger.info("Generating asset descriptions...")
    prompts = []
    assets_for_df = []
    for asset in assets:
      logger.info(f"  - Describing asset: {asset['file_uri']}")
      description = self._generate_asset_description(asset)
      prompts.append(description)
      asset_json_string = json.dumps(
        {
          "contents": [
            {
              "parts": [
                {
                  "file_data": {
                    "mime_type": asset["mime_type"],
                    "file_uri": asset["file_uri"],
                  }
                }
              ]
            }
          ]
        }
      )
      assets_for_df.append(asset_json_string)
    logger.info("Asset descriptions generated.")
    return prompts, assets_for_df

  def _generate_asset_description(self, asset: dict) -> str:
    """Generates a text description for a visual asset."""
    asset_part = Part.from_uri(uri=asset["file_uri"], mime_type=asset["mime_type"])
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
      logger.error(f"Error generating description for {asset['file_uri']}: {e}")
      return "Error generating description."

  @staticmethod
  def _parse_json_to_qa_records(json_response: str) -> dict[str, Any]:
    """Parses JSON response into QARecords."""
    json_response = re.sub(r"(.*```json|```.*)", "", json_response.strip())
    try:
      data = json.loads(json_response)
      qa_records = [
        QARecord(
          question=qa["question"],
          gt_answer=qa["answer"],
          answer_choices=qa["choices"],
          justification=qa["justification"],
        )
        for qa in data["qas"]
      ]
      rubrics = [
        f"<question>{rec.question}<choices>{','.join(rec.answer_choices)}"
        for rec in qa_records
      ]
      return {
        "questions": "\n".join(rubrics),
        "keywords": data["keywords"],
        "qa_records": qa_records,
      }
    except (json.JSONDecodeError, KeyError) as e:
      logger.error(f"Error parsing JSON to QA records: {e}")
      return {"questions": "", "keywords": "", "qa_records": []}

  @staticmethod
  def _parse_rubric_results(results: list[str]) -> dict[str, Any]:
    """Parses rubric results from the validator response."""
    rubric_results = {}
    for result in results:
      rubric_verdicts = AssetEvaluator._parse_question_blocks(result)
      for rubric, verdict in rubric_verdicts:
        rubric_results[rubric.lower()] = verdict.lower()
    return {"rubric_results": rubric_results}

  @staticmethod
  def _parse_question_blocks(txt: str) -> list[tuple[str, str]]:
    """Parses question blocks from the validator response."""
    responses = []
    question_blocks = _QUESTION_BLOCK_REGEX.findall(txt) or [txt]
    for block in question_blocks:
      q = AssetEvaluator._parse_question(block)
      v = AssetEvaluator._parse_verdict(block)
      if q and v:
        responses.append((q, v))
    return responses

  @staticmethod
  def _parse_question(txt: str) -> str | None:
    """Parses the question from a text block."""
    if not isinstance(txt, str) or not txt:
      return None
    try:
      txt = txt.split("Verdict:")[0]
      if "Question:" in txt:
        return txt.split("Question:")[-1].strip()
      if question := _QUESTION_REGEX.findall(txt):
        return question[0].strip()
    except Exception as e:
      logger.error(f"Failed to parse question: {e}")
    return None

  @staticmethod
  def _parse_verdict(txt: str) -> str | None:
    """Parses the verdict from a text block."""
    if not isinstance(txt, str) or not txt:
      return None
    try:
      if verdict := _VERDICT_REGEX.findall(txt):
        return verdict[0].strip()
    except Exception as e:
      logger.error(f"Failed to parse verdict: {e}")
    return None

  @staticmethod
  def _compute_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Computes scores for each row based on QA results."""
    qa_results = []
    final_scores = []
    for _, row in df.iterrows():
      rubric_results = row.get("gecko_metric/rubric_results", {})
      scores = []
      results = []
      for qa in row["qa_records"]:
        q = qa.question.lower()
        if q in rubric_results:
          if qa.gt_answer.lower() in rubric_results[q]:
            results.append(QAResult(qa, f"{qa.gt_answer} ✓"))
            scores.append(1)
          else:
            results.append(QAResult(qa, f"{rubric_results[q]} 🗴"))
            scores.append(0)
        else:
          results.append(QAResult(qa, "no result"))
          scores.append(0)
      qa_results.append(results)
      final_scores.append(np.mean(scores) if scores else 0)
    return df.assign(qa_results=qa_results, final_score=final_scores)

  @staticmethod
  def _format_results_for_json(df: pd.DataFrame) -> list[dict]:
    """Converts the results DataFrame to a JSON-serializable list."""
    results = df.to_dict(orient="records")
    for record in results:
      if "qa_records" in record:
        record["qa_records"] = [asdict(qa) for qa in record["qa_records"]]
      if "qa_results" in record:
        record["qa_results"] = [asdict(qa) for qa in record["qa_results"]]
    return results


if __name__ == "__main__":
  logging.basicConfig(level=logging.INFO)

  # Configuration
  PROJECT_ID = "brand-aligner-2"
  LOCATION = "us-central1"
  MODEL_NAME = "gemini-2.5-flash"

  # Example Assets
  example_assets = [
    {
      "mime_type": "video/mp4",
      "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/mountain.mp4",
    },
    # {
    #   "mime_type": "video/mp4",
    #   "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/couple.mp4",
    # },
    # {
    #   "mime_type": "image/jpeg",
    #   "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/images/coffee.png",
    # },
    # {
    #   "mime_type": "image/jpeg",
    #   "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/images/camera.png",
    # },
  ]

  # Execution
  evaluator = AssetEvaluator(
    project_id=PROJECT_ID, location=LOCATION, model_name=MODEL_NAME
  )
  evaluation_results = evaluator.evaluate(example_assets)
  print(json.dumps(evaluation_results, indent=2))
