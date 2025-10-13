#!/bin/bash

# Bootstrap script for Brand Canvas deployment
# This script creates all necessary GCP resources and configuration files

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m' # No Color

# Function to print colored output
print_info() {
  echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
  echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
  echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
  echo -e "${BLUE}$1${NC}"
}

print_bold() {
  echo -e "${BOLD}$1${NC}"
}

# Check if required commands are available
check_requirements() {
  local missing_tools=()

  if ! command -v gcloud &> /dev/null; then
    missing_tools+=("gcloud")
  fi

  if ! command -v terraform &> /dev/null; then
    missing_tools+=("terraform")
  fi

  if ! command -v gsutil &> /dev/null; then
    missing_tools+=("gsutil")
  fi

  if ! command -v firebase &> /dev/null; then
    missing_tools+=("firebase")
  fi

  if ! command -v jq &> /dev/null; then
    missing_tools+=("jq")
  fi

  if [ ${#missing_tools[@]} -gt 0 ]; then
    print_error "The following required tools are missing:"
    for tool in "${missing_tools[@]}"; do
      echo "  - $tool"
    done
    echo
    echo "Please install the missing tools:"
    echo "  - gcloud/gsutil: https://cloud.google.com/sdk/docs/install"
    echo "  - terraform: https://developer.hashicorp.com/terraform/install"
    echo "  - firebase: npm install -g firebase-tools"
    echo "  - jq: https://jqlang.github.io/jq/download/"
    exit 1
  fi

  print_info "All required tools are installed ✓"
}

# Read variables from terraform.tfvars or prompt user
read_config() {
  # Try to read from terraform/terraform.tfvars if it exists
  if [ -f "terraform/terraform.tfvars" ]; then
    print_info "Reading existing configuration from terraform/terraform.tfvars..."
    PROJECT_ID=$(grep "^project_id" terraform/terraform.tfvars 2>/dev/null | sed 's/.*=\s*"\(.*\)".*/\1/' || true)
    STATE_BUCKET=$(grep "^terraform_state_bucket" terraform/terraform.tfvars 2>/dev/null | sed 's/.*=\s*"\(.*\)".*/\1/' || true)
    REGION=$(grep "^region" terraform/terraform.tfvars 2>/dev/null | sed 's/.*=\s*"\(.*\)".*/\1/' || true)
    ENVIRONMENT=$(grep "^environment" terraform/terraform.tfvars 2>/dev/null | sed 's/.*=\s*"\(.*\)".*/\1/' || true)
    APP_NAME=$(grep "^app_name" terraform/terraform.tfvars 2>/dev/null | sed 's/.*=\s*"\(.*\)".*/\1/' || true)
    STORAGE_BUCKET=$(grep "^storage_bucket_name" terraform/terraform.tfvars 2>/dev/null | sed 's/.*=\s*"\(.*\)".*/\1/' || true)
    BACKEND_SERVICE_NAME=$(grep "^backend_service_name" terraform/terraform.tfvars 2>/dev/null | sed 's/.*=\s*"\(.*\)".*/\1/' || true)
  fi

  # Use environment variables if set
  PROJECT_ID=${PROJECT_ID:-$TF_VAR_project_id}
  STATE_BUCKET=${STATE_BUCKET:-$TF_VAR_terraform_state_bucket}
  REGION=${REGION:-$TF_VAR_region}
  ENVIRONMENT=${ENVIRONMENT:-$TF_VAR_environment}
  APP_NAME=${APP_NAME:-$TF_VAR_app_name}
  STORAGE_BUCKET=${STORAGE_BUCKET:-$TF_VAR_storage_bucket_name}
  BACKEND_SERVICE_NAME=${BACKEND_SERVICE_NAME:-$TF_VAR_backend_service_name}

  # Set defaults
  REGION=${REGION:-"us-central1"}
  ENVIRONMENT=${ENVIRONMENT:-"production"}
  APP_NAME=${APP_NAME:-"brand-canvas"}
  BACKEND_SERVICE_NAME=${BACKEND_SERVICE_NAME:-"${APP_NAME}-backend"}

  # Get current gcloud project as default
  CURRENT_PROJECT=$(gcloud config get project 2>/dev/null || true)

  echo
  print_header "=== Brand Canvas Infrastructure Configuration ==="
  echo

  # Prompt for missing values
  if [ -z "$PROJECT_ID" ]; then
    if [ -n "$CURRENT_PROJECT" ]; then
      read -p "Enter your Google Cloud Project ID [$CURRENT_PROJECT]: " PROJECT_ID
      PROJECT_ID=${PROJECT_ID:-$CURRENT_PROJECT}
    else
      read -p "Enter your Google Cloud Project ID: " PROJECT_ID
    fi
  else
    echo "Project ID: $PROJECT_ID"
  fi

  if [ -z "$STATE_BUCKET" ]; then
    DEFAULT_STATE_BUCKET="${PROJECT_ID}-terraform-state"
    read -p "Enter the Terraform state bucket name [$DEFAULT_STATE_BUCKET]: " STATE_BUCKET
    STATE_BUCKET=${STATE_BUCKET:-$DEFAULT_STATE_BUCKET}
  else
    echo "State Bucket: $STATE_BUCKET"
  fi

  # Prompt for region
  echo
  echo "Select a region for your resources:"
  echo "  1) us-central1 (Iowa)"
  echo "  2) us-east1 (South Carolina)"
  echo "  3) us-west1 (Oregon)"
  echo "  4) europe-west1 (Belgium)"
  echo "  5) europe-west4 (Netherlands)"
  echo "  6) asia-southeast1 (Singapore)"
  echo "  7) Custom"
  read -p "Enter your choice [1]: " region_choice

  case ${region_choice:-1} in
    1) REGION="us-central1" ;;
    2) REGION="us-east1" ;;
    3) REGION="us-west1" ;;
    4) REGION="europe-west1" ;;
    5) REGION="europe-west4" ;;
    6) REGION="asia-southeast1" ;;
    7) read -p "Enter custom region: " REGION ;;
    *) REGION="us-central1" ;;
  esac

  # Prompt for environment
  echo
  echo "Select environment:"
  echo "  1) development"
  echo "  2) staging"
  echo "  3) production"
  read -p "Enter your choice [3]: " env_choice

  case ${env_choice:-3} in
    1) ENVIRONMENT="development" ;;
    2) ENVIRONMENT="staging" ;;
    3) ENVIRONMENT="production" ;;
    *) ENVIRONMENT="production" ;;
  esac

  # Set resource configurations based on environment
  case $ENVIRONMENT in
    development)
      BACKEND_MEMORY="1Gi"
      BACKEND_CPU="1"
      MIN_INSTANCES="0"
      MAX_INSTANCES="2"
      ;;
    staging)
      BACKEND_MEMORY="2Gi"
      BACKEND_CPU="1"
      MIN_INSTANCES="1"
      MAX_INSTANCES="5"
      ;;
    production)
      BACKEND_MEMORY="2Gi"
      BACKEND_CPU="2"
      MIN_INSTANCES="1"
      MAX_INSTANCES="10"
      ;;
  esac

  # Prompt for OAuth support email for Firebase Auth
  echo
  print_info "Firebase Authentication requires a support email for the OAuth consent screen."
  print_info "This email must be associated with your GCP project."
  echo
  read -p "Enter support email for OAuth consent screen: " OAUTH_SUPPORT_EMAIL
  while [ -z "$OAUTH_SUPPORT_EMAIL" ]; do
    print_warning "Support email is required for Firebase Authentication."
    read -p "Enter support email for OAuth consent screen: " OAUTH_SUPPORT_EMAIL
  done

  # Generate storage bucket name if not provided
  if [ -z "$STORAGE_BUCKET" ]; then
    STORAGE_BUCKET="${PROJECT_ID}-${APP_NAME}-assets"
  fi

  # Set service account names
  RUNTIME_SA_NAME="${APP_NAME}-sa"
  BUILD_SA_NAME="${APP_NAME}-build-sa"
  RUNTIME_SA_EMAIL="${RUNTIME_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
  BUILD_SA_EMAIL="${BUILD_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

  echo
  print_info "Configuration Summary:"
  echo "  Project ID:          $PROJECT_ID"
  echo "  State Bucket:        $STATE_BUCKET"
  echo "  Region:              $REGION"
  echo "  Environment:         $ENVIRONMENT"
  echo "  App Name:            $APP_NAME"
  echo "  Backend Service:     $BACKEND_SERVICE_NAME"
  echo "  Storage Bucket:      $STORAGE_BUCKET"
  echo "  Backend Memory:      $BACKEND_MEMORY"
  echo "  Backend CPU:         $BACKEND_CPU"
  echo "  Min Instances:       $MIN_INSTANCES"
  echo "  Max Instances:       $MAX_INSTANCES"
  echo "  Runtime SA:          $RUNTIME_SA_EMAIL"
  echo "  Build SA:            $BUILD_SA_EMAIL"
  echo "  OAuth Support Email: $OAUTH_SUPPORT_EMAIL"
  echo

  read -p "Is this configuration correct? (y/n) " -n 1 -r
  echo
  if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    print_warning "Configuration cancelled. Please run the script again."
    exit 0
  fi
}

