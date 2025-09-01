import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, status

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/health",
    tags=["health"],
)


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=dict[str, Any],
)
async def health_check() -> dict[str, Any]:
    logger.info("Health check endpoint accessed")
    return {
        "status": "healthy",
        "timestamp": datetime.now(UTC).isoformat(),
        "service": "Brand Aligner API",
    }


@router.get(
    "/hello",
    status_code=status.HTTP_200_OK,
    response_model=dict[str, str],
)
async def hello_world() -> dict[str, str]:
    logger.info("Hello world endpoint accessed")
    return {"message": "Hello, World! This is the Brand Aligner API."}
