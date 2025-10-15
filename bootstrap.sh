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

# Frontend service name
frontend_service_name = "${APP_NAME}-frontend"

# Firebase config bucket name (leave empty to auto-generate)
firebase_config_bucket_name = ""

# Firebase Auth OAuth Configuration
# IMPORTANT: You must create OAuth credentials manually via Google Cloud Console
# 1. Go to: https://console.cloud.google.com/auth/overview/create?project=${PROJECT_ID}
# 2. Configure OAuth consent screen by providing an App name, User uspport email, audience (Internal), and contact email.
# 3. Go to: https://console.cloud.google.com/apis/credentials?project=${PROJECT_ID}
# 4. Click on Create credentials -> OAuth client ID. For Application type, select Web application.
# 5. Give it a name (e.g. Brand Canvas Web)
# 6. Add authorized JavaScript origin: https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app
# 7. Add authorized redirect URIs:
#    - https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app/__/auth/handler
#    - https://localhost/__/auth/handler (for local development)
# 8. Copy the Client ID and Client Secret below
google_oauth_client_id     = ""
google_oauth_client_secret = ""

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

  # Try to get Firebase config from Terraform outputs
  local FIREBASE_API_KEY=""
  local FIREBASE_AUTH_DOMAIN=""
  local FIREBASE_PROJECT_ID=""
  local FIREBASE_STORAGE_BUCKET=""
  local FIREBASE_MESSAGING_SENDER_ID=""
  local FIREBASE_APP_ID=""
  local FIREBASE_MEASUREMENT_ID=""

  if [ -d "terraform" ] && [ -f "terraform/.terraform/terraform.tfstate" ]; then
    print_info "Attempting to retrieve Firebase config from Terraform state..."
    cd terraform
    FIREBASE_API_KEY=$(terraform output -json firebase_config 2>/dev/null | jq -r '.apiKey // empty' || echo "")
    FIREBASE_AUTH_DOMAIN=$(terraform output -json firebase_config 2>/dev/null | jq -r '.authDomain // empty' || echo "")
    FIREBASE_PROJECT_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.projectId // empty' || echo "")
    FIREBASE_STORAGE_BUCKET=$(terraform output -json firebase_config 2>/dev/null | jq -r '.storageBucket // empty' || echo "")
    FIREBASE_MESSAGING_SENDER_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.messagingSenderId // empty' || echo "")
    FIREBASE_APP_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.appId // empty' || echo "")
    FIREBASE_MEASUREMENT_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.measurementId // empty' || echo "")
    cd ..

    if [ -n "$FIREBASE_API_KEY" ]; then
      print_info "✓ Firebase config retrieved from Terraform"
    else
      print_warning "Firebase config not available from Terraform. Build args will be empty."
      print_warning "Run 'terraform apply' first, then regenerate cloudbuild.yaml by running this script again."
    fi
  fi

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
    -e "s|{{FIREBASE_API_KEY}}|${FIREBASE_API_KEY}|g" \
    -e "s|{{FIREBASE_AUTH_DOMAIN}}|${FIREBASE_AUTH_DOMAIN}|g" \
    -e "s|{{FIREBASE_PROJECT_ID}}|${FIREBASE_PROJECT_ID}|g" \
    -e "s|{{FIREBASE_STORAGE_BUCKET}}|${FIREBASE_STORAGE_BUCKET}|g" \
    -e "s|{{FIREBASE_MESSAGING_SENDER_ID}}|${FIREBASE_MESSAGING_SENDER_ID}|g" \
    -e "s|{{FIREBASE_APP_ID}}|${FIREBASE_APP_ID}|g" \
    -e "s|{{FIREBASE_MEASUREMENT_ID}}|${FIREBASE_MEASUREMENT_ID}|g" \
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
GCS_BUCKET_NAME=${STORAGE_BUCKET}
GCS_SIGNER_SERVICE_ACCOUNT_EMAIL=${RUNTIME_SA_EMAIL}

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

