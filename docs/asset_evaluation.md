# Brand Canvas Asset Evaluation System - Technical Documentation

## Overview

Brand Canvas uses a sophisticated multi-stage evaluation system to assess generated assets against brand guidelines. The system leverages Google's Vertex AI Evaluation Service with the "Gecko" model for rubric-based assessment, combining prompt fidelity analysis with brand compliance checking.

## 1. Guideline Document Processing

### 1.1 Document Upload and Storage

When a brand guideline document is uploaded:

1. **File Upload**: The document (PDF) is uploaded through the `/v1/guidelines` endpoint
2. **Storage**: The file is stored in Google Cloud Storage at `gs://{bucket}/guidelines/{uuid}/{filename}`
3. **Processing**: The document is sent to Gemini 2.5 Flash for extraction

### 1.2 LLM Processing and Extraction

The guideline document is processed using the following approach:

#### Extraction Prompt Structure

```python
GUIDELINE_EXTRACTION_PROMPT = """
You are an expert in brand marketing and identity. Your task is to analyze the provided
brand guideline document and extract its core components into a structured JSON format.

Analyze the document and generate a JSON object containing:
1. `name`: A concise and descriptive name for the guideline document
2. `description`: A brief, one-sentence summary of the guideline's purpose
3. `applicable_categories`: A list of categories where this guideline applies
   Choose from: IMAGE, VIDEO, LINKEDIN_POST
4. `criteria`: A list of specific, actionable rules from the document
   For each criterion, provide:
   - `name`: A short title for the rule
   - `criterion_value`: The exact rule or instruction from the document
   - `severity`: BLOCKER (for "must"/"always") or WARNING (for "should"/"recommendations")
"""
```

#### LLM Configuration

- **Model**: Gemini 2.5 Flash
- **Input**: Multimodal content (text prompt + PDF file via GCS URI)
- **Output**: Structured JSON with response schema validation
- **Response Format**: `application/json` with Pydantic model validation

#### Example LLM Output

```json
{
  "name": "Acme Corp Visual Identity Guide 2024",
  "description": "Guidelines for visual and written content creation",
  "applicable_categories": ["IMAGE", "VIDEO"],
  "criteria": [
    {
      "criterion_id": "crit_logo",
      "name": "Logo Usage",
      "criterion_value": "The company logo must always be displayed in the top-left corner and should not be altered",
      "severity": "BLOCKER"
    },
    {
      "criterion_id": "crit_colors",
      "name": "Primary Color Palette",
      "criterion_value": "Use primarily blue (#0000FF) and white (#FFFFFF) for all marketing materials",
      "severity": "WARNING"
    }
  ]
}
```

### 1.3 Data Model Storage

The extracted guideline is stored in Firestore with the following structure:

```python
class Guideline(BaseModel):
  guideline_id: str  # Auto-generated: "guide_{uuid_hex[:10]}"
  guideline_version_id: str  # Version tracking
  name: str
  description: str
  file_uri: str  # GCS URI of original document
  applicable_categories: list[Category]
  criteria: list[Criterion]
  created_at: datetime
  last_updated: datetime
```

## 2. Asset Evaluation Process

### 2.1 Evaluation Workflow

The evaluation process follows these steps:

1. **Campaign Evaluation Trigger**: User initiates evaluation via `/v1/campaigns/{id}/evaluate`
2. **Report Creation**: A report is created with `PENDING` status
3. **Async Processing**: Evaluation runs asynchronously using `asyncio.create_task`
4. **Asset-by-Asset Processing**: Each asset is evaluated against all guidelines
5. **Result Aggregation**: Scores are computed and stored in the report

### 2.2 Evaluation Methodologies

The system employs three complementary evaluation techniques:

#### 2.2.1 Davidsonian Scene Graph (DSG) Analysis
- **Purpose**: Evaluates prompt fidelity
- **Method**: Decomposes text prompts into semantic components
- **Output**: Yes/No questions checking presence of each component

#### 2.2.2 General Quality & Mistakes (GQM) Evaluation
- **Purpose**: Assesses technical and aesthetic quality
- **Checks**: Object permanence, plausibility, aesthetic quality, natural movement
- **Output**: Yes/No questions for quality metrics

#### 2.2.3 Brand Alignment Scorecard (BAS)
- **Purpose**: Evaluates brand guideline compliance
- **Method**: Converts guidelines into granular Yes/No questions
- **Output**: Weighted criteria assessment

