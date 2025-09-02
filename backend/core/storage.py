import io
import logging
import uuid
from datetime import timedelta, datetime, UTC
from typing import Optional

from google.cloud import storage
from google.api_core.exceptions import NotFound
from pydantic import ValidationError

from backend.core.config import settings
from backend.core.models import AssetGroup, AssetVersion

logger = logging.getLogger(__name__)

# --- GCS Client ---
storage_client = storage.Client(project=settings.PROJECT_ID)
bucket = storage_client.bucket(settings.GCS_BUCKET_NAME)


def _get_signed_url(blob_path: str) -> str:
    """Generates a signed URL for a GCS blob."""
    try:
        # Create a blob object from the full GCS path
        blob = storage.Blob.from_string(blob_path, client=storage_client)
        # Generate a signed URL valid for 1 hour
        expiration_time = datetime.now(UTC) + timedelta(hours=1)
        signed_url = blob.generate_signed_url(
            version="v4",
            expiration=expiration_time,
            method="GET",
        )
        return signed_url
    except Exception as e:
        logger.error(f"Failed to generate signed URL for {blob_path}: {e}")
        # Return a placeholder or an empty string if URL generation fails
        return "https://placehold.co/600x400/png?text=Error"


def _generate_placeholder_image() -> bytes:
    """Generates a placeholder image bytes."""
    from PIL import Image

    img = Image.new("RGB", (600, 400), color="grey")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return buf.read()


def get_asset_group(asset_group_id: str) -> Optional[AssetGroup]:
    """
    Retrieves a single AssetGroup from GCS and populates its versions with fresh signed URLs.
    """
    blob_name = f"assets/{asset_group_id}/group.json"
    blob = bucket.blob(blob_name)
    try:
        group_data = blob.download_as_string()
        asset_group = AssetGroup.model_validate_json(group_data)

        # Dynamically generate signed URLs for all versions, avoiding duplicate calls
        for version in asset_group.versions:
            signed_url = _get_signed_url(version.gcs_path)
            version.url = signed_url
            version.thumbnail_url = signed_url  # Using same for simplicity

        # Ensure the active version also has a fresh URL
        if asset_group.active_version:
            # The active_version is a copy of one of the versions in the list.
            # We need to find it and ensure its URL is set.
            for v in asset_group.versions:
                if v.id == asset_group.active_version.id:
                    asset_group.active_version.url = v.url
                    asset_group.active_version.thumbnail_url = v.thumbnail_url
                    break
        return asset_group
    except NotFound:
        logger.warning(f"Asset group metadata not found: {blob_name}")
        return None
    except ValidationError as e:
        logger.error(f"Failed to validate AssetGroup data from GCS for {asset_group_id}: {e}")
        return None


def list_asset_groups() -> list[AssetGroup]:
    """
    Lists all AssetGroups, generating signed URLs only for the active version
    to improve performance.
    """
    asset_groups = []
    # Use storage.Client.list_blobs to correctly handle prefixes
    blobs = storage_client.list_blobs(bucket.name, prefix="assets/", delimiter="/")

    # The prefixes are available in the `prefixes` property of the iterator
    list(blobs)  # Consume the iterator to populate prefixes

    for prefix in blobs.prefixes:
        group_id = prefix.strip("/").split("/")[-1]
        blob_name = f"assets/{group_id}/group.json"
        blob = bucket.blob(blob_name)
        try:
            group_data = blob.download_as_string()
            asset_group = AssetGroup.model_validate_json(group_data)

            # OPTIMIZATION: Only generate signed URL for the active version
            if asset_group.active_version:
                signed_url = _get_signed_url(asset_group.active_version.gcs_path)
                asset_group.active_version.url = signed_url
                asset_group.active_version.thumbnail_url = signed_url

            # Clear URLs for other versions to avoid returning stale/empty data
            for version in asset_group.versions:
                if (
                    asset_group.active_version
                    and version.id == asset_group.active_version.id
                ):
                    continue
                version.url = ""
                version.thumbnail_url = ""

            asset_groups.append(asset_group)
        except NotFound:
            logger.warning(f"Asset group metadata not found for prefix: {prefix}")
        except ValidationError as e:
            logger.error(
                f"Failed to validate AssetGroup data for {group_id}: {e}"
            )

    return asset_groups