# Set the current project
setup_gcloud() {
  print_info "Setting current gcloud project to ${PROJECT_ID}..."

  # Check if user is authenticated
  if ! gcloud auth list --filter=status:ACTIVE --format="value(account)" | grep -q .; then
    print_warning "No active GCP account found. Initiating authentication..."
    gcloud auth login
  fi

  # Set the project
  if gcloud config set project "${PROJECT_ID}" 2>/dev/null; then
    print_info "Project set successfully ✓"
  else
    print_error "Could not set project. Make sure you have access to project ${PROJECT_ID}"
    echo "You may need to:"
    echo "  1. Ensure the project exists"
    echo "  2. Check you have the necessary permissions"
    echo "  3. Run: gcloud projects list"
    exit 1
  fi

  # Set quota project for Application Default Credentials
  print_info "Setting quota project for ADC..."
  if gcloud auth application-default login --quiet 2>/dev/null; then
    print_info "ADC authenticated ✓"
  fi

  if gcloud auth application-default set-quota-project "${PROJECT_ID}" 2>/dev/null; then
    print_info "Quota project set successfully ✓"
  else
    print_warning "Could not set quota project. Attempting re-authentication..."
    gcloud auth application-default login
    gcloud auth application-default set-quota-project "${PROJECT_ID}"
  fi

  # Get project number
  print_info "Retrieving project number..."
  PROJECT_NUMBER=$(gcloud projects describe "${PROJECT_ID}" --format='value(projectNumber)')
  if [ -z "$PROJECT_NUMBER" ]; then
    print_error "Could not retrieve project number for ${PROJECT_ID}"
    exit 1
  fi
  print_info "Project number: ${PROJECT_NUMBER} ✓"
}

