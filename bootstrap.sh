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
    PROJECT_ID=$(sed -n 's/^[[:space:]]*project_id[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' terraform/terraform.tfvars 2>/dev/null || true)
    STATE_BUCKET=$(sed -n 's/^[[:space:]]*terraform_state_bucket[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' terraform/terraform.tfvars 2>/dev/null || true)
    REGION=$(sed -n 's/^[[:space:]]*region[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' terraform/terraform.tfvars 2>/dev/null || true)
    ENVIRONMENT=$(sed -n 's/^[[:space:]]*environment[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' terraform/terraform.tfvars 2>/dev/null || true)
    APP_NAME=$(sed -n 's/^[[:space:]]*app_name[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' terraform/terraform.tfvars 2>/dev/null || true)
    STORAGE_BUCKET=$(sed -n 's/^[[:space:]]*storage_bucket_name[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' terraform/terraform.tfvars 2>/dev/null || true)
    BACKEND_SERVICE_NAME=$(sed -n 's/^[[:space:]]*backend_service_name[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' terraform/terraform.tfvars 2>/dev/null || true)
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

  # Get current gcloud project and account as defaults
  CURRENT_PROJECT=$(gcloud config get project 2>/dev/null || true)
  CURRENT_ACCOUNT=$(gcloud auth list --filter=status:ACTIVE --format="value(account)" 2>/dev/null | head -n 1 || true)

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
  echo "Select environment label:"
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

  # Prompt for database type
  echo
  echo "Select database backend:"
  echo "  1) Firestore (default)"
  echo "  2) Cloud SQL for PostgreSQL"
  read -p "Enter your choice [1]: " db_choice

  case ${db_choice:-1} in
    1) DATABASE_TYPE="firestore" ;;
    2) DATABASE_TYPE="postgres" ;;
    *) DATABASE_TYPE="firestore" ;;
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
  echo

  read -p "Approve configuration? (y/n) " -r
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

  # Get project number
  print_info "Retrieving project number..."
  PROJECT_NUMBER=$(gcloud projects describe "${PROJECT_ID}" --format='value(projectNumber)')
  if [ -z "$PROJECT_NUMBER" ]; then
    print_error "Could not retrieve project number for ${PROJECT_ID}"
    exit 1
  fi
  print_info "Project number: ${PROJECT_NUMBER} ✓"
}

