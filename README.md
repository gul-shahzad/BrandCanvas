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
- When creating an image, users provide text and optionally up to 4 images as input. Users can specify the resolution and aspect ratio.
- When creating a video, users provide text and optionally 1 image as start frame and/or 1 image as end frame. Users can specify resolution and whether or not to include audio in the generated video.
- After creating an image, users should be able to refine (i.e. re-generate) the image by prompting for edits, without leaving the page or breaking the workflow. 
- Users can download assets.
- Users can create campaigns and add assets to it. A campaign has a title, description, goal, start date, and end date.
- Users can view all assets in an "Assets" page in a grid view, with thumbnails shown for each asset. Users should be able to filter assets by tags and/or campaigns.
- Users can view all Campaigns in an Campaign page. Selecting a campaign allows users to see all assets associated with the Campaign and create an alignment report for the Campaign which runs against all assets and produce both per-asset scores and an aggregate, average score. 
- Assets with low alignment score should have a "re-generate using AI" button that will prompt the corresponding media model (image, video) to regenerate it. 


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
