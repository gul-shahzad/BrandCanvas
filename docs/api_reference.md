# API Reference

Brand Canvas REST API documentation.

## Base URL

```
http://localhost:8000/api/v1
```

## Authentication

Currently using session-based authentication. Future versions will support OAuth 2.0.

## Common Response Format

### Success Response

```json
{
  "status": "success",
  "data": {},
  "message": "Operation completed successfully"
}
```

### Error Response

```json
{
  "status": "error",
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error message",
    "details": {}
  }
}
```

## Asset Management

### Generate Image

Create a new AI-generated image using Imagen.

**Endpoint:** `POST /v1/images`

**Request Body:**
```json
{
  "prompt": "Vibrant beach scene with our product",
  "negative_prompt": "dark, gloomy, winter",
  "resolution": "1024x1024",
  "aspect_ratio": "1:1",
  "number_of_images": 1,
  "guideline_ids": ["guide_123"]
}
```

**Response:**
```json
{
  "generation_type": "text_to_image",
  "images": ["base64_string..."],
  "metadata": {}
}
```

### Upload Asset

Upload an existing file as a new asset.

**Endpoint:** `POST /v1/assets`

**Request:** Multipart form data
- `file`: The file to upload
- `name`: Asset name
- `category`: Asset category
- `tags`: Optional comma-separated tags

**Response:**
```json
{
  "id": "asset_grp_789",
  "name": "Uploaded Asset",
  "category": "IMAGE",
  "active_version": {
      "id": "asset_ver_101",
      "gcs_path": "..."
  }
}
```

### Create Asset from GCS

Create a new asset from a file already in Cloud Storage.

**Endpoint:** `POST /v1/assets/from-gcs`

**Request Body:**
```json
{
  "name": "Existing Asset",
  "category": "IMAGE",
  "prompt": "Source prompt for the asset",
  "gcs_path": "gs://bucket/path/to/file.png"
}
```

### List Assets

Get all asset groups with their active versions.

**Endpoint:** `GET /v1/assets`

**Response:**
```json
[
  {
    "id": "asset_grp_789",
    "name": "Summer Campaign Hero",
    "category": "IMAGE",
    "active_version": {
      "id": "asset_ver_101",
      "gcs_path": "..."
    }
  }
]
```

### Update Asset Group

Update metadata for an asset group.

**Endpoint:** `PUT /v1/assets/{asset_group_id}`

**Request Body:**
```json
{
  "name": "Updated Name",
  "category": "VIDEO",
  "tags": ["new", "tags"]
}
```

## Video Generation

### Generate Video

Create a new AI-generated video using Veo 3.0.

**Endpoint:** `POST /v1/videos`

**Request Body:**
```json
{
  "prompt": "A cinematic shot of waves crashing on a beach at sunset",
  "negative_prompt": "cartoon, animated, low quality",
  "aspect_ratio": "16:9",
  "resolution": "1080p",
  "duration_seconds": 8,
  "include_audio": false,
  "output_format": "MP4",
  "start_frame": "base64_encoded_image",
  "end_frame": "base64_encoded_image",
  "guideline_ids": ["guide_123"]
}
```

**Parameters:**
- `prompt`: Text description of the video (required)
- `negative_prompt`: What to avoid in generation (optional)
- `aspect_ratio`: One of "16:9", "9:16", "1:1", "4:3" (default: "16:9")
- `resolution`: "720p" or "1080p" (default: "1080p")
- `duration_seconds`: Currently fixed at 8 seconds
- `include_audio`: Whether to generate audio (default: false)
- `output_format`: "MP4" or "WEBM" (default: "MP4")
- `start_frame`: Base64-encoded image for first frame (optional)
- `end_frame`: Base64-encoded image for last frame (optional)
- `guideline_ids`: List of guideline IDs to align with (optional)

**Response:**
```json
{
  "operation_id": "op_abc123",
  "status": "PROCESSING",
  "message": "Video generation started",
  "estimated_time_seconds": 120
}
```

### Check Video Operation Status

Poll for video generation completion.

**Endpoint:** `GET /v1/videos/status/{operation_id}`

**Response (Processing):**
```json
{
  "operation_id": "op_abc123",
  "status": "PROCESSING",
  "progress_percentage": 45,
  "message": "Generating video frames..."
}
```

**Response (Completed):**
```json
{
  "operation_id": "op_abc123",
  "status": "COMPLETED",
  "video_uri": "gs://<BUCKET_NAME>/videos/...",
  "thumbnail_uri": "gs://<BUCKET_NAME>/thumbnails/...",
  "proxy_url": "/api/v1/videos/abc123/stream",
  "metadata": {
    "duration_seconds": 8,
    "resolution": "1920x1080",
    "format": "MP4",
    "size_bytes": 15728640
  }
}
```

