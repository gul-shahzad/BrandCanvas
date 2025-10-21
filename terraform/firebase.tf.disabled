# firebase.tf - Firebase Authentication configuration

# Local variables for Firebase configuration
locals {
  firebase_config_bucket = var.firebase_config_bucket_name != "" ? var.firebase_config_bucket_name : "${var.project_id}-firebase-config"
}

# Enable Firebase on the project
resource "google_firebase_project" "default" {
  provider = google-beta
  project  = var.project_id

  depends_on = [
    google_project_service.required_apis,
    time_sleep.wait_for_apis
  ]
}

# Create Firebase Web App
resource "google_firebase_web_app" "brand_canvas_web" {
  provider     = google-beta
  project      = var.project_id
  display_name = "${var.app_name}-web"

  depends_on = [google_firebase_project.default]
}

# OAuth Brand and Client are created by bootstrap.sh using gcloud CLI
# This avoids the "only one brand per project" limitation in Terraform

# Initialize Google Identity Platform configuration
resource "google_identity_platform_config" "default" {
  provider = google-beta
  project  = var.project_id

  # Enable sign-in with email
  sign_in {
    allow_duplicate_emails = false

    email {
      enabled = true
    }
  }

  # Authorized domains for Firebase Authentication
  authorized_domains = [
    "localhost",
    "${var.project_id}.firebaseapp.com",
    "${var.project_id}.web.app",
    "${var.app_name}-frontend-${data.google_project.project.number}.${var.region}.run.app"
  ]

  depends_on = [
    google_firebase_project.default,
    time_sleep.wait_for_apis
  ]
}

# Configure Google Sign-In as Identity Provider
# Note: Requires OAuth credentials to be set via variables
resource "google_identity_platform_default_supported_idp_config" "google_sign_in" {
  count = var.google_oauth_client_id != "" && var.google_oauth_client_secret != "" ? 1 : 0

  provider      = google-beta
  project       = var.project_id
  enabled       = true
  idp_id        = "google.com"
  client_id     = var.google_oauth_client_id
  client_secret = var.google_oauth_client_secret

  depends_on = [
    google_identity_platform_config.default,
    time_sleep.wait_for_apis
  ]
}

# Firebase App Hosting resources removed - frontend now deployed to Cloud Run

# Create a Firebase Storage bucket (optional, if using Firebase Storage)
resource "google_firebase_storage_bucket" "default" {
  provider  = google-beta
  project   = var.project_id
  bucket_id = google_storage_bucket.assets_bucket.id

  depends_on = [
    google_firebase_project.default,
    google_storage_bucket.assets_bucket
  ]
}

# Output Firebase configuration
data "google_firebase_web_app_config" "brand_canvas_config" {
  provider   = google-beta
  web_app_id = google_firebase_web_app.brand_canvas_web.app_id

  depends_on = [google_firebase_web_app.brand_canvas_web]
}

# Create a storage bucket to export Firebase config
resource "google_storage_bucket" "firebase_config" {
  provider      = google-beta
  name          = local.firebase_config_bucket
  location      = local.storage_location
  storage_class = "STANDARD"

  uniform_bucket_level_access = true

  labels = merge(
    var.labels,
    {
      purpose = "firebase-config"
    }
  )

  depends_on = [time_sleep.wait_for_apis]
}

# Export Firebase config as JSON to the bucket
resource "google_storage_bucket_object" "firebase_config_json" {
  provider = google-beta
  bucket   = google_storage_bucket.firebase_config.name
  name     = "firebase-config.json"

  content = jsonencode({
    apiKey            = data.google_firebase_web_app_config.brand_canvas_config.api_key
    authDomain        = data.google_firebase_web_app_config.brand_canvas_config.auth_domain
    projectId         = var.project_id
    storageBucket     = lookup(data.google_firebase_web_app_config.brand_canvas_config, "storage_bucket", "")
    messagingSenderId = lookup(data.google_firebase_web_app_config.brand_canvas_config, "messaging_sender_id", "")
    appId             = google_firebase_web_app.brand_canvas_web.app_id
    measurementId     = lookup(data.google_firebase_web_app_config.brand_canvas_config, "measurement_id", "")
  })

  depends_on = [
    google_storage_bucket.firebase_config,
    data.google_firebase_web_app_config.brand_canvas_config
  ]
}

# Outputs for Firebase configuration
output "firebase_config" {
  description = "Firebase configuration for the web app"
  value = {
    apiKey            = data.google_firebase_web_app_config.brand_canvas_config.api_key
    authDomain        = data.google_firebase_web_app_config.brand_canvas_config.auth_domain
    projectId         = var.project_id
    storageBucket     = data.google_firebase_web_app_config.brand_canvas_config.storage_bucket
    messagingSenderId = data.google_firebase_web_app_config.brand_canvas_config.messaging_sender_id
    appId             = google_firebase_web_app.brand_canvas_web.app_id
    measurementId     = data.google_firebase_web_app_config.brand_canvas_config.measurement_id
  }
  sensitive = true
}

output "firebase_config_bucket" {
  description = "GCS bucket containing Firebase config"
  value       = google_storage_bucket.firebase_config.name
}

output "firebase_config_url" {
  description = "Public URL to Firebase config JSON"
  value       = "gs://${google_storage_bucket.firebase_config.name}/firebase-config.json"
}