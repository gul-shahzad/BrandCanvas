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

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.auth import get_current_user_multi
from backend.core.database import get_db
from backend.core.models import Feedback
from backend.feedback.service import FeedbackService

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/feedback",
  tags=["feedback"],
)


@router.post(
  "",
  status_code=status.HTTP_201_CREATED,
  response_model=dict[str, str],
)
async def submit_feedback(
  feedback: Feedback, current_user: dict = Depends(get_current_user_multi), db: AsyncSession = Depends(get_db)
) -> dict[str, str]:
  """
  Submits user feedback.
  """
  try:
    logger.info("Boom!")
    feedback_service = FeedbackService(db)
    await feedback_service.create_feedback(feedback)
    return {"message": "Feedback submitted successfully"}
  except Exception as e:
    logger.error(f"Error submitting feedback: {e}")
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail="Failed to submit feedback.",
    )
