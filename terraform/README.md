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
terraform output firebase_config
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

### Firebase Resources
- **Firebase Project** - Enables Firebase services
- **Firebase Web App** - For frontend hosting
- **Firebase Storage Bucket** - Links to GCS bucket

### Google APIs Enabled
- Cloud Build API
- Cloud Run API
- Firestore API
- Cloud Storage API
- Vertex AI API
- Secret Manager API
- IAM API
- Firebase API
- Firebase App Hosting API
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
- Cloud Run service

### `iam.tf`
IAM roles and permissions for service accounts.

### `firebase.tf`
Firebase-specific resources and configuration.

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
| `firestore_database` | Firestore database name |
| `firebase_config` | Firebase web app configuration |
| `firebase_hosting_url` | Firebase hosting URL |

## Post-Deployment Steps

After Terraform deployment:

### 1. Deploy the Backend Application

```bash
# Build and deploy using Cloud Build
cd ..
./scripts/deploy-backend.sh -p $PROJECT_ID -r <region>
```

### 2. Update Frontend Configuration

Update `frontend/src/lib/firebase.ts` with the Firebase config from Terraform output:

```bash
terraform output -json firebase_config
```

Update `frontend/apphosting.yaml` with the backend URL:

```bash
terraform output backend_url
```

### 3. Deploy the Frontend

```bash
cd frontend
firebase init  # If not already initialized
firebase deploy --only apphosting
```

### 4. Apply CORS Configuration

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

## Troubleshooting

### API Not Enabled Error
If you get errors about APIs not being enabled:

```bash
# Manually enable the API
gcloud services enable <api-name>

# Then re-run terraform
terraform apply
```

### Permission Denied Errors
Ensure you have the necessary IAM roles:

```bash
# Check your roles
gcloud projects get-iam-policy $PROJECT_ID \
  --flatten="bindings[].members" \
  --filter="bindings.members:user:$(gcloud config get-value account)"
```

### State Lock Issues
If Terraform state is locked:

```bash
# Force unlock (use with caution)
terraform force-unlock <lock-id>
```

### Cloud Run Service Not Starting
Check the logs:

```bash
gcloud logging read "resource.type=cloud_run_revision" --limit 50
```

## Security Considerations

1. **Service Account Keys**: This configuration uses workload identity and doesn't create service account keys
2. **Public Access**: Cloud Run service allows unauthenticated access by default. Remove this for private APIs
3. **Bucket Access**: Configure bucket IAM based on your security requirements
4. **Secrets**: Use Secret Manager for sensitive configuration instead of environment variables

## Cost Optimization

To minimize costs:

1. Set `backend_min_instances = 0` for development environments
2. Use `storage_class = "NEARLINE"` for infrequently accessed data
3. Configure lifecycle rules to delete old temporary files
4. Set up budget alerts in GCP Console

## Contributing

When modifying the Terraform configuration:

1. Run `terraform fmt` to format the code
2. Run `terraform validate` to check syntax
3. Test in a development environment first
4. Document any new variables in `terraform.tfvars.example`
5. Update this README with significant changes

## Support

For issues:
1. Check the Terraform plan output carefully
2. Review GCP Console for service status
3. Check Cloud Logging for detailed error messages
4. Refer to the main [SELF_HOSTING.md](../SELF_HOSTING.md) guide