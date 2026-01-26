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
import os
import argparse
from google.cloud.sql.connector import Connector, IPTypes
import sqlalchemy
from sqlalchemy.ext.asyncio import create_async_engine


async def main():
  parser = argparse.ArgumentParser(description="Setup Cloud SQL permissions for IAM user.")
  parser.add_argument("--connection", required=True, help="Instance connection name")
  parser.add_argument("--db", required=True, help="Database name")
  parser.add_argument("--user", required=True, help="IAM user email (without .gserviceaccount.com)")
  parser.add_argument("--password", required=True, help="Postgres superuser password")

  args = parser.parse_args()

  # Create connector in the main loop
  loop = asyncio.get_running_loop()
  connector = Connector(loop=loop)

  async def getconn():
    conn = await connector.connect_async(
      args.connection, "asyncpg", user="postgres", password=args.password, db=args.db, ip_type=IPTypes.PUBLIC
    )
    return conn

  engine = create_async_engine(
    "postgresql+asyncpg://",
    async_creator=getconn,
  )

  queries = [
    # Create user if not exists (idempotent way in Postgres is slightly complex, so we check first)
    f"DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{args.user}') THEN CREATE USER \"{args.user}\" WITH LOGIN; END IF; END $$;",
    f'GRANT USAGE ON SCHEMA public TO "{args.user}";',
    f'GRANT CREATE ON SCHEMA public TO "{args.user}";',
    f'ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO "{args.user}";',
    f'GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO "{args.user}";',
    f'GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO "{args.user}";',
  ]

  try:
    async with engine.begin() as conn:
      for query in queries:
        print(f"Executing: {query}")
        await conn.execute(sqlalchemy.text(query))
  finally:
    await engine.dispose()
    await connector.close_async()

  print("Permissions granted successfully.")


if __name__ == "__main__":
  asyncio.run(main())
