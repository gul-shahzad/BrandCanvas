# main.tf - Main Terraform configuration for Brand Canvas

terraform {
  required_version = ">= 1.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 5.0"
    }
  }
}

# Configure the Google Provider
provider "google" {
  project = var.project_id
  region  = var.region
}

provider "google-beta" {
  project = var.project_id
  region  = var.region
}

# Local variables
locals {
  bucket_name = var.storage_bucket_name != "" ? var.storage_bucket_name : "${var.project_id}-${var.app_name}-assets"

  labels = merge(
    var.labels,
    {
      environment = var.environment
      project     = var.project_id
    }
  )

  backend_image = var.backend_image != "" ? var.backend_image : "gcr.io/${var.project_id}/${var.backend_service_name}:latest"
}

# Enable required Google APIs
resource "google_project_service" "required_apis" {
  for_each = var.enable_apis ? toset([
    "cloudbuild.googleapis.com",
    "run.googleapis.com",
    "firestore.googleapis.com",
    "storage.googleapis.com",
    "aiplatform.googleapis.com",
    "secretmanager.googleapis.com",
    "iam.googleapis.com",
    "firebase.googleapis.com",
    "firebaseapphosting.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "serviceusage.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com"
  ]) : []

  project = var.project_id
  service = each.value

  disable_on_destroy = false
}

# Wait for APIs to be enabled
resource "time_sleep" "wait_for_apis" {
  depends_on = [google_project_service.required_apis]

  create_duration = "30s"
}

# Create GCS bucket for assets
resource "google_storage_bucket" "assets_bucket" {
  name          = local.bucket_name
  location      = var.storage_location
  storage_class = var.storage_class

  uniform_bucket_level_access = true

  cors {
    origin          = var.allowed_origins
    method          = ["GET", "HEAD", "PUT", "POST", "DELETE", "OPTIONS"]
    response_header = ["*"]
    max_age_seconds = 3600
  }

  lifecycle_rule {
    condition {
      age = 90
      matches_prefix = ["temp/"]
    }
    action {
      type = "Delete"
    }
  }

  versioning {
    enabled = true
  }

  labels = local.labels

  depends_on = [time_sleep.wait_for_apis]
}

# Create Firestore database
resource "google_firestore_database" "database" {
  project     = var.project_id
  name        = "(default)"
  location_id = var.firebase_location
  type        = "FIRESTORE_NATIVE"

  depends_on = [time_sleep.wait_for_apis]
}

# Create service accounts
resource "google_service_account" "runtime_sa" {
  account_id   = var.runtime_service_account_name
  display_name = "Brand Canvas Runtime Service Account"
  description  = "Service account for Brand Canvas Cloud Run runtime"

  depends_on = [time_sleep.wait_for_apis]
}

resource "google_service_account" "build_sa" {
  account_id   = var.build_service_account_name
  display_name = "Brand Canvas Build Service Account"
  description  = "Service account for Brand Canvas Cloud Build"

  depends_on = [time_sleep.wait_for_apis]
}

# Cloud Run Service
# Note: Cloud Run service is deployed via cloudbuild.yaml after the Docker image is built
# This avoids chicken-and-egg problem where Terraform would try to deploy a non-existent image

# Outputs
output "project_id" {
  description = "GCP Project ID"
  value       = var.project_id
}

output "backend_url" {
  description = "URL of the deployed backend service (deterministic)"
  value       = "https://${var.backend_service_name}-${data.google_project.project.number}.${var.region}.run.app"
}

# Get project number for constructing URLs
data "google_project" "project" {
  project_id = var.project_id
}

output "bucket_name" {
  description = "Name of the GCS bucket"
  value       = google_storage_bucket.assets_bucket.name
}

output "runtime_service_account_email" {
  description = "Email of the runtime service account"
  value       = google_service_account.runtime_sa.email
}

output "build_service_account_email" {
  description = "Email of the build service account"
  value       = google_service_account.build_sa.email
}

output "firestore_database" {
  description = "Firestore database name"
  value       = google_firestore_database.database.name
}