### Stream Video

Stream video content from GCS through the backend proxy.

**Endpoint:** `GET /v1/videos/{video_path}/stream`

**Headers:**
- `Range`: Byte range for partial content (optional)

**Response:** Video stream with appropriate content-type headers

### Edit Video

Create an edited version of an existing video (placeholder endpoint).

**Endpoint:** `POST /v1/videos/edits`

**Request Body:**
```json
{
  "source_video": "base64_encoded_video",
  "instruction": "Make the colors more vibrant and add slow motion effect"
}
```

**Response:**
```json
{
  "message": "Video editing is not yet implemented"
}
```

### Health Check

Check video service status.

**Endpoint:** `GET /v1/video/health`

**Response:**
```json
{
  "status": "healthy",
  "service": "video-generation",
  "models": {
    "veo": "3.0",
    "gemini": "2.5-pro"
  }
}
```

## Guideline Management

### Create Guideline

Upload a PDF and extract brand guidelines.

**Endpoint:** `POST /v1/guidelines`

**Request:** Multipart form data
- `file`: PDF file containing brand guidelines
- `name`: Guideline name
- `description`: Optional description
- `applicable_categories`: JSON array of categories

**Response:**
```json
{
  "guideline_id": "guide_456",
  "guideline_version_id": "guide_ver_789",
  "name": "Visual Identity Guide 2025",
  "description": "Core brand visual standards",
  "file_uri": "gs://<BUCKET_NAME>/guidelines/...",
  "criteria": [
    {
      "criterion_id": "crit_001",
      "name": "Logo Usage",
      "criterion_value": "Extracted rule text...",
      "severity": "BLOCKER"
    }
  ]
}
```

### Update Guideline

Create a new version with modifications.

**Endpoint:** `PUT /v1/guidelines/{guideline_id}`

**Request Body:**
```json
{
  "name": "Updated Visual Identity Guide",
  "description": "Revised brand standards",
  "criteria": [
    {
      "criterion_id": "crit_001",
      "name": "Logo Usage",
      "criterion_value": "Updated rule text...",
      "severity": "BLOCKER"
    },
    {
      "name": "New Color Rule",
      "criterion_value": "New criterion...",
      "severity": "WARNING"
    }
  ]
}
```

**Response:**
```json
{
  "guideline_id": "guide_456",
  "guideline_version_id": "guide_ver_790",
  "name": "Updated Visual Identity Guide",
  "version_number": 2
}
```

### List Guidelines

Get all available guidelines.

**Endpoint:** `GET /v1/guidelines`

**Query Parameters:**
- `category`: Filter by applicable category (optional)
- `page`: Page number (default: 1)
- `limit`: Items per page (default: 20)

**Response:**
```json
{
  "items": [
    {
      "guideline_id": "guide_456",
      "guideline_version_id": "guide_ver_789",
      "name": "Visual Identity Guide 2025",
      "description": "Core brand visual standards",
      "applicable_categories": ["IMAGE", "VIDEO"],
      "criteria_count": 12,
      "created_at": "2025-09-10T09:00:00Z"
    }
  ],
  "total": 5,
  "page": 1,
  "limit": 20
}
```

## Campaign Management

### Create Campaign

Create a new campaign in DRAFT status.

**Endpoint:** `POST /v1/campaigns`

**Request Body:**
```json
{
  "name": "Q4 Holiday Campaign",
  "description": "Holiday season marketing push",
  "assets": [
    {
      "id": "asset_grp_789",
      "active_version": {
        "id": "asset_ver_101"
      }
    }
  ],
  "guidelines": [
    {
      "guideline_id": "guide_456",
      "guideline_version_id": "guide_ver_789"
    }
  ],
  "additional_guidance": "Focus on warmth and family themes"
}
```

**Response:**
```json
{
  "campaign_id": "camp_321",
  "name": "Q4 Holiday Campaign",
  "status": "DRAFT",
  "created_at": "2025-09-20T11:00:00Z"
}
```

### Update Campaign

Modify campaign details or asset/guideline assignments.

**Endpoint:** `PUT /v1/campaigns/{campaign_id}`

**Request Body:**
```json
{
  "name": "Updated Campaign Name",
  "assets_config": [
    {
      "asset_version_id": "asset_ver_102",
      "guideline_version_ids": ["guide_ver_789", "guide_ver_790"]
    }
  ]
}
```

**Response:**
```json
{
  "campaign_id": "camp_321",
  "name": "Updated Campaign Name",
  "status": "DRAFT",
  "updated_at": "2025-09-21T10:00:00Z"
}
```

