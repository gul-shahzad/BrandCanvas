/**
 * Generation API client for interacting with the backend generation service
 */

import { ImageGenerationRequest, ImageGenerationResponse } from '../types';
import { AuthenticatedAPIClient } from './client';

export interface RefineImageRequest {
  imageUri: string;
  prompt: string;
  aspect_ratio?: string;
}

export interface RefineImageResponse {
  refinedImageUri: string;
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
      add_watermark: request.add_watermark,
      guidance_scale: request.guidance_scale,
      seed: request.seed,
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
  ): Promise<RefineImageResponse> {
    const requestBody = {
      prompt: request.prompt,
      images: [request.imageUri],
      number_of_images: 1,
      aspect_ratio: request.aspect_ratio || '1:1',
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

    const responseData = (await response.json()) as ImageGenerationResponse;

    if (!responseData.images || responseData.images.length === 0) {
      throw new Error('No image returned from refinement process.');
    }

    const refinedImage = responseData.images[0] as any;
    const refinedImageUri = `data:${refinedImage.mime_type};base64,${refinedImage.image_bytes}`;

    return { refinedImageUri };
  }
}

// Export a default instance
export const generationAPI = new GenerationAPIClient();
