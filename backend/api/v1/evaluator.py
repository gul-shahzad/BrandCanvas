# Gecko multomodal eval module. Adapted from:
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_images_with_gecko.ipynb
# - https://colab.research.google.com/github/GoogleCloudPlatform/generative-ai/blob/main/gemini/evaluation/evaltask_approach/evaluate_videos_with_gecko.ipynb

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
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

MODEL = "gemini-2.5-flash"
PROJECT_ID = "brand-aligner-2"
LOCATION = "us-central1"

vertexai.init(project=PROJECT_ID, location=LOCATION)


def generate_asset_description(asset: dict) -> str:
  """Generates a detailed text description for a given visual asset file."""
  model = GenerativeModel(MODEL)
  asset_part = Part.from_uri(uri=asset["file_uri"], mime_type=asset["mime_type"])

  description_prompt = """
    Provide a detailed, single-paragraph description of this asset.
    Focus on the main subjects, composition, depicted actions, the setting, lighting, color palette, style, and overall mood.
    This description will be used as a prompt to evaluate quality, so be specific and capture key visual details.
  """

  try:
    response = model.generate_content([asset_part, description_prompt])
    return response.text.strip()
  except Exception as e:
    print(f"Error generating description for {asset['file_uri']}: {e}")
    return "Error generating description."


_QUESTION_REGEX = re.compile(r"Question:(.*?)Verdict:", re.DOTALL)
_VERDICT_REGEX = re.compile("Verdict:(.*)")
_QUESTION_BLOCK_REGEX = re.compile("<question>(.*?)</question>", re.DOTALL)
_TABLE_STYLE = [
  {
    "selector": "th",
    "props": [
      ("background-color", "#f2f2f2"),
      ("border", "1px solid gray"),
      ("color", "black"),
      ("font-size", "11pt"),
      ("text-align", "center"),
      ("word-break", "break-all"),
    ],
  },
  {"selector": "tr:nth-child(even)", "props": [("background-color", "#f9f9f9")]},
  {"selector": "tr:nth-child(odd)", "props": [("background-color", "white")]},
  {"selector": "tr:hover", "props": [("background-color", "#94e6ff")]},
  {"selector": "td:hover", "props": [("background-color", "#ffffb3")]},
]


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


def parse_json_to_qa_records(json_response: str) -> dict[str, Any]:
  """
  Parse the JSON response and convert it to a questions and QARecords.
  """
  json_response = re.sub(
    r"(.*```json|```.*)",
    "",
    json_response.strip(),
  )
  try:
    data = json.loads(json_response)
    qa_records = []
    rubrics = []
    for qa in data["qas"]:
      record = QARecord(
        question=qa["question"],
        gt_answer=qa["answer"],
        answer_choices=qa["choices"],
        justification=qa["justification"],
      )
      qa_records.append(record)
      rubrics.append(
        f"<question>{record.question}<choices>{','.join(record.answer_choices)}"
      )
    return {
      "questions": "\n".join(rubrics),
      "keywords": data["keywords"],
      "qa_records": qa_records,
    }
  except json.JSONDecodeError as e:
    return {
      "questions": f"Error decoding JSON response: {str(e)}",
      "keywords": "",
      "qa_records": json_response,
    }
  except KeyError as e:
    return {
      "questions": f"Missing required key in JSON structure: {str(e)}",
      "keywords": "",
      "qa_records": json_response,
    }


def parse_rubric_results(results: list[str]) -> dict[str, Any]:
  """Parses the rubric results from the rubric validator response."""
  rubric_results = {}
  for result in results:
    rubric_verdicts = _parse_question_blocks(result)
    for rubric, verdict in rubric_verdicts:
      rubric_results[rubric.lower()] = verdict.lower()
  return {"rubric_results": rubric_results}


def _parse_question_blocks(txt: str) -> list[tuple[str, bool]]:
  """Parses the question blocks from the rubric validator response."""
  responses = []
  question_blocks = _QUESTION_BLOCK_REGEX.findall(txt)
  if not question_blocks:
    question_blocks = [txt]
  for block in question_blocks:
    q = _parse_question(block)
    v = _parse_verdict(block)
    if q is not None and v is not None:
      responses.append((q, v))
  return responses


def _parse_question(txt: str):
  """Parses the question from the rubric validator response."""
  if not isinstance(txt, str) or not txt:
    return None
  try:
    txt = txt.split("Verdict:")[0]
    if "Question:" in txt:
      return txt.split("Question:")[-1].strip()
    if question := _QUESTION_REGEX.findall(txt):
      return question[0].strip()
  except Exception as e:
    print(f"Failed to parse question: {str(e)}")
    return None


def _parse_verdict(txt: str):
  """Parses the verdict from the rubric validator response."""
  if not isinstance(txt, str) or not txt:
    return None
  try:
    if verdict := _VERDICT_REGEX.findall(txt):
      verdict = verdict[0].strip()
      return verdict
  except Exception as e:
    print(f"Failed to parse question: {str(e)}")
    return None


def compute_scores(df: "pd.DataFrame") -> "pd.DataFrame":
  """Computes scores for each row based on QA results."""
  qa_results = []
  final_scores = []
  for idx, row in df.iterrows():
    rubric_results = {}
    for key in row.keys():
      if "rubric_results" in key:
        rubric_results = row[key]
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
    final_scores.append(np.mean(scores))
  df_with_score = df.assign(qa_results=qa_results, final_score=final_scores)
  return df_with_score


