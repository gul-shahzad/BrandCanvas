# Brand Aligner 2
This is the codebase for the BrandAligner 2.0 project.

## User Stories and Requirements

- **User Story 1: Create media content (image, video) with brand alignment assistance**: As a marketer, I want to generate image and videos aligned with brand guidelines
- **User Story 2: Add content/assets to campaign and have a “Campaign view”**: As a marketer, I want to group my assets into campaigns, and have a Campaign View where I see all the assets in a campaign and the overall brand alignment score
- **User Story 3: Produce a brand alignment report**: As a marketer, I want to upload an existing asset and assess brand alignment based on my company's guidelines
- **User Story 4: Use AI to improve asset alignment (text revision, precise image editing, video remake)**: As a marketer, I want to one-click regenerate assets (image, video) that do not follow brand guidelines

**High-level requirements (to be refined)**:
A web app Marketers can use to create media content (image and video) using Google Cloud's generative media models (Gemini 2.5, Imagen 4, Veo 3), in such a way that the content is aligned to brand guidelines of their organization.

- Users will be able to upload their brand guidelines as PDF (or input text). Guidelines can have categories (e.g. Linkedin, TikTok) which users can create. A brand guidelines can have multiple categories.
- Users should also be able to upload existing assets (image, video, text - including the ability to provide a public link to a webpage, e.g. blog article) and have an alignment score produced by Gemini for each of the guideline(s) that the user selected.
- The alignment score criteria (rubrics) should be inferred from the guidelines and created by Gemini, but should be editable by users.
- When creating an asset, users can tag the asset and/or add it to a campaign
- When creating an image, users provide text and optionally up to 4 images as input. Users can specify the resolution and aspect ratio.Ple
- When creating a video, users provide text and optionally 1 image as start frame and/or 1 image as end frame. Users can specify resolution and whether or not to include audio in the generated video.
- After creating an image, users should be able to refine (i.e. re-generate) the image by prompting for edits, without leaving the page or breaking the workflow.
- Users can download assets.
- Users can create campaigns and add assets to it. A campaign has a title, description, goal, start date, and end date.
- Users can view all assets in an "Assets" page in a grid view, with thumbnails shown for each asset. Users should be able to filter assets by tags and/or campaigns.
- Users can view all Campaigns in an Campaign page. Selecting a campaign allows users to see all assets associated with the Campaign and create an alignment report for the Campaign which runs against all assets and produce both per-asset scores and an aggregate, average score.
- Assets with low alignment score should have a "re-generate using AI" button that will prompt the corresponding media model (image, video) to regenerate it.

## Design
## **1\. System Overview**

**Brand Aligner** is a GenAI-powered platform designed to help marketing teams create, manage, and assess creative assets against brand guidelines. The system is composed of four primary components: **Assets**, **Guidelines**, **Campaigns**, and **Reports**.

The core workflow is as follows:

1. A user defines **Guidelines** by uploading documents and refining AI-extracted criteria.
2. Users create **Assets** (images, text, videos) using generative AI.
3. A **Campaign** is created, associating specific Assets with relevant Guidelines.
4. An evaluation is triggered, generating a **Report** that scores each asset's brand alignment.
5. Users can then edit assets based on the report feedback, creating new asset versions, and re-run the evaluation.
6. Campaign can be submitted for review by peers / management

---

## **2\. Core Components & Data Models**

Below are the JSON payloads for the primary resources.

### **2.1 Asset**

To handle asset editing and versioning, an **Asset** is split into two related objects: AssetGroup and AssetVersion. The AssetGroup is the parent container for a single creative concept, while AssetVersion represents each specific iteration of that creative.

#### **AssetGroup**

A container for all versions of a single asset.

JSON

```

{
  "asset_group_id": "asset_grp_1a2b3c",
  "name": "Summer Sale Banner",
  "creator_alias": "marketing_team_1",
  "category": "LINKEDIN_POST", // Enum: IMAGE, VIDEO, TEXT, BLOG_POST, EMAIL
  "created_at": "2025-09-15T10:00:00Z",
  "active_version_id": "asset_ver_xyz987" // Points to the current active version
}

```

#### **AssetVersion**

A specific instance of an asset. Editing an asset creates a new AssetVersion.

JSON

