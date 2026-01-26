# Brand Canvas Terraform Infrastructure

This directory contains Terraform configuration to deploy the Brand Canvas infrastructure on Google Cloud Platform.

## Prerequisites

1. **Terraform** >= 1.0 - [Install Guide](https://developer.hashicorp.com/terraform/install)
2. **Google Cloud SDK** - [Install Guide](https://cloud.google.com/sdk/docs/install)
3. **GCP Project** with billing enabled
4. **Appropriate IAM permissions** (Project Owner or Editor role)

## Quick Start

### 1. Authentication

```bash
# Login to GCP
gcloud auth login

# Set application default credentials
gcloud auth application-default login

# Set your project
export PROJECT_ID="your-project-id"
gcloud config set project $PROJECT_ID
```

### 2. Configure Terraform Variables

```bash
# Copy the example variables file
cp terraform.tfvars.example terraform.tfvars

# Edit terraform.tfvars with your values
# At minimum, set your project_id
```

### 3. Initialize Terraform

```bash
terraform init
```

### 4. Review the Plan

```bash
terraform plan
```

### 5. Apply the Configuration

```bash
terraform apply

# Review the planned changes and type 'yes' to confirm
```

### 6. Save Outputs

After successful deployment, save the outputs:

```bash
# Save outputs to a file
terraform output -json > outputs.json

# Get specific outputs
terraform output backend_url
terraform output bucket_name
```

## What Gets Created

This Terraform configuration creates:

### Core Infrastructure
- **Cloud Run Service** - Backend API service
- **Firestore Database** - NoSQL database for application data
- **Cloud Storage Bucket** - For storing media assets
- **Service Accounts** - For runtime and build operations

### IAM Configuration
- **Runtime Service Account** with roles:
  - Storage Admin
  - AI Platform User
  - Datastore User
  - Logging Writer
  - Monitoring Metric Writer
  - Service Account Token Creator

- **Build Service Account** with roles:
  - Cloud Build Builder
  - Cloud Run Admin
  - Service Account User
  - Storage Admin

### Google APIs Enabled
- Cloud Build API
- Cloud Run API
- Firestore API
- Cloud Storage API
- Vertex AI API
- Secret Manager API
- IAM API
- Cloud Resource Manager API
- Service Usage API
- Cloud Logging API
- Cloud Monitoring API

## Configuration Files

### `variables.tf`
Defines all input variables with defaults.

### `main.tf`
Main infrastructure resources:
- API enablement
- Cloud Storage bucket
- Firestore database
- Service accounts
- Cloud Run service (Backend)

### `iam.tf`
IAM roles and permissions for service accounts.

### `iap.tf.disabled`
Template for IAP configuration (if using Load Balancer). Note that Cloud Run now supports direct IAP integration via the `--iap` flag.

### `terraform.tfvars.example`
Example variables file - copy to `terraform.tfvars` and customize.

## Variables

Key variables to configure:

| Variable | Description | Default |
|----------|-------------|---------|
| `project_id` | GCP Project ID | (required) |
| `region` | GCP Region | `us-central1` |
| `environment` | Environment name | `production` |
| `app_name` | Application name prefix | `brand-canvas` |
| `backend_service_name` | Cloud Run service name | `brand-canvas-backend` |
| `storage_bucket_name` | GCS bucket name | Auto-generated |
| `allowed_origins` | CORS allowed origins | localhost URLs |

See `terraform.tfvars.example` for all available variables.

## Outputs

After deployment, Terraform provides these outputs:

| Output | Description |
|--------|-------------|
| `project_id` | GCP Project ID |
| `backend_url` | Cloud Run backend service URL |
| `bucket_name` | GCS bucket name |
| `runtime_service_account_email` | Runtime SA email |
| `build_service_account_email` | Build SA email |
| `database_name` | Database name (either Firestore or Cloud SQL for PostgreSQL) |

## Post-Deployment Steps

After Terraform deployment:

### 1. Deploy the Application

```bash
# Submit to Cloud Build
gcloud builds submit --config=cloudbuild.yaml
```

### 2. Configure IAP

Ensure you have configured the OAuth consent screen in the GCP Console and granted access to users via the IAP admin page.

### 3. Apply CORS Configuration

```bash
gsutil cors set gcs-cors.json gs://$(terraform output -raw bucket_name)
```

## Managing State

### Local State (Default)
State is stored locally in `terraform.tfstate`. Keep this file safe and backed up.

### Remote State (Recommended for Teams)

Create a GCS bucket for state:

```bash
gsutil mb gs://${PROJECT_ID}-terraform-state
```

Configure backend in `main.tf`:

```hcl
terraform {
  backend "gcs" {
    bucket = "your-project-id-terraform-state"
    prefix = "brand-canvas"
  }
}
```

Then reinitialize:

```bash
terraform init -migrate-state
```

## Destroying Infrastructure

To tear down all resources:

```bash
terraform destroy

# Review the resources to be destroyed and type 'yes' to confirm
```

**Warning**: This will delete all resources including data in Firestore and Storage!

## Security Considerations

1. **Service Account Keys**: This configuration uses workload identity and doesn't create service account keys.
2. **IAP Protection**: The frontend is protected by IAP, which manages user identity and authentication.
3. **Backend Access**: The backend only allows authenticated requests from the frontend service account.

## Cost Optimization

To minimize costs:

1. Set `backend_min_instances = 0` for development environments.
2. Use lifecycle rules to delete old temporary files.
3. Set up budget alerts in GCP Console.
