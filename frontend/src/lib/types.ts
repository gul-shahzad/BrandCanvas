/**
 * Copyright 2025 Google LLC
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

// Represents a single version of an asset, returned from the backend.
export type AssetVersion = {
  id: string;
  source_prompt: string;
  gcs_path: string;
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
  tags: string[]; // Tags for organizing and searching assets
  active_version: AssetVersion;
  versions: AssetVersion[];
  evaluation_score: AssetEvaluation;
  campaign_id?: string | null; // ID of the campaign this asset is assigned to
  created_at: string; // ISO 8601 date string
};


// This is a transformed type for client-side use, combining group and version info.
export type Asset = {
  id: string; // This will be the AssetGroup ID
  versionId: string; // This will be the AssetVersion ID
  name: string;
  url: string;
  thumbnailUrl: string;
  category: string;
  gcs_path: string;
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
  applicable_categories: Category[];
  created_at?: string; // ISO 8601 date string
  criteria?: Criteria[];
  status?: GuidelineStatus;
  progress?: number;
  current_step?: string;
  error_message?: string;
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
  IN_PROGRESS = 'IN_PROGRESS',
  COMPLETED = 'COMPLETED',
  FAILED = 'FAILED'
}

export enum GuidelineStatus {
  PENDING = 'PENDING',
  IN_PROGRESS = 'IN_PROGRESS',
  COMPLETED = 'COMPLETED',
  FAILED = 'FAILED'
}

export enum Severity {
  BLOCKER = 'BLOCKER',
  WARNING = 'WARNING'
}

export enum Category {
  IMAGE = 'IMAGE',
  VIDEO = 'VIDEO',
  LINKEDIN_POST = 'LINKEDIN_POST',
}

export type Campaign = {
  campaign_id: string;
  campaign_version_id: string;
  campaign_status: CampaignStatus;
  name: string;
  description: string;
  additional_guidance: string;
  asset_ids: string[];
  assets: AssetGroup[]; // Populated by the backend when fetching
  guidelines: Guideline[];
  created_at: string; // ISO 8601 date string
  last_updated: string; // ISO 8601 date string
};

export type CampaignCreateRequest = {
  name: string;
  description: string;
  additional_guidance?: string;
  asset_ids?: string[];
  guidelines?: Guideline[];
};

export type CampaignUpdateRequest = {
  name?: string;
  description?: string;
  additional_guidance?: string;
  asset_ids?: string[];
  guidelines?: Guideline[];
};

export type CampaignStatusUpdateRequest = {
  campaign_status: CampaignStatus;
};

export type CriterionRubric = {
  guideline_id: string;
  criterion_id: string;
  question: string;
  gt_answer: string;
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
  campaign_id: string;
  status: ReportStatus;
  progress: number; // 0-100
  current_step: string;
  total_assets: number;
  completed_assets: number;
  result?: CampaignEvaluationResult;
  error_message?: string;
  created_at: string; // ISO 8601 date string
  updated_at: string; // ISO 8601 date string
};


// Image generation types
export enum AspectRatio {
  SQUARE = 'SQUARE',
  VERTICAL = 'VERTICAL',
  HORIZONTAL = 'HORIZONTAL',
}

export enum ImageResolution {
  RESOLUTION_1K = 'RESOLUTION_1K',
  RESOLUTION_2K = 'RESOLUTION_2K',
  RESOLUTION_4K = 'RESOLUTION_4K',
}

export enum PersonGeneration {
  ALLOW_ALL = 'ALLOW_ALL',
  BLOCK_ALL = 'BLOCK_ALL',
  BLOCK_NONE = 'BLOCK_NONE',
}

export enum SafetyFilterLevel {
  BLOCK_FEW = 'BLOCK_FEW',
  BLOCK_SOME = 'BLOCK_SOME',
  BLOCK_ALL = 'BLOCK_ALL',
}

export enum ImageFormat {
  JPEG = 'JPEG',
  PNG = 'PNG',
  WEBP = 'WEBP',
}

export enum VideoFormat {
  MP4 = 'video/mp4',
  WEBM = 'video/webm',
}

export enum ImageGenerationType {
  IMAGE_TO_IMAGE = 'IMAGE_TO_IMAGE',
  TEXT_TO_IMAGE = 'TEXT_TO_IMAGE',
  EDIT_IMAGE = 'EDIT_IMAGE',
}

export interface ImageGenerationRequest {
  prompt: string;
  images?: File[] | null;
  image_mime_types?: string[] | null;
  aspect_ratio?: AspectRatio;
  resolution?: ImageResolution;
  number_of_images?: number;
  negative_prompt?: string | null;
  output_mime_type?: string;
  person_generation?: PersonGeneration;
  safety_filter_level?: SafetyFilterLevel;
  add_watermark?: boolean;
  guidance_scale?: number | null;
  seed?: number | null;
  language?: string | null;
  output_compression_quality?: number | null;
  enhance_prompt?: boolean;
  output_format?: ImageFormat;
  guideline_ids?: string[] | null;
}

// Assuming the `Image` type is a string representing the image data
export type Image = string;

export interface ImageGenerationResponse {
  generation_type: ImageGenerationType;
  images: Image[];
  gcs_uris?: string[] | null;
  thumbnail_uris?: string[] | null;
  metadata?: { [key: string]: any };
}

