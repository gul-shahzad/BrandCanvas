# Brand Canvas Agents

This directory contains all agents built for Brand Canvas using the Google Agent Developer Kit (ADK).

## Overview

The agents orchestrate all workflows supported by [Brand Canvas](../README.md). They are designed to be modular and specialized, breaking down the complex process of asset creation, management, and evaluation into a sequence of manageable steps. They handle user interaction, state management, and coordination, while delegating the core AI-driven analysis to the [MCP backend service](../mcp/README.md).

## Core Framework

- **Google Agent Developer Kit (ADK)**: The foundation for building these agents.
- **Orchestration**: A top-level `OrchestratorAgent` manages the overall flow, conditionally running sub-agents based on the user's request and the current state.
- **Specialized Agents**: The workflow is composed of several `LlmAgent` instances, each with a specific instruction and a set of tools (e.g., `planner_agent`, `guideline_processor_agent`).
- **Iteration**: A `CustomLoopAgent` is used to iterate over lists of guidelines and assets, running a specific sub-agent for each item.

## The Brand Aligner Agent

The Brand Aligner Agent's goal is to provide an end-to-end workflow for evaluating visual assets (images and videos) against a company's brand guidelines.

### Architecture & Workflow

1. **`planner_agent`**: The entry point for user interaction. It determines which guideline and asset files to use, confirms the plan with the user, and saves the plan to the session state.
2. **`guideline_processor_agent`**: For each guideline file, this agent calls the `guideline_processor_tool`. This tool makes an HTTP request to the MCP server's `/process_guideline` endpoint to extract structured rules from the document. The result is saved back into the agent's session state.
3. **`asset_evaluator_agent`**: For each asset file, this agent calls the `asset_evaluator_tool`. This tool gathers the asset, the processed guidelines, and user instructions and makes an HTTP request to the MCP server's `/evaluate_asset` endpoint to perform the evaluation.
4. **`summarizer_agent`**: After all evaluations are complete, this agent calculates a final summary and presents it to the user.

### Tools (`brand_aligner_agent/tools.py`)

Tools are the functions that agents can execute. The key tools for this agent act as clients for the MCP server:

- `guideline_processor_tool`: Calls the `/process_guideline` endpoint.
- `asset_evaluator_tool`: Calls the `/evaluate_asset` endpoint.

Other tools handle tasks like searching for files (`search_artifacts_tool`) and managing the agent's session state (`save_plan_to_state_tool`, `append_to_list_tool`).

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

- `MODEL_NAME`: The name of the generative model to use for agent reasoning.
- `GCS_BUCKET_NAME`: The GCS bucket for storing artifacts.
- `EVAL_MCP_SERVER_URL`: The full URL to the running MCP backend service (e.g., `http://localhost:8080`).
