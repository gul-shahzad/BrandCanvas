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

import json
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from backend.core.models import (
  AssetGroup,
  AssetVersion,
  Campaign,
  CampaignEvaluationResult,
  Criterion,
  CriterionRubric,
  Guideline,
  Severity,
)
from backend.eval.service import EvalService, _compute_scores_from_result, _parse_json_to_rubrics


def create_mock_campaign(asset_count=1, criteria_count=2):
  """Creates a mock Campaign object with test data."""
  criteria = [
    Criterion(
      criterion_id="cr-logo-visible",
      name="Logo Visibility",
      criterion_value="The company logo must be clearly visible.",
      severity=Severity.BLOCKER,
    ),
    Criterion(
      criterion_id="cr-background-simple",
      name="Background Simplicity",
      criterion_value="The background should be simple and not distracting.",
      severity=Severity.WARNING,
    ),
  ]
  # Add more generic criteria if needed to reach the desired count
  for i in range(len(criteria), criteria_count):
    criteria.append(
      Criterion(
        criterion_id=f"cr-generic-{i}",
        name=f"Generic Criterion {i}",
        criterion_value="Some rule.",
        severity=Severity.WARNING,
      )
    )

  mock_guideline = Guideline(
    guideline_id="gl-visual-identity",
    guideline_version_id="v2",
    name="Visual Identity Guideline",
    description="Core visual rules.",
    file_uri="",
    applicable_categories=[],
    criteria=criteria,
  )
  assets = []
  for i in range(asset_count):
    mock_asset_version = AssetVersion(
      id=f"asset-version-id-{i + 1}",
      source_prompt="A close-up of a gold watch on a man's wrist",
      gcs_path=f"gs://bucket/asset-{i + 1}.jpg",
      url="https://example.com/asset.jpg",
      thumbnail_url="https://example.com/thumbnail.jpg",
    )
    mock_asset_group = AssetGroup(
      id=f"asset-id-{i + 1}",
      name=f"Asset {i + 1}",
      category="IMAGE",
      active_version=mock_asset_version,
    )
    assets.append(mock_asset_group)

  return Campaign(
    campaign_id="camp-xyz-789",
    campaign_version_id="v2",
    name="Q3 Product Launch",
    description="Test campaign for new watch series.",
    additional_guidance="Avoid any text that is not the brand logo.",
    assets=assets,
    guidelines=[mock_guideline],
  )


def create_mock_eval_result(rubrics, verdicts):
  """Helper to create a mock EvalResult object with a metrics_table."""
  mock_result = MagicMock()
  mock_result.metrics_table = pd.DataFrame(
    [
      {
        "rubrics_internal": rubrics,
        "gecko_metric/verdicts": verdicts,
      }
    ]
  )
  return mock_result


@pytest.fixture
def mock_eval_service():
  """Provides a mocked EvalService instance for testing."""
  with (
    patch("backend.eval.service.vertexai.init"),
    patch("backend.eval.service.GenerativeModel") as mock_generative_model,
    patch("backend.eval.service.RubricBasedMetric") as mock_rubric_metric_class,
    patch("backend.eval.service.EvalTask") as mock_eval_task_class,
    patch("backend.eval.service.firestore_db") as mock_firestore_db,
  ):
    mock_gecko_metric_instance = mock_rubric_metric_class.return_value

    # Mock document retrieval to simulate cache miss by default
    # doc_ref.get() is now awaited, so it should return an awaitable or just be an AsyncMock
    mock_doc = MagicMock()
    mock_doc.exists = False

    async def get_doc():
      return mock_doc

    mock_doc_ref = MagicMock()
    mock_doc_ref.get = MagicMock(side_effect=get_doc)

    # Make .set awaitable
    async def set_doc(data):
      return None

    mock_doc_ref.set = MagicMock(side_effect=set_doc)

    mock_firestore_db.collection.return_value.document.return_value = mock_doc_ref

    evaluator = EvalService(project_id="test-project", location="us-central1", model_name="gemini-pro", batch_size=10)
    yield evaluator, mock_gecko_metric_instance, mock_eval_task_class, mock_generative_model


