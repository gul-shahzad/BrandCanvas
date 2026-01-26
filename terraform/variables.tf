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

# variables.tf - Terraform variables for Brand Canvas deployment

variable "project_id" {
  description = "GCP Project ID"
  type        = string
}

variable "region" {
  description = "GCP Region for resources"
  type        = string
  default     = "us-central1"
}

variable "environment" {
  description = "Environment name (development, staging, production)"
  type        = string
  default     = "production"
}

variable "app_name" {
  description = "Application name prefix for resources"
  type        = string
  default     = "brand-canvas"
}

variable "database_type" {
  description = "The type of database to use (firestore or postgres)"
  type        = string
  default     = "firestore"
}

# Cloud Run Configuration
variable "backend_service_name" {
  description = "Name of the Cloud Run backend service"
  type        = string
  default     = "brand-canvas-backend"
}

variable "frontend_service_name" {
  description = "Name of the Cloud Run frontend service"
  type        = string
  default     = "brand-canvas-frontend"
}

variable "backend_memory" {
  description = "Memory allocation for Cloud Run backend"
  type        = string
  default     = "2Gi"
}

variable "backend_cpu" {
  description = "CPU allocation for Cloud Run backend"
  type        = string
  default     = "2"
}

variable "backend_min_instances" {
  description = "Minimum number of Cloud Run instances"
  type        = number
  default     = 1
}

variable "backend_max_instances" {
  description = "Maximum number of Cloud Run instances"
  type        = number
  default     = 10
}

variable "backend_timeout" {
  description = "Request timeout in seconds"
  type        = number
  default     = 600
}

variable "backend_concurrency" {
  description = "Maximum concurrent requests per instance"
  type        = number
  default     = 100
}

# Storage Configuration
variable "storage_bucket_name" {
  description = "Name of the GCS bucket for assets"
  type        = string
  default     = ""
}

variable "storage_location" {
  description = "Location for GCS bucket"
  type        = string
  default     = "US"
}

variable "storage_class" {
  description = "Storage class for GCS bucket"
  type        = string
  default     = "STANDARD"
}

# Firestore/Database Configuration
variable "firestore_location" {
  description = "Location for Firestore database"
  type        = string
  default     = "nam5"
}

# Cloud SQL Configuration
variable "db_tier" {
  description = "The machine type to use"
  type        = string
  default     = "db-custom-2-7680"
}

variable "db_name" {
  description = "Name of the database"
  type        = string
  default     = "brandcanvas"
}

variable "db_user" {
  description = "The database user (IAM Service Account)"
  type        = string
}

# Terraform State Configuration
variable "terraform_state_bucket" {
  description = "GCS bucket name for Terraform state (managed outside Terraform)"
  type        = string
}

# IAP Configuration
# Note: IAP is enabled directly on Cloud Run frontend service via cloudbuild.yaml
# No OAuth configuration needed in Terraform - handled automatically by Cloud Run IAP

# Allowed Origins for CORS
variable "allowed_origins" {
  description = "List of allowed origins for CORS"
  type        = list(string)
  default = [
    "http://localhost:3000",
    "http://localhost:8000"
  ]
}

# Service Account Names
variable "runtime_service_account_name" {
  description = "Name for the runtime service account"
  type        = string
  default     = "brand-canvas-sa"
}

variable "build_service_account_name" {
  description = "Name for the Cloud Build service account"
  type        = string
  default     = "brand-canvas-build-sa"
}

# AI Model Configuration
variable "ai_model" {
  description = "Gemini model version to use"
  type        = string
  default     = "gemini-2.5-flash"
}

# Labels
variable "labels" {
  description = "Labels to apply to all resources"
  type        = map(string)
  default = {
    app        = "brand-canvas"
    managed-by = "terraform"
  }
}

# Enable APIs flags
variable "enable_apis" {
  description = "Whether to enable required Google APIs"
  type        = bool
  default     = true
}

