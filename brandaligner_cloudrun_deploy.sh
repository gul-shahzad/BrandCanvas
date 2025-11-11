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

set -e

# Default values
DEFAULT_PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
DEFAULT_LOCATION="us-central1"
DEFAULT_MODEL_NAME="gemini-2.5-flash"
SERVICE_NAME="brandaligner"

# Ask for user input with defaults
read -p "Enter Google Cloud Project ID [${DEFAULT_PROJECT_ID}]: " PROJECT_ID
PROJECT_ID=${PROJECT_ID:-$DEFAULT_PROJECT_ID}

if [ -z "$PROJECT_ID" ]; then
    echo "Error: Google Cloud Project ID is required."
    exit 1
fi

read -p "Enter Google Cloud Location (Region) [${DEFAULT_LOCATION}]: " LOCATION
LOCATION=${LOCATION:-$DEFAULT_LOCATION}

read -p "Enter Gemini Model Name [${DEFAULT_MODEL_NAME}]: " MODEL_NAME
MODEL_NAME=${MODEL_NAME:-$DEFAULT_MODEL_NAME}

read -p "Enter comma-separated emails to grant IAP access (optional): " IAP_EMAILS
IAP_EMAILS=${IAP_EMAILS:-}


echo "----------------------------------------"
echo "Using Project ID: $PROJECT_ID"
echo "Using Location:   $LOCATION"
echo "Using Model Name: $MODEL_NAME"
echo "Using Emails for IAP: $IAP_EMAILS"
echo "----------------------------------------"

GCS_BUCKET_NAME="${PROJECT_ID}-brandaligner-assets"
AGENT_IMAGE_NAME="gcr.io/${PROJECT_ID}/${SERVICE_NAME}-agent"
MCP_IMAGE_NAME="gcr.io/${PROJECT_ID}/${SERVICE_NAME}-mcp"

# Enable required services
echo "Enabling required Google Cloud services..."
gcloud services enable run.googleapis.com \
    cloudbuild.googleapis.com \
    storage.googleapis.com \
    iam.googleapis.com \
    iap.googleapis.com \
    artifactregistry.googleapis.com --project "${PROJECT_ID}"

# Check if bucket exists, create if not
if ! gsutil ls -b gs://${GCS_BUCKET_NAME} >/dev/null 2>&1; then
  echo "Creating GCS bucket: gs://${GCS_BUCKET_NAME}"
  gsutil mb -p ${PROJECT_ID} -l ${LOCATION} gs://${GCS_BUCKET_NAME}
else
  echo "GCS bucket gs://${GCS_BUCKET_NAME} already exists."
fi

# Build agent image
echo "Building agent container image..."
gcloud builds submit agents --tag "${AGENT_IMAGE_NAME}" --project "${PROJECT_ID}"

# Build mcp image
echo "Building mcp container image..."
gcloud builds submit mcp --tag "${MCP_IMAGE_NAME}" --project "${PROJECT_ID}"

echo "Deploying to Cloud Run..."

gcloud run deploy "${SERVICE_NAME}" \
  --project "${PROJECT_ID}" \
  --region "${LOCATION}" \
  --no-allow-unauthenticated \
  --container agent \
  --image "${AGENT_IMAGE_NAME}" \
  --port 8000 \
  --memory 2Gi \
  --cpu 2 \
  --set-env-vars "GOOGLE_CLOUD_PROJECT=${PROJECT_ID}" \
  --set-env-vars "GOOGLE_CLOUD_LOCATION=${LOCATION}" \
  --set-env-vars "GCS_BUCKET_NAME=${GCS_BUCKET_NAME}" \
  --set-env-vars "EVAL_MCP_SERVER_URL=http://localhost:8080" \
  --set-env-vars "MODEL_NAME=${MODEL_NAME}" \
  --container mcp \
  --image "${MCP_IMAGE_NAME}" \
  --memory 1Gi \
  --cpu 2 \
  --set-env-vars "PROJECT_ID=${PROJECT_ID}" \
  --set-env-vars "LOCATION=${LOCATION}" \
  --set-env-vars "MODEL_NAME=${MODEL_NAME}"

echo "Deployment complete."

echo "Note: For IAP to work, you must have an OAuth consent screen configured for your project."
echo "You can configure it here: https://console.cloud.google.com/apis/credentials/consent?project=${PROJECT_ID}"

if [ -n "$IAP_EMAILS" ]; then
    echo "Granting IAP access to: ${IAP_EMAILS}"
    # Convert comma-separated string to an array
    IFS=',' read -r -a email_array <<< "$IAP_EMAILS"
    for email in "${email_array[@]}"; do
        # Trim whitespace
        trimmed_email=$(echo "$email" | xargs)
        if [ -n "$trimmed_email" ]; then
            echo "Adding IAM policy binding for ${trimmed_email}..."
            gcloud beta iap web add-iam-policy-binding \
              --service="${SERVICE_NAME}" \
              --region="${LOCATION}" \
              --resource-type="cloud-run" \
              --condition="None" \
              --role="roles/iap.httpsResourceAccessor" \
              --member="user:${trimmed_email}"
        fi
    done
else
    echo "Skipping IAP access grant. No emails provided."
fi

SERVICE_URL=$(gcloud run services describe "${SERVICE_NAME}" --project "${PROJECT_ID}" --region "${LOCATION}" --format 'value(status.url)')
echo "Service URL: ${SERVICE_URL}"
