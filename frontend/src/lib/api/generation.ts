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

/**
 * Generation API client for interacting with the backend generation service
 */

import { ImageGenerationRequest, ImageGenerationResponse } from '../types';
import { AuthenticatedAPIClient } from './client';

export interface RefineImageRequest {
  imageUri: string;
  prompt: string;
  aspect_ratio?: string;
  guideline_ids?: string[];
}

export class GenerationAPIClient extends AuthenticatedAPIClient {
  constructor(baseUrl?: string) {
    super(baseUrl);
    console.log('GenerationAPIClient initialized with baseUrl:', this.baseUrl);
  }

  /**
   * Generate image(s)
   */
  async generateImage(
    request: ImageGenerationRequest
  ): Promise<ImageGenerationResponse> {
    // Create the request body for the backend
    const requestBody: any = {
      prompt: request.prompt,
      aspect_ratio: request.aspect_ratio,
      resolution: request.resolution,
      number_of_images: request.number_of_images,
      negative_prompt: request.negative_prompt,
      output_mime_type: request.output_mime_type,
      person_generation: request.person_generation,
      safety_filter_level: request.safety_filter_level,
      guidance_scale: request.guidance_scale,
      language: request.language,
      output_compression_quality: request.output_compression_quality,
      enhance_prompt: request.enhance_prompt,
      output_format: request.output_format,
      guideline_ids: request.guideline_ids,
    };

    // Process images to base64 if they are File objects
    if (request.images && request.images.length > 0) {
      const base64Images: string[] = [];
      const mimeTypes: string[] = [];

      for (const image of request.images) {
        if (image instanceof File) {
          // Convert File to base64
          const reader = new FileReader();
          const base64 = await new Promise<string>((resolve, reject) => {
            reader.onload = () => {
              const result = reader.result as string;
              // Remove data URL prefix (data:image/jpeg;base64,) to get just base64
              const base64Data = result.split(',')[1];
              resolve(base64Data);
            };
            reader.onerror = reject;
            reader.readAsDataURL(image);
          });
          base64Images.push(base64);
          mimeTypes.push(image.type);
        } else if (typeof image === 'string') {
          // Already base64
          base64Images.push(image);
          mimeTypes.push('image/jpeg'); // Default if not specified
        }
      }

      requestBody.images = base64Images;
      requestBody.image_mime_types = mimeTypes;
    }

    // Log the request for debugging
    console.log('Image generation request:', requestBody);

    // Send as JSON
    const response = await this.authenticatedFetch(
      `${this.baseUrl}/api/v1/images`,
      {
        method: 'POST',
        body: JSON.stringify(requestBody),
      }
    );

    if (!response.ok) {
      const error = await response.json();
      console.error('Image generation error:', error);
      throw new Error(error.detail || 'Failed to generate image');
    }

    return response.json();
  }

  /**
   * Refine image
   */
  async refineImage(
    request: RefineImageRequest
  ): Promise<ImageGenerationResponse> {
    // Extract base64 from data URL if needed
    let imageBase64 = request.imageUri;
    if (request.imageUri.startsWith('data:')) {
      const base64Index = request.imageUri.indexOf('base64,');
      if (base64Index !== -1) {
        imageBase64 = request.imageUri.substring(base64Index + 7);
      }
    }
    
    const requestBody = {
      prompt: request.prompt,
      images: [imageBase64],
      number_of_images: 1,
      aspect_ratio: request.aspect_ratio || '1:1',
      guideline_ids: request.guideline_ids,
    };

    const response = await this.authenticatedFetch(
      `${this.baseUrl}/api/v1/images`,
      {
        method: 'POST',
        body: JSON.stringify(requestBody),
      }
    );

    if (!response.ok) {
      const error = await response.json();
      console.error('Image refinement error:', error);
      throw new Error(error.detail || 'Failed to refine image');
    }

    return response.json();
  }
}

// Export a default instance
export const generationAPI = new GenerationAPIClient();