@pytest.mark.asyncio
async def test_evaluate_asset_with_na_verdict(mock_eval_service):
  """
  Tests that a verdict of 'N/A' is correctly excluded from the score calculation.
  """
  evaluator, mock_gecko_metric, mock_eval_task_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign()

  dsg_rubrics = [CriterionRubric(criterion_id="dsg-1", question="is it a watch?", gt_answer="yes")]
  bas_rubrics = [
    CriterionRubric(criterion_id="bas-1", question="if logo, is it visible?", gt_answer="yes"),
    CriterionRubric(criterion_id="bas-2", question="is background simple?", gt_answer="yes"),
  ]
  mock_gecko_metric.generate_rubrics.side_effect = [
    pd.DataFrame([{"rubrics_internal": dsg_rubrics}]),
    pd.DataFrame([{"rubrics_internal": bas_rubrics}]),
  ]

  mock_eval_task_class.return_value.evaluate.side_effect = [
    create_mock_eval_result(dsg_rubrics, {"is it a watch?": {"verdict": "yes"}}),
    create_mock_eval_result(
      bas_rubrics,
      {
        "if logo, is it visible?": {"verdict": "n/a"},
        "is background simple?": {"verdict": "yes"},
      },
    ),
  ]

  result = await evaluator.evaluate(mock_campaign)
  asset_evaluation = result.results[0]

  assert asset_evaluation.final_score == 1.0
  bas_verdict_group = next(v for v in asset_evaluation.guideline_verdicts if v.guideline_id == "gl-visual-identity")
  assert bas_verdict_group.mean_score == 1.0


@pytest.mark.asyncio
async def test_evaluate_asset_where_all_verdicts_are_na(mock_eval_service):
  """
  Tests that if all verdicts for a guideline are N/A, the score is -1.0.
  """
  evaluator, mock_gecko_metric, mock_eval_task_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign()
  dsg_rubrics = [CriterionRubric(criterion_id="dsg-1", question="q1?", gt_answer="yes")]
  bas_rubrics = [CriterionRubric(criterion_id="bas-1", question="q2?", gt_answer="yes")]
  mock_gecko_metric.generate_rubrics.side_effect = [
    pd.DataFrame([{"rubrics_internal": dsg_rubrics}]),
    pd.DataFrame([{"rubrics_internal": bas_rubrics}]),
  ]

  mock_eval_task_class.return_value.evaluate.side_effect = [
    create_mock_eval_result(dsg_rubrics, {"q1?": {"verdict": "yes"}}),
    create_mock_eval_result(bas_rubrics, {"q2?": {"verdict": "n/a"}}),
  ]

  result = await evaluator.evaluate(mock_campaign)
  asset_evaluation = result.results[0]
  bas_verdict_group = next(v for v in asset_evaluation.guideline_verdicts if v.guideline_id == "gl-visual-identity")

  assert bas_verdict_group.mean_score == -1.0
  assert asset_evaluation.final_score == 0.0  # avg(1.0, -1.0)


@pytest.mark.asyncio
def test_evaluate_asset_parses_and_enforces_blocker_rule(mock_eval_service):
  """
  Tests that the scorer corrects a BLOCKER's gt_answer to 'yes' and scores correctly.
  """
  evaluator, mock_gecko_metric, mock_eval_task_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign()
  bas_rubrics_from_llm = [
    CriterionRubric(criterion_id="cr-logo-visible", question="Is the logo visible?", gt_answer="no"),
    CriterionRubric(criterion_id="cr-background-simple", question="Is the background simple?", gt_answer="yes"),
  ]
  mock_gecko_metric.generate_rubrics.return_value = pd.DataFrame([{"rubrics_internal": bas_rubrics_from_llm}])

  verdicts = {"is the logo visible?": {"verdict": "yes"}, "is the background simple?": {"verdict": "yes"}}
  mock_eval_task_class.return_value.evaluate.return_value = create_mock_eval_result(bas_rubrics_from_llm, verdicts)

  score, guideline_verdicts = evaluator._run_evaluation_task(
    prompt_template="",
    prompt_params={},
    asset_uri="",
    guideline_id="gl-visual-identity",
    guideline=mock_campaign.guidelines[0],
  )

  assert score == 1.0
  blocker_verdict = next(v for v in guideline_verdicts if v.criterion_id == "cr-logo-visible")
  assert blocker_verdict.gt_answer == "yes"
  assert blocker_verdict.verdict == "yes"