# Create build service account (runtime SA is created by Terraform)
create_service_accounts() {
  print_info "Creating build service account..."

  # Create build service account (needed before Terraform runs)
  if gcloud iam service-accounts describe "${BUILD_SA_EMAIL}" --project="${PROJECT_ID}" &>/dev/null; then
    print_warning "Build service account ${BUILD_SA_EMAIL} already exists. Skipping creation."
  else
    print_info "Creating build service account ${BUILD_SA_EMAIL}..."
    gcloud iam service-accounts create "${BUILD_SA_NAME}" \
      --display-name="Brand Canvas Build Service Account" \
      --project="${PROJECT_ID}"
    print_info "Build service account created ✓"
  fi

  print_info "Note: Runtime service account will be created by Terraform"
}

# Grant IAM permissions
grant_iam_permissions() {
  print_info "Granting IAM permissions to build service account..."

  # Build service account permissions (runtime SA permissions are managed by Terraform)
  local build_roles=(
    "roles/cloudbuild.builds.builder"
    "roles/run.admin"
    "roles/iam.serviceAccountUser"
    "roles/iam.serviceAccountAdmin"
    "roles/storage.admin"
    "roles/firebase.admin"
    "roles/serviceusage.apiKeysAdmin"
  )

  for role in "${build_roles[@]}"; do
    echo -n "  Granting ${role} to build SA... "
    if gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
      --member="serviceAccount:${BUILD_SA_EMAIL}" \
      --role="$role" \
      --condition=None \
      --quiet &>/dev/null; then
      echo "✓"
    else
      echo "⚠ (may already be granted)"
    fi
  done

  print_info "Build SA IAM permissions granted ✓"
  print_info "Note: Runtime SA permissions will be managed by Terraform"
}