def pretty_print_qa_records_df(
  df: "pd.DataFrame", hide_columns: list[str]
) -> "pd.Styler":
  """Prints QA records data frame as stylized HTML table."""
  styled_df = df.copy()
  for col in df.columns:
    if (
      isinstance(df[col][0], list)
      and df[col][0]
      and isinstance(df[col][0][0], QARecord)
    ):
      styled_df[col] = styled_df[col].apply(lambda x: _qa_records_to_html_table(x))
  styles = _TABLE_STYLE.copy()
  styles.append(
    {
      "selector": "td",
      "props": [
        ("border", "1px solid gray"),
        ("color", "black"),
        ("min-width", "100px"),
        ("text-align", "center"),
      ],
    }
  )
  return (
    styled_df.style.hide(axis="index")
    .hide(subset=hide_columns, axis=1)
    .set_table_styles(styles)
  )


def pretty_print_result_df(df: "pd.DataFrame", hide_columns: list[str]) -> "pd.Styler":
  """Prints results data frame as stylized HTML table."""
  styled_df = df.copy()
  for col in df.columns:
    if (
      isinstance(df[col][0], list)
      and df[col][0]
      and isinstance(df[col][0][0], QARecord)
    ):
      styled_df[col] = styled_df[col].apply(lambda x: _qa_records_to_html_table(x))
  styles = _TABLE_STYLE.copy()
  styles.append(
    {
      "selector": "td",
      "props": [
        ("border", "1px solid gray"),
        ("color", "black"),
        ("min-width", "120px"),
        ("text-align", "center"),
      ],
    }
  )
  return (
    styled_df.style.hide(axis="index")
    .hide(subset=hide_columns, axis=1)
    .format({"final_score": "{:,.1f}"})
    .set_table_styles(styles)
  )


def _qa_records_to_html_table(data: list[QARecord]) -> str:
  """Converts a list to an HTML table."""
  if not data:
    return "<i>No data to display.</i>"
  html_table = "<table style='border-collapse: collapse'><thead><tr>"
  # Extract headers from the first element.
  keys = ["question", "answer_choices", "gt_answer"]
  if isinstance(data[0], QAResult):
    keys.append("result")
  else:
    keys.append("justification")
  for key in keys:
    html_table += f"<th>{key}</th>"
  html_table += "</tr></thead><tbody>"
  # Add rows
  for item in data:
    html_table += "<tr>"
    for key in keys:
      html_table += f"<td>{item.__dict__[key]}</td>"
    html_table += "</tr>"
  html_table += "</tbody></table>"
  return html_table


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
      "question_id": i,
      "question": "the question",
      "choices": ["a) option 1", "b) option 2", "c) option 3", "d) option 4"],
      "justification": "why this question is relevant to the keyword",
      "answer": "the identifier of the right answer (i.e. a, b, c, or d)"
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


# Rubric Generation
rubric_generation_config = RubricGenerationConfig(
  prompt_template=RUBRIC_GENERATION_PROMPT,
  parsing_fn=parse_json_to_qa_records,
)

# Rubric Validation
pointwise_metric = PointwiseMetric(
  metric="gecko_metric",
  metric_prompt_template=RUBRIC_VALIDATOR_PROMPT,
  custom_output_config=CustomOutputConfig(
    return_raw_output=True,
    parsing_fn=parse_rubric_results,
  ),
)

# Rubric Metric
rubric_based_gecko = RubricBasedMetric(
  generation_config=rubric_generation_config,
  critique_metric=pointwise_metric,
)

assets = [
  {
    "mime_type": "video/mp4",
    "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/mountain.mp4",
  },
  {
    "mime_type": "video/mp4",
    "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/couple.mp4",
  },
  {
    "mime_type": "image/jpeg",
    "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/images/coffee.png",
  },
  {
    "mime_type": "image/jpeg",
    "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/images/camera.png",
  },
]

# 1. Dynamically generate prompts from visual assets
print("Generating asset descriptions...")
prompts = []
assets_for_df = []
for asset in assets:
  print(f"  - Describing asset: {asset['file_uri']}")
  description = generate_asset_description(asset)
  prompts.append(description)

  # Format the asset into the JSON string required by the evaluation task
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

print("\nAsset descriptions generated.")

# 2. Create the evaluation dataset from the generated prompts
eval_dataset = pd.DataFrame(
  {
    "prompt": prompts,
    "asset": assets_for_df,
  }
)

# 3. Generate rubrics based on the new prompts
print("\nGenerating evaluation rubrics...")
dataset_with_rubrics = rubric_based_gecko.generate_rubrics(eval_dataset)
print("Rubrics generated. Displaying QA records (use display() if in a notebook):")
print(
  pretty_print_qa_records_df(
    dataset_with_rubrics, hide_columns=["prompt", "asset", "rubrics"]
  )
)

# 4. Evaluate with rubrics
print("\nEvaluating with generated rubrics...")
eval_task = EvalTask(
  dataset=dataset_with_rubrics,
  metrics=[rubric_based_gecko],
)
eval_result = eval_task.evaluate(response_column_name="asset")

# 5. Calculate and display final scores
print("Evaluation complete. Calculating final scores...")
dataset_with_final_scores = compute_scores(eval_result.metrics_table)
mean_score = np.mean(dataset_with_final_scores["final_score"])
print(f"Mean final score: {mean_score}")

print("\nDisplaying final results (use display() if in a notebook):")
print(
  pretty_print_result_df(
    dataset_with_final_scores,
    hide_columns=[
      "prompt",
      "asset",
      "rubrics",
      "qa_records",
      "gecko_metric/rubric_results",
    ],
  )
)