# Enable required Google Cloud APIs
enable_required_apis() {
  print_info "Enabling required Google Cloud APIs..."

  local required_apis=(
    "cloudresourcemanager.googleapis.com"
    "iam.googleapis.com"
    "sqladmin.googleapis.com"
  )

  for api in "${required_apis[@]}"; do
    echo -n "  Enabling ${api}... "
    if gcloud services enable "${api}" --project="${PROJECT_ID}" 2>/dev/null; then
      echo "✓"
    else
      echo "⚠ (may already be enabled or check permissions)"
    fi
  done

  print_info "Required APIs enabled ✓"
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
    "roles/artifactregistry.createOnPushWriter"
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

# OAuth credentials must be created manually via Google Cloud Console
# This is because the gcloud CLI command for creating OAuth clients is deprecated
# and doesn't support configuring redirect URIs properly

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
database_type = "${DATABASE_TYPE}"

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

# Frontend service name
frontend_service_name = "${APP_NAME}-frontend"

# Firestore Configuration
firestore_location = "nam5"

# Cloud SQL Configuration
db_tier = "db-custom-2-7680" # 2 vCPU, 7.5 GB RAM
db_name = "brandcanvas"
db_user = "${RUNTIME_SA_EMAIL}" # IAM Authentication

# IAP Configuration
# Note: IAP is enabled on the frontend Cloud Run service via the --iap flag in cloudbuild.yaml
# Configure IAP users via GCP Console: https://console.cloud.google.com/security/iap?project=${PROJECT_ID}
# No OAuth configuration needed - handled automatically by Cloud Run IAP

# CORS Allowed Origins
allowed_origins = [
  "http://localhost:3000",
  "http://localhost:8000",
  "http://localhost:9002",
  "http://localhost:9003",
  "https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app"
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
  ALLOWED_ORIGINS_JSON='["http://localhost:3000","http://localhost:8000","http://localhost:9002","http://localhost:9003","https://'${APP_NAME}'-frontend-'${PROJECT_NUMBER}'.'${REGION}'.run.app"]'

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
    -e "s|{{APP_NAME}}|${APP_NAME}|g" \
    -e "s|{{GCS_BUCKET_NAME}}|${STORAGE_BUCKET}|g" \
    -e "s|{{GCS_SIGNER_SERVICE_ACCOUNT_EMAIL}}|${RUNTIME_SA_EMAIL}|g" \
    -e "s|{{DATABASE_TYPE}}|${DATABASE_TYPE}|g" \
    -e "s|{{DB_INSTANCE_CONNECTION_NAME}}|${DB_INSTANCE_CONNECTION_NAME}|g" \
    -e "s|{{DB_USER}}|${DB_USER}|g" \
    -e "s|{{DB_NAME}}|${DB_NAME}|g" \
    -e "s|{{DB_IAM_AUTH}}|${DB_IAM_AUTH}|g" \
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
      "https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app"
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
DATABASE_TYPE=${DATABASE_TYPE}
GCS_BUCKET_NAME=${STORAGE_BUCKET}
GCS_SIGNER_SERVICE_ACCOUNT_EMAIL=${RUNTIME_SA_EMAIL}

# Database Configuration
DB_INSTANCE_CONNECTION_NAME=${PROJECT_ID}:${REGION}:${APP_NAME}-db
DB_USER=${RUNTIME_SA_EMAIL}
DB_NAME=brandcanvas
DB_IAM_AUTH=True

# API Configuration
DEBUG=false
LOG_LEVEL=INFO
HOST=0.0.0.0
PORT=8000

# CORS Configuration
ALLOWED_ORIGINS=["http://localhost:3000","http://localhost:8000","https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app"]

# AI Model Configuration
EVALUATION_MODEL=gemini-2.5-flash
EOF

  print_info "Created .env file ✓"
}

# Initialize and optionally apply Terraform
init_terraform() {
  echo
  print_header "=== Terraform Initialization ==="
  echo

  read -p "Would you like to initialize Terraform now? (y/n) " -r

  if [[ $REPLY =~ ^[Yy]$ ]]; then
    print_info "Initializing Terraform..."

    cd terraform
    if terraform init; then
      print_info "Terraform initialized successfully ✓"

      echo
      read -p "Would you like to apply Terraform now to create all infrastructure? (y/n) " -r

      if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo
        print_info "Running terraform plan..."
        echo
        terraform plan

        echo
        read -p "Proceed with terraform apply? (y/n) " -r

        if [[ $REPLY =~ ^[Yy]$ ]]; then
          print_info "Applying Terraform configuration..."
          if terraform apply -auto-approve; then
            echo
            print_info "✓ Terraform applied successfully!"
            print_info "All infrastructure has been created."

            # Return to root directory
            cd ..

            TERRAFORM_APPLIED=true

            # Ask if user wants to deploy now (runs Cloud Build)
            echo
            read -p "Would you like to build and deploy the application to Cloud Run now? (y/n) " -r

            if [[ $REPLY =~ ^[Yy]$ ]]; then
              echo
              print_info "Deploying applications to Cloud Run..."
              echo

              if gcloud builds submit . --service-account="projects/${PROJECT_ID}/serviceAccounts/${BUILD_SA_EMAIL}"; then
                echo
                print_info "✓ Deployment completed successfully!"
                DEPLOYMENT_SUCCESSFUL=true

                # Print IAP configuration instructions
                echo
                print_header "=== Configure IAP Access ==="
                echo
                print_info "Configure who can access the frontend via Identity-Aware Proxy:"
                echo -e "   ${GREEN}https://console.cloud.google.com/run/detail/${REGION}/${APP_NAME}-frontend/security?project=${PROJECT_ID}${NC}"
                echo
                echo "   1. Select 'Edit policy' under Authentication"
                echo "   2. Add principals (users or groups)"
                echo "   3. Click on 'Save'"
                echo "   4. Wait a few minutes for the changes to take effect"
                echo
                print_header "=== Deployment Complete ==="
                echo
                print_info "Service URLs:"
                echo -e "  Frontend (IAP-protected): ${GREEN}https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app${NC}"
                echo -e "  Backend (authenticated):  ${GREEN}https://${BACKEND_SERVICE_NAME}-${PROJECT_NUMBER}.${REGION}.run.app${NC}"
                echo
                print_info "  Note: Frontend has IAP enabled. Backend requires service-to-service authentication."
                echo
                print_info "✓ Your Brand Canvas application is now deployed!"
              else
                print_error "Deployment failed. Please check the error messages above."
                exit 1
              fi
            else
              print_info "Deployment skipped. You can deploy later using:"
              echo -e "  ${GREEN}gcloud builds submit . --service-account=projects/${PROJECT_ID}/serviceAccounts/${BUILD_SA_EMAIL}${NC}"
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

# Setup Database Permissions
setup_database() {
  if [ "$TERRAFORM_APPLIED" != "true" ]; then
    return
  fi

  echo
  print_header "=== Cloud SQL Database Setup ==="
  echo

  DB_INSTANCE_NAME="${APP_NAME}-db"
  DB_CONN_NAME="${PROJECT_ID}:${REGION}:${DB_INSTANCE_NAME}"

  print_info "Setting temporary admin password for 'postgres' user..."
  # Generate a random 16-character password
  POSTGRES_PASSWORD=$(LC_ALL=C tr -dc 'A-Za-z0-9' < /dev/urandom | head -c 16 || echo "CanvasPassword123")

  if gcloud sql users set-password postgres \
    --instance="${DB_INSTANCE_NAME}" \
    --password="${POSTGRES_PASSWORD}" \
    --project="${PROJECT_ID}" --quiet; then
    print_info "Admin password set successfully ✓"
  else
    print_error "Failed to set database password. Please ensure the instance exists."
    return
  fi

  print_info "Granting permissions to IAM Service Account (${RUNTIME_SA_EMAIL})..."
  # Strip suffix for Postgres user format
  IAM_DB_USER=$(echo "${RUNTIME_SA_EMAIL}" | sed 's/\.gserviceaccount\.com//')

  # Run the setup script
  if python3 scripts/setup_db_permissions.py \
    --connection "${DB_CONN_NAME}" \
    --db "${DB_NAME}" \
    --user "${IAM_DB_USER}" \
    --password "${POSTGRES_PASSWORD}"; then
    print_info "Database permissions granted successfully ✓"
  else
    print_warning "Automated permission setup failed. You may need to run it manually."
    echo "Command: python3 scripts/setup_db_permissions.py --connection ${DB_CONN_NAME} --db ${DB_NAME} --user ${IAM_DB_USER} --password [PASSWORD]"
  fi

  echo
  print_bold "IMPORTANT: Keep your 'postgres' password secure:"
  echo "  Password: ${POSTGRES_PASSWORD}"
  echo
}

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
  enable_required_apis

  echo

  create_service_accounts
  grant_iam_permissions
  create_state_bucket
  create_tfvars
  create_backend_config
  create_cloudbuild_config
  create_gcs_cors_config
  create_backend_env

  echo
  print_header "=== Bootstrap Completed Successfully! ==="
  echo
  print_info "Created files:"
  echo "  ✓ terraform/terraform.tfvars  - Terraform configuration"
  echo "  ✓ terraform/backend.tf        - State backend configuration"
  echo "  ✓ cloudbuild.yaml             - Cloud Build deployment config"
  echo "  ✓ gcs-cors.json               - GCS CORS configuration"
  echo "  ✓ .env                        - Backend environment variables"
  echo
  print_info "State bucket: gs://${STATE_BUCKET}"
  echo

  init_terraform
  if [ "$DATABASE_TYPE" == "postgres" ]; then
    setup_database
  fi

  # Only show next steps if deployment wasn't completed
  if [ "$DEPLOYMENT_SUCCESSFUL" != "true" ]; then
    echo
    print_header "=== Next Steps ==="
    echo

    if [ "$TERRAFORM_APPLIED" != "true" ]; then
      print_info "1. Run Terraform to create infrastructure:"
      echo
      echo -e "  ${GREEN}cd terraform && terraform init && terraform apply${NC}"
      echo
      print_info "   This will create:"
      echo "     • Service accounts and IAM permissions"
      echo "     • GCS bucket for assets"
      echo "     • Cloud SQL instance (PostgreSQL)"
      echo
      print_info "2. Deploy applications to Cloud Run:"
      echo
      echo -e "  ${GREEN}gcloud builds submit . --service-account=projects/${PROJECT_ID}/serviceAccounts/${BUILD_SA_EMAIL}${NC}"
      echo
      print_info "3. Configure IAP access:"
      echo
      echo "   After deployment, configure who can access the frontend via IAP:"
      echo -e "   ${GREEN}https://console.cloud.google.com/security/iap?project=${PROJECT_ID}${NC}"
      echo
      echo "   • Select 'Cloud Run' from the resource list"
      echo "   • Find '${APP_NAME}-frontend' service"
      echo "   • Click the checkbox and add principals (users/groups) in the right panel"
      echo "   • Grant the 'IAP-secured Web App User' role"
      echo
      print_info "Service URLs (after deployment):"
      echo "  Frontend (IAP-protected): https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app"
      echo "  Backend (authenticated):  https://${BACKEND_SERVICE_NAME}-${PROJECT_NUMBER}.${REGION}.run.app"
    elif [ "$DEPLOYMENT_SUCCESSFUL" != "true" ]; then
      print_info "1. Deploy applications to Cloud Run:"
      echo
      echo -e "  ${GREEN}gcloud builds submit . --service-account=projects/${PROJECT_ID}/serviceAccounts/${BUILD_SA_EMAIL}${NC}"
      echo
      print_info "2. Configure IAP access:"
      echo
      echo "   After deployment, configure who can access the frontend via IAP:"
      echo -e "   ${GREEN}https://console.cloud.google.com/security/iap?project=${PROJECT_ID}${NC}"
      echo
      echo "   • Select 'Cloud Run' from the resource list"
      echo "   • Find '${APP_NAME}-frontend' service"
      echo "   • Click the checkbox and add principals (users/groups) in the right panel"
      echo "   • Grant the 'IAP-secured Web App User' role"
      echo
      print_info "Service URLs (after deployment):"
      echo "  Frontend (IAP-protected): https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app"
      echo "  Backend (authenticated):  https://${BACKEND_SERVICE_NAME}-${PROJECT_NUMBER}.${REGION}.run.app"
    fi
    echo
    echo
  fi

  echo
  print_info "For more information, see README.md"
}

# Run the script
main "$@"
