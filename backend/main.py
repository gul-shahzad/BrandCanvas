import logging.config
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.v1 import (
  assets,
  campaigns,
  feedback,
  guidelines,
  health,
  image,
  video,
)
from backend.core.config import settings
from backend.core.logging import setup_logging

setup_logging(settings.LOG_LEVEL)

logger = logging.getLogger(__name__)
logger.debug("DEBUG: DEBUG-level logging enabled")


@asynccontextmanager
async def lifespan(app: FastAPI):
  logger.info("Starting up FastAPI application")
  yield
  logger.info("Shutting down FastAPI application")


app = FastAPI(
  title=settings.PROJECT_ID,
  version=settings.VERSION,
  lifespan=lifespan,
)

app.add_middleware(
  CORSMiddleware,
  allow_origins=settings.ALLOWED_ORIGINS,
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

app.include_router(health.router, prefix="/api/v1")
app.include_router(guidelines.router, prefix="/api/v1")
app.include_router(campaigns.router, prefix="/api/v1")
app.include_router(campaigns.reports_router, prefix="/api/v1")
app.include_router(assets.router, prefix="/api/v1")
app.include_router(image.router, prefix="/api/v1")
app.include_router(video.router, prefix="/api/v1")
app.include_router(feedback.router, prefix="/api/v1")


@app.get("/")
async def root() -> dict[str, str]:
  logger.info("Root endpoint accessed")
  return {"message": "Welcome to Brand Aligner API"}
