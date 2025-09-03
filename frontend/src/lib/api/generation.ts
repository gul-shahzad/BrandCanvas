/**
 * Generation API client for interacting with the backend generation service
 */

import { ImageGenerationRequest, ImageGenerationResponse } from '../types';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export class GenerationAPIClient {
  private baseUrl: string;

  constructor(baseUrl?: string) {
    this.baseUrl = baseUrl || API_URL;
    console.log('GenerationAPIClient initialized with baseUrl:', this.baseUrl);
  }

  /**
   * Generate image(s)
   */
  async generateImage(request: ImageGenerationRequest): Promise<ImageGenerationResponse> {
    const formData = new FormData();

    // Helper to append values if they exist
    const appendIfExists = (key: string, value: any) => {
      if (value !== null && value !== undefined) {
        formData.append(key, String(value));
      }
    };

    appendIfExists('prompt', request.prompt);
    appendIfExists('aspect_ratio', request.aspect_ratio);
    appendIfExists('resolution', request.resolution);
    appendIfExists('number_of_images', request.number_of_images);
    appendIfExists('negative_prompt', request.negative_prompt);
    appendIfExists('output_mime_type', request.output_mime_type);
    appendIfExists('person_generation', request.person_generation);
    appendIfExists('safety_filter_level', request.safety_filter_level);
    appendIfExists('add_watermark', request.add_watermark);
    appendIfExists('guidance_scale', request.guidance_scale);
    appendIfExists('seed', request.seed);
    appendIfExists('language', request.language);
    appendIfExists('output_compression_quality', request.output_compression_quality);
    appendIfExists('enhance_prompt', request.enhance_prompt);
    appendIfExists('output_format', request.output_format);

    if (request.images) {
      request.images.forEach(image => {
        formData.append('images', image);
        formData.append('image_mime_types', image.type);
      });
    }
    if (request.guideline_ids) {
      request.guideline_ids.forEach(id => formData.append('guideline_ids', id));
    }

    const response = await fetch(`${this.baseUrl}/api/v1/images/generate`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to generate image');
    }

    return response.json();
  }
}

// Export a default instance
export const generationAPI = new GenerationAPIClient();
