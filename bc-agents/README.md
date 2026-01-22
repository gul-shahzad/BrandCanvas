# Brand Canvas Agents

This directory contains all agents built for Brand Canvas using the Google Agent Developer Kit (ADK).

## Brand Aligner Agent

The Brand Aligner Agent provides an end-to-end workflow for evaluating visual assets (images and videos) against a company's brand guidelines. It operates as a self-contained application where orchestration, evaluation logic, and AI processing run within a single process.

### Architecture & Workflow

The agent utilizes the **Google Agent Developer Kit (ADK)** and follows a sequential chain of specialized agents:

1. **`brand_aligner_agent` (Root/Planner)**:
    * **Role**: Entry point for the user. It handles file uploads, searches for existing files in Google Cloud Storage (GCS), and formulates the execution plan.
    * **Tools**: `save_artifacts_to_gcs_tool`, `search_user_files_tool`, `save_plan_to_state_tool`.
    * **Next Step**: Transitions to the `guideline_processor_agent`.

2. **`guideline_processor_agent`**:
    * **Role**: Iterates through the selected guideline files one by one. It extracts structured criteria from documents (PDF, Markdown, Text).
    * **Tools**: `guideline_processor_tool` (calls `GuidelineService`).
    * **Next Step**: Transitions to the `asset_evaluator_agent`.

3. **`asset_evaluator_agent`**:
    * **Role**: Iterates through the selected asset files (images/videos) one by one. It evaluates each asset against the processed guidelines using a multimodal model.
    * **Tools**: `asset_evaluator_tool` (calls `EvalService`).
    * **Next Step**: Transitions to the `summarizer_agent`.

4. **`summarizer_agent`**:
    * **Role**: Aggregates the results from all evaluations and presents a final summary to the user.

### Services & Logic

* **In-Process Services**: The agent logic relies on `services.py` (`GuidelineService` and `EvalService`), which handle the interactions with Google's generative models (Gemini and Vertex AI Eval SDK).
* **Tools**: Defined in `tools.py`, these bridge the agents to the services and handle state management (reading/writing to GCS).

### Authentication

The agent implements a hybrid authentication strategy in `auth.py`:

* **Gemini Enterprise Mode**: When running within the Gemini Enterprise ecosystem, it utilizes the user's existing session token for seamless authentication.
* **Standalone/ADK Mode**: When running independently, it implements a standard OAuth2 flow, prompting the user to authenticate via Google to access GCS resources.

### State & Artifacts

* **Session State**: Used to pass the plan (file lists), processed guidelines, and evaluation reports between agents.
* **Google Cloud Storage (GCS)**: Acts as the persistent storage layer.
  * User uploads are saved as artifacts.
  * Processed guideline JSONs and Evaluation Report JSONs are stored for audit and retrieval.

## Getting Started

### 1. Prerequisites & Environment Setup

Before running or deploying the agent, you must configure the environment.

1. **Copy the environment template:**

    ```bash
    cp .env.template .env
    ```

2. **Configure `.env`:** Open the newly created `.env` file and fill in the required values (Project ID, Region, GCS Bucket, Model Name, etc.).

### 2. Local Testing (ADK Web Interface)

To test the agent locally using the ADK's built-in web interface:

1. **Install Dependencies:**
    This project uses `uv` for dependency management. The `Makefile` handles the installation.

    ```bash
    make install
    ```

2. **Run the Agent:**
    This starts the agent server and launches the local ADK web UI.

    ```bash
    make run
    ```

    Access the UI at `http://localhost:8080` (or the port specified in the output).

### 3. Deployment to Gemini Enterprise

To deploy the agent to the Gemini Enterprise platform:

1. **Deploy using the Python script:**

    ```bash
    uv run brand_aligner_agent_ae_deploy.py
    ```

### 4. Helper Scripts

The `scripts/` directory contains essential scripts for managing the agent's registration and configuration with Gemini Enterprise.

* **`scripts/config.sh`**: **CRITICAL**. This file contains all the variables required for Gemini Enterprise registration and deployment (e.g., Agent Engine ID, Service Account details). Ensure this is configured correctly before running the registration scripts.
* **`scripts/ge_register.sh`**: Registers the deployed agent with Gemini Enterprise.
* **`scripts/ge_unregister.sh`**: Unregisters the agent from Gemini Enterprise.

## Configuration Reference

The agent relies on the following key environment variables (defined in `.env`):

* `MODEL_NAME`: The name of the generative model to use for agent reasoning and evaluation (e.g., `gemini-1.5-pro-002`).
* `GCS_BUCKET_NAME`: The GCS bucket for storing artifacts and processed files.
* `PROJECT_ID`: The Google Cloud Project ID.
* `LOCATION`: The Google Cloud region (e.g., `us-central1`).
* `AUTH_ID`, `OAUTH_CLIENT_ID`, `OAUTH_CLIENT_SECRET`: Authentication credentials for the OAuth2 flow (if running in standalone mode).
