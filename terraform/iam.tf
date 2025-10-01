# iam.tf - IAM roles and permissions for Brand Canvas

# Runtime Service Account IAM Roles
# Storage Admin for GCS operations
resource "google_project_iam_member" "runtime_storage_admin" {
  project = var.project_id
  role    = "roles/storage.admin"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# AI Platform User for Vertex AI access
resource "google_project_iam_member" "runtime_aiplatform_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# Firestore User for database operations
resource "google_project_iam_member" "runtime_datastore_user" {
  project = var.project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# Logging Writer for Cloud Logging
resource "google_project_iam_member" "runtime_logging_writer" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.runtime_sa.email}"

  depends_on = [google_service_account.runtime_sa]
}

# Monitoring Metric Writer for Cloud Monitoring
resource "google_project_iam_member" "runtime_monitoring_writer" {
  project = var.project_id
  role    = "roles/monitoring.metricWriter"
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

# Build Service Account IAM Roles
# Cloud Build Builder role
resource "google_project_iam_member" "build_cloudbuild_builder" {
  project = var.project_id
  role    = "roles/cloudbuild.builds.builder"
  member  = "serviceAccount:${google_service_account.build_sa.email}"

  depends_on = [google_service_account.build_sa]
}

# Cloud Run Admin for deployment
resource "google_project_iam_member" "build_run_admin" {
  project = var.project_id
  role    = "roles/run.admin"
  member  = "serviceAccount:${google_service_account.build_sa.email}"

  depends_on = [google_service_account.build_sa]
}

# Service Account User to act as runtime service account
resource "google_project_iam_member" "build_sa_user" {
  project = var.project_id
  role    = "roles/iam.serviceAccountUser"
  member  = "serviceAccount:${google_service_account.build_sa.email}"

  depends_on = [google_service_account.build_sa]
}

# Allow build service account to impersonate runtime service account
resource "google_service_account_iam_member" "build_impersonate_runtime" {
  service_account_id = google_service_account.runtime_sa.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.build_sa.email}"

  depends_on = [
    google_service_account.runtime_sa,
    google_service_account.build_sa
  ]
}

# Storage Object Admin for build artifacts
resource "google_project_iam_member" "build_storage_admin" {
  project = var.project_id
  role    = "roles/storage.admin"
  member  = "serviceAccount:${google_service_account.build_sa.email}"

  depends_on = [google_service_account.build_sa]
}

# Allow Cloud Build to use the build service account
resource "google_project_iam_member" "cloudbuild_sa_user" {
  project = var.project_id
  role    = "roles/iam.serviceAccountUser"
  member  = "serviceAccount:${data.google_project.project.number}@cloudbuild.gserviceaccount.com"

  depends_on = [time_sleep.wait_for_apis]
}

# Data source to get project information
data "google_project" "project" {
  project_id = var.project_id
}

# Custom IAM role for minimal permissions (optional, more secure)
resource "google_project_iam_custom_role" "brand_canvas_runtime" {
  role_id     = "brandCanvasRuntime"
  title       = "Brand Canvas Runtime Role"
  description = "Custom role for Brand Canvas runtime with minimal required permissions"

  permissions = [
    # Storage permissions
    "storage.buckets.get",
    "storage.buckets.list",
    "storage.objects.create",
    "storage.objects.delete",
    "storage.objects.get",
    "storage.objects.list",
    "storage.objects.update",

    # Firestore permissions
    "datastore.databases.get",
    "datastore.entities.create",
    "datastore.entities.delete",
    "datastore.entities.get",
    "datastore.entities.list",
    "datastore.entities.update",
    "datastore.indexes.get",
    "datastore.indexes.list",

    # AI Platform permissions
    "aiplatform.endpoints.predict",
    "aiplatform.models.predict",

    # Logging permissions
    "logging.logEntries.create",

    # Monitoring permissions
    "monitoring.timeSeries.create",

    # Service account permissions for signing
    "iam.serviceAccounts.signBlob",
  ]

  depends_on = [time_sleep.wait_for_apis]
}

# Optional: Use custom role instead of predefined roles
# Uncomment these and comment out the predefined role assignments above
# to use the custom role with minimal permissions

# resource "google_project_iam_member" "runtime_custom_role" {
#   project = var.project_id
#   role    = google_project_iam_custom_role.brand_canvas_runtime.id
#   member  = "serviceAccount:${google_service_account.runtime_sa.email}"
#
#   depends_on = [
#     google_service_account.runtime_sa,
#     google_project_iam_custom_role.brand_canvas_runtime
#   ]
# }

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