```

{
  "asset_version_id": "asset_ver_xyz987",
  "asset_group_id": "asset_grp_1a2b3c",
  "version_number": 2,
  "status": "ACTIVE", // Enum: ACTIVE, ARCHIVED
  "description": "Second iteration with adjusted logo placement.",
  "asset_uri": "https://storage.googleapis.com/brand-aligner/summer_banner_v2.png",
  "thumbnail_uri": "https://storage.googleapis.com/brand-aligner/summer_banner_v2_thumb.png",
  "asset_format": "PNG", // e.g., PNG, MP4, TXT
  "created_at": "2025-09-16T14:30:00Z",
  "source_prompt": "A bright and sunny beach scene with our new product. Logo in top right. Version with more vibrant colors."
}

```

---

### **2.2 Guideline**

Defines the rules and criteria for brand alignment. Guidelines are versioned to track changes over time.

JSON

```

{
  "guideline_id": "guide_4d5e6f",
  "guideline_version_id": "guide_ver_7g8h9i", // Active version of the guideline
  "name": "Core Visual Identity Guide 2025",
  "description": "Guidelines for all external marketing visuals.",
  "file_uri": "https://storage.googleapis.com/brand-aligner/guides/visual_identity_2025.pdf",
  "applicable_categories": ["IMAGE", "VIDEO", "LINKEDIN_POST"],
  "created_at": "2025-09-10T09:00:00Z",
  "criteria": [
    {
      "criterion_id": "crit_logo_usage",
      "name": "Logo Usage",
      "criterion_value": "Images should always have the official company logo. It should not be stretched, recolored, or obscured. The logo must maintain a clear space of at least 10% of the asset's width from the edges.",
      "severity": "BLOCKER" // Enum: BLOCKER, WARNING
    },
    {
      "criterion_id": "crit_color_palette",
      "name": "Color Palette",
      "criterion_value": "Our dominant colors must adhere to the approved brand palette (primary: #0A2342, secondary: #FFFFFF, accent: #2CA58D)?",
      "severity": "WARNING"
    }
  ]
}

```

---

### **2.3 Campaign**

A campaign links specific asset versions to guideline versions for evaluation.

JSON

```

{
  "campaign_id": "camp_j1k2l3",
  "name": "Q4 Holiday Push",
  "creator_alias": "social_media_manager",
  "status": "PENDING_APPROVAL", // Enum: DRAFT, PENDING_APPROVAL, APPROVED, REJECTED
  "created_at": "2025-09-20T11:00:00Z",
  "updated_at": "2025-09-21T15:00:00Z",
  "latest_report_id": "report_m4n5o6",
  "assets_config": [
    {
      "asset_version_id": "asset_ver_xyz987",
      "guideline_version_ids": ["guide_ver_7g8h9i", "guide_ver_1a2b3c"]
    },
    {
      "asset_version_id": "asset_ver_abc123",
      "guideline_version_ids": ["guide_ver_7g8h9i"]
    }
  ]
}

```

---

### **2.4 Report**

Contains the results of a campaign evaluation. It's immutable and linked to the specific asset\_version\_ids and guideline\_version\_ids used at the time of the run.

JSON

```

{
  "report_id": "report_m4n5o6",
  "campaign_id": "camp_j1k2l3",
  "created_at": "2025-09-21T15:00:00Z",
  "summary_analytics": {
    "overall_alignment_score": 82.5,
    "total_assets": 15,
    "assets_with_blockers": 2,
    "assets_with_warnings": 5
  },
  "asset_evaluations": [
    {
      "asset_version_id": "asset_ver_xyz987",
      "alignment_score": 75.0,
      "status": "WARNING", // Enum: PASSED, WARNING, BLOCKED
      "summary_feedback": "Asset has minor color palette deviations. Logo usage is correct.",
      "criterion_results": [
        {
          "criterion_id": "crit_logo_usage",
          "guideline_version_id": "guide_ver_7g8h9i",
          "score": 100,
          "status": "PASSED",
          "feedback": "Official logo is correctly placed and clear."
        },
        {
          "criterion_id": "crit_color_palette",
          "guideline_version_id": "guide_ver_7g8h9i",
          "score": 50,
          "status": "WARNING",
          "feedback": "The background color #87CEEB is not part of the approved secondary or accent palettes."
        }
      ]
    }
  ]
}

```

---

## **3\. API Endpoints**

The API follows RESTful conventions.

### **Asset Management**

