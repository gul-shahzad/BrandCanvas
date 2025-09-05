from pathlib import Path

from pydantic import Field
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

  PROJECT_ID: str = "brand-aligner-2"
  LOCATION: str = "europe-west1"
  MODEL: str = "gemini-2.5-flash"
  VERSION: str = "0.1.0"
  API_V1_STR: str = "/api/v1"

  DEBUG: bool = Field(default=False, validation_alias="DEBUG")

  ALLOWED_ORIGINS: list[str] = Field(
    default=[
      "http://localhost:3000",
      "http://localhost:8000",
      "http://localhost:9002",
      "http://localhost:9003",
      "https://brand-aligner-2.firebaseapp.com",
      "https://brand-aligner-2--brand-aligner-2.europe-west4.hosted.app",
    ],
    validation_alias="ALLOWED_ORIGINS",
  )

  LOG_LEVEL: str = Field(default="INFO", validation_alias="LOG_LEVEL")

  HOST: str = Field(default="0.0.0.0", validation_alias="HOST")
  PORT: int = Field(default=8000, validation_alias="PORT")

  GCS_BUCKET_NAME: str = Field(
    default="emea-north-fsa-brand-aligner-assets", validation_alias="GCS_BUCKET_NAME"
  )

  GCS_SIGNER_SERVICE_ACCOUNT_EMAIL: str = Field(
    default=f"brand-aligner-sa@{PROJECT_ID}.iam.gserviceaccount.com",
    validation_alias="GCS_SIGNER_SERVICE_ACCOUNT_EMAIL",
  )


settings = Settings()
