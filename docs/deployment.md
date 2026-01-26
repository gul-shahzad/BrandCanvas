# Brand Canvas - Deployment Guide

This document describes how to deploy the Brand Canvas application to Google Cloud Platform.

## Deployment Architecture

The application is deployed using Google Cloud Build and runs on Google Cloud Run:

- **Backend**: FastAPI service running on Cloud Run.
- **Frontend**: Next.js service running on Cloud Run, protected by Identity-Aware Proxy (IAP).
- **Infrastructure**: Managed via Terraform.

## Automated Deployment

The recommended way to deploy is using the `bootstrap.sh` script, which handles the entire setup process.

### 1. Prerequisites
- Google Cloud SDK (`gcloud`) installed and authenticated
- Terraform installed
- Project ID with billing enabled

### 2. Run Bootstrap
```bash
./bootstrap.sh
```
The bootstrap script will:
- Enable necessary APIs
- Create service accounts and grant roles
- Initialize and apply Terraform
- Generate `cloudbuild.yaml` from the template
- Submit the build to Cloud Build

## Manual Deployment

If you need to trigger a redeployment after making changes:

### 1. Update Infrastructure (if needed)
```bash
cd terraform
terraform apply
```

### 2. Submit Build to Cloud Build
```bash
gcloud builds submit --config=cloudbuild.yaml
```

This will:
1. Build the Backend Docker image and push it to Google Container Registry.
2. Deploy the Backend to Cloud Run with authentication required.
3. Build the Frontend Docker image with the Backend URL injected as a build argument.
4. Deploy the Frontend to Cloud Run with IAP enabled.

## Configuration

### Environment Variables

Environment variables are managed during the Cloud Run deployment in `cloudbuild.yaml`.

Key Backend variables:
- `PROJECT_ID`: GCP Project ID
- `ENVIRONMENT`: e.g., "production"
- `ALLOWED_ORIGINS`: CORS settings
- `BACKEND_SERVICE_URL`: The URL of the backend service
- `FRONTEND_SERVICE_ACCOUNT`: The service account used by the frontend

Key Frontend variables:
- `NEXT_PUBLIC_API_URL`: The URL of the backend API

## Identity-Aware Proxy (IAP) Setup

The frontend is deployed with the `--iap` flag on Cloud Run. After deployment, you must:

1. **Configure OAuth Consent Screen**: If not already done, configure it in the GCP Console.
2. **Add Users**: Grant the `IAP-secured Web App User` role to individuals or groups in the IAP admin page.

## Troubleshooting

### Build Failures
Check the Cloud Build logs in the GCP Console for detailed error messages during the container build or deployment steps.

### Authentication Issues
- Ensure the Backend service has `no-allow-unauthenticated` set (handled by Cloud Build).
- Verify the Frontend service account has permission to invoke the Backend service.
- Check that IAP is active and the user has been granted access.

### CORS Errors
If the frontend cannot communicate with the backend proxy, verify the `ALLOWED_ORIGINS` in the backend configuration.