* POST /v1/assets/generate: Creates a new AssetGroup and its first AssetVersion.
  * **Body**: { "name": "...", "category": "...", "prompt": "..." }
* POST /v1/assets/upload: Uploads a file to create a new AssetGroup and AssetVersion.
  * **Form Data**: file, name, category
* POST /v1/assets/groups/{asset\_group\_id}/versions: Creates a new AssetVersion for an existing asset (the "Edit" flow).
  * **Body**: { "source\_prompt": "...", "source\_version\_id": "asset\_ver\_..." }
* GET /v1/assets/groups: Lists all AssetGroups with their active versions.
* GET /v1/assets/groups/{asset\_group\_id}/versions: Lists all AssetVersions for a given group.

### **Video Generation**

* POST /v1/videos: Creates a new video using Google Veo 3.0.
  * **Body**: 
    ```json
    {
      "prompt": "Description of the video",
      "negative_prompt": "What to avoid (optional)",
      "aspect_ratio": "16:9", // Options: "16:9", "9:16", "1:1", "4:3"
      "resolution": "1080p", // Options: "720p", "1080p"
      "duration_seconds": 8, // Currently fixed at 8 seconds
      "include_audio": false,
      "output_format": "MP4", // Options: "MP4", "WEBM"
      "start_frame": "base64_encoded_image (optional)",
      "end_frame": "base64_encoded_image (optional)",
      "guideline_ids": ["guide_id_1", "guide_id_2"] // Optional
    }
    ```
  * **Response**: Returns operation ID for polling and video metadata
  * **Features**:
    - Text-to-video generation
    - Image-to-video with start/end frame conditioning
    - Uses Gemini 2.5 Pro for end frame analysis when both frames provided
    - Automatic prompt enhancement based on frame images

* POST /v1/videos/edits: Creates a video edit (placeholder for future implementation).
  * **Body**: { "source_video": "base64_encoded_video", "instruction": "Edit instructions" }

* GET /v1/videos/operations/{operation_id}: Gets video generation operation status.
  * **Response**: Returns operation status and video URIs when complete
  * **Polling**: Frontend polls this endpoint until video is ready

* GET /v1/videos/{video_path}/stream: Gets video stream from Google Cloud Storage.
  * Acts as a proxy to serve videos without requiring public GCS access
  * Returns video with appropriate headers for browser playback

* GET /v1/video/health: Health check for video service.

### **Guideline Management**

* POST /v1/guidelines: Creates a new Guideline from a PDF upload. The backend AI service will parse it and return a draft guideline with extracted criteria.
* PUT /v1/guidelines/{guideline\_id}: Updates a guideline, creating a new guideline\_version. The body contains the full Guideline object with edits.
* GET /v1/guidelines: Lists all available guidelines.

### **Campaign & Report Management**

* POST /v1/campaigns: Creates a new campaign in DRAFT status.
  * **Body**: { "name": "...", "assets\_config": \[...\] }
* PUT /v1/campaigns/{campaign\_id}: Updates a campaign (e.g., add/remove assets).
* POST /v1/campaigns/{campaign\_id}/evaluate: Triggers the AI evaluation. This is an asynchronous call that creates a Report object.
  * Returns a report\_id that can be polled for status.
* GET /v1/reports/{report\_id}: Retrieves the evaluation report.
* POST /v1/campaigns/{campaign\_id}/submit: Submits a campaign for approval. Changes status to PENDING\_APPROVAL.

---

## **4\. Video Service Architecture**

### **Overview**

The video service leverages Google's Veo 3.0 API for video generation and Gemini 2.5 Pro for intelligent frame analysis. It supports both text-to-video and image-to-video generation with advanced conditioning capabilities.

### **Key Components**

#### **VideoService (backend/video/service.py)**
- **Configuration**: Uses VideoServiceConfig with model, safety, and storage settings
- **API Clients**: Initializes Google GenAI client for both Veo and Gemini models
- **Generation Methods**:
  - `generate()`: Main entry point that routes to text or image-to-video generation
  - `_generate_text_to_video()`: Creates videos from text prompts only
  - `_generate_image_to_video()`: Creates videos using frame images as conditioning
  - `check_video_operation_status()`: Polls Veo API for generation status