# Create OAuth Brand and Client for Firebase Auth
create_oauth_credentials() {
  print_info "Setting up OAuth credentials for Firebase Authentication..."

  # Check if OAuth brand already exists
  BRAND_NAME=$(gcloud iap oauth-brands list --format="value(name)" --project="${PROJECT_ID}" 2>/dev/null | head -n 1)

  if [ -z "$BRAND_NAME" ]; then
    print_info "Creating OAuth consent screen (brand)..."
    BRAND_NAME=$(gcloud iap oauth-brands create \
      --application_title="${APP_NAME}" \
      --support_email="${OAUTH_SUPPORT_EMAIL}" \
      --project="${PROJECT_ID}" \
      --format="value(name)" 2>&1)

    if [ $? -eq 0 ]; then
      print_info "OAuth brand created: ${BRAND_NAME} ✓"
    else
      print_warning "OAuth brand creation failed or already exists: ${BRAND_NAME}"
      # Try to get existing brand
      BRAND_NAME=$(gcloud iap oauth-brands list --format="value(name)" --project="${PROJECT_ID}" 2>/dev/null | head -n 1)
    fi
  else
    print_info "OAuth brand already exists: ${BRAND_NAME} ✓"
  fi

  # Create OAuth client
  print_info "Creating OAuth client..."
  CLIENT_OUTPUT=$(gcloud iap oauth-clients create "${BRAND_NAME}" \
    --display_name="${APP_NAME}-oauth-client" \
    --project="${PROJECT_ID}" \
    --format="value(name,secret)" 2>&1)

  if [ $? -eq 0 ]; then
    # Parse client ID and secret from output
    OAUTH_CLIENT_ID=$(echo "$CLIENT_OUTPUT" | awk '{print $1}' | sed 's/.*\///')
    OAUTH_CLIENT_SECRET=$(echo "$CLIENT_OUTPUT" | awk '{print $2}')

    print_info "OAuth client created ✓"
    print_info "Client ID: ${OAUTH_CLIENT_ID}"
  else
    print_warning "OAuth client creation may have failed. Using placeholders..."
    print_warning "You can create OAuth credentials manually and update terraform.tfvars"
    OAUTH_CLIENT_ID="PLACEHOLDER_CLIENT_ID"
    OAUTH_CLIENT_SECRET="PLACEHOLDER_CLIENT_SECRET"
  fi
}

# Create the state bucket
create_state_bucket() {
  print_info "Checking if bucket gs://${STATE_BUCKET} exists..."

  # Check if bucket exists
  if gsutil ls -p "${PROJECT_ID}" "gs://${STATE_BUCKET}" &> /dev/null; then
    print_warning "Bucket gs://${STATE_BUCKET} already exists. Skipping creation."

    # Ensure versioning is enabled
    print_info "Ensuring versioning is enabled..."
    gsutil versioning set on "gs://${STATE_BUCKET}" 2>/dev/null || true
  else
    print_info "Creating bucket gs://${STATE_BUCKET}..."

    # Create the bucket with uniform bucket-level access
    if gsutil mb -p "${PROJECT_ID}" -l "${REGION}" -b on "gs://${STATE_BUCKET}"; then
      print_info "Bucket created successfully ✓"

      # Enable versioning
      print_info "Enabling versioning on the bucket..."
      gsutil versioning set on "gs://${STATE_BUCKET}"

      # Set lifecycle rule to keep only 10 versions
      print_info "Setting lifecycle rules..."
      cat > /tmp/lifecycle.json <<EOF
{
  "lifecycle": {
    "rule": [
      {
        "action": {"type": "Delete"},
        "condition": {
          "numNewerVersions": 10
        }
      },
      {
        "action": {"type": "Delete"},
        "condition": {
          "age": 90,
          "matchesPrefix": ["terraform.tfstate"]
        }
      }
    ]
  }
}
EOF
      gsutil lifecycle set /tmp/lifecycle.json "gs://${STATE_BUCKET}"
      rm /tmp/lifecycle.json

      print_info "Bucket configuration completed ✓"
    else
      print_error "Failed to create bucket. Please check your permissions and project ID."
      exit 1
    fi
  fi
}

