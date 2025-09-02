/**
 * Guidelines API client for interacting with the backend guidelines service
 */

import { Guideline } from '../types';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export class GuidelinesAPIClient {
  private baseUrl: string;

  constructor(baseUrl?: string) {
    this.baseUrl = baseUrl || API_URL;
    console.log('GuidelinesAPIClient initialized with baseUrl:', this.baseUrl);
  }

  /**
   * List all guidelines
   */
  async listGuidelines(): Promise<Guideline[]> {
    const url = `${this.baseUrl}/api/v1/guidelines`;
    console.log('Attempting to fetch guidelines from:', url);
    
    try {
      const response = await fetch(url, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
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
    const response = await fetch(`${this.baseUrl}/api/v1/guidelines`, {
      method: 'POST',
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
    const response = await fetch(`${this.baseUrl}/api/v1/guidelines/${guidelineId}`, {
      method: 'PUT',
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
