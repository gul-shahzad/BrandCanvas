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

import { AuthenticatedAPIClient } from './client';

class FeedbackAPI extends AuthenticatedAPIClient {
  async submitFeedback(email: string | null, message: string): Promise<void> {
    const url = `${this.baseUrl}/api/v1/feedback`;
    const response = await this.authenticatedFetch(url, {
      method: 'POST',
      body: JSON.stringify({ email, message }),
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || 'Failed to submit feedback');
    }
  }
}

export const feedbackAPI = new FeedbackAPI();
