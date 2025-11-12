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

import hashlib
import io
import logging
import os
import subprocess
import tempfile
import uuid
from datetime import UTC, datetime, timedelta

from google.auth import default, impersonated_credentials
from google.auth.transport import requests
from google.cloud import firestore, storage
from PIL import Image
from pydantic import ValidationError

from backend.core.config import settings
from backend.core.models import AssetGroup, AssetVersion

logger = logging.getLogger(__name__)

# --- GCS Client ---
source_credentials, project_id = default(scopes=["https://www.googleapis.com/auth/cloud-platform"])

impersonated_creds = impersonated_credentials.Credentials(
  source_credentials=source_credentials,
  target_principal=settings.GCS_SIGNER_SERVICE_ACCOUNT_EMAIL,
  target_scopes=["https://www.googleapis.com/auth/cloud-platform"],
)


storage_client = storage.Client(project=settings.PROJECT_ID, credentials=impersonated_creds)
bucket = storage_client.bucket(settings.GCS_BUCKET_NAME)

# --- Firestore Client ---
firestore_db = firestore.AsyncClient(project=settings.PROJECT_ID, database="brandcanvas-db")
ASSET_GROUPS_COLLECTION = "asset_groups"

# --- URL Cache ---
_url_cache: dict[str, tuple[str, datetime]] = {}
_cache_ttl = timedelta(minutes=55)  # Refresh 5 minutes before 1-hour expiry


def get_signed_url(blob_path: str) -> str:
  """Generates a signed URL for a GCS blob with caching."""
  # Create cache key from blob path
  cache_key = hashlib.md5(blob_path.encode()).hexdigest()

  # Check cache
  if cache_key in _url_cache:
    url, timestamp = _url_cache[cache_key]
    if datetime.now(UTC) - timestamp < _cache_ttl:
      logger.debug(f"Using cached signed URL for {blob_path}")
      return url
    else:
      # Remove expired entry
      del _url_cache[cache_key]

  try:
    # Perform a refresh to get the access token (otherwise it's None)
    impersonated_creds.refresh(requests.Request())

    # Create a blob object from the full GCS path
    blob = storage.Blob.from_string(blob_path, client=storage_client)
    # Generate a signed URL valid for 1 hour
    expiration_time = datetime.now(UTC) + timedelta(hours=1)
    signed_url = blob.generate_signed_url(
      version="v4",
      expiration=expiration_time,
      method="GET",
      service_account_email=settings.GCS_SIGNER_SERVICE_ACCOUNT_EMAIL,
      access_token=impersonated_creds.token,
    )

    # Cache the URL
    _url_cache[cache_key] = (signed_url, datetime.now(UTC))
    logger.debug(f"Generated and cached new signed URL for {blob_path}")

    return signed_url
  except Exception as e:
    logger.error(f"Failed to generate signed URL for {blob_path}: {e}")
    # Return a placeholder or an empty string if URL generation fails
    return "https://placehold.co/600x400/png?text=Error"


def generate_signed_url(bucket_name: str, file_name: str, content_type: str) -> str:
  """Generates a v4 signed URL for uploading a file."""
  blob = bucket.blob(file_name)

  # The V4 signed URL process requires a signer, which we get from the
  # impersonated credentials.
  signer = impersonated_creds

  # Perform a refresh to get the access token, which is needed for signing.
  signer.refresh(requests.Request())

  # Generate the signed URL, valid for 15 minutes
  url = blob.generate_signed_url(
    version="v4",
    expiration=timedelta(minutes=15),
    method="PUT",
    content_type=content_type,
    service_account_email=settings.GCS_SIGNER_SERVICE_ACCOUNT_EMAIL,
    access_token=signer.token,
  )
  return url


