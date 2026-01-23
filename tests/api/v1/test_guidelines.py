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

import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.core.models import Guideline, GuidelineStatus, Category, Criterion

client = TestClient(app)

@pytest.fixture
def mock_firestore_db():
    with patch("backend.api.v1.guidelines.firestore_db") as mock_db:
        yield mock_db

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
            Criterion(
                criterion_id="c1",
                name="Logo Rule",
                criterion_value="Logo must be visible",
                severity="BLOCKER"
            )
        ],
        status=GuidelineStatus.COMPLETED,
        progress=100
    )

def test_list_guidelines(mock_firestore_db, mock_auth, sample_guideline):
    # Setup mock return values
    mock_doc = MagicMock()
    mock_doc.to_dict.return_value = sample_guideline.model_dump(mode="json")
    
    # Mock stream to return an async iterator-like or list
    # Since firestore_db.collection().stream() is mocked, we need to handle the async for loop if applicable
    # However, list_guidelines uses `async for doc in ...stream()`
    # We need to mock the stream method to return an async iterator
    
    class AsyncIterator:
        def __init__(self, items):
            self.items = items

        def __aiter__(self):
            self._iter = iter(self.items)
            return self

        async def __anext__(self):
            try:
                return next(self._iter)
            except StopIteration:
                raise StopAsyncIteration

    mock_firestore_db.collection.return_value.stream.return_value = AsyncIterator([mock_doc])

    response = client.get("/api/v1/guidelines")
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["guideline_id"] == "test_guideline_id"
    assert data[0]["name"] == "Test Guideline"

def test_create_manual_guideline(mock_firestore_db, mock_auth):
    request_data = {
        "name": "Manual Guide",
        "description": "Manually created",
        "applicable_categories": ["IMAGE"],
        "criteria": [
            {
                "criterion_id": "c_new",
                "name": "Manual Rule",
                "criterion_value": "Must be manually checked",
                "severity": "WARNING"
            }
        ]
    }

    # Mock the set operation
    mock_doc_ref = MagicMock()
    mock_doc_ref.set = AsyncMock()
    mock_firestore_db.collection.return_value.document.return_value = mock_doc_ref

    response = client.post("/api/v1/guidelines/manual", json=request_data)

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Manual Guide"
    assert data["status"] == "COMPLETED"
    assert len(data["criteria"]) == 1
    assert data["criteria"][0]["name"] == "Manual Rule"
    
    # Verify Firestore call
    mock_firestore_db.collection.assert_called_with("guidelines")
    mock_doc_ref.set.assert_called_once()

def test_update_guideline_criteria(mock_firestore_db, mock_auth, sample_guideline):
    # Mock getting the existing guideline
    mock_doc_ref = MagicMock()
    mock_doc_snapshot = MagicMock()
    mock_doc_snapshot.exists = True
    mock_doc_snapshot.to_dict.return_value = sample_guideline.model_dump(mode="json")
    
    # Setup async mocks
    mock_doc_ref.get = AsyncMock(return_value=mock_doc_snapshot)
    mock_doc_ref.set = AsyncMock()
    mock_firestore_db.collection.return_value.document.return_value = mock_doc_ref

    update_data = {
        "criteria": [
            {
                "criterion_id": "c1_updated",
                "name": "Updated Logo Rule",
                "criterion_value": "Logo must be VERY visible",
                "severity": "BLOCKER"
            }
        ]
    }

    response = client.put(f"/api/v1/guidelines/{sample_guideline.guideline_id}", json=update_data)

    assert response.status_code == 200
    data = response.json()
    assert len(data["criteria"]) == 1
    assert data["criteria"][0]["name"] == "Updated Logo Rule"
    
    # Verify Firestore set was called with updated data
    mock_doc_ref.set.assert_called_once()
    args, _ = mock_doc_ref.set.call_args
    saved_data = args[0]
    assert saved_data["criteria"][0]["name"] == "Updated Logo Rule"

def test_get_guideline_not_found(mock_firestore_db, mock_auth):
    # Mock document not existing
    mock_doc_ref = MagicMock()
    mock_doc_snapshot = MagicMock()
    mock_doc_snapshot.exists = False
    
    mock_doc_ref.get = AsyncMock(return_value=mock_doc_snapshot)
    mock_firestore_db.collection.return_value.document.return_value = mock_doc_ref

    response = client.get("/api/v1/guidelines/non_existent_id")
    
    assert response.status_code == 404

def test_delete_guideline(mock_firestore_db, mock_auth):
    mock_doc_ref = MagicMock()
    mock_doc_ref.delete = AsyncMock()
    mock_firestore_db.collection.return_value.document.return_value = mock_doc_ref

    response = client.delete("/api/v1/guidelines/test_id")
    
    assert response.status_code == 200
    mock_doc_ref.delete.assert_called_once()
