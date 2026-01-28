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
 * Campaigns API client for interacting with the backend campaigns service
 */

import { Campaign, CampaignCreateRequest, CampaignUpdateRequest, CampaignStatusUpdateRequest, CampaignStatus, Report } from '../types';
import { AuthenticatedAPIClient } from './client';

export class CampaignsAPIClient extends AuthenticatedAPIClient {
  constructor(baseUrl?: string) {
    super(baseUrl);
    console.log('CampaignsAPIClient initialized with baseUrl:', this.baseUrl);
  }

  /**
   * List all campaigns
   */
  async listCampaigns(): Promise<Campaign[]> {
    const url = `${this.baseUrl}/api/v1/campaigns`;
    console.log('Attempting to fetch campaigns from:', url);

    try {
      const response = await this.authenticatedFetch(url, {
        method: 'GET',
      });

      console.log('Response status:', response.status);
      console.log('Response ok:', response.ok);

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to list campaigns');
      }

      const data = await response.json();
      console.log('Campaigns data received:', data);
      return data;
    } catch (error) {
      console.error('Fetch error:', error);
      throw error;
    }
  }

  /**
   * Get a single campaign by ID
   */
  async getCampaign(campaignId: string): Promise<Campaign> {
    const url = `${this.baseUrl}/api/v1/campaigns/${campaignId}`;
    console.log('Attempting to fetch campaign from:', url);

    try {
      const response = await this.authenticatedFetch(url, {
        method: 'GET',
      });

      console.log('Response status:', response.status);
      console.log('Response ok:', response.ok);

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to get campaign');
      }

      const data = await response.json();
      console.log('Campaign data received:', data);
      return data;
    } catch (error) {
      console.error('Fetch error:', error);
      throw error;
    }
  }

  /**
   * Create a new campaign
   */
  async createCampaign(campaign: CampaignCreateRequest): Promise<Campaign> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/campaigns`, {
      method: 'POST',
      body: JSON.stringify(campaign),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to create campaign');
    }

    return response.json();
  }

  /**
   * Update an existing campaign
   */
  async updateCampaign(campaignId: string, update: CampaignUpdateRequest): Promise<Campaign> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/campaigns/${campaignId}`, {
      method: 'PUT',
      body: JSON.stringify(update),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to update campaign');
    }

    return response.json();
  }

  /**
   * Trigger campaign evaluation (returns report_id to poll for status)
   */
  async evaluateCampaign(campaignId: string): Promise<{ report_id: string }> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/campaigns/${campaignId}/evaluate`, {
      method: 'POST',
    });

    if (!response.ok) {
      // Handle non-JSON errors (e.g., 504 Gateway Timeout from proxy/LB)
      const contentType = response.headers.get('content-type');
      if (contentType && contentType.includes('application/json')) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to evaluate campaign');
      } else {
        const errorText = await response.text();
        throw new Error(errorText || `Failed to evaluate campaign (${response.status})`);
      }
    }

    return response.json();
  }

  /**
   * Update campaign status (RESTful endpoint)
   */
  async updateCampaignStatus(campaignId: string, status: CampaignStatus): Promise<Campaign> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/campaigns/${campaignId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ campaign_status: status }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to update campaign status');
    }

    return response.json();
  }

  /**
   * Submit campaign for approval (convenience method)
   */
  async submitCampaign(campaignId: string): Promise<Campaign> {
    return this.updateCampaignStatus(campaignId, CampaignStatus.PENDING_APPROVAL);
  }

  /**
   * Get evaluation report
   */
  async getReport(reportId: string): Promise<Report> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/reports/${reportId}`, {
      method: 'GET',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to get report');
    }

    return response.json();
  }

  /**
   * Delete a campaign
   */
  async deleteCampaign(campaignId: string): Promise<void> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/campaigns/${campaignId}`, {
      method: 'DELETE',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to delete campaign');
    }
  }

  /**
   * Unpublish a campaign (set back to DRAFT status) - convenience method
   */
  async unpublishCampaign(campaignId: string): Promise<Campaign> {
    return this.updateCampaignStatus(campaignId, CampaignStatus.DRAFT);
  }

  /**
   * List all evaluation reports for a campaign
   */
  async listCampaignReports(campaignId: string): Promise<Report[]> {
    const response = await this.authenticatedFetch(`${this.baseUrl}/api/v1/campaigns/${campaignId}/reports`, {
      method: 'GET',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to list campaign reports');
    }

    return response.json();
  }
}

// Export a default instance
export const campaignsAPI = new CampaignsAPIClient();