### 2.3 Rubric Generation Process

For each evaluation type, the system generates evaluation rubrics:

#### DSG/GQM Rubric Generation

```python
DSG_RUBRIC_GENERATION_PROMPT = """
Given a source prompt, create Yes/No questions to check:
1. Prompt Fidelity (DSG): Is each key component present?
2. General Quality (GQM): Is the asset technically well-made?

Example Output:
{
  "keywords": "A {1}[close-up] of a {2}[luxurious] {3}[gold] watch",
  "qas": [
    {
      "criterion_id": "prompt-component-1",
      "question": "Is the image a close-up shot?",
      "justification": "DSG: The source prompt states 'close-up' ({1})",
      "answer": "yes"
    },
    {
      "criterion_id": "gqm-artifacts",
      "question": "Is the image free of visual artifacts?",
      "justification": "GQM: Checks for aesthetic quality",
      "answer": "yes"
    }
  ]
}
"""
```

#### BAS Rubric Generation

```python
BAS_RUBRIC_GENERATION_PROMPT = """
Given brand guideline criteria, create Yes/No questions for compliance.
All questions must be phrased so "Yes" indicates compliance.

For negative rules like "Avoid beaches", the question should be:
"Is the setting something other than a beach?"

Example Output:
{
  "qas": [
    {
      "criterion_id": "cr-logo-visible",
      "question": "If a logo is present, is it clearly visible?",
      "justification": "BLOCKER requirement from guidelines",
      "answer": "yes"
    }
  ]
}
"""
```

## 3. Evaluation Execution

### 3.1 Vertex AI Evaluation Service Integration

The system uses Vertex AI's evaluation framework:

```python
class EvalService:
  def __init__(self):
    self.gecko_metric = RubricBasedMetric(
      generation_config=None,  # Provided per-run
      critique_metric=PointwiseMetric(
        metric="gecko_metric",
        metric_prompt_template=RUBRIC_VALIDATOR_PROMPT,
        custom_output_config=CustomOutputConfig(
          return_raw_output=True,
          parsing_fn=_parse_validator_results,
        )
      )
    )
```

### 3.2 Evaluation Prompt Structure

The validation prompt sent to the model:

```python
RUBRIC_VALIDATOR_PROMPT = """
# Instructions
Analyze the visual asset carefully. For each question, provide:
- "Yes": Asset complies with the statement
- "No": Asset does not comply
- "N/A": Question not applicable
- "Justification": Brief explanation (1-2 sentences)

{rubrics}  # Generated questions

# Visual Asset
{response}  # Asset being evaluated

# Output Format
<question>
Question: [Question Text]
Verdict: [Yes|No|N/A]
Justification: [Brief explanation]
</question>
"""
```

### 3.3 Evaluation Flow

```python
def evaluate_asset(asset_id, asset_uri, description, guidelines):
  guideline_verdicts = []

  # Step 1: DSG + GQM Evaluation (if source prompt exists)
  if description:
    dsg_score, dsg_verdicts = _run_evaluation_task(
      prompt_template=DSG_RUBRIC_GENERATION_PROMPT,
      asset_uri=asset_uri,
      guideline_id="dsg_prompt_adherence"
    )

  # Step 2: BAS Evaluation for each guideline
  for guideline in guidelines:
    criteria_str = format_criteria(guideline.criteria)
    bas_score, bas_verdicts = _run_evaluation_task(
      prompt_template=BAS_RUBRIC_GENERATION_PROMPT,
      asset_uri=asset_uri,
      guideline_id=guideline.guideline_id
    )

  # Step 3: Compute final score
  final_score = np.mean(all_scores)
  return AssetEvaluation(...)
```

## 4. Metric Calculation

### 4.1 Individual Question Scoring

For each Yes/No question:

```python
def score_question(verdict, gt_answer, severity):
  # BLOCKER criteria always expect "yes" as ground truth
  if severity == Severity.BLOCKER:
    gt_answer = "yes"

  # N/A verdicts are excluded from scoring
  if verdict == "n/a":
    return None

  # Score is 1.0 if verdict matches ground truth, 0.0 otherwise
  return 1.0 if verdict == gt_answer else 0.0
```

### 4.2 Guideline Score Aggregation

```python
def compute_guideline_score(verdicts):
  scores = []
  for verdict in verdicts:
    score = score_question(verdict.verdict, verdict.gt_answer, severity)
    if score is not None:
      scores.append(score)

  # Mean of all applicable scores
  return np.mean(scores) if scores else -1.0
```

