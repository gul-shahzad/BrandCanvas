import logging
from typing import Any

from fastapi import APIRouter, status

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/campaigns",
    tags=["campaigns"],
)


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=dict[str, Any],
)
async def list_campaigns() -> dict[str, Any]:
    logger.info("List campaigns accessed")
    raise NotImplementedError("Not implemented yet")
    # return {"status": "ok"}
