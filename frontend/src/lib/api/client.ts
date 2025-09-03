/**
 * Base API client with authentication support
 */

import { auth } from '@/lib/firebase';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export class AuthenticatedAPIClient {
  protected baseUrl: string;

  constructor(baseUrl?: string) {
    this.baseUrl = baseUrl || API_URL;
  }

  /**
   * Get authentication headers with Firebase ID token
   */
  protected async getAuthHeaders(): Promise<HeadersInit> {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
    };

    const user = auth.currentUser;
    console.log('Current user:', user?.email || 'Not logged in');
    
    if (user) {
      try {
        const token = await user.getIdToken();
        headers['Authorization'] = `Bearer ${token}`;
        console.log('Auth token added to headers');
      } catch (error) {
        console.error('Failed to get auth token:', error);
      }
    } else {
      console.warn('No authenticated user found. API calls will fail.');
    }

    return headers;
  }

  /**
   * Make an authenticated fetch request
   */
  protected async authenticatedFetch(url: string, options: RequestInit = {}): Promise<Response> {
    const authHeaders = await this.getAuthHeaders();

    const response = await fetch(url, {
      ...options,
      headers: {
        ...authHeaders,
        ...options.headers,
      },
    });

    return response;
  }
}
