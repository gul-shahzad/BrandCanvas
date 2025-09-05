# Google Cloud Storage CORS Configuration

## Overview
When serving media files (images, videos) from Google Cloud Storage directly to a web browser, you need to configure CORS (Cross-Origin Resource Sharing) to allow your frontend application to access these resources.

## Problem
Without proper CORS configuration, browsers will block requests to GCS with errors like:
```
Access to fetch at 'https://storage.googleapis.com/...' from origin 'http://localhost:9002' 
has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present on the requested resource.
```

## Solution

### 1. Create a CORS Configuration File
Create a file named `gcs-cors.json` with the following content:

```json
[
  {
    "origin": [
      "http://localhost:3000",
      "http://localhost:8000",
      "http://localhost:9002",
      "http://localhost:9003",
      "https://your-production-domain.com"
    ],
    "method": ["GET", "HEAD", "OPTIONS"],
    "responseHeader": ["Content-Type", "Access-Control-Allow-Origin"],
    "maxAgeSeconds": 3600
  }
]
```

(An example exists in this repo)

**Important:** Replace the origins with your actual development and production URLs.

### 2. Apply CORS Configuration to Your Bucket
Run the following command to apply the CORS configuration:

```bash
gcloud storage buckets update gs://YOUR-BUCKET-NAME --cors-file=gcs-cors.json
```

### 3. Verify Configuration
Check that the CORS configuration was applied successfully:

```bash
gcloud storage buckets describe gs://YOUR-BUCKET-NAME --format=json | jq '.cors'
```

You should see your CORS configuration in the output.

## Configuration Details

- **origin**: List of allowed origins that can access your bucket. Include all your frontend URLs (development and production).
- **method**: HTTP methods allowed for cross-origin requests. GET, HEAD, and OPTIONS are typically sufficient for media serving.
- **responseHeader**: Headers that the browser is allowed to access from the response.
- **maxAgeSeconds**: How long the browser can cache the CORS preflight response (3600 seconds = 1 hour).

## Troubleshooting

1. **Still getting CORS errors after configuration:**
   - Clear your browser cache
   - Verify the origin in the error message matches exactly what's in your CORS config (including protocol and port)
   - Check that the bucket name is correct

2. **Need to remove CORS configuration:**
   ```bash
   gcloud storage buckets update gs://YOUR-BUCKET-NAME --clear-cors
   ```

3. **Testing CORS:**
   You can test CORS headers using curl:
   ```bash
   curl -H "Origin: http://localhost:9002" \
        -H "Access-Control-Request-Method: GET" \
        -H "Access-Control-Request-Headers: X-Requested-With" \
        -X OPTIONS \
        -I https://storage.googleapis.com/YOUR-BUCKET-NAME/test-file
   ```

## Security Considerations

- Only include origins that actually need access to your bucket
- Avoid using wildcard (`*`) origins in production
- Regularly review and update your CORS configuration
- Consider using signed URLs for sensitive content instead of relying solely on CORS