import logging

from backend.core.models import Feedback
from backend.core.storage import firestore_db

logger = logging.getLogger(__name__)


class FeedbackService:
  """Service for feedback-related operations."""

  async def create_feedback(self, feedback: Feedback) -> None:
    """
    Stores a new feedback entry in Firestore.

    Args:
        feedback: The feedback data to store.
    """
    logger.debug("Creating a new feedback entry.")
    try:
      await firestore_db.collection("feedback").add(feedback.model_dump())
      logger.debug("Successfully created feedback entry.")
    except Exception as e:
      logger.error(f"Error creating feedback entry: {e}")
      raise
