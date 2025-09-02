/**
 * Campaigns API client for interacting with the backend campaigns service
 */

import { Campaign, CampaignCreateRequest, CampaignUpdateRequest, Report, AssetGroup, Guideline } from '../types';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export class CampaignsAPIClient {
  private baseUrl: string;

  constructor(baseUrl?: string) {
    this.baseUrl = baseUrl || API_URL;
    console.log('CampaignsAPIClient initialized with baseUrl:', this.baseUrl);
  }

  /**
   * List all campaigns
   */
  async listCampaigns(): Promise<Campaign[]> {
    const url = `${this.baseUrl}/api/v1/campaigns`;
    console.log('Attempting to fetch campaigns from:', url);
    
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
    const response = await fetch(`${this.baseUrl}/api/v1/campaigns`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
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
    const response = await fetch(`${this.baseUrl}/api/v1/campaigns/${campaignId}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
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
    const response = await fetch(`${this.baseUrl}/api/v1/campaigns/${campaignId}/evaluate`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to evaluate campaign');
    }

    return response.json();
  }

  /**
   * Submit campaign for approval
   */
  async submitCampaign(campaignId: string): Promise<Campaign> {
    const response = await fetch(`${this.baseUrl}/api/v1/campaigns/${campaignId}/submit`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to submit campaign');
    }

    return response.json();
  }

  /**
   * Get evaluation report
   */
  async getReport(reportId: string): Promise<Report> {
    const response = await fetch(`${this.baseUrl}/api/v1/reports/${reportId}`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to get report');
    }

    return response.json();
  }
}

// Export a default instance
export const campaignsAPI = new CampaignsAPIClient();