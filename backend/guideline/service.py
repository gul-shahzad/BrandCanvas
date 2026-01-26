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

"""Guideline service for managing brand guidelines and criteria."""

import logging

from backend.core.database import AsyncSessionLocal
from backend.core.repositories import GuidelineRepository

logger = logging.getLogger(__name__)


class GuidelineService:
  """Service for guideline-related operations."""

  async def get_guideline_criteria(self, guideline_id: str) -> list[dict]:
    """
    Retrieve criteria for a specific guideline from Database.

    Args:
        guideline_id: The ID of the guideline to retrieve criteria from.

    Returns:
        A list of criterion dictionaries with evaluation data.
    """
    logger.debug(f"Fetching criteria for guideline ID: {guideline_id}")

    try:
      async with AsyncSessionLocal() as session:
        repo = GuidelineRepository(session)
        guideline = await repo.get(guideline_id)

        if not guideline:
          logger.warning(f"Guideline with ID '{guideline_id}' not found.")
          return []

        criteria = [c.model_dump(mode="json") for c in guideline.criteria]

        logger.debug(f"Found {len(criteria)} criteria for guideline '{guideline_id}'.")
        return criteria

    except Exception as e:
      logger.error(f"Error retrieving criteria for guideline '{guideline_id}': {e}")
      return []
