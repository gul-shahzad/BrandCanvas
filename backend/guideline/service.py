"""Guideline service for managing brand guidelines and criteria."""

import logging
from backend.core.storage import firestore_db
from backend.core.models import Guideline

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
