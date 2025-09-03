/**
 * Guidelines API client for interacting with the backend guidelines service
 */

import { Guideline, Criteria } from '../types';
import { AuthenticatedAPIClient } from './client';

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
  async createGuideline(formData: FormData): Promise<Guideline> {
    const authHeaders = await this.getAuthHeaders();
    const headers: Record<string, string> = {};
    
    // Convert HeadersInit to plain object and remove Content-Type
    if (authHeaders instanceof Headers) {
      authHeaders.forEach((value, key) => {
        if (key.toLowerCase() !== 'content-type') {
          headers[key] = value;
        }
      });
    } else if (typeof authHeaders === 'object') {
      Object.entries(authHeaders).forEach(([key, value]) => {
        if (key.toLowerCase() !== 'content-type' && typeof value === 'string') {
          headers[key] = value;
        }
      });
    }
    
    const response = await fetch(`${this.baseUrl}/api/v1/guidelines`, {
      method: 'POST',
      headers,
      body: formData,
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
  async updateGuideline(guidelineId: string, formData: FormData): Promise<Guideline> {
    const authHeaders = await this.getAuthHeaders();
    const headers: Record<string, string> = {};
    
    // Convert HeadersInit to plain object and remove Content-Type
    if (authHeaders instanceof Headers) {
      authHeaders.forEach((value, key) => {
        if (key.toLowerCase() !== 'content-type') {
          headers[key] = value;
        }
      });
    } else if (typeof authHeaders === 'object') {
      Object.entries(authHeaders).forEach(([key, value]) => {
        if (key.toLowerCase() !== 'content-type' && typeof value === 'string') {
          headers[key] = value;
        }
      });
    }
    
    const response = await fetch(`${this.baseUrl}/api/v1/guidelines/${guidelineId}`, {
      method: 'PUT',
      headers,
      body: formData,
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
