# Architecture

Technical architecture and implementation details for Brand Canvas.

```mermaid
graph TD
    %% Users
    User([User / Marketing Team])

    subgraph GCP [Google Cloud Platform]
        style GCP fill:#f9f9f9,stroke:#333,stroke-width:2px,color:black

        %% Frontend Service
        subgraph FrontendLayer [Frontend Layer]
            style FrontendLayer fill:#e3f2fd,stroke:#1565c0,color:black
            IAP[Identity-Aware Proxy]
            NextJS["Next.js Application<br/>(Cloud Run)"]
            Proxy["API Proxy Route<br/>(BFF Pattern)"]
        end

        %% Backend Service
        subgraph BackendLayer [Backend Layer]
            style BackendLayer fill:#fff3e0,stroke:#ff9800,color:black
            FastAPI["FastAPI Backend<br/>(Cloud Run)"]

            subgraph Services [Services]
                style Services fill:#fff,stroke:#ff9800,stroke-dasharray: 5 5,color:black
                ImageSvc[Image Service]
                VideoSvc[Video Service]
                EvalSvc[Evaluation Service]
                GuideSvc[Guideline Service]
            end
        end

        %% Data & Storage
        subgraph DataLayer [Data Persistence]
            style DataLayer fill:#e8f5e9,stroke:#2e7d32,color:black
            Firestore[("Firestore /<br/>CloudSQL for PostgreSQL")]
            GCS[("Cloud Storage<br/>Media Assets")]
        end

        %% AI Models
        subgraph AILayer [Vertex AI / GenAI]
            style AILayer fill:#f3e5f5,stroke:#7b1fa2,color:black
            Imagen["Imagen 4<br/>(Image Gen)"]
            Veo["Veo 3<br/>(Video Gen)"]
            Gemini["Gemini 2.5 Pro<br/>(Evaluation & Multimodal)"]
        end
    end

    %% Flows
    User -->|"HTTPS (Auth)"| IAP
    IAP -->|Authenticated Request| NextJS

    NextJS -->|Internal API Call| Proxy
    Proxy -->|Service-to-Service OIDC| FastAPI

    %% Backend Internal
    FastAPI --> ImageSvc
    FastAPI --> VideoSvc
    FastAPI --> EvalSvc
    FastAPI --> GuideSvc

    %% Service Integrations
    ImageSvc -->|Generate| Imagen
    ImageSvc -->|Refine/Align| Gemini
    VideoSvc -->|Generate| Veo
    VideoSvc -->|Prompt Enhancement| Gemini
    EvalSvc -->|Assess Alignment| Gemini
    GuideSvc -->|Extract Criteria| Gemini

    %% Data Access
    Services -->|Read/Write| Firestore
    Services -->|Upload/Download| GCS
    NextJS -->|"Load Assets (Signed URLs)"| GCS

    %% Styling for specific nodes
    classDef service fill:#fff,stroke:#333,stroke-width:1px;
    class ImageSvc,VideoSvc,EvalSvc,GuideSvc service;
```

## System Overview

Brand Canvas is a microservices-based application built on Google Cloud Platform, leveraging cutting-edge generative AI models for content creation and evaluation.

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Next.js App   │────▶│  FastAPI Backend │────▶│  Google Cloud   │
│   (Frontend)    │     │    (Python)      │     │    Services     │
└─────────────────┘     └──────────────────┘     └─────────────────┘
                              │                          │
                              ▼                          ▼
                              │
                              ▼
                        ┌──────────────┐          ┌──────────────┐
                        │ Firestore /  │          │  GCS Storage │
                        │  Cloud SQL   │          │ (Media Files)│
                        └──────────────┘          └──────────────┘