# Create terraform.tfvars file
create_tfvars() {
  print_info "Creating terraform/terraform.tfvars file..."

  # Backup existing file if it exists
  if [ -f "terraform/terraform.tfvars" ]; then
    backup_file="terraform/terraform.tfvars.backup.$(date +%Y%m%d_%H%M%S)"
    mv terraform/terraform.tfvars "$backup_file"
    print_warning "Existing terraform.tfvars backed up to $backup_file"
  fi

  cat > terraform/terraform.tfvars <<EOF
# Brand Canvas Terraform Configuration
# Generated by bootstrap.sh on $(date)

# Core Configuration
project_id = "${PROJECT_ID}"
region     = "${REGION}"
environment = "${ENVIRONMENT}"
app_name    = "${APP_NAME}"

# Terraform State
terraform_state_bucket = "${STATE_BUCKET}"

# Cloud Run Backend Configuration
backend_service_name  = "${BACKEND_SERVICE_NAME}"
backend_memory        = "${BACKEND_MEMORY}"
backend_cpu          = "${BACKEND_CPU}"
backend_min_instances = ${MIN_INSTANCES}
backend_max_instances = ${MAX_INSTANCES}
backend_timeout       = 600
backend_concurrency   = 100

# Storage Configuration
storage_bucket_name = "${STORAGE_BUCKET}"
storage_location    = "$(if [[ ${REGION} == us-* ]]; then echo "US"; elif [[ ${REGION} == europe-* ]]; then echo "EU"; elif [[ ${REGION} == asia-* ]]; then echo "ASIA"; else echo "${REGION}"; fi)"
storage_class       = "STANDARD"

# Firebase/Firestore location
firebase_location = "nam5"

# Firebase App Hosting Backend ID
firebase_app_hosting_backend_id = "backend"

# Firebase config bucket name (leave empty to auto-generate)
firebase_config_bucket_name = ""

# Firebase Auth OAuth Configuration
# OAuth credentials created by bootstrap.sh
google_oauth_client_id     = "${OAUTH_CLIENT_ID}"
google_oauth_client_secret = "${OAUTH_CLIENT_SECRET}"

# CORS Allowed Origins
allowed_origins = [
  "http://localhost:3000",
  "http://localhost:8000",
  "http://localhost:9002",
  "http://localhost:9003",
  "https://${PROJECT_ID}.firebaseapp.com",
  "https://${PROJECT_ID}--${PROJECT_ID}.${REGION}.hosted.app"
]

# Service Account Names
runtime_service_account_name = "${RUNTIME_SA_NAME}"
build_service_account_name   = "${BUILD_SA_NAME}"

# AI Model Configuration
ai_model = "gemini-2.5-flash"

# Resource Labels
labels = {
  app         = "${APP_NAME}"
  environment = "${ENVIRONMENT}"
  managed-by  = "terraform"
  created-by  = "bootstrap-script"
}

# Enable APIs automatically
enable_apis = true
EOF

  print_info "Created terraform/terraform.tfvars with your configuration ✓"
}

# Create backend configuration file
create_backend_config() {
  print_info "Creating terraform/backend.tf..."

  cat > terraform/backend.tf <<EOF
# backend.tf - Terraform backend configuration for Brand Canvas
# This file configures remote state storage in Google Cloud Storage

terraform {
  backend "gcs" {
    bucket = "${STATE_BUCKET}"
    prefix = "terraform/state"
  }
}
EOF

  print_info "Created terraform/backend.tf ✓"
}

# Create cloudbuild.yaml from template
create_cloudbuild_config() {
  print_info "Creating cloudbuild.yaml from template..."

  if [ ! -f "cloudbuild.yaml.template" ]; then
    print_error "cloudbuild.yaml.template not found!"
    exit 1
  fi

  # Backup existing file if it exists
  if [ -f "cloudbuild.yaml" ]; then
    backup_file="cloudbuild.yaml.backup.$(date +%Y%m%d_%H%M%S)"
    mv cloudbuild.yaml "$backup_file"
    print_warning "Existing cloudbuild.yaml backed up to $backup_file"
  fi

  # Build allowed origins JSON array
  ALLOWED_ORIGINS_JSON='["http://localhost:3000","http://localhost:8000","http://localhost:9002","http://localhost:9003","https://'${PROJECT_ID}'.firebaseapp.com","https://'${PROJECT_ID}'--'${PROJECT_ID}'.'${REGION}'.hosted.app"]'

  # Replace placeholders
  sed \
    -e "s|{{PROJECT_ID}}|${PROJECT_ID}|g" \
    -e "s|{{PROJECT_NUMBER}}|${PROJECT_NUMBER}|g" \
    -e "s|{{REGION}}|${REGION}|g" \
    -e "s|{{SERVICE_NAME}}|${BACKEND_SERVICE_NAME}|g" \
    -e "s|{{SERVICE_ACCOUNT}}|${RUNTIME_SA_EMAIL}|g" \
    -e "s|{{ALLOWED_ORIGINS}}|${ALLOWED_ORIGINS_JSON}|g" \
    -e "s|{{MEMORY}}|${BACKEND_MEMORY}|g" \
    -e "s|{{CPU}}|${BACKEND_CPU}|g" \
    -e "s|{{TIMEOUT}}|600|g" \
    -e "s|{{CONCURRENCY}}|100|g" \
    -e "s|{{MAX_INSTANCES}}|${MAX_INSTANCES}|g" \
    -e "s|{{MIN_INSTANCES}}|${MIN_INSTANCES}|g" \
    -e "s|{{ENVIRONMENT}}|${ENVIRONMENT}|g" \
    cloudbuild.yaml.template > cloudbuild.yaml

  print_info "Created cloudbuild.yaml ✓"
}

