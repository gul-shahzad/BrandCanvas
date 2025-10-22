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
    const url = `${this.baseUrl}/api/v1/assets`;  // No trailing slash to avoid redirect issues with proxy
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

    // Determine if we should use the proxy (production with IAP) or direct backend (localhost)
    const useProxy = typeof window !== 'undefined' && !window.location.hostname.includes('localhost');
    const url = useProxy
      ? `/api/proxy/v1/assets/`
      : `${this.baseUrl}/api/v1/assets/`;

    // For FormData uploads, don't set Content-Type header (browser sets it with boundary)
    const response = await fetch(url, {
      method: 'POST',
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
