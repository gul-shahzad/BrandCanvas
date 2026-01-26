# Brand Canvas (aka Brand Aligner 2.0)

A GenAI-powered fullstack web application that helps marketing teams create, manage, and assess creative assets against brand guidelines using Google Cloud's generative AI models.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Documentation](#documentation)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Quick Start](#quick-start)
  - [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [Testing](#testing)
- [Contributing](#contributing)

## Overview

Brand Canvas is a comprehensive platform designed to streamline the creation and management of brand-aligned marketing assets. The system leverages Google's latest generative AI models (Gemini 2.5, Imagen 4, Veo 3) to generate, evaluate, and refine creative content against established brand guidelines.

### Core Workflow

1. **Define Guidelines** - Upload brand documents or manually define criteria to refine AI-extracted rules
2. **Create Assets** - Generate images, text, and videos using generative AI
3. **Build Campaigns** - Associate specific assets with relevant guidelines
4. **Evaluate Alignment** - Run AI-powered assessments to score brand compliance
5. **Iterate & Improve** - Edit assets based on feedback and create new versions
6. **Submit for Approval** - Route campaigns through review workflow

## Features

- **Multi-modal Asset Generation** - Create images (Imagen 4) and videos (Veo 3) with AI
- **Brand Guideline Management** - Upload PDFs and extract evaluation criteria automatically or create guidelines manually
- **Campaign Organization** - Group assets and link them to specific brand guidelines
- **Bulk Asset Upload** - Drag-and-drop support for uploading multiple assets with auto-categorization
- **AI-Powered Evaluation** - Automated assessment with detailed scoring and feedback
- **Version Control** - Track all iterations of assets with full version history
- **Approval Workflow** - Submit campaigns for review with status tracking
- **Real-time Preview** - Live display of generated content with refinement options
- **Enterprise Security** - IAP-protected frontend with service-to-service authentication

## Documentation

Detailed technical documentation is available in the `/docs` directory:

- **[API Reference](docs/api-reference.md)** - Complete REST API documentation
- **[Data Models](docs/data-models.md)** - Detailed data model specifications
- **[Architecture](docs/architecture.md)** - System architecture and technical design
- **[Frontend Guide](docs/frontend.md)** - Frontend implementation details
- **[Deployment Guide](docs/deployment.md)** - Production deployment instructions

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js 16+
- Google Cloud SDK (`gcloud`)
- Terraform 1.0+
- jq (JSON processor)
- Access to GCP project with appropriate permissions
- (Optional) `psql` client for local database access

### Fresh Deployment (New Project)

For a brand new deployment on GCP, use the automated bootstrap script:

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd <repository>
   ```

2. **Authenticate and set up gcloud**
   ```bash
   make auth # Will run gcloud auth login --update-adc
   gcloud config set project <your-project-id>
   gcloud auth application-default set-quota-project <your-project-id>
   ```

3. **Run the bootstrap script**
   ```bash
   ./bootstrap.sh
   ```

   The bootstrap script will:
   - Check for required tools (gcloud, terraform, jq)
   - Prompt for GCP project configuration
   - Create necessary GCP resources (service accounts, buckets, IAM policies)
   - Provision a **Cloud SQL for PostgreSQL** for secure, compliant data storage
   - Generate configuration files:
     - `terraform/terraform.tfvars` - Terraform variables
     - `terraform/backend.tf` - State backend configuration
     - `cloudbuild.yaml` - Cloud Build deployment config
     - `gcs-cors.json` - GCS CORS configuration
     - `.env` - Backend environment variables
   - Initialize Terraform
   - Deploy infrastructure and services

4. **(Optional) Deploy the application manually**
   The bootstrap script will do these steps, but in case you prefer to run them manually (or, for subsequent deploys after changes):

   ```bash
   # Apply Terraform configuration
   cd terraform && terraform apply

   # Deploy via Cloud Build (using the service account created by bootstrap)
   gcloud beta builds submit \
     --config=cloudbuild.yaml \
     --service-account=projects/YOUR_PROJECT_ID/serviceAccounts/brand-canvas-build-sa@YOUR_PROJECT_ID.iam.gserviceaccount.com
   ```

   Replace `YOUR_PROJECT_ID` with your actual GCP project ID.

5. **Configure IAP (if using Identity-Aware Proxy)**
   - Follow the post-deployment instructions printed by bootstrap.sh
   - Add authorized users in the GCP Console

### Clean Up Deployment

To remove all generated configuration files (for a fresh re-deployment):

```bash
./scripts/cleanup.sh
```

This will remove:
- All configuration files generated by bootstrap.sh
  - `terraform/terraform.tfvars`
  - `terraform/backend.tf`
  - `cloudbuild.yaml`
  - `gcs-cors.json`
  - `.env`
- Terraform initialization files
  - `terraform/.terraform/` directory
  - `terraform/.terraform.lock.hcl`
- Backup files created during re-runs

**Note**: This does NOT delete GCP resources. To remove cloud infrastructure, run the following:
```bash
cd terraform && terraform destroy
```

(You should run `terraform destroy` BEFORE the cleanup script, so you don't lose the terraform state and variables information)

### Local Development Setup

For local development (without deploying to GCP):

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd <repository>
   ```

2. **Authenticate**
   ```bash
   make auth
   ```

   **Note for PostgreSQL Users:** If you are using Cloud SQL for PostgreSQL with IAM authentication, you must impersonate the service account to access the database from your local machine:
   ```bash
   gcloud auth application-default login --impersonate-service-account=brand-canvas-sa@${PROJECT_ID}.iam.gserviceaccount.com
   ```
   Replace `${PROJECT_ID}` with your GCP project ID (e.g., `fsa-global-ttp`).

3. **Configure environment**
   Backend
   ```bash
   # Edit .env with your configuration
   # The .env file is generated by the bootstrap script
   # Alternatively, copy .env.example
   # Add the following
   AUTH_DISABLED=True
   ```

   Frontend
   ```bash
   # Create a frontend/.env.local to disable auth for local devleopment
   NEXT_PUBLIC_AUTH_DISABLED=true
   ```

4. **Run the application**
   ```bash
   make run
   ```

The application will be available at `http://localhost:3000` (frontend) and `http://localhost:8000` (API).
If you alternatively execute `make dev`, uvicorn will run with the `--reload` feature, allowing you to hot-swap backend changes without requiring a restart.

### Development Setup

#### GCP Configuration

```bash
# Set your project ID
export PROJECT_ID="your-project-id"

# Configure gcloud
gcloud auth login
gcloud config set project $PROJECT_ID
gcloud auth application-default set-quota-project $PROJECT_ID

# Create a configuration profile (optional)
gcloud config configurations create brandcanvas
gcloud config configurations activate brandcanvas

# Impersonate service account
# (Required for local access to Cloud SQL for PostgreSQL with IAM Auth)
gcloud auth application-default login \
  --impersonate-service-account brand-canvas-sa@$PROJECT_ID.iam.gserviceaccount.com
```

#### Environment Variables

The `.env` file is automatically generated by `bootstrap.sh`.

#### Install Dependencies

```bash
# Backend dependencies
uv pip install -r requirements.txt

# Frontend dependencies
cd frontend && npm install
```

## Project Structure

```
brand-canvas/
├── backend/              # FastAPI backend application
│   ├── api/             # API endpoints
│   ├── core/            # Core functionality
│   │   ├── auth.py     # Service-to-service authentication
│   │   ├── config.py   # Configuration management
│   │   ├── database.py # Database connection logic
│   │   ├── repositories.py # Data access layer
│   │   ├── storage.py  # GCS utilities
│   │   └── tables.py   # SQLAlchemy models
│   ├── services/        # Business logic services
│   ├── models/          # Data models
│   ├── image/           # Image generation service
│   ├── video/           # Video generation service
│   └── evaluation/      # Evaluation engine
├── frontend/            # Next.js frontend application
│   └── src/
│       ├── app/
│       │   ├── api/    # Next.js API routes
│       │   │   ├── proxy/  # Backend proxy with auth
│       │   │   └── auth/   # Auth endpoints
│       │   └── dashboard/  # Dashboard pages
│       ├── components/  # Reusable components
│       ├── lib/        # Libraries and utilities
│       │   └── api/    # API client services
│       └── contexts/   # React contexts
├── terraform/           # Infrastructure as Code
├── docs/               # Technical documentation
├── tests/              # Test suites
├── scripts/            # Utility scripts
│   └── cleanup.sh      # Remove generated configs
├── bootstrap.sh        # Automated deployment setup
└── Makefile           # Development commands
```

## Authentication Architecture

Brand Canvas uses a secure service-to-service authentication model:

### Production (Cloud Run)

1. **Frontend Protection**: Frontend is protected with Identity-Aware Proxy (IAP)
   - Users authenticate via Google Sign-In
   - IAP validates user identity and injects headers

2. **Backend Authentication**: Backend validates service account OIDC tokens
   - Frontend runs with a service account identity
   - Proxy route (`/api/proxy/*`) obtains OIDC tokens for backend calls
   - Backend validates tokens and extracts user context

3. **Request Flow**:
   ```
   User → IAP → Frontend → Proxy Route → Backend
                  ↓           ↓
              IAP headers  OIDC token + User context
   ```

### Local Development

- Frontend makes direct API calls to backend (no auth)
- Backend runs in development mode without authentication
- Set `ENVIRONMENT=development` in `.env`

### Key Components

- **`backend/core/auth.py`**: Service-to-service authentication middleware
- **`frontend/src/app/api/proxy/[...path]/route.ts`**: Proxy with OIDC token injection
- **`frontend/src/contexts/AuthContext.tsx`**: Frontend auth state management

## Testing

### Run Tests

```bash
# Run all tests
make test

# Run with coverage
uv run pytest --cov=backend tests/

# Run specific test file
uv run pytest tests/test_image_service.py
```

### Code Quality

```bash
# Format code
make format

# Run linting
make lint

# Run both format and lint
make check
```

### API Testing

You can test the API using the provided cURL examples:

```bash
# Create a campaign
curl -X POST http://localhost:8000/api/v1/campaigns \
  -H "Content-Type: application/json" \
  -d '{"name": "Test Campaign", "description": "Testing"}'

# Trigger evaluation
curl -X POST http://localhost:8000/api/v1/campaigns/{campaign_id}/evaluate
```

See the [API Reference](docs/api-reference.md) for complete endpoint documentation.

## Frontend Pages

The application includes several key pages:

- **Generate** (`/dashboard/generate`) - Create AI-powered images and videos
- **Assets** (`/dashboard/assets`) - Manage all generated and uploaded assets
- **Campaigns** (`/dashboard/campaigns`) - Organize assets and guidelines
- **Guidelines** (`/dashboard/guidelines`) - Upload and manage brand guidelines
- **Reports** (`/dashboard/reports`) - View evaluation results and scores

## Contributing

### Development Workflow

1. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature
   ```

2. **Make changes and test**
   ```bash
   make test
   make format
   make lint
   ```

3. **Commit with conventional commits**
   ```bash
   git commit -m "feat: add new feature"
   ```

4. **Push and create PR**
   ```bash
   git push origin feature/your-feature
   ```

### Code Standards

- **Python**: Use `ruff` for formatting (2 spaces for indentation)
- **TypeScript**: Follow ESLint configuration
- **Testing**: Write tests for new features
- **Documentation**: Update relevant docs for significant changes
- **Security**: Never commit secrets or API keys

### Commit Message Format

Follow conventional commits:
- `feat:` - New feature
- `fix:` - Bug fix
- `docs:` - Documentation changes
- `style:` - Code style changes
- `refactor:` - Code refactoring
- `test:` - Test changes
- `chore:` - Build/config changes

## Support

For questions or issues:
- Check the [documentation](docs/)
- Open an issue on GitHub
- Contact the development team

## License

[License information]

---

For detailed technical information, please refer to the [documentation](docs/).