# Create GCS CORS configuration
create_gcs_cors_config() {
  print_info "Creating gcs-cors.json..."

  # Backup existing file if it exists
  if [ -f "gcs-cors.json" ]; then
    backup_file="gcs-cors.json.backup.$(date +%Y%m%d_%H%M%S)"
    mv gcs-cors.json "$backup_file"
    print_warning "Existing gcs-cors.json backed up to $backup_file"
  fi

  cat > gcs-cors.json <<EOF
[
  {
    "origin": [
      "http://localhost:3000",
      "http://localhost:8000",
      "http://localhost:9002",
      "http://localhost:9003",
      "https://${PROJECT_ID}.firebaseapp.com",
      "https://${PROJECT_ID}--${PROJECT_ID}.${REGION}.hosted.app"
    ],
    "method": ["GET", "HEAD", "OPTIONS"],
    "responseHeader": ["Content-Type", "Access-Control-Allow-Origin"],
    "maxAgeSeconds": 3600
  }
]
EOF

  print_info "Created gcs-cors.json ✓"
}

# Create backend .env file
create_backend_env() {
  print_info "Creating .env file for backend..."

  # Backup existing file if it exists
  if [ -f ".env" ]; then
    backup_file=".env.backup.$(date +%Y%m%d_%H%M%S)"
    mv .env "$backup_file"
    print_warning "Existing .env backed up to $backup_file"
  fi

  cat > .env <<EOF
# Brand Canvas Backend Configuration
# Generated by bootstrap.sh on $(date)

# GCP Configuration
PROJECT_ID=${PROJECT_ID}
LOCATION=${REGION}
GCS_BUCKET_NAME=${STORAGE_BUCKET}
GCS_SIGNER_SERVICE_ACCOUNT_EMAIL=${RUNTIME_SA_EMAIL}

# API Configuration
DEBUG=false
LOG_LEVEL=INFO
HOST=0.0.0.0
PORT=8000

# CORS Configuration
ALLOWED_ORIGINS=["http://localhost:3000","http://localhost:8000","https://${PROJECT_ID}.firebaseapp.com","https://${PROJECT_ID}--${PROJECT_ID}.${REGION}.hosted.app"]

# AI Model Configuration
EVALUATION_MODEL=gemini-2.5-flash
EOF

  print_info "Created .env file ✓"
}

# Create Firebase configuration files
create_firebase_configs() {
  print_info "Creating Firebase configuration files..."

  # Create frontend/.firebaserc
  if [ -f "frontend/.firebaserc" ]; then
    backup_file="frontend/.firebaserc.backup.$(date +%Y%m%d_%H%M%S)"
    mv frontend/.firebaserc "$backup_file"
    print_warning "Existing frontend/.firebaserc backed up to $backup_file"
  fi

  cat > frontend/.firebaserc <<EOF
{
  "projects": {
    "default": "${PROJECT_ID}"
  }
}
EOF
  print_info "Created frontend/.firebaserc ✓"

  # Create frontend/firebase.json
  if [ -f "frontend/firebase.json" ]; then
    backup_file="frontend/firebase.json.backup.$(date +%Y%m%d_%H%M%S)"
    mv frontend/firebase.json "$backup_file"
    print_warning "Existing frontend/firebase.json backed up to $backup_file"
  fi

  cat > frontend/firebase.json <<EOF
{
  "apphosting": {
    "backendId": "${PROJECT_ID}",
    "rootDir": "/",
    "ignore": [
      "node_modules",
      ".git",
      "firebase-debug.log",
      "firebase-debug.*.log",
      "functions"
    ]
  }
}
EOF
  print_info "Created frontend/firebase.json ✓"

  # Create frontend/apphosting.yaml (placeholder - will need backend URL later)
  if [ -f "frontend/apphosting.yaml" ]; then
    backup_file="frontend/apphosting.yaml.backup.$(date +%Y%m%d_%H%M%S)"
    mv frontend/apphosting.yaml "$backup_file"
    print_warning "Existing frontend/apphosting.yaml backed up to $backup_file"
  fi

  cat > frontend/apphosting.yaml <<EOF
# Settings for Backend (on Cloud Run).
# See https://firebase.google.com/docs/app-hosting/configure#cloud-run
runConfig:
  minInstances: 0
  # maxInstances: 100
  # concurrency: 80
  # cpu: 1
  # memoryMiB: 512

# Environment variables and secrets.
env:
  # Configure environment variables.
  # See https://firebase.google.com/docs/app-hosting/configure#user-defined-environment
  - variable: NEXT_PUBLIC_API_URL
    value: PLACEHOLDER_BACKEND_URL
    availability:
      - BUILD
      - RUNTIME

  # Grant access to secrets in Cloud Secret Manager.
  # See https://firebase.google.com/docs/app-hosting/configure#secret-parameters
  # - variable: MY_SECRET
  #   secret: mySecretRef
EOF
  print_info "Created frontend/apphosting.yaml (with placeholder backend URL) ✓"
}