def _create_placeholder_thumbnail() -> bytes:
  """Create a placeholder thumbnail image."""
  try:
    # Create a simple gray placeholder image
    img = Image.new("RGB", (300, 169), color=(128, 128, 128))
    img_io = io.BytesIO()
    img.save(img_io, format="JPEG", quality=85)
    img_io.seek(0)
    return img_io.read()
  except Exception as e:
    logger.error(f"Error creating placeholder thumbnail: {e}")
    # Return empty bytes as last resort
    return b""


def _extract_video_thumbnail(video_bytes: bytes, time_offset: float = 1.0) -> bytes:
  """
  Extract a thumbnail from a video at a specified time offset.

  Args:
      video_bytes: Video file bytes
      time_offset: Time in seconds to extract the frame (default 1 second)

  Returns:
      Thumbnail image bytes in JPEG format
  """
  try:
    # Use ffmpeg to extract a frame from the video
    # Save video to temp file
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as temp_video:
      temp_video.write(video_bytes)
      temp_video_path = temp_video.name

    # Extract frame to temp image file
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as temp_thumb:
      temp_thumb_path = temp_thumb.name

    try:
      # Use ffmpeg to extract a frame at the specified time
      # Try to find ffmpeg in common locations
      ffmpeg_path = "ffmpeg"
      for path in ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg"]:
        if os.path.exists(path):
          ffmpeg_path = path
          break

      cmd = [
        ffmpeg_path,
        "-i",
        temp_video_path,
        "-ss",
        str(time_offset),  # Seek to time offset
        "-vframes",
        "1",  # Extract 1 frame
        "-vf",
        "scale=300:-1",  # Scale to 300px width, maintain aspect ratio
        "-q:v",
        "2",  # High quality JPEG
        temp_thumb_path,
        "-y",  # Overwrite output file
      ]

      result = subprocess.run(cmd, capture_output=True, text=True)

      if result.returncode != 0:
        logger.error(f"ffmpeg error: {result.stderr}")
        # Fallback: create a placeholder thumbnail
        return _create_placeholder_thumbnail()

      # Read the extracted thumbnail
      with open(temp_thumb_path, "rb") as f:
        thumbnail_bytes = f.read()

      return thumbnail_bytes

    finally:
      # Clean up temp files
      if os.path.exists(temp_video_path):
        os.unlink(temp_video_path)
      if os.path.exists(temp_thumb_path):
        os.unlink(temp_thumb_path)

  except Exception as e:
    logger.error(f"Error extracting video thumbnail: {e}")
    # Return a placeholder thumbnail on error
    return _create_placeholder_thumbnail()


def _generate_placeholder_image() -> bytes:
  """Generates a placeholder image bytes."""
  from PIL import Image

  img = Image.new("RGB", (600, 400), color="grey")
  buf = io.BytesIO()
  img.save(buf, "PNG")
  buf.seek(0)
  return buf.read()


async def get_asset_group(asset_group_id: str) -> AssetGroup | None:
  """
  Retrieves a single AssetGroup from Firestore and populates
  its versions with fresh signed URLs.
  """
  doc_ref = firestore_db.collection(ASSET_GROUPS_COLLECTION).document(asset_group_id)
  try:
    doc = await doc_ref.get()
    if not doc.exists:
      logger.warning(f"Asset group not found in Firestore: {asset_group_id}")
      return None

    asset_group = AssetGroup.model_validate(doc.to_dict())

    # Dynamically generate signed URLs for all versions
    for version in asset_group.versions:
      signed_url = get_signed_url(version.gcs_path)
      version.url = signed_url
      # Generate thumbnail URL from thumbnail path if available
      version.thumbnail_url = get_signed_url(version.thumbnail_gcs_path) if version.thumbnail_gcs_path else signed_url

    # Ensure the active version also has a fresh URL
    if asset_group.active_version:
      for v in asset_group.versions:
        if v.id == asset_group.active_version.id:
          asset_group.active_version.url = v.url
          asset_group.active_version.thumbnail_url = v.thumbnail_url
          asset_group.active_version.thumbnail_gcs_path = v.thumbnail_gcs_path
          break
    return asset_group
  except ValidationError as e:
    logger.error(f"Failed to validate AssetGroup data from Firestore for {asset_group_id}: {e}")
    return None


