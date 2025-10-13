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

# Cloud Run Configuration
variable "backend_service_name" {
  description = "Name of the Cloud Run backend service"
  type        = string
  default     = "brand-canvas-backend"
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

# Firebase Configuration
variable "firebase_location" {
  description = "Location for Firebase/Firestore"
  type        = string
  default     = "us-central"
}

variable "firebase_app_hosting_backend_id" {
  description = "ID for the Firebase App Hosting backend"
  type        = string
  default     = "backend"
}

variable "firebase_config_bucket_name" {
  description = "Name of the GCS bucket for Firebase config export (defaults to project-id-firebase-config)"
  type        = string
  default     = ""
}

# Firebase Auth Configuration
# OAuth brand and client are created via bootstrap.sh using gcloud CLI
variable "google_oauth_client_id" {
  description = "Google OAuth Client ID for Firebase Auth (created by bootstrap.sh)"
  type        = string
  default     = ""
}

variable "google_oauth_client_secret" {
  description = "Google OAuth Client Secret for Firebase Auth (created by bootstrap.sh)"
  type        = string
  sensitive   = true
  default     = ""
}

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

