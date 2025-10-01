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

  VERSION: str = "0.1.0"  # App Version

  PROJECT_ID: str = Field(default="brand-aligner-2", validation_alias="PROJECT_ID")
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

  GCS_BUCKET_NAME: str = Field(
    default=f"{PROJECT_ID}-assets",
    validation_alias="GCS_BUCKET_NAME",
  )

  GCS_SIGNER_SERVICE_ACCOUNT_EMAIL: str = Field(
    default=f"brand-canvas-sa@{PROJECT_ID}.iam.gserviceaccount.com",
    validation_alias="GCS_SIGNER_SERVICE_ACCOUNT_EMAIL",
  )


settings = Settings()
