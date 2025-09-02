import logging

from fastapi import APIRouter, status

from backend.core.models import Guideline

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/guidelines",
  tags=["guidelines"],
)


@router.get(
  "",
  status_code=status.HTTP_200_OK,
  response_model=list[Guideline],
)
async def list_guidelines() -> list[Guideline]:
  logger.debug("List guidelines accessed")
  raise NotImplementedError("Not implemented yet")


@router.post(
  "",
  status_code=status.HTTP_201_CREATED,
  response_model=Guideline,
)
async def create_guideline(guideline: Guideline) -> Guideline:
  logger.debug("Create guideline accessed")
  raise NotImplementedError("Not implemented yet")


@router.put(
  "",
  status_code=status.HTTP_200_OK,
  response_model=Guideline,
)
async def update_guideline(guideline: Guideline) -> Guideline:
  logger.debug("Update guideline accessed")
  raise NotImplementedError("Not implemented yet")
