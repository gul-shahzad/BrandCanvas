import logging
from typing import Any

from fastapi import APIRouter, status

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/guidelines",
    tags=["guidelines"],
)


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=dict[str, Any],
)
async def list_guidelines() -> dict[str, Any]:
    logger.info("List guidelines accessed")
    raise NotImplementedError("Not implemented yet")
    # return {"status": "ok"}
