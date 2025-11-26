#!/bin/bash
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

# --- COMMON CONFIGURATION ---

# -- Project and App Details --
export PROJECT_ID="fsa-global-ttp"
export PROJECT_NUMBER=$(gcloud projects describe "${PROJECT_ID}" --format="value(projectNumber)")
export LOCATION="us-central1"
export STAGING_BUCKET="gs://fsa-global-ttp-staging"
export GEMINI_ENTERPRISE_APP_ID="fsa-global-ttp-ge"
export REASONING_ENGINE_LOCATION="us-central1" # Should be the same as LOCATION
export GCS_BUCKET_NAME="fsa-global-ttp-brandaligner-agent-assets"
export MODEL_NAME="gemini-2.5-flash"
export GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY="true"
export OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT="true"

# -- Agent Details --
export AGENT_DISPLAY_NAME="Brand Aligner"
export AGENT_DESCRIPTION="Searches for and evaluates visual assets (images/videos) against brand guidelines to ensure compliance and stylistic alignment."
export AGENT_TOOL_DESCRIPTION="Use whenever a user uploads files or asks to check visual assets against brand guidelines, including scenarios where the user needs to search for or retrieve existing assets and guidelines from their workspace to perform the evaluation."

# -- For a fresh deployment to Agent Engine, leave the REASONING_ENGINE_ID empty, otherwise use ID of the last deployment that needs to be updated. --
export REASONING_ENGINE_ID=""

# -- Agent Engine Details --
export ADK_DEPLOYMENT_ID="projects/${PROJECT_NUMBER}/locations/${REASONING_ENGINE_LOCATION}/reasoningEngines/${REASONING_ENGINE_ID}"

# -- Gemini Enterprise Authorization Details (Optional: only if your agent needs OAuth 2.0) --
# -- Leave any of OAUTH_CLIENT_ID or OAUTH_CLIENT_SECRET empty to skip authorization resource creation --
SAFE_AGENT_DISPLAY_NAME=$(echo "$AGENT_DISPLAY_NAME" | tr '[:upper:]' '[:lower:]' | tr ' ' '-')
export AUTH_ID="${PROJECT_ID}-${SAFE_AGENT_DISPLAY_NAME}-oauth-id"
export OAUTH_CLIENT_ID=""
export OAUTH_CLIENT_SECRET=""
export OAUTH_TOKEN_URI="https://oauth2.googleapis.com/token"
export OAUTH_AUTH_URI_BASE="https://accounts.google.com/o/oauth2/v2/auth"
export OAUTH_AUTH_URI="${OAUTH_AUTH_URI_BASE}?client_id=${OAUTH_CLIENT_ID}&include_granted_scopes=true&response_type=code&access_type=offline&prompt=consent&scope=https%3A%2F%2Fwww.googleapis.com%2Fauth%2Fuserinfo.email"