```

## Tech Stack

### Frontend
- **Framework**: React 18 with TypeScript (Next.js 15)
- **State Management**: React Context + Hooks
- **Styling**: Tailwind CSS
- **Build Tool**: Next.js (Turbopack)
- **HTTP Client**: Axios / Fetch
- **UI Components**: Radix UI + Lucide React

### Backend
- **Framework**: FastAPI (Python 3.10+)
- **Async Runtime**: Uvicorn with asyncio
- **Package Manager**: UV
- **Code Quality**: Ruff (linting & formatting)
- **Testing**: Pytest with async support
- **API Documentation**: OpenAPI/Swagger (auto-generated)

### Cloud Services
- **Platform**: Google Cloud Platform (GCP)
- **Storage**: Google Cloud Storage (GCS)
- **AI Models**:
  - Gemini 2.5 (text analysis, evaluation & multimodal refinement)
  - Imagen 4 (image generation)
  - Veo 3 (video generation)
- **Authentication**: Google IAM with service accounts + IAP
- **Monitoring**: Cloud Logging & Monitoring

### Database
- **Primary Database**: Firestore (default) or Cloud SQL for PostgreSQL
- **Collections/Tables**: Assets, Guidelines, Campaigns, Reports, Feedback
- **Media Storage**: Google Cloud Storage (GCS) for images, videos, and documents
- **Real-time Updates**: Firestore's real-time synchronization capabilities (if used)

## Service Architecture

### Core Services

#### 1. Asset Service
Manages creation, versioning, and storage of creative assets.

```python
class AssetService:
    - generate_image()
    - generate_video()
    - create_version()
    - archive_version()
    - get_asset_group()
    - list_asset_versions()
```

**Responsibilities:**
- AI model integration for generation
- Version control logic
- Storage management in GCS
- Thumbnail generation
- Metadata extraction

#### 2. Guideline Service
Handles brand guideline management and criteria extraction.

```python
class GuidelineService:
    - create_from_pdf()
    - extract_criteria()
    - update_guideline()
    - get_evaluation_prompts()
```

**Responsibilities:**
- PDF parsing and analysis
- AI-powered criteria extraction
- Version management
- Category mapping

#### 3. Campaign Service
Orchestrates campaigns and asset-guideline relationships.

```python
class CampaignService:
    - create_campaign()
    - update_campaign()
    - submit_for_approval()
    - manage_workflow()
```

**Responsibilities:**
- Campaign lifecycle management
- Asset-guideline mapping
- Approval workflow
- Status transitions

#### 4. Evaluation Service
Performs AI-powered brand alignment assessments.

```python
class EvaluationService:
    - evaluate_campaign()
    - score_asset()
    - generate_feedback()
    - create_report()
```

**Responsibilities:**
- Orchestrating evaluations
- AI model integration for scoring
- Report generation
- Feedback aggregation

#### 5. Storage Service
Handles all file storage operations.

```python
class StorageService:
    - upload_file()
    - download_file()
    - generate_signed_url()
    - delete_file()
```

**Responsibilities:**
- GCS integration
- Signed URL generation
- File organization
- Cleanup operations

## AI Integration

### Image Generation (Imagen 4)

```python
class ImageService:
    def __init__(self):
        self.client = genai.ImageGenerationClient()
        self.model = "imagen-4"

    async def generate(self, request: ImageGenerationRequest):
        # Enhance prompt with brand guidelines
        enhanced_prompt = self._build_brand_aligned_prompt(
            request.prompt,
            request.guideline_ids
        )

        # Generate with Imagen 4
        response = await self.client.generate_images(
            model=self.model,
            prompt=enhanced_prompt,
            negative_prompt=request.negative_prompt,
            number_of_images=1,
            aspect_ratio=request.aspect_ratio
        )

        return self._process_response(response)
```

**Features:**
- Brand-aligned prompt enhancement
- Multiple resolution support
- Negative prompt handling
- Batch generation capability

### Video Generation (Veo 3)

```python
class VideoService:
    def __init__(self):
        self.client = genai.VideoGenerationClient()
        self.gemini = genai.GenerativeModel("gemini-2.5-pro")

    async def generate(self, request: VideoGenerationRequest):
        # Analyze frames with Gemini if provided
        if request.end_frame:
            frame_analysis = await self._analyze_frame(
                request.end_frame
            )
            request.prompt = self._enhance_with_analysis(
                request.prompt,
                frame_analysis
            )

        # Generate with Veo 3
        operation = await self.client.generate_video(
            prompt=request.prompt,
            image_conditioning=request.start_frame,
            video_generation_config=config
        )

        return operation.name