async def list_asset_groups() -> list[AssetGroup]:
  """
  Lists all AssetGroups from Firestore, generating signed URLs
  only for the active version.
  """
  asset_groups = []
  docs = firestore_db.collection(ASSET_GROUPS_COLLECTION).stream()
  async for doc in docs:
    try:
      asset_group = AssetGroup.model_validate(doc.to_dict())

      # OPTIMIZATION: Only generate signed URL for the active version
      if asset_group.active_version:
        signed_url = get_signed_url(asset_group.active_version.gcs_path)
        asset_group.active_version.url = signed_url
        # Generate thumbnail URL from thumbnail path if available
        asset_group.active_version.thumbnail_url = (
          get_signed_url(asset_group.active_version.thumbnail_gcs_path)
          if asset_group.active_version.thumbnail_gcs_path
          else signed_url
        )

      # Clear URLs for other versions to avoid returning stale/empty data,
      # but preserve active thumbnail
      for version in asset_group.versions:
        if asset_group.active_version and version.id == asset_group.active_version.id:
          version.url = asset_group.active_version.url
          version.thumbnail_url = asset_group.active_version.thumbnail_url
          version.thumbnail_gcs_path = asset_group.active_version.thumbnail_gcs_path
          continue
        version.url = ""
        version.thumbnail_url = ""
        # Note: thumbnail_gcs_path is preserved even when URL is cleared

      asset_groups.append(asset_group)
    except ValidationError as e:
      logger.error(f"Failed to validate AssetGroup data for doc {doc.id}: {e}")

  # Sort by created_at in descending order (newest first)
  asset_groups.sort(key=lambda x: x.created_at, reverse=True)

  return asset_groups


async def save_asset_group(asset_group: AssetGroup):
  """
  Saves or updates an AssetGroup's metadata in Firestore.
  The signed URLs are NOT saved; only the permanent GCS path is stored.
  """
  group_to_save = asset_group.model_copy(deep=True)

  # Before saving, strip the temporary signed URLs
  for version in group_to_save.versions:
    version.url = ""
    version.thumbnail_url = ""
  if group_to_save.active_version:
    group_to_save.active_version.url = ""
    group_to_save.active_version.thumbnail_url = ""

  doc_ref = firestore_db.collection(ASSET_GROUPS_COLLECTION).document(group_to_save.id)
  await doc_ref.set(group_to_save.model_dump())
  logger.info(f"Saved asset group metadata to Firestore: {group_to_save.id}")


async def delete_asset_group(asset_group_id: str):
  """
  Deletes an AssetGroup from Firestore and all its associated files from GCS.
  """
  # First, delete the Firestore document
  doc_ref = firestore_db.collection(ASSET_GROUPS_COLLECTION).document(asset_group_id)
  await doc_ref.delete()
  logger.info(f"Deleted asset group {asset_group_id} from Firestore.")

  # Then, delete all associated files in GCS
  prefix = f"assets/{asset_group_id}/"
  blobs = storage_client.list_blobs(bucket.name, prefix=prefix)
  for blob in blobs:
    blob.delete()
    logger.info(f"Deleted GCS blob: {blob.name}")


def create_asset_version_in_gcs(
  asset_group_id: str, source_prompt: str, source_version_id: str | None = None
) -> AssetVersion:
  """
  Creates a new asset version by uploading a placeholder image to GCS.
  """
  version_id = f"asset_ver_{uuid.uuid4().hex[:10]}"
  file_name = f"{version_id}.png"
  blob_name = f"assets/{asset_group_id}/{file_name}"
  gcs_path = f"gs://{bucket.name}/{blob_name}"

  image_bytes = _generate_placeholder_image()

  blob = bucket.blob(blob_name)
  blob.upload_from_string(image_bytes, content_type="image/png")

  signed_url = get_signed_url(gcs_path)

  new_version = AssetVersion(
    id=version_id,
    source_prompt=source_prompt,
    source_version_id=source_version_id,
    gcs_path=gcs_path,
    url=signed_url,
    thumbnail_url=signed_url,
  )

  metadata_to_set = new_version.model_dump(exclude={"url", "thumbnail_url"}, exclude_none=True)
  for key, value in metadata_to_set.items():
    metadata_to_set[key] = str(value)

  blob.metadata = metadata_to_set
  blob.patch()

  logger.info(f"Created new asset version in GCS: {blob_name}")
  return new_version


