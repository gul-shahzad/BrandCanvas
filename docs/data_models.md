# Data Models

This document describes the core data models used in Brand Canvas.

## Overview

The system is built around four primary entities that work together to manage brand-aligned creative content:

1. **Assets** - Creative content with versioning support
2. **Guidelines** - Brand rules with evaluation criteria
3. **Campaigns** - Collections linking assets to guidelines
4. **Reports** - Immutable evaluation results

## Asset Management

### AssetGroup

A container for all versions of a single creative concept. This allows tracking the evolution of an asset over time while maintaining a single reference point.

```json
{
  "asset_group_id": "asset_grp_<ID>",
  "name": "Summer Sale Banner",
  "creator_alias": "marketing_team_1",
  "category": "LINKEDIN_POST",
  "created_at": "2025-09-15T10:00:00Z",
  "active_version_id": "asset_ver_<ID>"
}
```

**Fields:**
- `asset_group_id`: Unique identifier for the asset group
- `name`: Human-readable name for the asset
- `creator_alias`: Identifier of the user/team who created it
- `category`: Type of asset (IMAGE, VIDEO, TEXT, BLOG_POST, EMAIL, LINKEDIN_POST)
- `created_at`: Timestamp of initial creation
- `active_version_id`: Points to the current active version

### AssetVersion

A specific iteration of an asset. Each edit creates a new version, preserving history.

```json
{
  "asset_version_id": "asset_ver_<ID>",
  "asset_group_id": "asset_grp_<ID>",
  "version_number": 2,
  "status": "ACTIVE",
  "description": "Second iteration with adjusted logo placement.",
  "asset_uri": "gs://<BUCKET_NAME>/assets/summer_banner_v2.png",
  "thumbnail_uri": "gs://<BUCKET_NAME>/thumbnails/summer_banner_v2_thumb.png",
  "asset_format": "PNG",
  "created_at": "2025-09-16T14:30:00Z",
  "source_prompt": "A bright beach scene with product. Logo top right.",
  "source_version_id": "asset_ver_<PREVIOUS_ID>",
  "metadata": {
    "width": 1920,
    "height": 1080,
    "size_bytes": 2048576,
    "guideline_ids": ["guide_<ID>"]
  }
}
```

**Fields:**
- `asset_version_id`: Unique identifier for this version
- `asset_group_id`: Reference to parent group
- `version_number`: Sequential version number
- `status`: ACTIVE or ARCHIVED
- `description`: Optional description of changes
- `asset_uri`: Storage location of the actual asset
- `thumbnail_uri`: Storage location of thumbnail
- `asset_format`: File format (PNG, MP4, TXT, etc.)
- `created_at`: Version creation timestamp
- `source_prompt`: Generation/edit prompt used
- `source_version_id`: Reference to previous version (if edited)
- `metadata`: Additional asset-specific data

## Brand Guidelines

### Guideline

Defines the rules and criteria for brand alignment. Guidelines are versioned to track changes over time.

```json
{
  "guideline_id": "guide_<ID>",
  "guideline_version_id": "guide_ver_<ID>",
  "name": "Core Visual Identity Guide 2025",
  "description": "Guidelines for all external marketing visuals.",
  "file_uri": "gs://<BUCKET_NAME>/guidelines/visual_identity_2025.pdf",
  "applicable_categories": ["IMAGE", "VIDEO", "LINKEDIN_POST"],
  "created_at": "2025-09-10T09:00:00Z",
  "updated_at": "2025-09-10T09:00:00Z",
  "criteria": []
}
```

**Fields:**
- `guideline_id`: Unique identifier for the guideline
- `guideline_version_id`: Active version identifier
- `name`: Human-readable name
- `description`: Detailed description
- `file_uri`: Original document location
- `applicable_categories`: Asset types this applies to
- `created_at`: Initial creation timestamp
- `updated_at`: Last modification timestamp
- `criteria`: Array of evaluation criteria (see below)

### Criterion

Individual evaluation rule within a guideline.

```json
{
  "criterion_id": "crit_<ID>",
  "name": "Logo Usage",
  "criterion_value": "Images must include the official company logo. It should not be stretched, recolored, or obscured. Maintain 10% clear space from edges.",
  "evaluation_prompt": "Check if the logo is present, properly sized, unmodified, and has adequate clear space.",
  "severity": "BLOCKER",
  "examples": {
    "good": ["example1.png", "example2.png"],
    "bad": ["violation1.png", "violation2.png"]
  }
}
```

**Fields:**
- `criterion_id`: Unique identifier
- `name`: Short descriptive name
- `criterion_value`: Full rule description
- `evaluation_prompt`: AI evaluation instructions
- `severity`: BLOCKER (must fix) or WARNING (should fix)
- `examples`: Optional reference examples

## Campaign Management

### Campaign

Links specific asset versions to guideline versions for evaluation.

