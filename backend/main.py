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
  uploads,
  video,
)
from backend.core.config import settings
from backend.core.logging import setup_logging

from backend.core.database import init_db

setup_logging(settings.LOG_LEVEL)

logger = logging.getLogger(__name__)
logger.debug("DEBUG: DEBUG-level logging enabled")


@asynccontextmanager
async def lifespan(app: FastAPI):
  logger.info(f"Starting up FastAPI application (Database: {settings.DATABASE_TYPE})")
  if settings.DATABASE_TYPE == "postgres":
    try:
      await init_db()
      logger.info("Database tables initialized successfully")
    except Exception as e:
      logger.error(f"Failed to initialize database tables: {e}")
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
app.include_router(uploads.router, prefix="/api/v1")


@app.get("/")
async def root() -> dict[str, str]:
  logger.info("Root endpoint accessed")
  return {"message": "Welcome to Brand Aligner API"}