def save_asset_group(asset_group: AssetGroup):
    """
    Saves or updates an AssetGroup's metadata file in GCS.
    The signed URLs are NOT saved; only the permanent GCS path is stored.
    """
    # Create a deep copy to avoid modifying the original object in memory
    group_to_save = asset_group.model_copy(deep=True)

    # Before saving, strip the temporary signed URLs to store only the GCS path
    for version in group_to_save.versions:
        version.url = ""
        version.thumbnail_url = ""
    if group_to_save.active_version:
        group_to_save.active_version.url = ""
        group_to_save.active_version.thumbnail_url = ""

    blob_name = f"assets/{group_to_save.id}/group.json"
    blob = bucket.blob(blob_name)
    blob.upload_from_string(
        group_to_save.model_dump_json(indent=2),
        content_type="application/json"
    )
    logger.info(f"Saved asset group metadata to {blob_name}")


def create_asset_version_in_gcs(
        asset_group_id: str,
        source_prompt: str,
        source_version_id: Optional[str] = None
) -> AssetVersion:
    """
    Creates a new asset version by uploading a placeholder image to GCS.
    The AssetVersion model is populated with the permanent GCS path and temporary signed URLs.
    """
    version_id = f"asset_ver_{uuid.uuid4().hex[:10]}"
    file_name = f"{version_id}.png"
    blob_name = f"assets/{asset_group_id}/{file_name}"
    gcs_path = f"gs://{bucket.name}/{blob_name}"

    # In a real scenario, this would be the generated image from a model
    image_bytes = _generate_placeholder_image()

    blob = bucket.blob(blob_name)
    blob.upload_from_string(image_bytes, content_type="image/png")

    # Generate signed URLs for immediate use
    signed_url = _get_signed_url(gcs_path)

    # Create the AssetVersion model
    new_version = AssetVersion(
        id=version_id,
        source_prompt=source_prompt,
        source_version_id=source_version_id,
        gcs_path=gcs_path,
        url=signed_url,
        thumbnail_url=signed_url,  # For simplicity, using the same URL
    )

    # Store metadata on the GCS object (optional but good practice)
    metadata_to_set = new_version.model_dump(exclude={"url", "thumbnail_url"}, exclude_none=True)
    # GCS metadata values must be strings
    for key, value in metadata_to_set.items():
        metadata_to_set[key] = str(value)

    blob.metadata = metadata_to_set
    blob.patch()

    logger.info(f"Created new asset version in GCS: {blob_name}")
    return new_version


def create_asset_version_from_upload(
    asset_group_id: str,
    file_name: str,
    file_content: bytes,
    file_content_type: str,
    source_prompt: Optional[str] = "Uploaded by user",
) -> AssetVersion:
    """
    Creates a new asset version from an uploaded file.
    """
    version_id = f"asset_ver_{uuid.uuid4().hex[:10]}"
    # Use a sanitized version of the original filename
    blob_name = f"assets/{asset_group_id}/{version_id}_{file_name}"
    gcs_path = f"gs://{bucket.name}/{blob_name}"

    blob = bucket.blob(blob_name)
    blob.upload_from_string(file_content, content_type=file_content_type)

    # Generate signed URLs for immediate use
    signed_url = _get_signed_url(gcs_path)

    new_version = AssetVersion(
        id=version_id,
        source_prompt=source_prompt,
        gcs_path=gcs_path,
        url=signed_url,
        thumbnail_url=signed_url,
    )

    metadata_to_set = new_version.model_dump(
        exclude={"url", "thumbnail_url"}, exclude_none=True
    )
    for key, value in metadata_to_set.items():
        metadata_to_set[key] = str(value)

    blob.metadata = metadata_to_set
    blob.patch()

    logger.info(f"Created new asset version from upload: {blob_name}")
    return new_version
