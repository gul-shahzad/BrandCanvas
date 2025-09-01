"""Utility functions for image processing and handling."""

import mimetypes
from pathlib import Path

from google.genai import types


def make_part_from_file(
    file_path: str | Path, mime_type: str | None = None
) -> types.Part:
    """
    Create a Part object from a local image file.

    Args:
        file_path: Path to the image file (can be string or Path object)
        mime_type: MIME type of the image. If None, will be auto-detected from
            file extension

    Returns:
        A Part object containing the image data

    Raises:
        FileNotFoundError: If the file doesn't exist
        ValueError: If mime_type cannot be determined

    Example:
        >>> part = make_part_from_file('path/to/image.jpg')
        >>> # Or with explicit mime type
        >>> part = make_part_from_file('path/to/image.jpg', 'image/jpeg')
    """
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"Image file not found: {file_path}")

    if not file_path.is_file():
        raise ValueError(f"Path is not a file: {file_path}")

    # Auto-detect MIME type if not provided
    if mime_type is None:
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if mime_type is None:
            # Fallback for common image extensions
            extension_to_mime = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".gif": "image/gif",
                ".webp": "image/webp",
                ".bmp": "image/bmp",
                ".svg": "image/svg+xml",
                ".ico": "image/x-icon",
            }
            file_extension = file_path.suffix.lower()
            mime_type = extension_to_mime.get(file_extension)

            if mime_type is None:
                raise ValueError(
                    f"Could not determine MIME type for file: {file_path}. "
                    f"Please provide mime_type explicitly."
                )

    # Read the file and create Part
    with open(file_path, "rb") as f:
        image_bytes = f.read()

    return types.Part.from_bytes(data=image_bytes, mime_type=mime_type)


def make_part_from_gcs_uri(gcs_uri: str, mime_type: str | None = None) -> types.Part:
    """
    Create a Part object from a Google Cloud Storage URI.

    Args:
        gcs_uri: GCS URI of the image (e.g., 'gs://bucket-name/path/to/image.jpg')
        mime_type: MIME type of the image. If None, will be auto-detected from
            URI extension

    Returns:
        A Part object referencing the GCS image

    Raises:
        ValueError: If the URI is not a valid GCS URI or mime_type cannot be determined

    Example:
        >>> part = make_part_from_gcs_uri('gs://my-bucket/images/photo.jpg')
        >>> # Or with explicit mime type
        >>> part = make_part_from_gcs_uri(
        ...     'gs://my-bucket/images/photo.jpg', 'image/jpeg'
        ... )
    """
    # Validate GCS URI format
    if not gcs_uri.startswith("gs://"):
        raise ValueError(
            f"Invalid GCS URI format: {gcs_uri}. GCS URIs must start with 'gs://'"
        )

    # Extract the path component after the bucket
    try:
        # Format: gs://bucket-name/path/to/file
        parts = gcs_uri[5:].split("/", 1)  # Remove 'gs://' prefix
        if len(parts) < 2:
            raise ValueError(f"Invalid GCS URI format: {gcs_uri}")
    except Exception as e:
        raise ValueError(f"Error parsing GCS URI: {gcs_uri}. {str(e)}") from e

    # Auto-detect MIME type if not provided
    if mime_type is None:
        # Get the file extension from the URI
        file_path = Path(gcs_uri)
        mime_type, _ = mimetypes.guess_type(str(file_path))

        if mime_type is None:
            # Fallback for common image extensions
            extension_to_mime = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".gif": "image/gif",
                ".webp": "image/webp",
                ".bmp": "image/bmp",
                ".svg": "image/svg+xml",
                ".ico": "image/x-icon",
            }
            file_extension = file_path.suffix.lower()
            mime_type = extension_to_mime.get(file_extension)

            if mime_type is None:
                raise ValueError(
                    f"Could not determine MIME type for GCS URI: {gcs_uri}. "
                    f"Please provide mime_type explicitly."
                )

    return types.Part.from_uri(file_uri=gcs_uri, mime_type=mime_type)


def validate_image_mime_type(mime_type: str) -> bool:
    """
    Validate if a MIME type is a supported image format.

    Args:
        mime_type: MIME type string to validate

    Returns:
        True if the MIME type is a supported image format, False otherwise
    """
    supported_image_types = {
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/gif",
        "image/webp",
        "image/bmp",
        "image/svg+xml",
        "image/x-icon",
        "image/tiff",
    }
    return mime_type.lower() in supported_image_types


def get_image_format_from_mime_type(mime_type: str) -> str:
    """
    Get a standardized image format string from a MIME type.

    Args:
        mime_type: MIME type string

    Returns:
        Standardized format string (e.g., 'JPEG', 'PNG', 'GIF')

    Raises:
        ValueError: If the MIME type is not a recognized image format
    """
    mime_to_format = {
        "image/jpeg": "JPEG",
        "image/jpg": "JPEG",
        "image/png": "PNG",
        "image/gif": "GIF",
        "image/webp": "WEBP",
        "image/bmp": "BMP",
        "image/svg+xml": "SVG",
        "image/x-icon": "ICO",
        "image/tiff": "TIFF",
    }

    format_string = mime_to_format.get(mime_type.lower())
    if format_string is None:
        raise ValueError(f"Unrecognized image MIME type: {mime_type}")

    return format_string
