// Represents a single version of an asset, returned from the backend.
export type AssetVersion = {
  id: string;
  source_prompt: string;
  url: string;
  thumbnail_url: string;
  source_version_id: string | null;
  created_at: string; // ISO 8601 date string
};

// Represents a group of assets, which is the main object we'll list.
export type AssetGroup = {
  id: string;
  name: string;
  category: string;
  active_version: AssetVersion;
  versions: AssetVersion[];
  created_at: string; // ISO 8601 date string
};


// This is a transformed type for client-side use, combining group and version info.
export type Asset = {
  id: string; // This will be the AssetGroup ID
  versionId: string; // This will be the AssetVersion ID
  name: string;
  url: string;
  thumbnailUrl: string;
  tags: string[]; // Will be derived from category for now
  campaign: string; // Will be derived from category for now
  alignmentScore?: {
    score: number;
    justification: string;
    guidelineId: string;
  };
};

export type Criteria = {
  criterion_id: string,
  name: string,
  criterion_value: string,
  severity: string
}

export type Guideline = {
  guideline_id: string;
  guideline_version_id?: string;
  name: string;
  description: string;
  file_uri?: string;
  applicable_categories: string[];
  created_at?: string; // ISO 8601 date string
  criteria?: Criteria[];
};

// Campaign related types
export enum CampaignStatus {
  DRAFT = 'DRAFT',
  PENDING_APPROVAL = 'PENDING_APPROVAL',
  APPROVED = 'APPROVED',
  REJECTED = 'REJECTED'
}

export enum ReportStatus {
  PENDING = 'PENDING',
  COMPLETED = 'COMPLETED',
  FAILED = 'FAILED'
}

export enum Severity {
  BLOCKER = 'BLOCKER',
  WARNING = 'WARNING'
}

export type Campaign = {
  campaign_id: string;
  campaign_version_id: string;
  campaign_status: CampaignStatus;
  name: string;
  description: string;
  additional_guidance: string;
  assets: AssetGroup[];
  guidelines: Guideline[];
  created_at: string; // ISO 8601 date string
  last_updated: string; // ISO 8601 date string
};

export type CampaignCreateRequest = {
  name: string;
  description: string;
  additional_guidance?: string;
  assets?: AssetGroup[];
  guidelines?: Guideline[];
};

export type CampaignUpdateRequest = {
  name?: string;
  description?: string;
  additional_guidance?: string;
  assets?: AssetGroup[];
  guidelines?: Guideline[];
};

export type CriterionRubric = {
  criterion_id: string;
  question: string;
  gt_answer: string;
  answer_choices: string[];
  justification: string;
};

export type CriterionVerdict = CriterionRubric & {
  verdict: string;
};

export type GuidelineVerdict = {
  guideline_id: string;
  mean_score: number;
  verdicts: CriterionVerdict[];
};

export type AssetEvaluation = {
  asset_id: string;
  description: string;
  guideline_verdicts: GuidelineVerdict[];
  final_score: number;
};

export type CampaignEvaluationResult = {
  campaign_id: string;
  mean_score: number;
  results: AssetEvaluation[];
};

export type Report = {
  report_id: string;
  status: ReportStatus;
  result?: CampaignEvaluationResult;
  created_at: string; // ISO 8601 date string
};