```

**Features:**
- Image-to-video generation
- Frame conditioning
- Gemini-powered frame analysis
- Asynchronous operation tracking

### Evaluation Engine (Gemini 2.5 Pro)

```python
class EvaluationEngine:
    def __init__(self):
        self.model = genai.GenerativeModel("gemini-2.5-pro")

    async def evaluate_asset(
        self,
        asset: Asset,
        criterion: Criterion
    ):
        # Build evaluation prompt
        prompt = self._build_evaluation_prompt(
            asset_content=asset.uri,
            criterion_value=criterion.value,
            evaluation_instructions=criterion.evaluation_prompt
        )

        # Get AI evaluation
        response = await self.model.generate_content_async(
            prompt,
            generation_config={
                "response_mime_type": "application/json",
                "response_schema": EvaluationSchema
            }
        )

        return self._parse_evaluation(response)
```

**Features:**
- Structured output with JSON schema
- Multi-modal evaluation (image + text)
- Confidence scoring
- Evidence extraction

## Data Flow

### Asset Generation Flow

```
User Request → API Gateway → Asset Service
                                 │
                                 ▼
                        Guideline Service
                         (fetch criteria)
                                 │
                                 ▼
                          AI Model (Imagen/Veo)
                                 │
                                 ▼
                          Storage Service
                            (save to GCS)
                                 │
                                 ▼
                            Firestore
                         (save metadata)
                                 │
                                 ▼
                         Response to User
```

### Evaluation Flow

```
Trigger Evaluation → Campaign Service → Evaluation Service
                                              │
                                              ▼
                                    Fetch Assets & Guidelines
                                              │
                                              ▼
                                    ┌─────────────────┐
                                    │  Process Each   │
                                    │  Asset-Guideline│
                                    │   Combination   │
                                    └─────────────────┘
                                              │
                                              ▼
                                     Gemini 2.5 Pro
                                    (parallel evaluation)
                                              │
                                              ▼
                                     Aggregate Scores
                                              │
                                              ▼
                                     Generate Report
                                              │
                                              ▼
                                     Store & Return
```

## Storage Architecture

### Google Cloud Storage Structure

```
<BUCKET_NAME>/
├── assets/
│   ├── images/
│   │   ├── {year}/{month}/{asset_id}.png
│   │   └── {year}/{month}/{asset_id}.jpg
│   ├── videos/
│   │   └── {year}/{month}/{asset_id}.mp4
│   └── documents/
│       └── {year}/{month}/{asset_id}.pdf
├── thumbnails/
│   └── {year}/{month}/{asset_id}_thumb.jpg
├── guidelines/
│   └── {guideline_id}/
│       ├── original.pdf
│       └── extracted_content.json
└── temp/
    └── {session_id}/
        └── {temp_file}
```

### Firestore Collections Structure

```javascript
// Firestore Collections
firestore/
├── asset_groups/
│   └── {asset_group_id}/
│       ├── name: string
│       ├── category: string
│       ├── creator_alias: string
│       ├── active_version_id: string
│       ├── created_at: timestamp
│       └── versions/ (subcollection)
│           └── {version_id}/
│               ├── version_number: number
│               ├── status: string
│               ├── asset_uri: string
│               ├── thumbnail_uri: string
│               ├── source_prompt: string
│               ├── metadata: map
│               └── created_at: timestamp
│
├── guidelines/
│   └── {guideline_id}/
│       ├── name: string
│       ├── description: string
│       ├── file_uri: string
│       ├── active_version_id: string
│       ├── applicable_categories: array
│       ├── created_at: timestamp
│       └── criteria/ (subcollection)
│           └── {criterion_id}/
│               ├── name: string
│               ├── criterion_value: string
│               ├── severity: string
│               └── evaluation_prompt: string
│
├── campaigns/
│   └── {campaign_id}/
│       ├── name: string
│       ├── status: string
│       ├── creator_alias: string
│       ├── latest_report_id: string
│       ├── assets_config: array
│       ├── created_at: timestamp
│       └── updated_at: timestamp
│
└── reports/
    └── {report_id}/
        ├── campaign_id: string
        ├── status: string
        ├── summary_analytics: map
        ├── created_at: timestamp
        ├── completed_at: timestamp
        └── asset_evaluations: array
