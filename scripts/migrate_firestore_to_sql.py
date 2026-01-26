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

"""
Script to migrate data from Firestore to Cloud SQL (PostgreSQL).

Usage:
    export PROJECT_ID=your-project-id
    export DB_USER=your-db-user
    export DB_NAME=brandcanvas
    export DB_INSTANCE_CONNECTION_NAME=project:region:instance
    python scripts/migrate_firestore_to_sql.py
"""

import asyncio
import logging
import os
import sys

from google.cloud import firestore
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

# Add backend to path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from backend.core.config import settings
from backend.core.database import get_db_connection
from backend.core.models import AssetGroup, Campaign, Guideline, Report, Feedback
from backend.core.repositories import (
  AssetGroupRepository,
  CampaignRepository,
  GuidelineRepository,
  ReportRepository,
  FeedbackRepository,
)
from backend.core.tables import Base

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Firestore (Source)
firestore_client = firestore.AsyncClient(project=settings.PROJECT_ID, database="brandcanvas-db")


async def migrate_collection(collection_name: str, repo_cls, model_cls, session: AsyncSession, id_field: str = "id"):
  """Generic function to migrate a collection."""
  logger.info(f"Migrating collection: {collection_name}...")
  count = 0
  try:
    repo = repo_cls(session)
    async for doc in firestore_client.collection(collection_name).stream():
      try:
        data = doc.to_dict()
        # Handle model validation
        model = model_cls.model_validate(data)

        # Check if exists
        obj_id = getattr(model, id_field)
        # Handle aliases
        if id_field == "guideline_id" and hasattr(model, "guideline_id"):
          obj_id = model.guideline_id
        elif id_field == "campaign_id" and hasattr(model, "campaign_id"):
          obj_id = model.campaign_id
        elif id_field == "report_id" and hasattr(model, "report_id"):
          obj_id = model.report_id

        existing = await repo.get(obj_id)
        if existing:
          logger.info(f"Skipping existing {collection_name}: {obj_id}")
          continue

        # Create
        # For repositories with specialized create methods, we might need to adjust,
        # but standard create takes the model.
        if collection_name == "asset_groups":
          await repo.create(model)
        elif collection_name == "campaigns":
          await repo.create(model)
        elif collection_name == "guidelines":
          await repo.create(model)
        elif collection_name == "reports":
          await repo.create(model)
        elif collection_name == "feedback":
          await repo.create(model)

        count += 1
        if count % 100 == 0:
          logger.info(f"Migrated {count} documents from {collection_name}...")
      except Exception as e:
        logger.error(f"Failed to migrate document {doc.id} in {collection_name}: {e}")

    logger.info(f"Finished migrating {collection_name}. Total: {count}")
  except Exception as e:
    logger.error(f"Error migrating collection {collection_name}: {e}")


async def main():
  logger.info("Starting migration from Firestore to Cloud SQL...")

  # Initialize SQL Engine (Destination)
  # We duplicate engine creation logic here to run as a script
  if settings.DB_INSTANCE_CONNECTION_NAME and settings.DB_IAM_AUTH:
    engine = create_async_engine(
      "postgresql+asyncpg://",
      async_creator=get_db_connection,
      echo=False,
    )
  else:
    # Fallback/Local
    engine = create_async_engine(
      f"postgresql+asyncpg://{settings.DB_USER}@/{settings.DB_NAME}",
      echo=False,
    )

  try:
    async with engine.begin() as conn:
      await conn.run_sync(Base.metadata.create_all)

    async with AsyncSession(engine) as session:
      # Migrate Collections in order
      await migrate_collection("guidelines", GuidelineRepository, Guideline, session, id_field="guideline_id")
      await migrate_collection("asset_groups", AssetGroupRepository, AssetGroup, session, id_field="id")
      await migrate_collection("campaigns", CampaignRepository, Campaign, session, id_field="campaign_id")
      await migrate_collection("reports", ReportRepository, Report, session, id_field="report_id")
      await migrate_collection(
        "feedback", FeedbackRepository, Feedback, session, id_field="id"
      )  # IDs might be auto-generated in SQL, logic might need tweak if ID preservation is strict

    logger.info("Migration completed.")
  finally:
    await engine.dispose()
    # Close Firestore client if it was opened globally/implicitly
    # In this script, it is global 'firestore_client'
    firestore_client.close()


if __name__ == "__main__":
  asyncio.run(main())
