# Brand Aligner - MCP Backend Service

This directory contains the MCP (Model Context Protocol) backend service for Brand Canvas. It is a FastAPI application that provides specialized, model-driven services to the [Brand Canvas agents](../agents/README.md).

## Overview

The MCP server abstracts the direct interaction with Google's generative models for complex tasks that are central to Brand Canvas workflows. Instead of embedding this logic within the agent, the agent's tools make simple HTTP requests to this server.

## Services

### Guideline Service

- **Source**: `src/guideline_service.py`
- **Description**: This service is responsible for interpreting brand guideline documents. It receives a URI to a document in Google Cloud Storage (GCS) and uses a powerful generative model (Gemini) to analyze its content.
- **Output**: It extracts a structured JSON object from the unstructured document, identifying the guideline's name, description, applicable categories, and a detailed list of specific criteria with their respective severity levels (`BLOCKER` or `WARNING`).

### Evaluation Service

- **Source**: `src/eval_service.py`
- **Description**: This service evaluates a given visual asset (image or video) against a set of structured guidelines and a user prompt. It uses the Vertex AI Evaluation framework to conduct a comprehensive, rubric-based analysis.
- **Process**:
    1. **DSG (Davidsonian Scene Graph) + GQM (General Quality & Mistakes) Evaluation**: First, it assesses prompt fidelity and general technical quality by generating and answering a set of Yes/No questions based on the user's prompt.
    2. **BAS (Brand Alignment Scorecard) Evaluation**: It then generates a second set of Yes/No questions based on the specific brand criteria extracted by the Guideline Service. It answers these questions to determine how well the asset complies with the brand identity.
- **Output**: It returns a detailed `AssetEvaluation` object containing scores and justifications for each criterion.

## API Endpoints

The server exposes the following endpoints:

- `POST /process_guideline`
  - **Purpose**: To process a single brand guideline document.
  - **Request Body**: `GuidelineRequest` containing the `file_uri` (GCS path) and `mime_type`.
  - **Response**: A `Guideline` object with the extracted structured data.

- `POST /evaluate_asset`
  - **Purpose**: To evaluate a single asset against guidelines.
  - **Request Body**: `EvaluationRequest` containing the asset to evaluate, a list of processed `guidelines`, and any `additional_guidance`.
  - **Response**: An `AssetEvaluation` object with the detailed evaluation results.

- `POST /evaluate`
  - **Purpose**: To evaluate a list of assets concurrently.
  - **Response**: A list of `AssetEvaluation` objects.

## Setup and Configuration

### Dependencies

Dependencies are managed with `uv` and are defined in `pyproject.toml`. Install them by running:

```bash
make install
```

### Environment Variables

The server requires the following environment variables to be set.

1. **Create a `.env` file.** Copy the template:

    ```bash
    cp .env.template .env
    ```

2. **Edit the `.env` file.** Open the file and provide values for the following variables:

- `PROJECT_ID`: Your Google Cloud project ID.
- `LOCATION`: The Google Cloud region for the models (e.g., `us-central1`).
- `MODEL_NAME`: The name of the generative model to use (e.g., `gemini-2.5-flash`).

## Running the Server

- **For production:**

    ```bash
    make run
    ```

- **For development (with hot-reloading):**

    ```bash
    make dev
    ```

The server will start on `http://0.0.0.0:8080`.