### Evaluate Campaign

Trigger AI evaluation of campaign assets against guidelines.

**Endpoint:** `POST /v1/campaigns/{campaign_id}/evaluate`

**Request Body (optional):**
```json
{
  "evaluation_mode": "FULL",
  "priority": "HIGH"
}
```

**Response:**
```json
{
  "report_id": "report_654",
  "campaign_id": "camp_321",
  "status": "PROCESSING",
  "message": "Evaluation started",
  "estimated_completion": "2025-09-21T15:05:00Z"
}
```

### Update Campaign Status

Update the status of a campaign (e.g., submit for approval).

**Endpoint:** `PATCH /v1/campaigns/{campaign_id}/status`

**Request Body:**
```json
{
  "campaign_status": "PENDING_APPROVAL"
}
```

**Response:**
```json
{
  "campaign_id": "camp_321",
  "status": "PENDING_APPROVAL",
  "last_updated": "2025-09-21T16:00:00Z"
}
```

### List Campaigns

Get campaigns with filtering options.

**Endpoint:** `GET /v1/campaigns`

**Query Parameters:**
- `status`: Filter by status (optional)
- `creator`: Filter by creator alias (optional)
- `created_after`: ISO timestamp (optional)
- `created_before`: ISO timestamp (optional)
- `page`: Page number (default: 1)
- `limit`: Items per page (default: 20)

**Response:**
```json
{
  "items": [
    {
      "campaign_id": "camp_321",
      "name": "Q4 Holiday Campaign",
      "status": "PENDING_APPROVAL",
      "creator_alias": "marketing_team",
      "asset_count": 15,
      "latest_score": 82.5,
      "created_at": "2025-09-20T11:00:00Z"
    }
  ],
  "total": 12,
  "page": 1,
  "limit": 20
}
```

## Reports

### Get Report

Retrieve evaluation report details.

**Endpoint:** `GET /v1/reports/{report_id}`

**Response:**
```json
{
  "report_id": "report_654",
  "campaign_id": "camp_321",
  "status": "COMPLETED",
  "created_at": "2025-09-21T15:00:00Z",
  "completed_at": "2025-09-21T15:05:00Z",
  "summary_analytics": {
    "overall_alignment_score": 82.5,
    "total_assets": 15,
    "assets_passed": 8,
    "assets_with_warnings": 5,
    "assets_with_blockers": 2
  },
  "asset_evaluations": [
    {
      "asset_version_id": "asset_ver_101",
      "asset_name": "Hero Banner",
      "alignment_score": 75.0,
      "status": "WARNING",
      "summary_feedback": "Minor color palette issues",
      "criterion_results": [
        {
          "criterion_id": "crit_001",
          "criterion_name": "Logo Usage",
          "score": 100,
          "status": "PASSED",
          "feedback": "Logo correctly placed"
        }
      ]
    }
  ]
}
```

### Export Report

Export report in various formats.

**Endpoint:** `GET /v1/reports/{report_id}/export`

**Query Parameters:**
- `format`: "PDF", "CSV", or "JSON" (default: "PDF")

**Response:** File download with appropriate content-type

## Error Codes

| Code | Description |
|------|-------------|
| `INVALID_REQUEST` | Request validation failed |
| `RESOURCE_NOT_FOUND` | Requested resource doesn't exist |
| `UNAUTHORIZED` | Authentication required |
| `FORBIDDEN` | Insufficient permissions |
| `CONFLICT` | Resource state conflict |
| `RATE_LIMITED` | Too many requests |
| `INTERNAL_ERROR` | Server error |
| `SERVICE_UNAVAILABLE` | Temporary service issue |

## Rate Limiting

- **Default limit**: 100 requests per minute per user
- **Video generation**: 10 requests per hour
- **Image generation**: 30 requests per hour
- **Evaluation**: 20 requests per hour

Headers included in responses:
- `X-RateLimit-Limit`: Request limit
- `X-RateLimit-Remaining`: Remaining requests
- `X-RateLimit-Reset`: Reset timestamp

## Pagination

Standard pagination parameters:
- `page`: Page number (starts at 1)
- `limit`: Items per page (max 100)

Response includes:
- `total`: Total number of items
- `page`: Current page
- `limit`: Items per page
- `has_next`: Boolean for next page
- `has_prev`: Boolean for previous page

## Webhooks (Future)

Planned webhook events:
- `asset.created`
- `asset.version.created`
- `campaign.evaluated`
- `campaign.approved`
- `campaign.rejected`

## SDK Support (Future)

Planned SDK languages:
- Python
- TypeScript/JavaScript
- Go
- Java