#### **Frame Processing**
- **Start Frame**: Used as primary conditioning image for video generation
- **End Frame**: Analyzed by Gemini to extract visual details and enhance prompts
- **Gemini Integration**: 
  - Analyzes end frame to understand desired final state
  - Generates detailed descriptions of visual elements
  - Enhances prompts with transition instructions

#### **Storage Integration**
- Videos stored in Google Cloud Storage (GCS)
- Automatic thumbnail generation
- Signed URLs for secure access
- Proxy endpoint for streaming without public GCS access

### **Video Generation Flow**

1. **Request Processing**:
   - Parse incoming request with prompt and optional frame images
   - Decode base64 frame data if provided
   - Map aspect ratios and resolutions to Veo-supported formats

2. **Frame Analysis** (if end frame provided):
   - Send end frame to Gemini for analysis
   - Extract colors, objects, composition, lighting
   - Generate transition instructions

3. **Prompt Enhancement**:
   - Combine user prompt with frame analysis
   - Add negative prompts if specified
   - Include brand guideline context if provided

4. **Video Generation**:
   - Submit to Veo 3.0 with conditioning image
   - Receive operation ID for tracking
   - Store in active operations map

5. **Status Polling**:
   - Frontend polls status endpoint
   - Check operation completion
   - Return video URIs when ready

6. **Delivery**:
   - Generate signed URLs for video access
   - Provide proxy streaming endpoint
   - Return metadata for frontend display

---

## **5\. Key Architectural Flows**

### **Flow 1: New Campaign Evaluation**

1. **User Creates Campaign**: Frontend sends POST /v1/campaigns with a name and an assets\_config array, mapping asset\_version\_ids to guideline\_version\_ids.
2. **User Runs Evaluation**: Frontend sends POST /v1/campaigns/{id}/evaluate.
3. **Backend Process**:
   * The API validates the request and queues an evaluation job.
   * A new Report object is created with a PROCESSING status.
   * For each asset in assets\_config, the evaluation service fetches the asset data and the specified guideline criteria.
   * The GenAI model is called with the asset and the evaluation\_prompt for each criterion.
   * Results are collected, scores are calculated, and the Report object is updated with the final data and a COMPLETED status.
4. **User Views Report**: Frontend polls and then retrieves the final results via GET /v1/reports/{report\_id}.

### **Flow 2: Editing an Asset from a Report**

1. **User Clicks "Edit"**: In the report view, the user decides to edit an asset (asset\_version\_id: asset\_ver\_xyz987).
2. **Frontend Action**: The frontend initiates the asset creation flow but passes the original asset's data and the AI feedback as context.
3. **User Creates New Version**: The user modifies the prompt (e.g., "Change the background to an approved brand color") and submits. The frontend sends POST /v1/assets/groups/{asset\_group\_id}/versions with the new prompt.
4. **Backend Process**:
   * A new AssetVersion (asset\_ver\_new456) is created with version\_number incremented and status: ACTIVE.
   * The previous version (asset\_ver\_xyz987) has its status changed to ARCHIVED.
   * The AssetGroup's active\_version\_id is updated to asset\_ver\_new456.
5. **Campaign Update**: The user updates the campaign to use the new version. The frontend sends PUT /v1/campaigns/{id} with the updated assets\_config reflecting the new asset\_version\_id.
6. **Re-evaluation**: The user can now re-run the campaign evaluation to get an updated report.



## **6\. Frontend Pages**

### **Generate Page (/dashboard/generate)**

The Generate page is the central hub for creating AI-powered content including images and videos.

#### **Features:**

* **Content Type Selection**: Toggle between Image and Video generation modes
* **Prompt Input**: Text area for describing the desired content
* **Image Upload for Conditioning**: 
  - For images: Upload reference images for style guidance
  - For videos: Upload start frame and/or end frame images for image-to-video generation
* **Configuration Options**:
  - **Image Mode**: 
    - Resolution: 1024x1024, 2048x2048
    - Aspect ratio controlled by resolution
  - **Video Mode**:
    - Resolution: 720p (HD), 1080p (Full HD)  
    - Duration: 8 seconds (currently fixed due to API limitations)
    - Aspect ratio: Automatically determined by frame images or defaults to 16:9
* **Live Preview**: Real-time display of generated content
* **Refinement Features**:
  - **Image Refinement**: Input box appears after generation to refine with additional prompts
  - **Video Refinement**: Similar refinement box for videos to regenerate with modifications
  - Press Enter or click the wand button to apply refinements
