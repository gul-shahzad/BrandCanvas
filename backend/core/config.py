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

from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def get_env_file_path() -> str:
  """Check for .env file in backend/ first, then fallback to current directory."""
  backend_env = Path("backend/.env")
  current_env = Path(".env")

  if backend_env.exists():
    return str(backend_env)
  elif current_env.exists():
    return str(current_env)
  return "backend/.env"  # Default to backend/.env if neither exists


class Settings(BaseSettings):
  model_config = SettingsConfigDict(
    env_file=get_env_file_path(),
    env_ignore_empty=True,
    extra="ignore",
  )

  VERSION: str = "0.1.0"  # App Version

  PROJECT_ID: str = Field(default="brand-canvas", validation_alias="PROJECT_ID")
  LOCATION: str = Field(default="europe-west1", validation_alias="LOCATION")
  EVALUATION_MODEL: str = Field(default="gemini-2.5-flash", validation_alias="EVALUATION_MODEL")

  DEBUG: bool = Field(default=False, validation_alias="DEBUG")

  ALLOWED_ORIGINS: list[str] = Field(
    default=["*"],  # Avoid using this default in production
    validation_alias="ALLOWED_ORIGINS",
  )

  LOG_LEVEL: str = Field(default="INFO", validation_alias="LOG_LEVEL")

  HOST: str = Field(default="0.0.0.0", validation_alias="HOST")
  PORT: int = Field(default=8000, validation_alias="PORT")

  DATABASE_TYPE: str = Field(default="firestore", validation_alias="DATABASE_TYPE")  # 'firestore' or 'postgres'

  GCS_BUCKET_NAME: str = Field(
    default="",  # Will be set by validator if not provided
    validation_alias="GCS_BUCKET_NAME",
  )

  GCS_SIGNER_SERVICE_ACCOUNT_EMAIL: str = Field(
    default="",  # Will be set by validator if not provided
    validation_alias="GCS_SIGNER_SERVICE_ACCOUNT_EMAIL",
  )

  # Database Configuration
  DB_INSTANCE_CONNECTION_NAME: str = Field(
    default="",
    validation_alias="DB_INSTANCE_CONNECTION_NAME",
    description="Cloud SQL Instance Connection Name (project:region:instance)",
  )
  DB_USER: str = Field(default="", validation_alias="DB_USER")
  DB_NAME: str = Field(default="brandcanvas", validation_alias="DB_NAME")
  DB_IAM_AUTH: bool = Field(default=True, validation_alias="DB_IAM_AUTH")

  @model_validator(mode="after")
  def set_defaults_from_project_id(self):
    """Set GCS bucket and service account defaults based on PROJECT_ID if not provided."""
    if not self.GCS_BUCKET_NAME:
      self.GCS_BUCKET_NAME = f"{self.PROJECT_ID}-brand-canvas-assets"
    if not self.GCS_SIGNER_SERVICE_ACCOUNT_EMAIL:
      self.GCS_SIGNER_SERVICE_ACCOUNT_EMAIL = f"brand-canvas-sa@{self.PROJECT_ID}.iam.gserviceaccount.com"
    if not self.DB_INSTANCE_CONNECTION_NAME and self.PROJECT_ID:
      # Default assumption, can be overridden by env var
      self.DB_INSTANCE_CONNECTION_NAME = f"{self.PROJECT_ID}:{self.LOCATION}:brand-canvas-db"
    if not self.DB_USER and self.PROJECT_ID:
      self.DB_USER = f"brand-canvas-sa@{self.PROJECT_ID}.iam"
    return self

  # Service-to-service authentication configuration
  # Backend service URL for OIDC token audience verification
  BACKEND_SERVICE_URL: str | None = Field(
    default=None,
    validation_alias="BACKEND_SERVICE_URL",
    description="Backend Cloud Run service URL (e.g., https://backend-service-xxx.region.run.app)",
  )

  # Frontend service account email for service-to-service auth
  FRONTEND_SERVICE_ACCOUNT: str | None = Field(
    default=None,
    validation_alias="FRONTEND_SERVICE_ACCOUNT",
    description="Frontend service account email allowed to call backend",
  )

  AUTH_DISABLED: bool = Field(
    default=False,
    validation_alias="AUTH_DISABLED",
    description="Disable authentication for local development",
  )

  @property
  def MODEL(self) -> str:
    """Alias for EVALUATION_MODEL for backward compatibility."""
    return self.EVALUATION_MODEL


settings = Settings()
