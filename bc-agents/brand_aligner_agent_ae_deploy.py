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

import os
import json
import vertexai

from dotenv import load_dotenv
from vertexai import agent_engines
from brand_aligner_agent.agent import root_agent


load_dotenv(override=True)
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT")
LOCATION = os.getenv("GOOGLE_CLOUD_LOCATION")
GCS_BUCKET = os.getenv("GCS_BUCKET_NAME")

vertexai.init(
  project=PROJECT_ID,
  location=LOCATION,
  staging_bucket=f"gs://{GCS_BUCKET}",
)

adk_app = agent_engines.AdkApp(
  agent=root_agent,
  enable_tracing=True,
)

if os.path.exists(".agent_engine_resource.json"):
  with open(".agent_engine_resource.json", "r") as f:
    app_resource_data = json.load(f)
    existing_resource_name = app_resource_data.get("resource_name")
else:
  existing_resource_name = None

common_args = dict(
    agent_engine=adk_app,
    extra_packages=[
        "brand_aligner_agent/__init__.py",
        "brand_aligner_agent/agent.py",
        "brand_aligner_agent/models.py",
        "brand_aligner_agent/services.py",
        "brand_aligner_agent/tools.py",
    ],
    requirements=[
        "google-adk==1.16.0",
        "google-cloud-aiplatform[adk,agent-engines,evaluation]<=1.126.1,>1.118.0",
        "google-cloud-storage<=3.5.0,>=2.9.1",
        "google-genai>=1.49.0",
        "pandas>=2.3.2",
        "numpy>=2.3.2",
        "cloudpickle>=3.1.2",
    ],
    env_vars={
        "PROJECT_ID": PROJECT_ID,
        "LOCATION": LOCATION,
        "GOOGLE_GENAI_USE_VERTEXAI": os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "true"),
        "GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY": os.getenv("GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY", "true"),
        "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": os.getenv("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "true"),
        "GCS_BUCKET_NAME": GCS_BUCKET,
        "MODEL_NAME": os.getenv("MODEL_NAME", "gemini-2.5-flash"),
    },
    gcs_dir_name="build-dev",
    display_name="Brand Aligner (v.1.16.auto-GCS)",
    description="Searches for and evaluates visual assets (images/videos) against brand guidelines to ensure compliance and stylistic alignment.",
)

if existing_resource_name:
  print(f"Updating existing Agent Engine resource: {existing_resource_name}")
  remote_app = agent_engines.update(
      resource_name=existing_resource_name,
      **common_args,
  )
else:
  print("Creating new Agent Engine resource")
  remote_app = agent_engines.create(
      **common_args,
  )

print(f"Deployment finished!")

app_resource_data = {"resource_name": remote_app.resource_name}
with open(".agent_engine_resource.json", "w") as f:
  json.dump(app_resource_data, f, indent=2)

print(f"Resource Name: {remote_app.resource_name}")

# Base: projects/695224592519/locations/us-central1/reasoningEngines/

# NOT WORKING
# GCS v1.16.0 => 4304047063022174208 => GcsArtifactService doesn't work
# GCS v1.17.0 => 7824736071719059456 => GcsArtifactService doesn't work
# GCS v1.18.0 => 1901376661820014592 => GcsArtifactService doesn't work
# No-GCS (App) => 8996797874742231040 => doesn't work, session issue like on adk web
# No-GCS v.1.17.0 => 1212325918832328704 => doesn't work (Part.inline_data from InMemoryArtifactService)
# No-GCS v.1.18.0 => 2145696941604864000 => doesn't work (Part.inline_data from InMemoryArtifactService)

# WORKING
# No-GCS v.1.16.0 => 6077339416299307008 => works but doesn't save files to GCS
# No-GCS v.1.16.auto-GCS => 7030272949953232896 => working, uploads via GE not working!
# No-GCS v.1.16.artifact-then-GCS => 4574966728106180608 => EVERYTHING WORKING!