# Initialize and optionally apply Terraform
init_terraform() {
  echo
  print_header "=== Terraform Initialization ==="
  echo

  read -p "Would you like to initialize Terraform now? (y/n) " -n 1 -r
  echo

  if [[ $REPLY =~ ^[Yy]$ ]]; then
    print_info "Initializing Terraform..."

    cd terraform
    if terraform init; then
      print_info "Terraform initialized successfully ✓"

      echo
      read -p "Would you like to apply Terraform now to create all infrastructure? (y/n) " -n 1 -r
      echo

      if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo
        print_info "Running terraform plan..."
        echo
        terraform plan

        echo
        read -p "Proceed with terraform apply? (y/n) " -n 1 -r
        echo

        if [[ $REPLY =~ ^[Yy]$ ]]; then
          print_info "Applying Terraform configuration..."
          if terraform apply -auto-approve; then
            echo
            print_info "✓ Terraform applied successfully!"
            print_info "All infrastructure has been created."

            # Extract Firebase configuration from Terraform outputs
            echo
            print_info "Extracting Firebase configuration from Terraform..."

            # Get Firebase config values
            API_KEY=$(terraform output -json firebase_config 2>/dev/null | jq -r '.apiKey // empty')
            AUTH_DOMAIN=$(terraform output -json firebase_config 2>/dev/null | jq -r '.authDomain // empty')
            STORAGE_BUCKET=$(terraform output -json firebase_config 2>/dev/null | jq -r '.storageBucket // empty')
            MESSAGING_SENDER_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.messagingSenderId // empty')
            APP_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.appId // empty')
            MEASUREMENT_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.measurementId // empty')

            # Get backend URL if available
            BACKEND_URL=$(terraform output -raw backend_url 2>/dev/null || echo "PLACEHOLDER_BACKEND_URL")

            # Return to root directory
            cd ..

            # Create firebase.ts file
            if [ -n "$API_KEY" ]; then
              print_info "Generating frontend/src/lib/firebase.ts..."
              cat > frontend/src/lib/firebase.ts <<EOF
import { initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider } from "firebase/auth";
import { getAnalytics } from "firebase/analytics";

const firebaseConfig = {
  apiKey: "${API_KEY}",
  authDomain: "${AUTH_DOMAIN}",
  projectId: "${PROJECT_ID}",
  storageBucket: "${STORAGE_BUCKET}",
  messagingSenderId: "${MESSAGING_SENDER_ID}",
  appId: "${APP_ID}",
  measurementId: "${MEASUREMENT_ID}"
};

const app = initializeApp(firebaseConfig);
export const auth = getAuth(app);
export const googleProvider = new GoogleAuthProvider();
export const analytics = typeof window !== 'undefined' ? getAnalytics(app) : null;
EOF
              print_info "✓ Firebase configuration file created"
            else
              print_warning "Could not extract Firebase config from Terraform outputs"
              print_warning "You may need to create frontend/src/lib/firebase.ts manually"
            fi

            # Update apphosting.yaml with backend URL
            if [ -f "frontend/apphosting.yaml" ] && [ "$BACKEND_URL" != "PLACEHOLDER_BACKEND_URL" ]; then
              print_info "Updating frontend/apphosting.yaml with backend URL..."
              sed -i.bak "s|PLACEHOLDER_BACKEND_URL|${BACKEND_URL}|g" frontend/apphosting.yaml
              rm -f frontend/apphosting.yaml.bak
              print_info "✓ Updated apphosting.yaml with backend URL: ${BACKEND_URL}"
            fi

            # Firebase deployment
            echo
            print_header "=== Firebase Deployment ==="
            echo
            print_info "Now deploying frontend to Firebase App Hosting..."
            echo

            # Firebase login
            print_info "Authenticating with Firebase..."
            if firebase login --reauth; then
              print_info "✓ Firebase authentication successful"

              # Deploy to Firebase App Hosting
              print_info "Deploying to Firebase App Hosting..."
              if cd frontend && firebase deploy --only apphosting --project "${PROJECT_ID}"; then
                cd ..
                echo
                print_info "✓ Firebase App Hosting deployment successful!"
              else
                cd ..
                print_error "Firebase deployment failed. You can deploy manually later."
              fi
            else
              print_error "Firebase authentication failed. You can deploy manually later."
            fi
          else
            print_error "Terraform apply failed. Please check the error messages above."
            cd ..
            exit 1
          fi
        else
          print_warning "Terraform apply cancelled."
        fi
      else
        echo
        print_info "You can apply Terraform later by running:"
        echo -e "  ${GREEN}cd terraform && terraform apply${NC}"
      fi
    else
      print_error "Terraform initialization failed. Please check the error messages above."
      cd ..
      exit 1
    fi
    cd ..
  else
    echo
    print_info "To initialize Terraform later, run:"
    echo -e "  ${GREEN}cd terraform && terraform init${NC}"
  fi
}

