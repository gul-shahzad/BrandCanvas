#!/bin/bash

# --- Configuration ---
# This bucket name is read from your project's settings.
GCS_BUCKET_NAME="emea-north-fsa-brand-aligner-assets"
NUM_ASSETS=5 # Number of mock assets to create

# --- Script ---
echo "Using bucket: gs://${GCS_BUCKET_NAME}"

echo "Clearing existing mock assets from GCS..."
# Use a wildcard to only remove mock asset groups.
# The command might fail if no mock assets exist, so we ignore errors with `|| true`.
gcloud storage rm -r "gs://${GCS_BUCKET_NAME}/assets/asset_grp_mock_*" > /dev/null 2>&1 || true
echo "Previous mock assets cleared."

echo "Creating ${NUM_ASSETS} mock asset groups..."

# Download a placeholder image to upload
echo "Downloading placeholder image..."
curl -L "https://picsum.photos/512" -o placeholder.png

for i in $(seq 1 $NUM_ASSETS)
do
  # Generate unique IDs
  GROUP_ID="asset_grp_mock_$(uuidgen | head -c 8)"
  VERSION_ID="asset_ver_mock_$(uuidgen | head -c 8)"

  # Define asset details
  GCS_PATH="gs://${GCS_BUCKET_NAME}/assets/${GROUP_ID}/${VERSION_ID}.png"
  NAME="Mock Asset ${i}"
  CATEGORY="Generated Mocks"
  PROMPT="A mock prompt for asset group number ${i}."

  # Create the group.json file locally using a heredoc
  # This matches the new data model which stores the permanent gcs_path
  # and expects the url fields to be empty (they get populated on-the-fly).
  cat <<EOF > group.json
{
  "id": "${GROUP_ID}",
  "name": "${NAME}",
  "category": "${CATEGORY}",
  "active_version": {
    "id": "${VERSION_ID}",
    "source_prompt": "${PROMPT}",
    "gcs_path": "${GCS_PATH}",
    "url": "",
    "thumbnail_url": "",
    "source_version_id": null
  },
  "versions": [
    {
      "id": "${VERSION_ID}",
      "source_prompt": "${PROMPT}",
      "gcs_path": "${GCS_PATH}",
      "url": "",
      "thumbnail_url": "",
      "source_version_id": null
    }
  ]
}
EOF

  echo "--> Uploading group ${i} (${GROUP_ID})..."

  # 1. Upload the placeholder image file
  gcloud storage cp placeholder.png "${GCS_PATH}" > /dev/null

  # 2. Upload the metadata file
  gcloud storage cp group.json "gs://${GCS_BUCKET_NAME}/assets/${GROUP_ID}/group.json" > /dev/null

done

# --- Cleanup ---
rm placeholder.png group.json

echo ""
echo "✅ Done. ${NUM_ASSETS} mock asset groups were created in GCS."
