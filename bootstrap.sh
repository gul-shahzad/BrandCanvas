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

  if [ ${#missing_tools[@]} -gt 0 ]; then
    print_error "The following required tools are missing:"
    for tool in "${missing_tools[@]}"; do
      echo "  - $tool"
    done
    echo
    echo "Please install the missing tools:"
    echo "  - gcloud/gsutil: https://cloud.google.com/sdk/docs/install"
    echo "  - terraform: https://developer.hashicorp.com/terraform/install"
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

  echo
  print_header "=== Brand Canvas Infrastructure Configuration ==="
  echo

  # Prompt for missing values
  if [ -z "$PROJECT_ID" ]; then
    read -p "Enter your Google Cloud Project ID: " PROJECT_ID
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

# Enable required APIs
enable_apis() {
  print_info "Enabling required Google Cloud APIs..."

  local apis=(
    "cloudbuild.googleapis.com"
    "run.googleapis.com"
    "firestore.googleapis.com"
    "storage.googleapis.com"
    "aiplatform.googleapis.com"
    "secretmanager.googleapis.com"
    "iam.googleapis.com"
    "firebase.googleapis.com"
    "firebaseapphosting.googleapis.com"
    "cloudresourcemanager.googleapis.com"
    "serviceusage.googleapis.com"
    "logging.googleapis.com"
    "monitoring.googleapis.com"
  )

  for api in "${apis[@]}"; do
    echo -n "  Enabling $api... "
    if gcloud services enable "$api" --project="${PROJECT_ID}" 2>/dev/null; then
      echo "✓"
    else
      echo "⚠ (may already be enabled)"
    fi
  done

  print_info "API enablement completed ✓"
}

# Create service accounts
create_service_accounts() {
  print_info "Creating service accounts..."

  # Create runtime service account
  if gcloud iam service-accounts describe "${RUNTIME_SA_EMAIL}" --project="${PROJECT_ID}" &>/dev/null; then
    print_warning "Runtime service account ${RUNTIME_SA_EMAIL} already exists. Skipping creation."
  else
    print_info "Creating runtime service account ${RUNTIME_SA_EMAIL}..."
    gcloud iam service-accounts create "${RUNTIME_SA_NAME}" \
      --display-name="Brand Canvas Runtime Service Account" \
      --project="${PROJECT_ID}"
    print_info "Runtime service account created ✓"
  fi

  # Create build service account
  if gcloud iam service-accounts describe "${BUILD_SA_EMAIL}" --project="${PROJECT_ID}" &>/dev/null; then
    print_warning "Build service account ${BUILD_SA_EMAIL} already exists. Skipping creation."
  else
    print_info "Creating build service account ${BUILD_SA_EMAIL}..."
    gcloud iam service-accounts create "${BUILD_SA_NAME}" \
      --display-name="Brand Canvas Build Service Account" \
      --project="${PROJECT_ID}"
    print_info "Build service account created ✓"
  fi
}

# Grant IAM permissions
grant_iam_permissions() {
  print_info "Granting IAM permissions..."

  # Build service account permissions
  local build_roles=(
    "roles/cloudbuild.builds.builder"
    "roles/run.admin"
    "roles/iam.serviceAccountUser"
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

  # Runtime service account permissions
  local runtime_roles=(
    "roles/storage.admin"
    "roles/aiplatform.user"
    "roles/datastore.user"
    "roles/logging.logWriter"
    "roles/monitoring.metricWriter"
    "roles/iam.serviceAccountTokenCreator"
  )

  for role in "${runtime_roles[@]}"; do
    echo -n "  Granting ${role} to runtime SA... "
    if gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
      --member="serviceAccount:${RUNTIME_SA_EMAIL}" \
      --role="$role" \
      --condition=None \
      --quiet &>/dev/null; then
      echo "✓"
    else
      echo "⚠ (may already be granted)"
    fi
  done

  print_info "IAM permissions granted ✓"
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
storage_location    = "${REGION//-*/}"  # Use multi-region location
storage_class       = "STANDARD"

# Firebase/Firestore location
firebase_location = "${REGION//-*/}"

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

# Docker image (leave empty to use default)
# backend_image = "gcr.io/${PROJECT_ID}/${BACKEND_SERVICE_NAME}:latest"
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

# Initialize Terraform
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
      print_info "You can now run:"
      echo -e "  ${GREEN}cd terraform && terraform plan${NC}     - To see what will be created"
      echo -e "  ${GREEN}cd terraform && terraform apply${NC}    - To create the infrastructure"
    else
      print_error "Terraform initialization failed. Please check the error messages above."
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
  read -p "Enable required Google Cloud APIs? (y/n) " -n 1 -r
  echo
  if [[ $REPLY =~ ^[Yy]$ ]]; then
    enable_apis
  fi

  create_service_accounts
  grant_iam_permissions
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
  print_bold "MANUAL STEPS AFTER DEPLOYMENT:"
  echo
  print_bold "1. Configure Firebase Authentication (Google Sign-In):"
  print_bold "   a. Go to: https://console.firebase.google.com/project/${PROJECT_ID}/authentication"
  print_bold "   b. Click 'Get Started' (if first time) or 'Sign-in method'"
  print_bold "   c. Select 'Google' provider and toggle 'Enable'"
  print_bold "   d. Set project support email and click 'Save'"
  echo
  print_bold "2. Add Firebase App Hosting URL to OAuth Authorized Domains:"
  print_bold "   a. Go to: https://console.cloud.google.com/apis/credentials/consent?project=${PROJECT_ID}"
  print_bold "   b. Under 'Authorized domains', click 'Add domain'"
  print_bold "   c. Add: ${PROJECT_ID}--${PROJECT_ID}.${REGION}.hosted.app"
  print_bold "   d. Click 'Save'"
  echo
  print_info "Expected URLs:"
  echo "  Backend:  ${GREEN}https://${BACKEND_SERVICE_NAME}-${PROJECT_NUMBER}.${REGION}.run.app${NC}"
  echo "  Frontend: ${GREEN}https://${PROJECT_ID}.firebaseapp.com${NC}"
  echo
  print_info "For more information, see SELF_HOSTING.md"
}

# Run the script
main "$@"
