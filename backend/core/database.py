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

import asyncio
import logging
from collections.abc import AsyncGenerator

from google.cloud import firestore
from google.cloud.sql.connector import Connector, IPTypes
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.core.config import settings

logger = logging.getLogger(__name__)

# --- Firestore (Optional) ---
_firestore_db: firestore.AsyncClient | None = None


def get_firestore_db() -> firestore.AsyncClient:
  global _firestore_db
  if _firestore_db is None:
    _firestore_db = firestore.AsyncClient(project=settings.PROJECT_ID, database="brandcanvas-db")
  return _firestore_db


# --- PostgreSQL (Optional) ---
# Cache Connector per event loop to avoid ConnectorLoopError
_connectors: dict[asyncio.AbstractEventLoop, Connector] = {}


async def get_connector() -> Connector:
  loop = asyncio.get_running_loop()
  if loop not in _connectors:
    logger.debug(f"Creating new Cloud SQL Connector for loop {id(loop)}")
    # Explicitly pass the running loop to Connector to ensure it binds correctly
    # regardless of get_event_loop() state.
    _connectors[loop] = Connector(loop=loop)
  return _connectors[loop]


async def get_db_connection():
  """Helper to create a connection object for the async engine."""
  connector = await get_connector()
  conn = await connector.connect_async(
    settings.DB_INSTANCE_CONNECTION_NAME,
    "asyncpg",
    user=settings.DB_USER,
    db=settings.DB_NAME,
    enable_iam_auth=settings.DB_IAM_AUTH,
    ip_type=IPTypes.PUBLIC,  # Use PUBLIC for local dev or if no Private Service Connect
  )
  return conn


# Create the Async Engine
# If running locally with a direct connection string (e.g., local postgres), use that.
# Otherwise, use the Cloud SQL Connector.
if settings.DB_INSTANCE_CONNECTION_NAME and settings.DB_IAM_AUTH:
  engine = create_async_engine(
    "postgresql+asyncpg://",
    async_creator=get_db_connection,
    echo=settings.DEBUG,
  )
else:
  # Fallback for local development if standard connection string is provided
  # (Not fully implemented in config yet, but good practice stub)
  engine = create_async_engine(
    f"postgresql+asyncpg://{settings.DB_USER}@/{settings.DB_NAME}",
    echo=settings.DEBUG,
  )

AsyncSessionLocal = async_sessionmaker(
  bind=engine,
  class_=AsyncSession,
  expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
  """Dependency for getting an async database session."""
  async with AsyncSessionLocal() as session:
    try:
      yield session
    finally:
      await session.close()


async def init_db():
  """Initializes the database (creates tables)."""
  from backend.core.tables import Base

  async with engine.begin() as conn:
    await conn.run_sync(Base.metadata.create_all)
