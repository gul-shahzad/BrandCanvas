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
