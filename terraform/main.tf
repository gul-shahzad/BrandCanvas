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

# main.tf - Main Terraform configuration for Brand Canvas

terraform {
  required_version = ">= 1.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 6.0"
    }
  }
}

# Configure the Google Provider with user project override for quota checks
provider "google" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}

# Configure the Google Beta Provider with user project override for quota checks
provider "google-beta" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}

# Provider without user project override for initial project setup and API enablement
provider "google-beta" {
  alias                 = "no_user_project_override"
  project               = var.project_id
  region                = var.region
  user_project_override = false
}

# Local variables
locals {
  bucket_name = var.storage_bucket_name != "" ? var.storage_bucket_name : "${var.project_id}-${var.app_name}-assets"

  # Normalize storage location to valid GCS multi-region or region
  # Valid multi-regions: US, EU, ASIA
  # If storage_location is already valid, use it; otherwise map to multi-region
  storage_location = (
    startswith(lower(var.storage_location), "us") ? "us-central1" :
    startswith(lower(var.storage_location), "europe") ? "europe-west3" :
    startswith(lower(var.storage_location), "asia") ? "	asia-south1" :
    var.storage_location  # Use as-is if it's a valid region
  )

  labels = merge(
    var.labels,
    {
      environment = var.environment
      project     = var.project_id
    }
  )
}

# Enable required Google APIs
resource "google_project_service" "required_apis" {
  for_each = var.enable_apis ? toset([
    "cloudbuild.googleapis.com",
    "compute.googleapis.com",
    "run.googleapis.com",
    "firestore.googleapis.com",
    "storage.googleapis.com",
    "aiplatform.googleapis.com",
    "secretmanager.googleapis.com",
    "iam.googleapis.com",
    "firebase.googleapis.com",
    "firebasestorage.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "serviceusage.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
    "pubsub.googleapis.com",
    "identitytoolkit.googleapis.com",
    "iap.googleapis.com"
  ]) : []

  provider = google-beta.no_user_project_override
  project  = var.project_id
  service  = each.value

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
  location      = local.storage_location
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
      age            = 90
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
  name        = "brandcanvas-db"
  location_id = var.firestore_location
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

# Reference existing build service account (created by bootstrap script)
data "google_service_account" "build_sa" {
  account_id = var.build_service_account_name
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

output "frontend_url" {
  description = "URL of the deployed frontend service (deterministic)"
  value       = "https://${var.app_name}-frontend-${data.google_project.project.number}.${var.region}.run.app"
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
  value       = data.google_service_account.build_sa.email
}

output "firestore_database" {
  description = "Firestore database name"
  value       = google_firestore_database.database.name
}
