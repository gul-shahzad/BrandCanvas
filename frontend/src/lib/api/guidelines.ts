/**
 * Guidelines API client for interacting with the backend guidelines service
 */

import { Guideline, Criteria } from '../types';
import { AuthenticatedAPIClient } from './client';

export interface GuidelineCreateRequest {
  name: string;
  description: string;
  applicable_categories: string[];
  file: {
    content: string; // base64 content
    mime_type: string;
    filename: string;
  };
}

export interface GuidelineUpdateRequest {
  name?: string;
  description?: string;
  applicable_categories?: string[];
  file?: {
    content: string; // base64 content
    mime_type: string;
    filename: string;
  };
}

export class GuidelinesAPIClient extends AuthenticatedAPIClient {
  constructor(baseUrl?: string) {
    super(baseUrl);
    console.log('GuidelinesAPIClient initialized with baseUrl:', this.baseUrl);
  }

  /**
   * List all guidelines
   */
  async listGuidelines(): Promise<Guideline[]> {
    const url = `${this.baseUrl}/api/v1/guidelines/`;  // Added trailing slash
    console.log('Attempting to fetch guidelines from:', url);
    
    try {
      const response = await this.authenticatedFetch(url, {
        method: 'GET',
      });

      console.log('Response status:', response.status);
      console.log('Response ok:', response.ok);

      if (!response.ok) {
        let errorMessage = 'Failed to list guidelines';
        try {
          const error = await response.json();
          errorMessage = error.detail || errorMessage;
          
          // Check for authentication errors
          if (response.status === 401 || response.status === 403) {
            console.error('Authentication error. Please ensure you are logged in.');
            errorMessage = 'Authentication required. Please log in.';
          }
        } catch (e) {
          console.error('Could not parse error response:', e);
        }
        throw new Error(errorMessage);
      }

      const data = await response.json();
      console.log('Guidelines data received:', data);
      return data;
    } catch (error) {
      console.error('Fetch error:', error);
      throw error;
    }
  }

  /**
   * Get criteria for a specific guideline
   */
  async getGuidelineCriteria(guidelineId: string): Promise<Criteria[]> {
    const response = await this.authenticatedFetch(
      `${this.baseUrl}/api/v1/guidelines/${guidelineId}/criteria/`, 
      {
        method: 'GET',
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to get guideline criteria');
    }

    return response.json();
  }

  /**
   * Delete a guideline
   */
  async deleteGuideline(guidelineId: string): Promise<void> {
    const response = await this.authenticatedFetch(
      `${this.baseUrl}/api/v1/guidelines/${guidelineId}`, 
      {
        method: 'DELETE',
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to delete guideline');
    }
  }

  /**
   * Create a new guideline
   */
  async createGuideline(request: GuidelineCreateRequest): Promise<Guideline> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/guidelines`, {
      method: 'POST',
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || 'Failed to upload guideline');
    }

    return response.json();
  }

  /**
   * Update an existing guideline
   */
  async updateGuideline(guidelineId: string, request: GuidelineUpdateRequest): Promise<Guideline> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/guidelines/${guidelineId}`, {
      method: 'PUT',
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || 'Failed to update guideline');
    }

    return response.json();
  }
}

// Export a default instance
export const guidelinesAPI = new GuidelinesAPIClient();
