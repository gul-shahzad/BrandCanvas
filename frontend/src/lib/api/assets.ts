/**
 * Assets API client for interacting with the backend assets service
 */

import { AssetGroup, AssetEvaluation, Guideline } from '../types';
import { AuthenticatedAPIClient } from './client';

export class AssetsAPIClient extends AuthenticatedAPIClient {
  constructor(baseUrl?: string) {
    super(baseUrl);
    console.log('AssetsAPIClient initialized with baseUrl:', this.baseUrl);
  }

  /**
   * List all asset groups
   */
  async listAssetGroups(): Promise<AssetGroup[]> {
    const url = `${this.baseUrl}/api/v1/assets/`;  // Added trailing slash to prevent redirect
    console.log('Attempting to fetch asset groups from:', url);

    try {
      const response = await this.authenticatedFetch(url, {
        method: 'GET',
      });

      console.log('Response status:', response.status);
      console.log('Response ok:', response.ok);

      if (!response.ok) {
        let errorMessage = 'Failed to list asset groups';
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
      console.log('Asset groups data received:', data);
      return data;
    } catch (error) {
      console.error('Fetch error:', error);
      throw error;
    }
  }

  /**
   * Update an asset group
   */
  async updateAssetGroup(assetGroupId: string, update: { name: string; category: string; tags?: string[] }): Promise<AssetGroup> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/assets/${assetGroupId}`, {
      method: 'PUT',
      body: JSON.stringify(update),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to update asset group');
    }

    return response.json();
  }

  /**
   * Delete an asset group
   */
  async deleteAssetGroup(assetGroupId: string): Promise<void> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/assets/${assetGroupId}`, {
      method: 'DELETE',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to delete asset group');
    }
  }

  /**
   * Upload a new asset
   */
  async uploadAsset(file: File, name: string, category: string): Promise<AssetGroup> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('name', name);
    formData.append('category', category);

    // Get auth headers but remove Content-Type (FormData sets it)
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

    const response = await fetch(`${this.baseUrl}/api/v1/assets/`, {
      method: 'POST',
      headers,
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to upload asset');
    }

    return response.json();
  }

  /**
   * Create a new asset from a GCS path
   */
  async createAssetFromGCS(request: { name: string; category: string; prompt: string; gcs_path: string; thumbnail_gcs_path?: string; tags?: string[] }): Promise<AssetGroup> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/assets/from-gcs/`, {
      method: 'POST',
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to create asset from GCS');
    }

    return response.json();
  }

  /**
   * Evaluate an asset against guidelines
   */
  async evaluateAsset(assetGroupId: string, guidelines: Guideline[], additionalGuidance: string = ''): Promise<AssetEvaluation> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/assets/${assetGroupId}/evaluate`, {
      method: 'POST',
      body: JSON.stringify({
        guidelines,
        additional_guidance: additionalGuidance,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to evaluate asset');
    }

    return response.json();
  }
}

// Export a default instance
export const assetsAPI = new AssetsAPIClient();
