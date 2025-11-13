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

source "$(dirname "${BASH_SOURCE[0]}")/config.sh"

# -- Deployment Configuration --
export AGENTS_DIR="../agents"
export AGENT_DIR="${AGENTS_DIR}/brand_aligner_agent"
export ENV_FILE="${AGENTS_DIR}/.env"
export REQUIREMENTS_FILE="${AGENTS_DIR}/.requirements.txt"

echo "--- PART 1: DEPLOYING TO AGENT ENGINE ---"

echo "Compiling requirements from pyproject.toml"
uv pip compile ${AGENTS_DIR}/pyproject.toml -o "${REQUIREMENTS_FILE}" > /dev/null 2>&1

echo "Deploying agent to Agent Engine"
CMD=(uv run adk deploy agent_engine \
        --project="${PROJECT_ID}" \
        --region="${LOCATION}" \
        --staging_bucket="${STAGING_BUCKET}" \
        --display_name="${AGENT_DISPLAY_NAME}" \
        --description="${AGENT_DESCRIPTION}" \
        --env_file="${ENV_FILE}" \
        --requirements_file="${REQUIREMENTS_FILE}" \
        --trace_to_cloud \
        "${AGENT_DIR}")

if [ -n "${REASONING_ENGINE_ID}" ]; then
    CMD+=(--agent_engine_id "${REASONING_ENGINE_ID}")
fi

"${CMD[@]}"

echo "--- AGENT ENGINE DEPLOYMENT COMPLETE ---"
echo ""