# Create helper scripts (no longer needed - Cloud Build handles everything)

# Main execution
main() {
  echo
  print_header "=========================================="
  print_header "  Brand Canvas Deployment Bootstrap"
  print_header "=========================================="
  echo

  check_requirements
  read_config
  setup_gcloud

  echo

  create_service_accounts
  grant_iam_permissions
  create_oauth_credentials
  create_state_bucket
  create_tfvars
  create_backend_config
  create_cloudbuild_config
  create_gcs_cors_config
  create_backend_env
  create_firebase_configs

  echo
  print_header "=== Bootstrap Completed Successfully! ==="
  echo
  print_info "Created files:"
  echo "  ✓ terraform/terraform.tfvars  - Terraform configuration"
  echo "  ✓ terraform/backend.tf        - State backend configuration"
  echo "  ✓ cloudbuild.yaml             - Cloud Build deployment config"
  echo "  ✓ gcs-cors.json               - GCS CORS configuration"
  echo "  ✓ .env                        - Backend environment variables"
  echo "  ✓ frontend/.firebaserc        - Firebase project config"
  echo "  ✓ frontend/firebase.json      - Firebase app config"
  echo "  ✓ frontend/apphosting.yaml    - Firebase App Hosting config"
  echo
  print_info "State bucket: gs://${STATE_BUCKET}"
  echo

  init_terraform

  echo
  print_header "=== Next Steps ==="
  echo
  print_info "Deploy the complete infrastructure with a single command:"
  echo
  echo -e "  ${GREEN}gcloud builds submit . --service-account=projects/${PROJECT_ID}/serviceAccounts/${BUILD_SA_EMAIL}${NC}"
  echo
  print_info "This command will automatically:"
  echo "  1. Build and push the backend Docker image"
  echo "  2. Run Terraform to create/update ALL infrastructure:"
  echo "     • Service accounts and IAM permissions"
  echo "     • GCS bucket for assets"
  echo "     • Firestore database"
  echo "     • Firebase project and web app"
  echo "     • Cloud Run backend service"
  echo "  3. Extract Firebase configuration from Terraform"
  echo "  4. Update frontend/src/lib/firebase.ts automatically"
  echo "  5. Update frontend/apphosting.yaml with backend URL"
  echo "  6. Deploy frontend to Firebase App Hosting"
  echo
  print_info "Alternatively, deploy Firebase App Hosting manually:"
  echo
  echo -e "  ${GREEN}firebase login --reauth${NC}"
  echo -e "  ${GREEN}cd frontend && firebase deploy --only apphosting --project ${PROJECT_ID}${NC}"
  echo
  print_info "Expected URLs:"
  echo "  Backend:  ${GREEN}https://${BACKEND_SERVICE_NAME}-${PROJECT_NUMBER}.${REGION}.run.app${NC}"
  echo "  Frontend: ${GREEN}https://${PROJECT_ID}.firebaseapp.com${NC}"
  echo
  print_info "For more information, see SELF_HOSTING.md"
}

# Run the script
main "$@"
