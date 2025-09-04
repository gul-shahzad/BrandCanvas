/**
 * Video API client for interacting with the backend video service
 */

import { AuthenticatedAPIClient } from './client';

export interface VideoGenerationRequest {
  prompt: string;
  negativePrompt?: string;
  aspectRatio?: string;
  resolution?: string;
  durationSeconds?: number;
  includeAudio?: boolean;
  outputFormat?: string;
  startFrame?: string; // Base64 encoded image or data URL
  endFrame?: string; // Base64 encoded image or data URL
  guidelineIds?: string[]; // Brand guideline IDs
  authToken?: string
}

export interface VideoEditRequest {
  sourceVideo: string; // Base64 encoded video
  instruction: string;
  outputFormat?: string;
}

export interface VideoGenerationResponse {
  generationType: 'TEXT_TO_VIDEO' | 'IMAGE_TO_VIDEO' | 'VIDEO_TO_VIDEO';
  operationId?: string; // Operation ID for polling status
  videos: string[]; // Base64 encoded videos
  videoFormats: string[];
  metadata: Record<string, any>;
  gcsUris?: string[];
}

export class VideoAPIClient extends AuthenticatedAPIClient {
  private authToken?: string;
  
  constructor(baseUrl?: string) {
    super(baseUrl);
  }
  
  /**
   * Set an explicit auth token to use instead of getting it from Firebase
   */
  setAuthToken(token: string) {
    this.authToken = token;
  }
  
  /**
   * Override getAuthHeaders to use explicit token if set
   */
  protected async getAuthHeaders(): Promise<HeadersInit> {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
    };

    // Use explicit token if set (for server actions)
    if (this.authToken) {
      headers['Authorization'] = `Bearer ${this.authToken}`;
      return headers;
    }

    // Otherwise fall back to parent implementation (Firebase auth)
    return super.getAuthHeaders();
  }

  /**
   * Generate a new video from text prompt and optional images
   */
  async generateVideo(request: VideoGenerationRequest): Promise<VideoGenerationResponse> {
    // Set auth token if provided
    if (request.authToken) {
      this.setAuthToken(request.authToken);
    }

    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/videos`, {
      method: 'POST',
      body: JSON.stringify({
        prompt: request.prompt,
        negative_prompt: request.negativePrompt,
        aspect_ratio: request.aspectRatio || '16:9',
        resolution: request.resolution || '1080p',
        duration_seconds: request.durationSeconds || 5,
        include_audio: request.includeAudio || false,
        output_format: request.outputFormat || 'MP4',
        start_frame: request.startFrame,
        end_frame: request.endFrame,
        guideline_ids: request.guidelineIds,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to generate video');
    }

    const data = await response.json();
    return {
      generationType: data.generation_type,
      operationId: data.operation_id,
      videos: data.videos,
      videoFormats: data.video_formats,
      metadata: data.metadata,
      gcsUris: data.gcs_uris,
    };
  }

  /**
   * Edit an existing video based on instructions
   */
  async editVideo(request: VideoEditRequest): Promise<VideoGenerationResponse> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/videos/edits`, {
      method: 'POST',
      body: JSON.stringify({
        source_video: request.sourceVideo,
        instruction: request.instruction,
        output_format: request.outputFormat || 'MP4',
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to edit video');
    }

    const data = await response.json();
    return {
      generationType: data.generation_type,
      operationId: data.operation_id,
      videos: data.videos,
      videoFormats: data.video_formats,
      metadata: data.metadata,
      gcsUris: data.gcs_uris,
    };
  }

  /**
   * Check the status of a video generation operation
   */
  async checkVideoStatus(operationId: string): Promise<{
    done: boolean;
    error?: string;
    videoUris?: string[];
    metadata?: Record<string, any>;
  }> {

    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/videos/status/${encodeURIComponent(operationId)}`, {
      method: 'GET',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to check video status');
    }

    const data = await response.json();
    return {
      done: data.done,
      error: data.error,
      videoUris: data.video_uris,
      metadata: data.metadata,
    };
  }

  /**
   * Check if video service is healthy
   */
  async checkHealth(): Promise<{
    status: string;
    service: string;
    veoModel: string;
    geminiModel: string;
  }> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/videos/health`);
    
    if (!response.ok) {
      throw new Error('Video service is not healthy');
    }

    const data = await response.json();
    return {
      status: data.status,
      service: data.service,
      veoModel: data.veo_model,
      geminiModel: data.gemini_model,
    };
  }
}

// Export a default instance
export const videoAPI = new VideoAPIClient();