### 4.3 Asset and Campaign Scoring

```python
# Asset Score: Mean of all guideline scores
asset_score = np.mean([g.mean_score for g in guideline_verdicts])

# Campaign Score: Mean of all asset scores
campaign_score = np.mean([a.final_score for a in asset_evaluations])
```

### 4.4 Score Interpretation

- **100%**: Perfect compliance with all criteria
- **85-99%**: High compliance with minor issues
- **70-84%**: Moderate compliance, improvements recommended
- **50-69%**: Low compliance, significant changes needed
- **Below 50%**: Poor compliance, major rework required
- **-1**: No applicable criteria (special case)

## 5. Report Generation

### 5.1 Report Structure

```python
class Report(BaseModel):
  report_id: str
  campaign_id: str
  status: ReportStatus  # PENDING, IN_PROGRESS, COMPLETED, FAILED
  progress: int  # 0-100
  current_step: str
  total_assets: int
  completed_assets: int
  result: CampaignEvaluationResult
  error_message: str | None
  created_at: datetime
  updated_at: datetime
```

### 5.2 Evaluation Result Structure

```python
class CampaignEvaluationResult(BaseModel):
  campaign_id: str
  mean_score: float
  results: list[AssetEvaluation]

class AssetEvaluation(BaseModel):
  asset_id: str
  description: str
  guideline_verdicts: list[GuidelineVerdict]
  final_score: float

class GuidelineVerdict(BaseModel):
  guideline_id: str
  mean_score: float
  verdicts: list[CriterionVerdict]

class CriterionVerdict(BaseModel):
  guideline_id: str
  criterion_id: str
  question: str
  gt_answer: str  # Expected answer
  gt_justification: str
  verdict: str  # Actual answer
  justification: str  # Model's reasoning
```

## 6. Key Implementation Details

### 6.1 Multimodal Asset Handling

Assets are passed to the evaluation model as multimodal JSON:

```python
def create_multimodal_json_string(file_paths):
  parts_list = []
  for path in file_paths:
    parts_list.append({
      "file_data": {
        "file_uri": path,  # GCS URI
        "mime_type": get_mime_type(path)
      }
    })
  return json.dumps({"contents": [{"parts": parts_list}]})
```

### 6.2 Asynchronous Processing

Evaluations run asynchronously to avoid blocking:

```python
async def evaluate_campaign(campaign_id):
  # Create report with PENDING status
  report = create_report(campaign_id)

  # Start async evaluation
  asyncio.create_task(run_evaluation_async(report.id, campaign))

  # Return immediately
  return report
```

### 6.3 Progress Tracking

Real-time progress updates during evaluation:

```python
for idx, asset in enumerate(campaign.assets):
  progress = int((idx / total_assets) * 100)
  await update_report(
    progress=progress,
    current_step=f"Evaluating asset {idx + 1} of {total_assets}",
    completed_assets=idx
  )
```

## 7. Severity Handling

### 7.1 BLOCKER vs WARNING

- **BLOCKER**: Critical requirements that must be met
  - Always expects "yes" as ground truth
  - Failure indicates major compliance issue
  - Examples: Logo placement, legal disclaimers

- **WARNING**: Recommendations for improvement
  - Can have flexible ground truth
  - Failure indicates opportunity for enhancement
  - Examples: Color suggestions, style preferences

### 7.2 Severity Impact on Scoring

BLOCKER criteria are given special treatment:

```python
if severity_map.get(rubric.criterion_id) == Severity.BLOCKER:
  gt_answer = "yes"  # Force expected answer to "yes"
```

## 8. Error Handling

The system includes comprehensive error handling:

- **Missing Guidelines**: Returns empty criteria list
- **Evaluation Failures**: Logs exception, returns 0.0 score
- **Invalid JSON**: Parsing errors caught and logged
- **Network Issues**: Retry mechanisms for API calls

## Summary

The Brand Canvas evaluation system provides a sophisticated, multi-layered approach to assessing generated assets against brand guidelines. By combining prompt fidelity analysis (DSG), quality assessment (GQM), and brand compliance checking (BAS), it delivers comprehensive feedback that helps ensure generated content meets both creative and brand requirements. The use of Vertex AI's evaluation service with custom rubric generation and validation provides scalable, consistent, and interpretable results.