@pytest.mark.asyncio
async def test_evaluate_asset_with_blocker_failure(mock_eval_service):
  """
  Tests scoring when a BLOCKER criterion fails the verdict stage.
  """
  evaluator, mock_gecko_metric, mock_eval_task_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign()
  dsg_rubrics = [CriterionRubric(criterion_id="dsg-1", question="is it a watch?", gt_answer="yes")]
  bas_rubrics = [
    CriterionRubric(criterion_id="cr-logo-visible", question="is logo visible?", gt_answer="yes"),
    CriterionRubric(criterion_id="cr-background-simple", question="is background simple?", gt_answer="yes"),
  ]
  mock_gecko_metric.generate_rubrics.side_effect = [
    pd.DataFrame([{"rubrics_internal": dsg_rubrics}]),
    pd.DataFrame([{"rubrics_internal": bas_rubrics}]),
  ]

  mock_eval_task_class.return_value.evaluate.side_effect = [
    create_mock_eval_result(dsg_rubrics, {"is it a watch?": {"verdict": "yes"}}),
    create_mock_eval_result(
      bas_rubrics, {"is logo visible?": {"verdict": "no"}, "is background simple?": {"verdict": "yes"}}
    ),
  ]

  result = await evaluator.evaluate(mock_campaign)
  asset_evaluation = result.results[0]

  # DSG score = 1.0. BAS score = 0.5. Final = avg(1.0, 0.5) = 0.75
  assert asset_evaluation.final_score == 0.75
  bas_verdict_group = next(v for v in asset_evaluation.guideline_verdicts if v.guideline_id == "gl-visual-identity")
  assert bas_verdict_group.mean_score == 0.5


@pytest.mark.asyncio
async def test_evaluate_campaign_aggregates_results(mock_eval_service):
  """
  Tests that the 'evaluate' method correctly averages scores from multiple assets.
  """
  evaluator, mock_gecko_metric, mock_eval_task_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign(asset_count=2)

  asset1_dsg_rubrics = [CriterionRubric(criterion_id="dsg-1", question="A1Q1?", gt_answer="yes")]
  asset1_bas_rubrics = [CriterionRubric(criterion_id="bas-1", question="A1Q2?", gt_answer="yes")]
  asset2_dsg_rubrics = [CriterionRubric(criterion_id="dsg-2", question="A2Q1?", gt_answer="yes")]
  asset2_bas_rubrics = [CriterionRubric(criterion_id="bas-2", question="A2Q2?", gt_answer="yes")]

  mock_gecko_metric.generate_rubrics.side_effect = [
    pd.DataFrame([{"rubrics_internal": asset1_dsg_rubrics}]),
    pd.DataFrame([{"rubrics_internal": asset1_bas_rubrics}]),
    pd.DataFrame([{"rubrics_internal": asset2_dsg_rubrics}]),
    pd.DataFrame([{"rubrics_internal": asset2_bas_rubrics}]),
  ]

  asset1_dsg = create_mock_eval_result(asset1_dsg_rubrics, {"a1q1?": {"verdict": "yes"}})
  asset1_bas = create_mock_eval_result(asset1_bas_rubrics, {"a1q2?": {"verdict": "yes"}})
  asset2_dsg = create_mock_eval_result(asset2_dsg_rubrics, {"a2q1?": {"verdict": "yes"}})
  asset2_bas = create_mock_eval_result(asset2_bas_rubrics, {"a2q2?": {"verdict": "no"}})

  mock_eval_task_class.return_value.evaluate.side_effect = [asset1_dsg, asset1_bas, asset2_dsg, asset2_bas]
  result = await evaluator.evaluate(mock_campaign)

  assert isinstance(result, CampaignEvaluationResult)
  assert result.mean_score == 0.75
  assert len(result.results) == 2
  assert result.results[0].final_score == 1.0
  assert result.results[1].final_score == 0.5


