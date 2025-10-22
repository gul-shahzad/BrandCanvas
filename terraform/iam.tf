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

# iam.tf - IAM roles and permissions for Brand Canvas

# Runtime Service Account IAM Roles
# Storage Object Admin for GCS operations
resource "google_project_iam_member" "runtime_storage_object_admin" {
  project = var.project_id
  role    = "roles/storage.objectAdmin"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# Vertex AI User
resource "google_project_iam_member" "runtime_vertex_ai_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# BigQuery User
resource "google_project_iam_member" "runtime_bigquery_user" {
  project = var.project_id
  role    = "roles/bigquery.user"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# Datastore User for Firestore operations
resource "google_project_iam_member" "runtime_datastore_user" {
  project = var.project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# Logs Writer for Cloud Logging
resource "google_project_iam_member" "runtime_logs_writer" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# Service Account Token Creator for signing URLs
resource "google_project_iam_member" "runtime_token_creator" {
  project = var.project_id
  role    = "roles/iam.serviceAccountTokenCreator"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# Pub/Sub Editor
resource "google_project_iam_member" "runtime_pubsub_editor" {
  project = var.project_id
  role    = "roles/pubsub.editor"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# Build Service Account IAM Roles
# Cloud Build Builder role
resource "google_project_iam_member" "build_cloudbuild_builder" {
  project = var.project_id
  role    = "roles/cloudbuild.builds.builder"
  member  = "serviceAccount:${data.google_service_account.build_sa.email}"

  depends_on = [data.google_service_account.build_sa]
}

# Cloud Run Admin for deployment
resource "google_project_iam_member" "build_run_admin" {
  project = var.project_id
  role    = "roles/run.admin"
  member  = "serviceAccount:${data.google_service_account.build_sa.email}"

  depends_on = [data.google_service_account.build_sa]
}

# Service Account User to act as runtime service account
resource "google_project_iam_member" "build_sa_user" {
  project = var.project_id
  role    = "roles/iam.serviceAccountUser"
  member  = "serviceAccount:${data.google_service_account.build_sa.email}"

  depends_on = [data.google_service_account.build_sa]
}

# Allow build service account to impersonate runtime service account
resource "google_service_account_iam_member" "build_impersonate_runtime" {
  service_account_id = google_service_account.runtime_sa.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${data.google_service_account.build_sa.email}"

  depends_on = [
    google_service_account.runtime_sa,
    data.google_service_account.build_sa
  ]
}

# Storage Object Admin for build artifacts
resource "google_project_iam_member" "build_storage_admin" {
  project = var.project_id
  role    = "roles/storage.admin"
  member  = "serviceAccount:${data.google_service_account.build_sa.email}"

  depends_on = [data.google_service_account.build_sa]
}

# Artifact Registry Writer for pushing container images
resource "google_project_iam_member" "build_artifact_registry_writer" {
  project = var.project_id
  role    = "roles/artifactregistry.createOnPushWriter"
  member  = "serviceAccount:${data.google_service_account.build_sa.email}"

  depends_on = [data.google_service_account.build_sa]
}

# Allow setting IAM policies
resource "google_project_iam_member" "build_project_iam_admin" {
  project = var.project_id
  role    = "roles/resourcemanager.projectIamAdmin"
  member  = "serviceAccount:${data.google_service_account.build_sa.email}"

  depends_on = [data.google_service_account.build_sa]
}

# Allow Cloud Build to use the build service account
resource "google_project_iam_member" "cloudbuild_sa_user" {
  project = var.project_id
  role    = "roles/iam.serviceAccountUser"
  member  = "serviceAccount:${data.google_project.project.number}@cloudbuild.gserviceaccount.com"

  depends_on = [time_sleep.wait_for_apis]
}

# Bucket-level IAM for more granular control
resource "google_storage_bucket_iam_member" "bucket_admin" {
  bucket = google_storage_bucket.assets_bucket.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [
    google_storage_bucket.assets_bucket,
    google_service_account.runtime_sa
  ]
}

# Allow public read access to the bucket (optional, for serving public assets)
# Uncomment if you want assets to be publicly readable
# resource "google_storage_bucket_iam_member" "bucket_public_read" {
#   bucket = google_storage_bucket.assets_bucket.name
#   role   = "roles/storage.objectViewer"
#   member = "allUsers"
#
#   depends_on = [google_storage_bucket.assets_bucket]
# }

# Service-to-Service Authentication
# Allow frontend service account to invoke backend Cloud Run service
# This enables the frontend to call the backend with service account OIDC tokens
resource "google_project_iam_member" "frontend_run_invoker" {
  project = var.project_id
  role    = "roles/run.invoker"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# Allow runtime SA to generate OIDC tokens (for frontend calling backend)
resource "google_service_account_iam_member" "runtime_token_creator_self" {
  service_account_id = google_service_account.runtime_sa.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}