* **Action Buttons**:
  - Generate: Creates new content based on inputs
  - Start Over: Clears current generation and inputs
  - Add to Assets: Saves generated content to the assets library (video only)

#### **Technical Implementation:**

* **State Management**: React hooks manage generation state, polling status, and refinement prompts
* **API Integration**: 
  - Images use direct API calls with immediate response
  - Videos use asynchronous generation with polling mechanism
* **Frame Processing**: Base64 encoding/decoding for image uploads
* **Video Playback**: Uses proxy URLs through backend for secure GCS streaming
* **Error Handling**: Comprehensive error logging for video playback issues

### **Assets Page (/dashboard/assets)**

Displays all generated and uploaded assets in a grid view with filtering capabilities.

### **Campaigns Page (/dashboard/campaigns)**

Manages marketing campaigns and associates assets with brand guidelines for evaluation.

### **Guidelines Page (/dashboard/guidelines)**

Upload and manage brand guidelines that are used for asset alignment scoring.

## Getting Started
To contribute to the project, use GCP project ID `brand-aligner-2` (in vdantas@ Argolis org - you will need a user).

1. Authenticate using gcloud
```
make auth
```

2. (Optional) Create gcloud config
```
gcloud config set project brand-aligner-2
gcloud auth application-default set-quota-project brand-aligner-2
gcloud config configurations create brandaligner
```

Also, impersonate the service account which will be used to sign google cloud URLs, so that you don't have to download keys locally:

```
gcloud auth application-default login --impersonate-service-account brand-aligner-sa@brand-aligner-2.iam.gserviceaccount.com
```

Later, you can then just run:
```
gcloud config configurations activate brandaligner
```

3. To run the app:
```
cp .env.example .env # Edit values if needed
make run
```

4. We're using ruff for formatting and linting. Before commits, run:
```
make format
make lint
```

5. We're using pytest for unit testing. After creating tests for your features, run:
```
make test
```

## Testing with cURL

Once the server is running (`make run`), you can use the following `curl` commands to test the API endpoints.

### 1. Create a Campaign

This command creates a new campaign with a sample asset and guideline.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/campaigns \
-H "Content-Type: application/json" \
-d '{ \
    "name": "Boat Ad Campaign", \
    "description": "A campaign for boat advertisements.", \
    "assets": [ \
        { \
            "id": "group-1", \
            "name": "Boat Ad Campaign", \
            "category": "Marketing Imagery", \
            "active_version": { \
                "id": "version-1", \
                "source_prompt": "A photo of boats in a harbor.", \
                "gcs_path": "gs://cloud-samples-data/generative-ai/image/boats.jpeg", \
                "url": "http://example.com/temp-url", \
                "thumbnail_url": "http://example.com/temp-thumbnail-url", \
                "source_version_id": null, \
                "created_at": "2025-09-02T10:00:00.000Z" \
            }, \
            "versions": [], \
            "created_at": "2025-09-02T10:00:00.000Z" \
        } \
    ], \
    "guidelines": [ \
        { \
            "guideline_id": "guideline-1", \
            "guideline_version_id": "gv-1", \
            "name": "Core Visual Elements", \
            "description": "Guidelines for required visual elements.", \
            "file_uri": "http://example.com/guideline.pdf", \
            "applicable_categories": [ \
                "IMAGE" \
            ], \
            "criteria": [ \
                { \
                    "criterion_id": "crit-1", \
                    "name": "Must Contain Boats", \
                    "criterion_value": "The image must prominently feature one or more boats.", \
                    "severity": "BLOCKER" \
                }, \
                { \
                    "criterion_id": "crit-2", \
                    "name": "Daylight Setting", \
                    "criterion_value": "The image must be set during the daytime.", \
                    "severity": "WARNING" \
                } \
            ], \
            "created_at": "2025-09-02T10:00:00.000Z" \
        } \
    ], \
    "additional_guidance": "Avoid overly saturated colors. The mood should be calm and serene." \
}'
```

The server will respond with the created campaign object. Look for the `"campaign_id"` in the response. You'll need it for the next step.

### 2. Evaluate a Campaign

This command triggers the evaluation for the campaign you just created. Replace `{campaign_id}` with the actual ID from the previous step's response.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/campaigns/{campaign_id}/evaluate
```

The server will respond with a detailed evaluation report.
