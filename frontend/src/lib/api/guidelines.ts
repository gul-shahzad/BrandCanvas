/**
 * Guidelines API client for interacting with the backend guidelines service
 */

import { Guideline } from '../types';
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
    const url = `${this.baseUrl}/api/v1/guidelines`;
    console.log('Attempting to fetch guidelines from:', url);
    
    try {
      const response = await this.authenticatedFetch(url, {
        method: 'GET',
      });

      console.log('Response status:', response.status);
      console.log('Response ok:', response.ok);

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to list guidelines');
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
