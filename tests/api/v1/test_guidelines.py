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

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.core.database import get_db
from backend.core.models import Category, Criterion, Guideline, GuidelineStatus
from backend.core.repositories import GuidelineRepository
from backend.main import app

client = TestClient(app)

# Mock Repository
mock_repo = MagicMock(spec=GuidelineRepository)


# Override get_db dependency
async def override_get_db():
  yield AsyncMock()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
def mock_guideline_repo():
  with patch("backend.api.v1.guidelines.GuidelineRepository", return_value=mock_repo):
    yield mock_repo


@pytest.fixture
def mock_auth():
  # Mock authentication to bypass security for tests
  with patch("backend.api.v1.guidelines.get_current_user_multi") as mock_auth:
    mock_auth.return_value = {"email": "test@example.com"}
    yield mock_auth


@pytest.fixture
def sample_guideline():
  return Guideline(
    guideline_id="test_guideline_id",
    guideline_version_id="1",
    name="Test Guideline",
    description="Test Description",
    file_uri="gs://bucket/test.pdf",
    applicable_categories=[Category.IMAGE],
    criteria=[
      Criterion(criterion_id="c1", name="Logo Rule", criterion_value="Logo must be visible", severity="BLOCKER")
    ],
    status=GuidelineStatus.COMPLETED,
    progress=100,
  )


def test_list_guidelines(mock_guideline_repo, mock_auth, sample_guideline):
  mock_guideline_repo.list = AsyncMock(return_value=[sample_guideline])

  response = client.get("/api/v1/guidelines")

  assert response.status_code == 200
  data = response.json()
  assert len(data) == 1
  assert data[0]["guideline_id"] == "test_guideline_id"
  assert data[0]["name"] == "Test Guideline"


def test_create_manual_guideline(mock_guideline_repo, mock_auth):
  request_data = {
    "name": "Manual Guide",
    "description": "Manually created",
    "applicable_categories": ["IMAGE"],
    "criteria": [
      {
        "criterion_id": "c_new",
        "name": "Manual Rule",
        "criterion_value": "Must be manually checked",
        "severity": "WARNING",
      }
    ],
  }

  mock_guideline_repo.create = AsyncMock()

  response = client.post("/api/v1/guidelines/manual", json=request_data)

  assert response.status_code == 201
  data = response.json()
  assert data["name"] == "Manual Guide"
  assert data["status"] == "COMPLETED"
  assert len(data["criteria"]) == 1
  assert data["criteria"][0]["name"] == "Manual Rule"

  mock_guideline_repo.create.assert_called_once()


def test_update_guideline_criteria(mock_guideline_repo, mock_auth, sample_guideline):
  mock_guideline_repo.get = AsyncMock(return_value=sample_guideline)
  mock_guideline_repo.update = AsyncMock()

  update_data = {
    "criteria": [
      {
        "criterion_id": "c1_updated",
        "name": "Updated Logo Rule",
        "criterion_value": "Logo must be VERY visible",
        "severity": "BLOCKER",
      }
    ]
  }

  response = client.put(f"/api/v1/guidelines/{sample_guideline.guideline_id}", json=update_data)

  assert response.status_code == 200
  data = response.json()
  assert len(data["criteria"]) == 1
  assert data["criteria"][0]["name"] == "Updated Logo Rule"

  mock_guideline_repo.update.assert_called_once()


def test_get_guideline_not_found(mock_guideline_repo, mock_auth):
  mock_guideline_repo.get = AsyncMock(return_value=None)

  response = client.get("/api/v1/guidelines/non_existent_id")

  assert response.status_code == 404


def test_delete_guideline(mock_guideline_repo, mock_auth, sample_guideline):
  mock_guideline_repo.get = AsyncMock(return_value=sample_guideline)
  mock_guideline_repo.delete = AsyncMock()

  response = client.delete("/api/v1/guidelines/test_id")

  assert response.status_code == 200
  mock_guideline_repo.delete.assert_called_once()
