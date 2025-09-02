import logging

from fastapi import APIRouter, status

from backend.core.models import Guideline
from backend.core.storage import firestore_db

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
  """
  Persists a new guideline document in the Firestore database.

  This function takes a `Guideline` object, converts it into a dictionary,
  and saves it to the `guidelines` collection in Firestore using the
  `guideline_id` as the document ID.

  Args:
      guideline: A `Guideline` model instance containing the data to be persisted.

  Returns:
      The original `Guideline` object after successfully saving it.
  """
  logger.debug(f"Creating guideline with id: {guideline.guideline_id}")
  guideline_ref = firestore_db.collection("guidelines").document(guideline.guideline_id)
  await guideline_ref.set(guideline.model_dump())
  logger.info(f"Successfully created guideline: {guideline.guideline_id}")
  return guideline


@router.put(
  "",
  status_code=status.HTTP_200_OK,
  response_model=Guideline,
)
async def update_guideline(guideline: Guideline) -> Guideline:
  logger.debug("Update guideline accessed")
  raise NotImplementedError("Not implemented yet")