# Firebase App Hosting removed - frontend now deployed to Cloud Run
# No Firebase hosting configuration files needed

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

            # Run the Firebase config generation script
            print_info "Generating Firebase configuration for frontend..."
            if [ -f "./scripts/generate-firebase-config.sh" ]; then
              chmod +x ./scripts/generate-firebase-config.sh
              if ./scripts/generate-firebase-config.sh; then
                print_info "✓ Firebase configuration generated successfully"
                TERRAFORM_APPLIED=true
              else
                print_warning "Failed to generate Firebase configuration"
                print_warning "You may need to run './scripts/generate-firebase-config.sh' manually"
              fi
            else
              print_warning "Firebase config script not found at ./scripts/generate-firebase-config.sh"
              print_warning "You may need to create frontend/src/lib/firebase.ts manually"
            fi

            # Frontend deployment handled by Cloud Build - no additional steps needed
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

  echo
  print_header "=== Next Steps ==="
  echo
  print_info "1. Create OAuth 2.0 credentials for Firebase Authentication:"
  echo
  echo "   a. Go to Google Cloud Console > APIs & Services > Credentials:"
  echo -e "      ${GREEN}https://console.cloud.google.com/apis/credentials?project=${PROJECT_ID}${NC}"
  echo
  echo "   b. Configure OAuth consent screen (if not already done)"
  echo "      • User Type: External"
  echo "      • Add your email as a test user"
  echo
  echo "   c. Create OAuth 2.0 Client ID:"
  echo "      • Application type: Web application"
  echo "      • Name: ${APP_NAME}-oauth-client"
  echo
  echo "   d. Add Authorized redirect URI:"
  echo  "      https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app/__/auth/handler "
  echo  "      https://localhost/__/auth/handler "
  echo
  echo "   e. Add Authorized JavaScript origin:"
  echo -e "      ${GREEN}https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app${NC}"
  echo
  echo "   f. Copy the Client ID and Client Secret to terraform/terraform.tfvars:"
  echo "      • google_oauth_client_id"
  echo "      • google_oauth_client_secret"
  echo
  print_info "2. Run Terraform to create/update infrastructure:"
  echo
  echo -e "  ${GREEN}cd terraform && terraform init && terraform apply${NC}"
  echo
  print_info "   This will create:"
  echo "     • Service accounts and IAM permissions"
  echo "     • GCS bucket for assets"
  echo "     • Firestore database"
  echo "     • Firebase project and web app (for authentication)"
  echo "     • Identity Platform configuration with Google Sign-In"
  echo
  print_info "3. Generate Firebase configuration (if not already done by Terraform apply):"
  echo
  if [ "$TERRAFORM_APPLIED" = true ]; then
    print_info "   ${GREEN}✓ Already done!${NC} Firebase config was generated after Terraform apply."
  else
    echo -e "  ${GREEN}./scripts/generate-firebase-config.sh${NC}"
  fi
  echo
  print_info "4. Deploy applications to Cloud Run by running the following from the project's root directory:"
  echo
  echo -e "  ${GREEN}gcloud builds submit . --service-account=projects/${PROJECT_ID}/serviceAccounts/${BUILD_SA_EMAIL}${NC}"
  echo
  print_info "   This will automatically:"
  echo "     • Build and push the backend Docker image"
  echo "     • Deploy backend to Cloud Run"
  echo "     • Build and push the frontend Docker image"
  echo "     • Deploy frontend to Cloud Run"
  echo
  print_info "Expected URLs:"
  echo "  Backend:  ${GREEN}https://${BACKEND_SERVICE_NAME}-${PROJECT_NUMBER}.${REGION}.run.app${NC}"
  echo "  Frontend: ${GREEN}https://${APP_NAME}-frontend-${PROJECT_NUMBER}.${REGION}.run.app${NC}"
  echo
  print_info "For local development:"
  echo "  • Backend: The .env file has been created"
  echo "  • Frontend: Run './scripts/generate-firebase-config.sh' after Terraform apply"
  echo
  print_info "For more information, see README.md"
}

# Run the script
main "$@"
