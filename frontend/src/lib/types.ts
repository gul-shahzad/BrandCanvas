export type Asset = {
  id: string;
  type: 'image' | 'video' | 'text';
  name: string;
  url: string; // for image/video, or content for text
  thumbnailUrl: string;
  tags: string[];
  campaign: string;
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