```json
{
  "campaign_id": "camp_<ID>",
  "name": "Q4 Holiday Push",
  "description": "Holiday season marketing campaign",
  "creator_alias": "social_media_manager",
  "status": "PENDING_APPROVAL",
  "created_at": "2025-09-20T11:00:00Z",
  "updated_at": "2025-09-21T15:00:00Z",
  "latest_report_id": "report_<ID>",
  "assets_config": [],
  "metadata": {
    "target_audience": "18-35 demographic",
    "channels": ["Instagram", "LinkedIn"],
    "launch_date": "2025-12-01"
  }
}
```

**Fields:**
- `campaign_id`: Unique identifier
- `name`: Campaign name
- `description`: Detailed description
- `creator_alias`: Creator identifier
- `status`: Workflow state (see below)
- `created_at`: Creation timestamp
- `updated_at`: Last modification timestamp
- `latest_report_id`: Most recent evaluation report
- `assets_config`: Asset-guideline mappings (see below)
- `metadata`: Additional campaign data

### Campaign Status

- `DRAFT`: Being edited, not submitted
- `PENDING_APPROVAL`: Submitted for review
- `APPROVED`: Approved for use
- `REJECTED`: Needs revision

### Asset Configuration

Maps assets to guidelines within a campaign.

```json
{
  "asset_version_id": "asset_ver_<ID>",
  "guideline_version_ids": ["guide_ver_<ID1>", "guide_ver_<ID2>"],
  "notes": "Primary hero image for campaign"
}
```

## Evaluation Reports

### Report

Immutable record of a campaign evaluation at a point in time.

```json
{
  "report_id": "report_<ID>",
  "campaign_id": "camp_<ID>",
  "campaign_snapshot": {},
  "created_at": "2025-09-21T15:00:00Z",
  "completed_at": "2025-09-21T15:05:00Z",
  "status": "COMPLETED",
  "summary_analytics": {
    "overall_alignment_score": 82.5,
    "total_assets": 15,
    "assets_passed": 8,
    "assets_with_warnings": 5,
    "assets_with_blockers": 2,
    "criteria_evaluated": 45,
    "average_processing_time_ms": 3200
  },
  "asset_evaluations": []
}
```

**Fields:**
- `report_id`: Unique identifier
- `campaign_id`: Source campaign
- `campaign_snapshot`: Frozen state of campaign at evaluation time
- `created_at`: Evaluation start time
- `completed_at`: Evaluation end time
- `status`: PROCESSING, COMPLETED, FAILED
- `summary_analytics`: Aggregate metrics
- `asset_evaluations`: Detailed results (see below)

### Asset Evaluation

Individual asset scoring within a report.

```json
{
  "asset_version_id": "asset_ver_<ID>",
  "asset_name": "Summer Banner",
  "alignment_score": 75.0,
  "status": "WARNING",
  "summary_feedback": "Asset has minor color palette deviations. Logo usage is correct.",
  "processing_time_ms": 2800,
  "criterion_results": []
}
```

**Fields:**
- `asset_version_id`: Evaluated asset version
- `asset_name`: Asset name at evaluation time
- `alignment_score`: Overall score (0-100)
- `status`: PASSED, WARNING, BLOCKED
- `summary_feedback`: AI-generated summary
- `processing_time_ms`: Evaluation duration
- `criterion_results`: Individual criterion scores

### Criterion Result

Evaluation result for a single criterion.

```json
{
  "criterion_id": "crit_<ID>",
  "criterion_name": "Logo Usage",
  "guideline_version_id": "guide_ver_<ID>",
  "guideline_name": "Visual Identity Guide",
  "score": 100,
  "status": "PASSED",
  "feedback": "Official logo is correctly placed with adequate clear space.",
  "confidence": 0.95,
  "evidence": {
    "logo_detected": true,
    "position": "top-right",
    "clear_space_percentage": 12.5
  }
}
```

**Fields:**
- `criterion_id`: Evaluated criterion
- `criterion_name`: Criterion name
- `guideline_version_id`: Source guideline version
- `guideline_name`: Guideline name
- `score`: Individual score (0-100)
- `status`: PASSED, WARNING, FAILED
- `feedback`: Detailed AI feedback
- `confidence`: AI confidence level (0-1)
- `evidence`: Structured evaluation data

## Relationships

### Entity Relationships

```
AssetGroup (1) -----> (*) AssetVersion
    |
    v
Campaign (*) <-----> (*) Guideline
    |
    v
Report (1) -----> (*) AssetEvaluation
    |
    v
CriterionResult (*) <---- (1) Criterion
```

### Key Principles

1. **Immutability**: Reports are never modified after creation
2. **Versioning**: Assets and guidelines maintain full version history
3. **Traceability**: Every evaluation links to specific versions
4. **Atomicity**: Evaluations capture complete state at a point in time

## Status Enumerations

### Asset Status
- `ACTIVE`: Current version in use
- `ARCHIVED`: Historical version

### Campaign Status
- `DRAFT`: Under construction
- `PENDING_APPROVAL`: Awaiting review
- `APPROVED`: Approved for use
- `REJECTED`: Requires changes

### Evaluation Status
- `PASSED`: Meets all criteria
- `WARNING`: Minor issues present
- `BLOCKED`: Critical issues found

### Report Status
- `PROCESSING`: Evaluation in progress
- `COMPLETED`: Successfully finished
- `FAILED`: Error during evaluation