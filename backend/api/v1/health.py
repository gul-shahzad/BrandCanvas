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

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, status

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/health",
  tags=["health"],
)


@router.get(
  "",
  status_code=status.HTTP_200_OK,
  response_model=dict[str, Any],
)
async def health_check() -> dict[str, Any]:
  logger.info("Health check endpoint accessed")
  return {
    "status": "healthy",
    "timestamp": datetime.now(UTC).isoformat(),
    "service": "Brand Aligner API",
  }


@router.get(
  "/hello",
  status_code=status.HTTP_200_OK,
  response_model=dict[str, str],
)
async def hello_world() -> dict[str, str]:
  logger.info("Hello world endpoint accessed")
  return {"message": "Hello, World! This is the Brand Aligner API."}
