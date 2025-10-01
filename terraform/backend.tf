# backend.tf - Terraform backend configuration for Brand Canvas
# This file configures remote state storage in Google Cloud Storage

terraform {
  backend "gcs" {
    bucket = "vdantas-brand-canvas-terraform-state"
    prefix = "terraform/state"
  }
}
