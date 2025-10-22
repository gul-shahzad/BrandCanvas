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

from backend.core.storage import firestore_db

logger = logging.getLogger(__name__)


class GuidelineService:
  """Service for guideline-related operations."""

  async def get_guideline_criteria(self, guideline_id: str) -> list[dict]:
    """
    Retrieve criteria for a specific guideline from Firestore.

    Args:
        guideline_id: The ID of the guideline to retrieve criteria from.

    Returns:
        A list of criterion dictionaries with evaluation data.
    """
    logger.debug(f"Fetching criteria for guideline ID: {guideline_id}")

    try:
      doc_ref = firestore_db.collection("guidelines").document(guideline_id)
      doc = await doc_ref.get()

      if not doc.exists:
        logger.warning(f"Guideline with ID '{guideline_id}' not found.")
        return []

      guideline_data = doc.to_dict()
      criteria = guideline_data.get("criteria", [])

      logger.debug(f"Found {len(criteria)} criteria for guideline '{guideline_id}'.")
      return criteria

    except Exception as e:
      logger.error(f"Error retrieving criteria for guideline '{guideline_id}': {e}")
      return []
