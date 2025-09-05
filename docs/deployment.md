# Brand Aligner 2.0 - Deployment Guide

This document describes the deployment scripts available in the `scripts/` directory for deploying the application to Google Cloud Platform.

## Available Scripts

### 1. Backend Deployment (`deploy-backend.sh`)

Deploys the backend service to Google Cloud Run.

#### What it does:
- Verifies GCP authentication and project configuration
- Creates service accounts if they don't exist
- Configures environment-specific resources (CPU, memory, scaling)
- Submits build to Cloud Build using `cloudbuild.yaml`
- Deploys the backend service to Cloud Run
- Returns the service URL upon successful deployment

#### Usage:
```bash
./scripts/deploy-backend.sh [OPTIONS]
```

#### Optional Arguments:
- `-p, --project` - GCP Project ID (default: `brand-aligner-2`)
- `-r, --region` - GCP Region (default: `europe-west1`)
- `-e, --environment` - Environment: development|staging|production (default: `production`)
- `-s, --service` - Service name (default: `brand-aligner-backend`)
- `-a, --service-account` - Service account email for Cloud Run (default: `brand-aligner-sa@{PROJECT_ID}.iam.gserviceaccount.com`)
- `-h, --help` - Show help message

#### Examples:
```bash
# Deploy to production (default)
./scripts/deploy-backend.sh

# Deploy to staging environment
./scripts/deploy-backend.sh -e staging

# Deploy to development with custom project
./scripts/deploy-backend.sh -p my-project -e development

# Deploy with custom service account
./scripts/deploy-backend.sh -a backend-sa@brand-aligner-2.iam.gserviceaccount.com
```

#### IAM Roles Granted to Service Account:
- `roles/storage.admin` - For GCS bucket operations
- `roles/aiplatform.user` - For Vertex AI API access
- `roles/datastore.user` - For Firestore operations
- `roles/logging.logWriter` - For Cloud Logging
- `roles/monitoring.metricWriter` - For Cloud Monitoring

### 2. Frontend Deployment (`deploy-frontend.sh`)

Deploys the frontend (Next.js application) to Firebase App Hosting (which also uses Cloud Run).

#### What it does:
- Changes to the frontend directory
- Builds the Next.js app with production environment variables
- Deploys to Firebase App Hosting

#### Usage:
Ensure your `apphosting.yaml` contains the right value for the backend URL in the NEXT_PUBLIC_API_URL environment variable.

```bash
./scripts/deploy-frontend.sh
```

#### Notes:
- No command-line arguments needed
- Requires Firebase CLI to be installed and configured

## Updating Default Values

### Backend Script Defaults

To change the default values for the backend deployment script, edit the following variables at the top of `scripts/deploy-backend.sh`:

```bash
# Default values (lines 10-16)
PROJECT_ID="brand-aligner-2"
REGION="europe-west1"
ENVIRONMENT="production"
SERVICE_NAME="brand-aligner-backend"
BUILD_SERVICE_ACCOUNT="projects/${PROJECT_ID}/serviceAccounts/brand-aligner-build-sa@${PROJECT_ID}.iam.gserviceaccount.com"
SERVICE_ACCOUNT="brand-aligner-sa@${PROJECT_ID}.iam.gserviceaccount.com"
```

To modify environment-specific configurations (memory, CPU, scaling), edit the case statement starting at line 96:

```bash
case $ENVIRONMENT in
    development)
        MEMORY="1Gi"
        CPU="1"
        MIN_INSTANCES="0"
        MAX_INSTANCES="2"
        ;;
    # ... other environments
```

### Frontend Script Defaults

To change the default values for frontend deployment, edit `frontend/apphosting.yaml`:

## Prerequisites

### For Backend Deployment:
- Google Cloud SDK (`gcloud`) installed and authenticated
- Appropriate IAM permissions in the GCP project
- `cloudbuild.yaml` file in the project root
- Build service account configured in the project

### For Frontend Deployment:
- Node.js and npm installed
- Firebase CLI installed (`npm install -g firebase-tools`)
- Firebase project configured
- Frontend dependencies installed (`cd frontend && npm install`)

## Troubleshooting

### Backend Deployment Issues:
- If authentication fails, run: `gcloud auth login`
- If project mismatch occurs, the script will automatically set the correct project
- Check Cloud Build logs at: `https://console.cloud.google.com/cloud-build/builds?project={PROJECT_ID}`
- Ensure the build service account exists and has necessary permissions

### Frontend Deployment Issues:
- Ensure you're authenticated with Firebase: `firebase login`
- Check that the backend URL is accessible
- Verify npm dependencies are installed
- Check Firebase deployment logs for detailed error messages

## Post-Deployment Verification

### Backend:
After successful deployment, test the backend health endpoint:
```bash
curl {SERVICE_URL}/api/v1/health
```

### Frontend:
After deployment, Firebase will provide the hosting URL where the application is accessible.