@pytest.mark.asyncio
async def test_evaluate_asset_no_rubrics_generated(mock_eval_service):
  """
  Tests the case where the EvalTask fails to generate any rubrics for a guideline.
  """
  evaluator, mock_gecko_metric, mock_eval_task_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign()
  dsg_rubrics = [CriterionRubric(criterion_id="dsg-1", question="q1?", gt_answer="yes")]
  mock_gecko_metric.generate_rubrics.side_effect = [
    pd.DataFrame([{"rubrics_internal": dsg_rubrics}]),
    pd.DataFrame([{"rubrics_internal": []}]),
  ]

  mock_eval_task_class.return_value.evaluate.side_effect = [
    create_mock_eval_result(dsg_rubrics, {"q1?": {"verdict": "yes"}}),
    create_mock_eval_result([], {}),
  ]

  result = await evaluator.evaluate(mock_campaign)
  asset_evaluation = result.results[0]
  bas_verdict_group = next(v for v in asset_evaluation.guideline_verdicts if v.guideline_id == "gl-visual-identity")

  assert bas_verdict_group.mean_score == 0.0
  assert asset_evaluation.final_score == 0.5


@pytest.mark.asyncio
def test_evaluate_asset_with_batching(mock_eval_service):
  """
  Tests that if a large number of rubrics are generated, they are batched
  correctly and the final score is aggregated from all batches.
  """
  evaluator, mock_gecko_metric, mock_eval_task_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign()

  total_rubrics = 20
  all_rubrics = [
    CriterionRubric(criterion_id=f"rid-{i}", question=f"q{i}?", gt_answer="yes") for i in range(total_rubrics)
  ]
  mock_gecko_metric.generate_rubrics.return_value = pd.DataFrame([{"rubrics_internal": all_rubrics}])

  # Batch 1: 10 rubrics, all pass
  verdicts_batch1 = {f"q{i}?": {"verdict": "yes"} for i in range(10)}
  # Batch 2: 10 rubrics, 5 fail and 5 n/a
  verdicts_batch2 = {f"q{i}?": {"verdict": "no"} for i in range(10, 15)}
  verdicts_batch2.update({f"q{i}?": {"verdict": "n/a"} for i in range(15, 20)})

  rubrics_batch1 = all_rubrics[:10]
  rubrics_batch2 = all_rubrics[10:]

  mock_eval_task_class.return_value.evaluate.side_effect = [
    create_mock_eval_result(rubrics_batch1, verdicts_batch1),
    create_mock_eval_result(rubrics_batch2, verdicts_batch2),
  ]

  score, guideline_verdicts = evaluator._run_evaluation_task(
    prompt_template="",
    prompt_params={},
    asset_uri="",
    guideline_id="gl-visual-identity",
    guideline=mock_campaign.guidelines[0],
  )

  # 10 correct out of 15 total
  assert score == pytest.approx(10 / 15)
  assert len(guideline_verdicts) == 20
  assert mock_eval_task_class.return_value.evaluate.call_count == 2


def test_compute_scores_from_result_logic():
  """
  Tests the _compute_scores_from_result function directly with various cases.
  """
  mock_guideline = create_mock_campaign().guidelines[0]

  rubrics = [
    CriterionRubric(guideline_id="gl-id", criterion_id="cr-1", question="q1-correct", gt_answer="yes"),
    CriterionRubric(guideline_id="gl-id", criterion_id="cr-2", question="q2-incorrect", gt_answer="yes"),
    CriterionRubric(guideline_id="gl-id", criterion_id="cr-3", question="q3-na", gt_answer="yes"),
    CriterionRubric(guideline_id="gl-id", criterion_id="cr-logo-visible", question="q4-blocker", gt_answer="no"),
  ]
  verdicts = {
    "q1-correct": {"verdict": "yes"},
    "q2-incorrect": {"verdict": "no"},
    "q3-na": {"verdict": "n/a"},
    "q4-blocker": {"verdict": "yes"},
  }
  df = pd.DataFrame([{"rubrics_internal": rubrics, "gecko_metric/verdicts": verdicts}])

  mean_score, criterion_verdicts = _compute_scores_from_result(df, mock_guideline)

  assert mean_score == pytest.approx(2 / 3)
  assert len(criterion_verdicts) == 4

  blocker_verdict = next(v for v in criterion_verdicts if v.criterion_id == "cr-logo-visible")
  assert blocker_verdict.gt_answer == "yes"
  assert blocker_verdict.verdict == "yes"


