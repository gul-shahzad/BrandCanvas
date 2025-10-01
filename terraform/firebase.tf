# firebase.tf - Firebase and App Hosting configuration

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

# Grant App Hosting compute runner role
resource "google_project_iam_member" "app_hosting_compute_runner" {
  provider = google-beta
  project  = var.project_id
  role     = "roles/firebaseapphosting.computeRunner"
  member   = google_service_account.app_hosting_compute.member

  depends_on = [google_service_account.app_hosting_compute]
}

# Firebase App Hosting Backend
# Note: The backend resource is not yet available in Terraform
# It will be created automatically on first deploy via cloudbuild.yaml
# using: firebase apphosting:backends:create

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
  project    = var.project_id
  web_app_id = google_firebase_web_app.brand_canvas_web.app_id

  depends_on = [google_firebase_web_app.brand_canvas_web]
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
  value       = "https://${var.project_id}--${var.project_id}.${var.region}.hosted.app"
}