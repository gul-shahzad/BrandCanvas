import logging

from fastapi import APIRouter, Depends, HTTPException, status

from backend.core.auth import get_current_user_multi
from backend.core.models import Feedback
from backend.feedback.service import FeedbackService

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/feedback",
  tags=["feedback"],
)

feedback_service = FeedbackService()


@router.post(
  "",
  status_code=status.HTTP_201_CREATED,
  response_model=dict[str, str],
)
async def submit_feedback(feedback: Feedback, current_user: dict = Depends(get_current_user_multi)) -> dict[str, str]:
  """
  Submits user feedback.
  """
  try:
    logger.info("Boom!")
    await feedback_service.create_feedback(feedback)
    return {"message": "Feedback submitted successfully"}
  except Exception as e:
    logger.error(f"Error submitting feedback: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail="Failed to submit feedback.",
    )