def test_parser_handles_malformed_json():
  """Tests the parser's resilience to bad JSON from the model."""
  malformed_json_string = '{"qas": [{"criterion_id": "cr-1"}'
  result = _parse_json_to_rubrics(malformed_json_string)
  assert result["rubrics_internal"] == []
  assert "Error" in result["questions"]


def test_parser_handles_missing_required_keys():
  """
  Tests that the parser skips rubrics that are missing required keys.
  """
  payload_with_missing_keys = {
    "qas": [
      {"criterion_id": "cr-valid", "question": "This one is good", "answer": "yes"},
      {"criterion_id": "cr-bad-1", "gt_justification": "This one is bad, no question"},
    ]
  }
  json_string = json.dumps(payload_with_missing_keys)
  result = _parse_json_to_rubrics(json_string)

  assert len(result["rubrics_internal"]) == 0
  assert "Error" in result["questions"]


def test_parser_handles_empty_qas_list():
  """Tests the parser with a valid JSON structure but an empty 'qas' list."""
  json_string = '{"qas": []}'
  result = _parse_json_to_rubrics(json_string)
  assert result["rubrics_internal"] == []
  assert result["questions"] == ""


@pytest.mark.asyncio
async def test_evaluate_asset_with_criteria_filtering(mock_eval_service):
  """
  Tests that the AI-powered criteria filtering works and the evaluation is run
  only on the filtered subset of criteria.
  """
  evaluator, mock_gecko_metric, mock_eval_task_class, _ = mock_eval_service
  # Create a campaign with 11 criteria to trigger filtering (batch_size is 10)
  mock_campaign = create_mock_campaign(criteria_count=11)

  # Mock the filtering model's response to return only one relevant criterion
  mock_filtering_response = MagicMock()
  mock_filtering_response.text = '{"relevant_criterion_ids": ["cr-logo-visible"]}'

  # Patch the filtering_model on the already-created evaluator instance
  mock_filtering_model_instance = MagicMock()
  mock_filtering_model_instance.generate_content.return_value = mock_filtering_response
  evaluator.filtering_model = mock_filtering_model_instance

  # Mock the main evaluation pipeline
  dsg_rubrics = [CriterionRubric(criterion_id="dsg-1", question="is it a watch?", gt_answer="yes")]
  # BAS rubrics should only be generated for the single filtered criterion
  bas_rubrics = [CriterionRubric(criterion_id="cr-logo-visible", question="is logo visible?", gt_answer="yes")]
  mock_gecko_metric.generate_rubrics.side_effect = [
    pd.DataFrame([{"rubrics_internal": dsg_rubrics}]),
    pd.DataFrame([{"rubrics_internal": bas_rubrics}]),
  ]
  mock_eval_task_class.return_value.evaluate.side_effect = [
    create_mock_eval_result(dsg_rubrics, {"is it a watch?": {"verdict": "yes"}}),
    create_mock_eval_result(bas_rubrics, {"is logo visible?": {"verdict": "yes"}}),
  ]

  # Spy on the internal method to check what it's called with
  with patch.object(evaluator, "_run_evaluation_task", wraps=evaluator._run_evaluation_task) as spy_run_task:
    await evaluator.evaluate(mock_campaign)

    # Find the call for the Brand Alignment (BAS) evaluation
    bas_call = next(call for call in spy_run_task.call_args_list if call.kwargs["guideline_id"] == "gl-visual-identity")
    passed_guideline = bas_call.kwargs["guideline"]

    # Assert that the guideline passed to the task has been filtered
    assert len(passed_guideline.criteria) == 1
    assert passed_guideline.criteria[0].criterion_id == "cr-logo-visible"
