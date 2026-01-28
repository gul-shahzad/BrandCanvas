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

from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import Feedback
from backend.core.repositories import FeedbackRepository

logger = logging.getLogger(__name__)


class FeedbackService:
  """Service for feedback-related operations."""

  def __init__(self, db: AsyncSession):
    self.repo = FeedbackRepository(db)

  async def create_feedback(self, feedback: Feedback) -> None:
    """
    Stores a new feedback entry.

    Args:
        feedback: The feedback data to store.
    """
    logger.debug("Creating a new feedback entry.")
    try:
      await self.repo.create(feedback)
      logger.debug("Successfully created feedback entry.")
    except Exception as e:
      logger.error(f"Error creating feedback entry: {e}")
      raise
