import json
from unittest.mock import MagicMock, patch

import pytest

from backend.core.models import (
  AssetGroup,
  AssetVersion,
  Campaign,
  CampaignEvaluationResult,
  Criterion,
  Guideline,
  Severity,
)
from backend.eval.service import EvalService


def create_mock_campaign(asset_count=1):
  """Creates a mock Campaign object with test data reflecting new logic."""
  mock_blocker_criterion = Criterion(
    criterion_id="cr-logo-visible",
    name="Logo Visibility",
    criterion_value="The company logo must be clearly visible.",
    severity=Severity.BLOCKER,
  )
  mock_warning_criterion = Criterion(
    criterion_id="cr-background-simple",
    name="Background Simplicity",
    criterion_value="The background should be simple and not distracting.",
    severity=Severity.WARNING,
  )
  mock_guideline = Guideline(
    guideline_id="gl-visual-identity",
    guideline_version_id="v2",
    name="Visual Identity Guideline",
    description="Core visual rules.",
    file_uri="",
    applicable_categories=[],
    criteria=[mock_blocker_criterion, mock_warning_criterion],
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


@pytest.fixture
def mock_eval_service():
  """Provides a mocked Evaluator instance for testing."""
  with (
    patch("backend.eval.service.vertexai.init"),
    patch("backend.eval.service.GenerativeModel") as mock_model_class,
    patch("backend.eval.service.Part") as mock_part_class,
  ):
    evaluator = EvalService(project_id="test-project", location="us-central1", model_name="gemini-pro")
    yield evaluator, mock_model_class, mock_part_class


def test_evaluate_asset_with_na_verdict(mock_eval_service):
  """
  Tests that a verdict of 'N/A' is correctly excluded from the score calculation.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign()
  mock_model_instance = mock_model_class.return_value

  mock_rubric_payload = {
    "qas": [
      {"criterion_id": "cr-logo-visible", "question": "if logo, is it visible?", "answer": "yes"},
      {"criterion_id": "cr-background-simple", "question": "is background simple?", "answer": "yes"},
    ]
  }
  mock_verdict_text = """
    <question>Question: if logo, is it visible?\nVerdict: N/A</question>
    <question>Question: is background simple?\nVerdict: Yes</question>
    """
  mock_model_instance.generate_content.side_effect = [
    MagicMock(text=json.dumps(mock_rubric_payload)),
    MagicMock(text=mock_verdict_text),
  ]

  result = evaluator.evaluate(mock_campaign)
  asset_evaluation = result.results[0]

  assert asset_evaluation.final_score == 1.0
  assert asset_evaluation.guideline_verdicts[0].mean_score == 1.0
  assert len(asset_evaluation.guideline_verdicts[0].verdicts) == 2

  na_verdict = next(v for v in asset_evaluation.guideline_verdicts[0].verdicts if v.verdict == "n/a")
  assert na_verdict is not None


def test_evaluate_asset_where_all_verdicts_are_na(mock_eval_service):
  """
  Tests that if all verdicts for a guideline are N/A, the score is 0 and not an error.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign()
  mock_model_instance = mock_model_class.return_value

  mock_rubric_payload = {"qas": [{"criterion_id": "cr-logo-visible", "question": "q1?", "answer": "yes"}]}
  mock_verdict_text = "<question>Question: q1?\nVerdict: N/A</question>"
  mock_model_instance.generate_content.side_effect = [
    MagicMock(text=json.dumps(mock_rubric_payload)),
    MagicMock(text=mock_verdict_text),
  ]

  result = evaluator.evaluate(mock_campaign)
  asset_evaluation = result.results[0]

  assert asset_evaluation.guideline_verdicts[0].mean_score == -1
  assert asset_evaluation.final_score == -1
  assert len(asset_evaluation.guideline_verdicts[0].verdicts) == 1


def test_evaluate_asset_parses_and_enforces_blocker_rule(mock_eval_service):
  """
  Tests that the parser correctly overrides a BLOCKER's gt_answer to 'yes',
  even if the LLM mistakenly returns 'no'.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign()
  mock_model_instance = mock_model_class.return_value

  mock_rubric_payload = {
    "qas": [
      {
        "criterion_id": "cr-logo-visible",  # This is a BLOCKER
        "question": "Is the company logo clearly visible?",
        "answer": "no",  # Incorrectly suggested by LLM
        "justification": "A mistaken justification.",
      },
      {
        "criterion_id": "cr-background-simple",  # This is a WARNING
        "question": "Is the background simple?",
        "answer": "yes",
        "justification": "The background is simple.",
      },
    ]
  }
  mock_verdict_text = """
    <question>Question: is the company logo clearly visible?\nVerdict: Yes</question>
    <question>Question: is the background simple?\nVerdict: Yes</question>
    """
  mock_model_instance.generate_content.side_effect = [
    MagicMock(text=json.dumps(mock_rubric_payload)),
    MagicMock(text=mock_verdict_text),
  ]

  result = evaluator.evaluate(mock_campaign)
  asset_evaluation = result.results[0]

  assert asset_evaluation.final_score == 1.0

  guideline_verdict = asset_evaluation.guideline_verdicts[0]
  assert guideline_verdict.mean_score == 1.0

  blocker_verdict = next(v for v in guideline_verdict.verdicts if v.criterion_id == "cr-logo-visible")
  assert blocker_verdict.gt_answer == "yes"
  assert blocker_verdict.verdict == "yes"


def test_evaluate_asset_with_blocker_failure(mock_eval_service):
  """
  Tests scoring when a BLOCKER criterion fails the verdict stage.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign()
  mock_model_instance = mock_model_class.return_value

  mock_rubric_payload = {
    "qas": [
      {
        "criterion_id": "cr-logo-visible",
        "question": "Is logo visible?",
        "answer": "yes",
      },
      {
        "criterion_id": "cr-background-simple",
        "question": "Is background simple?",
        "answer": "yes",
      },
    ]
  }
  mock_verdict_text = """
    <question>Question: is logo visible?\nVerdict: No</question>
    <question>Question: is background simple?\nVerdict: Yes</question>
    """
  mock_model_instance.generate_content.side_effect = [
    MagicMock(text=json.dumps(mock_rubric_payload)),
    MagicMock(text=mock_verdict_text),
  ]

  result = evaluator.evaluate(mock_campaign)
  asset_evaluation = result.results[0]

  assert asset_evaluation.final_score == 0.5
  assert asset_evaluation.guideline_verdicts[0].mean_score == 0.5


def test_evaluate_campaign_aggregates_results(mock_eval_service):
  """
  Tests that the main 'evaluate' method correctly averages scores from multiple assets.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign(asset_count=2)
  mock_model_instance = mock_model_class.return_value

  rubrics_asset1 = MagicMock(
    text=json.dumps(
      {
        "qas": [
          {"criterion_id": "cr-logo-visible", "question": "Q1?", "answer": "yes"},
          {"criterion_id": "cr-background-simple", "question": "Q2?", "answer": "yes"},
        ]
      }
    )
  )
  verdicts_asset1 = MagicMock(
    text="<question>Question: q1?\nVerdict: yes</question><question>Question: q2?\nVerdict: yes</question>"
  )

  rubrics_asset2 = MagicMock(
    text=json.dumps(
      {
        "qas": [
          {"criterion_id": "cr-logo-visible", "question": "Q3?", "answer": "yes"},
          {"criterion_id": "cr-background-simple", "question": "Q4?", "answer": "yes"},
        ]
      }
    )
  )
  verdicts_asset2 = MagicMock(
    text="<question>Question: q3?\nVerdict: no</question><question>Question: q4?\nVerdict: yes</question>"
  )

  mock_model_instance.generate_content.side_effect = [
    rubrics_asset1,
    verdicts_asset1,
    rubrics_asset2,
    verdicts_asset2,
  ]

  result = evaluator.evaluate(mock_campaign)

  assert isinstance(result, CampaignEvaluationResult)
  assert result.mean_score == 0.75
  assert len(result.results) == 2
  assert result.results[0].final_score == 1.0
  assert result.results[1].final_score == 0.5


def test_evaluate_asset_no_rubrics_generated(mock_eval_service):
  """
  Tests the case where the model fails to generate any rubrics.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_model_instance = mock_model_class.return_value
  mock_campaign = create_mock_campaign()

  mock_rubric_payload = {"qas": []}
  mock_model_instance.generate_content.return_value = MagicMock(text=json.dumps(mock_rubric_payload))

  result = evaluator.evaluate_asset(
    asset_id="asset-id-1",
    asset_uri="gs://b/a.jpg",
    description="desc",
    guidelines=mock_campaign.guidelines,
  )

  assert result.final_score == 0
  assert len(result.guideline_verdicts) == 0
  mock_model_instance.generate_content.assert_called_once()


def test_parser_handles_malformed_json(mock_eval_service):
  """
  Tests the static parser method's resilience to bad JSON from the model.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_guideline = create_mock_campaign().guidelines[0]

  malformed_json_string = '{"qas": [{"criterion_id": "cr-1"}'
  rubrics = EvalService._parse_json_to_rubrics(malformed_json_string, mock_guideline)

  assert rubrics == []


def test_parser_handles_missing_required_keys(mock_eval_service):
  """
  Tests that the parser skips rubrics that are missing required keys like 'criterion_id' or 'answer'.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_guideline = create_mock_campaign().guidelines[0]

  payload_with_missing_keys = {
    "qas": [
      {"criterion_id": "cr-valid", "question": "This one is good", "answer": "yes"},
      {"question": "This one is bad, no id", "answer": "no"},
      {"criterion_id": "cr-bad-2", "question": "This is bad, no answer"},
    ]
  }
  json_string = json.dumps(payload_with_missing_keys)
  rubrics = EvalService._parse_json_to_rubrics(json_string, mock_guideline)

  assert len(rubrics) == 1
  assert rubrics[0].criterion_id == "cr-valid"
