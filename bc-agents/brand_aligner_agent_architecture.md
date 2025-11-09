# Brand Aligner Agent Architecture

This document provides a visual representation of the Brand Aligner agent's architecture, detailing the flow of information between the user, the agent components, the MCP backend, and Google Cloud services.

```mermaid
graph TD
    subgraph User Interaction
        User
    end

    subgraph AGENTS [ADK Agents]
        style Orchestrator fill:#d4edff,stroke:#333,stroke-width:2px
        Orchestrator["OrchestratorAgent"]
        Planner["PlannerAgent"]
        GuidelineLoop["GuidelineLoop"]
        AssetLoop["AssetLoop"]
        Summarizer["SummarizerAgent"]

        Orchestrator -- "1. Run Planner" --> Planner
        Orchestrator -- "2. Run Guideline Loop" --> GuidelineLoop
        Orchestrator -- "3. Run Asset Loop" --> AssetLoop
        Orchestrator -- "4. Run Summarizer" --> Summarizer
    end

    subgraph TOOLS [Agent Tools]
        style GuidelineTool fill:#e2ffe2,stroke:#333,stroke-width:1px
        style AssetTool fill:#e2ffe2,stroke:#333,stroke-width:1px
        style ArtifactTools fill:#e2ffe2,stroke:#333,stroke-width:1px

        GuidelineTool["guideline_processor_tool"]
        AssetTool["asset_evaluator_tool"]
        ArtifactTools["search/save artifacts"]
    end

    subgraph MCP [MCP Backend]
        style MCPServer fill:#fff0d4,stroke:#333,stroke-width:2px
        MCPServer["FastAPI Server </br> (/process_guideline, /evaluate_asset)"]
        GuidelineService["GuidelineService"]
        EvalService["EvalService"]

        MCPServer --> GuidelineService
        MCPServer --> EvalService
    end

    subgraph CLOUD [Google Cloud]
        style GCS fill:#f8d7da,stroke:#333,stroke-width:1px
        style GenModels fill:#f8d7da,stroke:#333,stroke-width:1px
        GCS["Google Cloud Storage </br> (Artifacts, Files)"]
        GenModels["Generative Models </br> (Gemini, Vertex AI Eval)"]
    end

    %% --- Connections ---

    User -- "Provides Prompt & Files" --> Planner

    Planner -- "calls" --> ArtifactTools
    ArtifactTools -- "Reads/Writes Artifacts" --> GCS

    GuidelineLoop -- "calls tool for each guideline" --> GuidelineTool
    GuidelineTool -- "HTTP POST" --> MCPServer

    AssetLoop -- "calls tool for each asset" --> AssetTool
    AssetTool -- "HTTP POST" --> MCPServer

    GuidelineService -- "Reads Guideline Doc" --> GCS
    GuidelineService -- "Extracts Criteria via LLM" --> GenModels

    EvalService -- "Reads Asset" --> GCS
    EvalService -- "Performs Evaluation via Vertex Eval" --> GenModels

    Summarizer -- "Presents Final Report" --> User

    style MCP fill:#e1bee7,stroke:#333,stroke-width:2px
    style CLOUD fill:#e3f2fd,stroke:#333,stroke-width:2px
```
