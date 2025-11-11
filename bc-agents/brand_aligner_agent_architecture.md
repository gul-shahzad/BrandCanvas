# Brand Aligner Agent Architecture

This document provides a visual representation of the Brand Aligner agent's consolidated, in-process architecture.

The agent's logic is self-contained. The backend services (`GuidelineService`, `EvalService`) run as part of the agent's own process, and the agent's tools invoke these services directly without making network calls.

```mermaid
graph TD
    subgraph User Interaction
        User
    end

    subgraph AGENT_PROCESS [Agent Process]
        style AGENTS fill:#d4edff,stroke:#333,stroke-width:2px
        style TOOLS fill:#e2ffe2,stroke:#333,stroke-width:1px
        style SERVICES fill:#fff0d4,stroke:#333,stroke-width:1px

        subgraph AGENTS [ADK Agents]
            Orchestrator["OrchestratorAgent"]
            Planner["PlannerAgent"]
            GuidelineLoop["GuidelineLoop"]
            AssetLoop["AssetLoop"]
            Summarizer["SummarizerAgent"]
        end

        subgraph TOOLS [Agent Tools]
            GuidelineTool["guideline_processor_tool"]
            AssetTool["asset_evaluator_tool"]
            ArtifactTools["search/save artifacts"]
        end

        subgraph SERVICES [In-Process Services]
            GuidelineService["GuidelineService"]
            EvalService["EvalService"]
        end

        Orchestrator -- "1. Run Planner" --> Planner
        Orchestrator -- "2. Run Guideline Loop" --> GuidelineLoop
        Orchestrator -- "3. Run Asset Loop" --> AssetLoop
        Orchestrator -- "4. Run Summarizer" --> Summarizer

        GuidelineLoop -- "calls tool" --> GuidelineTool
        AssetLoop -- "calls tool" --> AssetTool
        Planner -- "calls" --> ArtifactTools

        GuidelineTool -- "Invokes" --> GuidelineService
        AssetTool -- "Invokes" --> EvalService
    end


    subgraph CLOUD [Google Cloud]
        style GCS fill:#f8d7da,stroke:#333,stroke-width:1px
        style GenModels fill:#f8d7da,stroke:#333,stroke-width:1px
        GCS["Google Cloud Storage </br> (Artifacts, Files)"]
        GenModels["Generative Models </br> (Gemini, Vertex AI Eval)"]
    end

    %% --- Connections ---

    User -- "Provides Prompt & Files" --> Planner
    ArtifactTools -- "Reads/Writes Artifacts" --> GCS

    GuidelineService -- "Reads Guideline Doc" --> GCS
    GuidelineService -- "Extracts Criteria via LLM" --> GenModels

    EvalService -- "Reads Asset" --> GCS
    EvalService -- "Performs Evaluation via Vertex Eval" --> GenModels

    Summarizer -- "Presents Final Report" --> User

    style CLOUD fill:#e3f2fd,stroke:#333,stroke-width:2px
```
