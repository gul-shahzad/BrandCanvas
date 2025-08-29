# brand-aligner-2
This is the codebase for the BrandAligner 2.0 project. 

## Features

- **User Story 1: Create media content (image, video) with brand alignment assistance**: As a marketer, I want to generate image and videos aligned with brand guidelines
- **User Story 2: Add content/assets to campaign and have a “Campaign view”**: As a marketer, I want to group my assets into campaigns, and have a Campaign View where I see all the assets in a campaign and the overall brand alignment score 
- **User Story 3: Produce a brand alignment report**: As a marketer, I want to upload an existing asset and assess brand alignment based on my company's guidelines
- **User Story 4: Use AI to improve asset alignment (text revision, precise image editing, video remake)**: As a marketer, I want to one-click regenerate assets (image, video) that do not follow brand guidelines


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
