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

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_root():
  response = client.get("/")
  assert response.status_code == 200
  assert response.json() == {"message": "Welcome to Brand Aligner API"}


def test_health_check():
  response = client.get("/api/v1/health")
  assert response.status_code == 200
  data = response.json()
  assert data["status"] == "healthy"
  assert "timestamp" in data
  assert data["service"] == "Brand Aligner API"


def test_hello_world():
  response = client.get("/api/v1/health/hello")
  assert response.status_code == 200
  assert response.json() == {"message": "Hello, World! This is the Brand Aligner API."}
