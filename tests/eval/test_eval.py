import json
from unittest.mock import MagicMock, patch

import pytest

from backend.core.models import (
  AssetEvaluation,
  AssetGroup,
  AssetVersion,
  Campaign,
  CampaignEvaluationResult,
  Criterion,
  Guideline,
)
from backend.eval.service import EvalService


def create_mock_campaign(asset_count=1):
  """Creates a mock Campaign object with test data."""
  mock_criterion1 = Criterion(
    criterion_id="cr-logo-placement",
    name="Logo Placement",
    criterion_value="The logo must be in the top-right corner.",
    severity="BLOCKER",
  )
  mock_criterion2 = Criterion(
    criterion_id="cr-color-palette",
    name="Color Palette",
    criterion_value="Use only the primary brand colors (blue, white).",
    severity="WARNING",
  )
  mock_guideline = Guideline(
    guideline_id="gl-main-branding",
    guideline_version_id="v1",
    name="Main Branding Guideline",
    description="Core branding rules.",
    file_uri="",
    applicable_categories=[],
    criteria=[mock_criterion1, mock_criterion2],
  )
  assets = []
  for i in range(asset_count):
    mock_asset_version = AssetVersion(
      id=f"asset-version-id-{i + 1}",
      source_prompt=f"A vibrant image for asset {i + 1}",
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
    campaign_id="camp-123",
    campaign_version_id="v1",
    name="Test Campaign",
    description="A campaign for testing.",
    additional_guidance="No extra guidance.",
    assets=assets,
    guidelines=[mock_guideline],
  )


@pytest.fixture
def mock_eval_service():
  """Provides a mocked Evaluator instance for testing."""
  with (
    patch("backend.eval.service.vertexai.init") as mock_init,
    patch("backend.eval.service.GenerativeModel") as mock_model_class,
    patch("backend.eval.service.Part") as mock_part_class,
  ):
    # The Evaluator is now instantiated while the patches are active
    evaluator = EvalService(
      project_id="test-project", location="us-central1", model_name="gemini-pro"
    )
    # We can yield all the mocks along with the instance for inspection in tests
    yield evaluator, mock_model_class, mock_part_class


def test_evaluate_asset_happy_path(mock_eval_service):
  """
  Tests the successful evaluation of a single asset where all verdicts are correct.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign(asset_count=1)
  mock_asset = mock_campaign.assets[0]
  mock_model_instance = mock_model_class.return_value

  mock_rubric_payload = {
    "qas": [
      {
        "criterion_id": "cr-logo-placement",
        "question": "Where is the logo located?",
        "choices": ["a) top-left", "b) top-right", "c) bottom-left"],
        "answer": "b",
        "justification": "The logo should be top-right.",
      },
      {
        "criterion_id": "cr-color-palette",
        "question": "What colors are used?",
        "choices": ["a) red, green", "b) blue, white", "c) yellow, black"],
        "answer": "b",
        "justification": "Primary brand colors are blue and white.",
      },
    ]
  }
  mock_rubric_response = MagicMock(text=json.dumps(mock_rubric_payload))

  mock_verdict_text = """
        <question>
        Question: Where is the logo located?
        Verdict: b
        </question>
        <question>
        Question: What colors are used?
        Verdict: b
        </question>
        """
  mock_verdict_response = MagicMock(text=mock_verdict_text)

  mock_model_instance.generate_content.side_effect = [
    mock_rubric_response,
    mock_verdict_response,
  ]

  result = evaluator.evaluate_asset(
    asset_id=mock_asset.id,
    asset_uri=mock_asset.active_version.gcs_path,
    description=mock_asset.active_version.source_prompt,
    guidelines=mock_campaign.guidelines,
    additional_guidance=mock_campaign.additional_guidance,
  )

  assert isinstance(result, AssetEvaluation)
  assert result.asset_id == "asset-id-1"
  assert result.final_score == 1.0
  assert len(result.guideline_verdicts) == 1
  assert result.guideline_verdicts[0].mean_score == 1.0
  assert len(result.guideline_verdicts[0].verdicts) == 2
  assert result.guideline_verdicts[0].verdicts[0].verdict.strip() == "b"
  assert mock_model_instance.generate_content.call_count == 2


def test_evaluate_asset_with_incorrect_verdict(mock_eval_service):
  """
  Tests that scores are calculated correctly when some verdicts are wrong.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign(asset_count=1)
  mock_model_instance = mock_model_class.return_value
  mock_rubric_payload = {
    "qas": [
      {
        "criterion_id": "cr-1",
        "question": "Q1?",
        "choices": ["a", "b"],
        "answer": "a",
        "justification": "",
      },
      {
        "criterion_id": "cr-2",
        "question": "Q2?",
        "choices": ["c", "d"],
        "answer": "c",
        "justification": "",
      },
    ]
  }
  mock_verdict_text = "<question>Question: Q1?\nVerdict: a</question><question>Question: Q2?\nVerdict: d</question>"
  mock_model_instance.generate_content.side_effect = [
    MagicMock(text=json.dumps(mock_rubric_payload)),
    MagicMock(text=mock_verdict_text),
  ]

  result = evaluator.evaluate_asset(
    asset_id="asset-id-1",
    asset_uri="gs://b/a.jpg",
    description="desc",
    guidelines=mock_campaign.guidelines,
  )

  assert result.final_score == 0.5
  assert result.guideline_verdicts[0].mean_score == 0.5


