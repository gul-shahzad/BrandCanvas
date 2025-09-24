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

1. **Define Guidelines** - Upload brand documents and refine AI-extracted criteria
2. **Create Assets** - Generate images, text, and videos using generative AI
3. **Build Campaigns** - Associate specific assets with relevant guidelines
4. **Evaluate Alignment** - Run AI-powered assessments to score brand compliance
5. **Iterate & Improve** - Edit assets based on feedback and create new versions
6. **Submit for Approval** - Route campaigns through review workflow

## Features

- **Multi-modal Asset Generation** - Create images (Imagen 4) and videos (Veo 3) with AI
- **Brand Guideline Management** - Upload PDFs and extract evaluation criteria automatically
- **Campaign Organization** - Group assets and link them to specific brand guidelines
- **AI-Powered Evaluation** - Automated assessment with detailed scoring and feedback
- **Version Control** - Track all iterations of assets with full version history
- **Approval Workflow** - Submit campaigns for review with status tracking
- **Real-time Preview** - Live display of generated content with refinement options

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
- Access to GCP project with appropriate permissions

### Quick Start

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd brand-canvas
   ```

2. **Set up authentication**
   ```bash
   make auth
   ```

3. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

4. **Run the application**
   ```bash
   make run
   ```

The application will be available at `http://localhost:3000` (frontend) and `http://localhost:8000` (API).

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

# Impersonate service account (if needed)
gcloud auth application-default login \
  --impersonate-service-account <SERVICE_ACCOUNT_NAME>@$PROJECT_ID.iam.gserviceaccount.com
```

#### Environment Variables

Create a `.env` file with the following configuration:

```env
# GCP Configuration
PROJECT_ID=your-project-id
BUCKET_NAME=your-bucket-name
SERVICE_ACCOUNT=your-service-account@project.iam.gserviceaccount.com

# AI Models
GEMINI_MODEL=gemini-2.5-pro
IMAGEN_MODEL=imagen-4
VEO_MODEL=veo-3

# Database
# Firestore is used as the primary database (configured via GCP project)

# Application
ENVIRONMENT=development
DEBUG=true
```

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
│   ├── services/        # Business logic services
│   ├── models/          # Data models
│   ├── image/           # Image generation service
│   ├── video/           # Video generation service
│   └── evaluation/      # Evaluation engine
├── frontend/            # React frontend application
│   ├── src/
│   │   ├── components/  # Reusable components
│   │   ├── pages/      # Page components
│   │   ├── services/   # API client services
│   │   └── utils/      # Utility functions
│   └── public/         # Static assets
├── docs/               # Technical documentation
├── tests/              # Test suites
├── scripts/            # Utility scripts
└── Makefile           # Development commands
```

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
