# Brand Canvas Agents

This directory contains all agents built for Brand Canvas using the Google Agent Developer Kit (ADK).

## Brand Aligner Agent

The Brand Aligner Agent provides an end-to-end workflow for evaluating visual assets (images and videos) against a company's brand guidelines. It is designed as a self-contained application where all logic for orchestration, evaluation, and AI processing runs within a single process.

### Core Framework & Architecture

- **Google Agent Developer Kit (ADK)**: The foundation for building the agent.
- **Orchestration**: A top-level `OrchestratorAgent` manages the overall flow, conditionally running sub-agents based on the user's request and the current state.
- **Specialized Agents**: The workflow is composed of several `LlmAgent` instances, each with a specific instruction and a set of tools:
    1. **`planner_agent`**: The entry point for user interaction. It determines which guideline and asset files to use and confirms the plan with the user.
    2. **`guideline_processor_agent`**: For each guideline file, this agent calls a tool that uses an in-process `GuidelineService` to extract structured rules from the document.
    3. **`asset_evaluator_agent`**: For each asset file, this agent calls a tool that uses an in-process `EvalService` to perform the evaluation against the guidelines.
    4. **`summarizer_agent`**: After all evaluations are complete, this agent calculates a final summary and presents it to the user.
- **Iteration**: A `CustomLoopAgent` is used to iterate over lists of guidelines and assets, running a specific sub-agent for each item.

### Services & Tools

- **`services.py`**: This file contains the `GuidelineService` and `EvalService` classes. They handle the core logic of processing documents and evaluating assets using Google's generative models (Gemini and the Vertex AI Eval SDK).
- **`tools.py`**: The tools are direct clients of the in-process services, allowing the agent to perform its functions without making external network calls to a backend.

### State & Artifact Management

- The agent's session state is used to pass information between agents (e.g., the list of files to process, the extracted guidelines, and the final evaluation results).
- All user-uploaded files, processed guidelines, and evaluation results are stored as versioned artifacts in Google Cloud Storage (GCS) using the ADK's built-in artifact management system.

## Getting Started

To get started with the agent:

1. **Set up environment variables.** Copy the template file to a new `.env` file:

    ```bash
    cp .env.template .env
    ```

    Then, open `.env` and fill in the required values.

2. **Install dependencies.**

    ```bash
    make install
    ```

3. **Run the agent.** This will start the agent's web UI.

    ```bash
    make run
    ```

## Configuration

The agents require the following environment variables:

- `MODEL_NAME`: The name of the generative model to use for agent reasoning and evaluation.
- `GCS_BUCKET_NAME`: The GCS bucket for storing artifacts.
- `PROJECT_ID`: The Google Cloud Project ID.
- `LOCATION`: The Google Cloud region (e.g., `us-central1`).