def test_evaluate_asset_no_rubrics_generated(mock_eval_service):
  """
  Tests the case where the model fails to generate any rubrics.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_campaign = create_mock_campaign(asset_count=1)
  mock_model_instance = mock_model_class.return_value
  mock_rubric_payload = {"qas": []}
  mock_model_instance.generate_content.return_value = MagicMock(
    text=json.dumps(mock_rubric_payload)
  )

  result = evaluator.evaluate_asset(
    asset_id="asset-id-1",
    asset_uri="gs://b/a.jpg",
    description="desc",
    guidelines=mock_campaign.guidelines,
  )

  assert result.final_score == 0
  assert len(result.guideline_verdicts) == 0
  mock_model_instance.generate_content.assert_called_once()


def test_evaluate_campaign_aggregates_results(mock_eval_service):
  """
  Tests that the main 'evaluate' method correctly processes multiple assets and averages their scores.
  """
  evaluator, mock_model_class, _ = mock_eval_service
  mock_campaign_two_assets = create_mock_campaign(asset_count=2)
  mock_model_instance = mock_model_class.return_value

  rubrics_asset1 = MagicMock(
    text=json.dumps(
      {
        "qas": [
          {
            "criterion_id": "c1",
            "question": "Q1?",
            "answer": "a",
            "choices": [],
            "justification": "",
          }
        ]
      }
    )
  )
  verdicts_asset1 = MagicMock(text="<question>Question: Q1?\nVerdict: a</question>")

  rubrics_asset2 = MagicMock(
    text=json.dumps(
      {
        "qas": [
          {
            "criterion_id": "c1",
            "question": "Q2?",
            "answer": "b",
            "choices": [],
            "justification": "",
          }
        ]
      }
    )
  )
  verdicts_asset2 = MagicMock(text="<question>Question: Q2?\nVerdict: c</question>")

  mock_model_instance.generate_content.side_effect = [
    rubrics_asset1,
    verdicts_asset1,
    rubrics_asset2,
    verdicts_asset2,
  ]

  result = evaluator.evaluate(mock_campaign_two_assets)

  assert isinstance(result, CampaignEvaluationResult)
  assert result.mean_score == 0.5
  assert len(result.results) == 2
  assert result.results[0].asset_id == "asset-id-1"
  assert result.results[0].final_score == 1.0
  assert result.results[1].asset_id == "asset-id-2"
  assert result.results[1].final_score == 0.0


def test_parser_handles_malformed_json(mock_eval_service):
  """
  Tests the static parser method's resilience to bad JSON from the model.
  """
  evaluator, _, _ = mock_eval_service
  malformed_json_string = '{"qas": [{"question": "good"}'  # Missing closing brackets
  rubrics = evaluator._parse_json_to_rubrics(malformed_json_string, "gl-1")
  assert rubrics == []


def test_parser_handles_missing_criterion_id(mock_eval_service):
  """
  Tests that the parser skips rubrics that are missing the required 'criterion_id'.
  """
  evaluator, _, _ = mock_eval_service
  payload_with_missing_id = {
    "qas": [
      {
        "criterion_id": "cr-valid",
        "question": "This one is good",
        "answer": "a",
        "choices": [],
        "justification": "",
      },
      {
        "question": "This one is bad",
        "answer": "b",
        "choices": [],
        "justification": "",
      },
    ]
  }
  json_string = json.dumps(payload_with_missing_id)
  rubrics = evaluator._parse_json_to_rubrics(json_string, "gl-1")

  assert len(rubrics) == 1
  assert rubrics[0].criterion_id == "cr-valid"
