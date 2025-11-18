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
import json
import vertexai

from dotenv import load_dotenv
from vertexai import agent_engines


load_dotenv(override=True)
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT")
LOCATION = os.getenv("GOOGLE_CLOUD_LOCATION")
STAGING_BUCKET = os.getenv("STAGING_BUCKET")

vertexai.init(
  project=PROJECT_ID,
  location=LOCATION,
  staging_bucket=f"gs://{STAGING_BUCKET}",
)


async def main():

  with open(".agent_engine_resource.json", "r") as f:
    resource_data = json.load(f)
    remote_app_resource_name = resource_data["resource_name"]

  remote_app = agent_engines.get(remote_app_resource_name)
  remote_session = await remote_app.async_create_session(user_id="user")
  print(remote_session)

  async for event in remote_app.async_stream_query(
    user_id="user",
    session_id=remote_session["id"],
    message="list existing files",
  ):
    print(event)

  # async for event in remote_app.async_stream_query(
  #   user_id="user",
  #   session_id=remote_session["id"],
  #   message="""evaluate room_video.mp4 against cymbal_guidelines.pdf.
  #   Note that room_video.mp4 was created using room.jpg and the prompt "pan across the image in a slow fashion".
  #   For this evaluation run, ensure that "no additional props nor entities" are present in the generated video that were not present in the source image.""",
  # ):
  #   print(event)


asyncio.run(main())
