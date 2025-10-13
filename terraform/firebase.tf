# firebase.tf - Firebase and App Hosting configuration

# Local variables for Firebase configuration
locals {
  firebase_config_bucket = var.firebase_config_bucket_name != "" ? var.firebase_config_bucket_name : "${var.project_id}-firebase-config"

  # Map Cloud Run regions to nearest supported Firebase App Hosting regions
  # Supported regions: us-central1, us-east4, us-east5, asia-east1, asia-southeast1, europe-west4
  firebase_app_hosting_region = (
    contains(["us-central1", "us-east4", "us-east5", "asia-east1", "asia-southeast1", "europe-west4"], var.region)
    ? var.region
    : (
      # Map unsupported regions to nearest supported region
      startswith(var.region, "us-") ? "us-central1" :
      startswith(var.region, "europe-") ? "europe-west4" :
      startswith(var.region, "asia-") ? "asia-southeast1" :
      "us-central1"  # Default fallback
    )
  )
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
    google_firebase_project.default,
    time_sleep.wait_for_apis
  ]
}

# Firebase App Hosting Service Account
# This service account is required by Firebase App Hosting
resource "google_service_account" "app_hosting_compute" {
  provider     = google-beta
  project      = var.project_id
  account_id   = "firebase-app-hosting-compute"
  display_name = "Firebase App Hosting compute service account"

  # Do not throw if already exists
  create_ignore_already_exists = true

  depends_on = [time_sleep.wait_for_apis]
}

# Firebase App Hosting IAM Roles
# Grant App Hosting compute runner role
resource "google_project_iam_member" "app_hosting_compute_runner" {
  provider = google-beta
  project  = var.project_id
  role     = "roles/firebaseapphosting.computeRunner"
  member   = google_service_account.app_hosting_compute.member

  depends_on = [google_service_account.app_hosting_compute]
}

# Grant Developer Connect read token accessor for reading connected Github repos
resource "google_project_iam_member" "app_hosting_developerconnect" {
  provider = google-beta
  project  = var.project_id
  role     = "roles/developerconnect.readTokenAccessor"
  member   = google_service_account.app_hosting_compute.member

  depends_on = [google_service_account.app_hosting_compute]
}

# Grant Firebase Admin SDK service agent role
resource "google_project_iam_member" "app_hosting_firebase_adminsdk" {
  provider = google-beta
  project  = var.project_id
  role     = "roles/firebase.sdkAdminServiceAgent"
  member   = google_service_account.app_hosting_compute.member

  depends_on = [google_service_account.app_hosting_compute]
}

# Firebase App Hosting Backend
resource "google_firebase_app_hosting_backend" "default" {
  provider         = google-beta
  project          = var.project_id
  location         = local.firebase_app_hosting_region
  backend_id       = var.firebase_app_hosting_backend_id
  app_id           = google_firebase_web_app.brand_canvas_web.app_id
  display_name     = "${var.app_name} Backend"
  serving_locality = "GLOBAL_ACCESS"
  service_account  = google_service_account.app_hosting_compute.email
  environment      = var.environment

  labels = merge(
    var.labels,
    {
      environment = var.environment
    }
  )

  depends_on = [
    google_firebase_web_app.brand_canvas_web,
    google_service_account.app_hosting_compute,
    google_project_iam_member.app_hosting_compute_runner,
    google_project_iam_member.app_hosting_developerconnect,
    google_project_iam_member.app_hosting_firebase_adminsdk,
    time_sleep.wait_for_apis
  ]
}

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

output "firebase_hosting_url" {
  description = "Firebase Hosting URL"
  value       = "https://${var.project_id}.firebaseapp.com"
}

output "firebase_app_hosting_url" {
  description = "Firebase App Hosting URL"
  value       = "https://${var.project_id}--${var.firebase_app_hosting_backend_id}.${var.region}.hosted.app"
}

output "firebase_config_bucket" {
  description = "GCS bucket containing Firebase config"
  value       = google_storage_bucket.firebase_config.name
}

output "firebase_config_url" {
  description = "Public URL to Firebase config JSON"
  value       = "gs://${google_storage_bucket.firebase_config.name}/firebase-config.json"
}

output "firebase_app_hosting_backend_id" {
  description = "Firebase App Hosting Backend ID"
  value       = google_firebase_app_hosting_backend.default.backend_id
}