```

## Security Architecture

### Authentication & Authorization

1. **Service Account Management**
   - Dedicated service accounts per environment
   - Minimal required permissions
   - Regular key rotation

2. **API Security**
   - JWT token authentication
   - Rate limiting per endpoint
   - Request validation & sanitization

3. **Storage Security**
   - Signed URLs with expiration
   - Bucket-level IAM policies
   - Encryption at rest and in transit

### Data Protection

1. **Sensitive Data Handling**
   - No PII in logs
   - Encrypted database connections
   - Secure credential storage

2. **Audit Trail**
   - Immutable report records
   - Version history preservation
   - Activity logging

## Performance Optimization

### Caching Strategy

1. **Application Cache**
   - Redis for session data
   - In-memory cache for guidelines
   - Response caching for reports

2. **CDN Integration**
   - Static asset delivery
   - Thumbnail caching
   - API response caching

### Async Processing

1. **Task Queue**
   - Celery for background jobs
   - Priority queues for evaluations
   - Retry mechanisms

2. **Parallel Processing**
   - Concurrent AI evaluations
   - Batch asset generation
   - Streaming responses

## Monitoring & Observability

### Metrics Collection

```yaml
Key Metrics:
  - API response times
  - AI model latency
  - Error rates by endpoint
  - Storage usage trends
  - Evaluation throughput
```

### Logging Strategy

```python
# Structured logging format
{
    "timestamp": "2025-09-21T10:00:00Z",
    "level": "INFO",
    "service": "evaluation",
    "trace_id": "abc123",
    "message": "Evaluation completed",
    "metadata": {
        "campaign_id": "camp_123",
        "duration_ms": 3200,
        "asset_count": 15
    }
}
```

### Health Checks

- `/health` - Overall system health
- `/ready` - Readiness probe
- `/metrics` - Prometheus metrics

## Deployment Architecture

### Container Strategy

```dockerfile
# Multi-stage build
FROM python:3.10-slim as builder
# Build dependencies

FROM python:3.10-slim
# Runtime with minimal footprint
```

### Environment Configuration

```yaml
Environments:
  Development:
    - Local development
    - Mock AI services available
    - Debug logging enabled

  Staging:
    - Full GCP integration
    - Production-like data
    - Performance testing

  Production:
    - High availability setup
    - Auto-scaling enabled
    - Full monitoring
```

## Scalability Considerations

### Horizontal Scaling

1. **Stateless Services**
   - No server-side sessions
   - Distributed cache
   - Shared storage (GCS)

2. **Load Balancing**
   - Round-robin for API
   - Queue-based for evaluations
   - Geographic distribution

### Vertical Scaling

1. **Resource Optimization**
   - Connection pooling
   - Efficient queries
   - Batch operations

2. **AI Model Optimization**
   - Request batching
   - Model caching
   - Parallel inference

## Future Architecture Enhancements

### Planned Improvements

1. **Multi-region Support**
   - Geographic redundancy
   - Data replication
   - Edge caching

2. **Advanced AI Features**
   - Custom model fine-tuning
   - Real-time collaboration
   - Predictive scoring

3. **Enterprise Features**
   - SSO integration
   - Advanced RBAC
   - API versioning

### Technology Roadmap

- GraphQL API layer
- WebSocket support for real-time updates
- Kubernetes orchestration
- Event-driven architecture with Pub/Sub