def create_asset_version_from_gcs_path(
  asset_group_id: str,
  source_prompt: str,
  gcs_path: str,
  thumbnail_gcs_path: str | None = None,
) -> AssetVersion:
  """
  Creates a new AssetVersion model from an existing GCS path without uploading.
  """
  version_id = f"asset_ver_{uuid.uuid4().hex[:10]}"

  # Generate signed URLs for immediate use
  signed_url = get_signed_url(gcs_path)

  # Generate thumbnail URL - use thumbnail path if provided, otherwise use main asset URL
  thumbnail_url = get_signed_url(thumbnail_gcs_path) if thumbnail_gcs_path else signed_url

  # Create the AssetVersion model
  new_version = AssetVersion(
    id=version_id,
    source_prompt=source_prompt,
    gcs_path=gcs_path,
    thumbnail_gcs_path=thumbnail_gcs_path,
    url=signed_url,
    thumbnail_url=thumbnail_url,
  )

  logger.info(f"Created new asset version from GCS path: {gcs_path}")
  return new_version


def create_asset_version_from_upload(
  asset_group_id: str,
  file_name: str,
  file_content: bytes,
  file_content_type: str,
  source_prompt: str | None = "Uploaded by user",
) -> AssetVersion:
  """
  Creates a new asset version from an uploaded file.
  """
  version_id = f"asset_ver_{uuid.uuid4().hex[:10]}"
  blob_name = f"assets/{asset_group_id}/{version_id}_{file_name}"
  gcs_path = f"gs://{bucket.name}/{blob_name}"

  blob = bucket.blob(blob_name)
  blob.upload_from_string(file_content, content_type=file_content_type, timeout=300)

  signed_url = get_signed_url(gcs_path)
  thumbnail_gcs_path = None
  thumbnail_url = signed_url

  if "video" in file_content_type:
    try:
      thumbnail_bytes = _extract_video_thumbnail(file_content)
      thumbnail_blob_name = blob_name.replace(file_name, f"{version_id}_thumbnail.jpg")
      thumbnail_blob = bucket.blob(thumbnail_blob_name)
      thumbnail_blob.upload_from_string(thumbnail_bytes, content_type="image/jpeg")
      thumbnail_gcs_path = f"gs://{bucket.name}/{thumbnail_blob_name}"
      thumbnail_url = get_signed_url(thumbnail_gcs_path)
      logger.info(f"Extracted and saved thumbnail for uploaded video: {thumbnail_gcs_path}")
    except Exception as e:
      logger.error(f"Failed to extract thumbnail from uploaded video: {e}")
      # Fallback to using the video itself as the thumbnail
      thumbnail_gcs_path = None
      thumbnail_url = signed_url

  new_version = AssetVersion(
    id=version_id,
    source_prompt=source_prompt,
    gcs_path=gcs_path,
    url=signed_url,
    thumbnail_url=thumbnail_url,
    thumbnail_gcs_path=thumbnail_gcs_path,
  )

  metadata_to_set = new_version.model_dump(exclude={"url", "thumbnail_url"}, exclude_none=True)
  for key, value in metadata_to_set.items():
    metadata_to_set[key] = str(value)

  blob.metadata = metadata_to_set
  blob.patch()

  logger.info(f"Created new asset version from upload: {blob_name}")
  return new_version
