#!/bin/bash
set -euo pipefail

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default values
PROJECT_ID="brand-aligner-2"
REGION="europe-west1"
ENVIRONMENT="production"
SERVICE_NAME="brand-aligner-backend"
BUILD_SERVICE_ACCOUNT="projects/${PROJECT_ID}/serviceAccounts/brand-aligner-build-sa@${PROJECT_ID}.iam.gserviceaccount.com"
SERVICE_ACCOUNT="brand-aligner-sa@${PROJECT_ID}.iam.gserviceaccount.com"


# Function to print colored output
print_color() {
    local color=$1
    local message=$2
    echo -e "${color}${message}${NC}"
}

# Function to show usage
usage() {
    cat << EOF
Usage: $0 [OPTIONS]

Deploy Brand Aligner backend to Google Cloud Run

OPTIONS:
    -p, --project               GCP Project ID (default: brand-aligner-2)
    -r, --region                GCP Region (default: us-central1)
    -e, --environment           Environment (development|staging|production) (default: production)
    -s, --service               Service name (default: brand-aligner-backend)
    -a, --service-account       The service account email to be used by the Cloud Run service (default: brand-aligner-sa@{PROJECT_ID}.iam.gserviceaccount.com)
    -h, --help                  Show this help message

EXAMPLES:
    # Deploy to production
    $0

    # Deploy to staging environment
    $0 -e staging

    # Deploy to development with custom project
    $0 -p my-project -e development

    # Deploy with custom service account
    $0 -a brand-aligner-backend@brand-aligner-2.iam.gserviceaccount.com
EOF
    exit 0
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -p|--project)
            PROJECT_ID="$2"
            shift 2
            ;;
        -r|--region)
            REGION="$2"
            shift 2
            ;;
        -e|--environment)
            ENVIRONMENT="$2"
            shift 2
            ;;
        -s|--service)
            SERVICE_NAME="$2"
            shift 2
            ;;
        -a|--service-account)
            SERVICE_ACCOUNT="$2"
            shift 2
            ;;
        -h|--help)
            usage
            ;;
        *)
            print_color "$RED" "Unknown option: $1"
            usage
            ;;
    esac
done

# Set service account if not provided
if [ -z "$SERVICE_ACCOUNT" ]; then
    SERVICE_ACCOUNT="${SERVICE_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
fi

# Set environment-specific configurations
case $ENVIRONMENT in
    development)
        MEMORY="1Gi"
        CPU="1"
        MIN_INSTANCES="0"
        MAX_INSTANCES="2"
        ;;
    staging)
        MEMORY="2Gi"
        CPU="1"
        MIN_INSTANCES="1"
        MAX_INSTANCES="5"
        ;;
    production)
        MEMORY="2Gi"
        CPU="2"
        MIN_INSTANCES="1"
        MAX_INSTANCES="10"
        ;;
    *)
        print_color "$RED" "Invalid environment: $ENVIRONMENT"
        print_color "$YELLOW" "Valid environments: development, staging, production"
        exit 1
        ;;
esac

# Check if gcloud is installed
if ! command -v gcloud &> /dev/null; then
    print_color "$RED" "gcloud CLI is not installed. Please install it first."
    exit 1
fi

# Check if current project matches
CURRENT_PROJECT=$(gcloud config get-value project 2>/dev/null)
if [ "$CURRENT_PROJECT" != "$PROJECT_ID" ]; then
    print_color "$YELLOW" "Current project ($CURRENT_PROJECT) doesn't match target project ($PROJECT_ID)"
    print_color "$GREEN" "Setting project to $PROJECT_ID..."
    gcloud config set project "$PROJECT_ID"
fi

# Verify authentication
print_color "$GREEN" "Verifying GCP authentication..."
if ! gcloud auth list --filter=status:ACTIVE --format="value(account)" | grep -q .; then
    print_color "$RED" "No active GCP account found. Please authenticate first:"
    print_color "$YELLOW" "Run: gcloud auth login"
    exit 1
fi

# Display deployment configuration
print_color "$GREEN" "\n======================================"
print_color "$GREEN" "Deployment Configuration"
print_color "$GREEN" "======================================"
echo "Project ID:               $PROJECT_ID"
echo "Region:                   $REGION"
echo "Environment:              $ENVIRONMENT"
echo "Service Name:             $SERVICE_NAME"
echo "App Service Account:      $SERVICE_ACCOUNT"
echo "Build Service Account:    $BUILD_SERVICE_ACCOUNT"
echo "Memory:                   $MEMORY"
echo "CPU:                      $CPU"
echo "Min Instances:            $MIN_INSTANCES"
echo "Max Instances:            $MAX_INSTANCES"
print_color "$GREEN" "======================================\n"

# Confirm deployment
read -p "Do you want to proceed with the deployment? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    print_color "$YELLOW" "Deployment cancelled."
    exit 0
fi

# Check if service account exists
print_color "$GREEN" "Checking service account..."
if ! gcloud iam service-accounts describe "$SERVICE_ACCOUNT" --project="$PROJECT_ID" &>/dev/null; then
    print_color "$YELLOW" "Service account $SERVICE_ACCOUNT does not exist."
    read -p "Do you want to create it? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_color "$GREEN" "Creating service account..."
        gcloud iam service-accounts create "${SERVICE_NAME}" \
            --display-name="Brand Aligner Backend Service Account" \
            --project="$PROJECT_ID"
        
        # Grant necessary roles
        print_color "$GREEN" "Granting necessary IAM roles..."
        for role in \
            "roles/storage.admin" \
            "roles/aiplatform.user" \
            "roles/datastore.user" \
            "roles/logging.logWriter" \
            "roles/monitoring.metricWriter"; do
            gcloud projects add-iam-policy-binding "$PROJECT_ID" \
                --member="serviceAccount:$SERVICE_ACCOUNT" \
                --role="$role" \
                --quiet
        done
    else
        print_color "$RED" "Cannot proceed without service account."
        exit 1
    fi
fi

# Submit build to Cloud Build
print_color "$GREEN" "Submitting build to Cloud Build..."
gcloud builds submit \
    --config=cloudbuild.yaml \
    --project="$PROJECT_ID" \
    --region="$REGION" \
    --substitutions="_REGION=${REGION},_MEMORY=${MEMORY},_CPU=${CPU},_MIN_INSTANCES=${MIN_INSTANCES},_MAX_INSTANCES=${MAX_INSTANCES},_ENVIRONMENT=${ENVIRONMENT},_SERVICE_ACCOUNT=${SERVICE_ACCOUNT}" \
    --service-account="$BUILD_SERVICE_ACCOUNT" \
    .

# Check deployment status
if [ $? -eq 0 ]; then
    print_color "$GREEN" "\n======================================"
    print_color "$GREEN" "Deployment Successful!"
    print_color "$GREEN" "======================================"
    
    # Get service URL
    SERVICE_URL=$(gcloud run services describe "$SERVICE_NAME" \
        --region="$REGION" \
        --project="$PROJECT_ID" \
        --format="value(status.url)")
    
    print_color "$GREEN" "Service URL: $SERVICE_URL"
    print_color "$GREEN" "\nYou can test the deployment with:"
    print_color "$YELLOW" "curl ${SERVICE_URL}/api/v1/health"
else
    print_color "$RED" "\n======================================"
    print_color "$RED" "Deployment Failed!"
    print_color "$RED" "======================================"
    print_color "$YELLOW" "Check the Cloud Build logs for details:"
    print_color "$YELLOW" "https://console.cloud.google.com/cloud-build/builds?project=$PROJECT_ID"
    exit 1
fi