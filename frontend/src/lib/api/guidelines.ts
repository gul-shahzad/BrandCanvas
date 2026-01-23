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
 * Guidelines API client for interacting with the backend guidelines service
 */

import { Criteria, Guideline } from "../types";
import { AuthenticatedAPIClient } from "./client";

export interface GuidelineCreateRequest {
  name: string;
  description: string;
  applicable_categories: string[];
  file: File;
}

export interface GuidelineUpdateRequest {
  name?: string;
  description?: string;
  applicable_categories?: string[];
  file?: File;
  gcs_path?: string;
  content_type?: string;
  criteria?: Criteria[];
}

export class GuidelinesAPIClient extends AuthenticatedAPIClient {
  constructor(baseUrl?: string) {
    super(baseUrl);
    console.log("GuidelinesAPIClient initialized with baseUrl:", this.baseUrl);
  }

  /**
   * List all guidelines
   */
  async listGuidelines(): Promise<Guideline[]> {
    const url = `${this.baseUrl}/api/v1/guidelines`;
    console.log("Attempting to fetch guidelines from:", url);

    try {
      const response = await this.authenticatedFetch(url, {
        method: "GET",
      });

      console.log("Response status:", response.status);
      console.log("Response ok:", response.ok);

      if (!response.ok) {
        let errorMessage = "Failed to list guidelines";
        try {
          const error = await response.json();
          errorMessage = error.detail || errorMessage;

          // Check for authentication errors
          if (response.status === 401 || response.status === 403) {
            console.error(
              "Authentication error. Please ensure you are logged in."
            );
            errorMessage = "Authentication required. Please log in.";
          }
        } catch (e) {
          console.error("Could not parse error response:", e);
        }
        throw new Error(errorMessage);
      }

      const data = await response.json();
      console.log("Guidelines data received:", data);
      return data;
    } catch (error) {
      console.error("Fetch error:", error);
      throw error;
    }
  }

  /**
   * Get criteria for a specific guideline
   */
  async getGuidelineCriteria(guidelineId: string): Promise<Criteria[]> {
    const response = await this.authenticatedFetch(
      `${this.baseUrl}/api/v1/guidelines/${guidelineId}/criteria`,
      {
        method: "GET",
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Failed to get guideline criteria");
    }

    return response.json();
  }

  /**
   * Get a specific guideline by ID (for polling status)
   */
  async getGuideline(guidelineId: string): Promise<Guideline> {
    const response = await this.authenticatedFetch(
      `${this.baseUrl}/api/v1/guidelines/${guidelineId}`,
      {
        method: "GET",
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Failed to get guideline");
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
        method: "DELETE",
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Failed to delete guideline");
    }
  }

  /**
   * Create a new guideline from a GCS path
   */
  async createGuidelineFromGCS(request: {
    name: string;
    description: string;
    applicable_categories: string[];
    gcs_path: string;
    content_type: string;
  }): Promise<Guideline> {
    const response = await this.authenticatedFetch(
      `${this.baseUrl}/api/v1/guidelines/from-gcs`,
      {
        method: "POST",
        body: JSON.stringify(request),
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Failed to create guideline from GCS");
    }

    return response.json();
  }

  /**
   * Create a manual guideline
   */
  async createManualGuideline(request: {
    name: string;
    description: string;
    applicable_categories: string[];
    criteria: Criteria[];
  }): Promise<Guideline> {
    const response = await this.authenticatedFetch(
      `${this.baseUrl}/api/v1/guidelines/manual`,
      {
        method: "POST",
        body: JSON.stringify(request),
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Failed to create manual guideline");
    }

    return response.json();
  }

  /**
   * Update guideline
   */
  async updateGuideline(guideline_id: string, request: {
    name?: string;
    description?: string;
    applicable_categories?: string[];
    gcs_path?: string;
    content_type?: string;
    criteria?: Criteria[];
  }): Promise<Guideline> {
    const response = await this.authenticatedFetch(
      `${this.baseUrl}/api/v1/guidelines/${guideline_id}`,
      {
        method: "PUT",
        body: JSON.stringify(request),
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Failed to update guideline");
    }

    return response.json();
  }
}

// Export a default instance
export const guidelinesAPI = new GuidelinesAPIClient();
