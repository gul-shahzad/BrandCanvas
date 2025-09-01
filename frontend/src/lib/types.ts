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


export type Guideline = {
  id: string;
  name: string;
  categories: string[];
  content: string; // The raw guideline text/content
  summary: string;
  keywords: string[];
};
