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
 * Base API client with IAP and direct-to-backend authentication support
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

async function getIdToken(targetAudience: string): Promise<string | null> {
  // This function will only work when running on Google Cloud.
  // For local development, it will fail, and we'll proceed without an auth header.
  if (typeof window === 'undefined' || window.location.hostname.includes('localhost')) {
    console.log('Skipping token fetch for local development or SSR.');
    return null;
  }

  const metadataUrl = `http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity?audience=${targetAudience}`;
  const headers = { "Metadata-Flavor": "Google" };

  try {
    const response = await fetch(metadataUrl, { headers });
    if (response.ok) {
      const token = await response.text();
      return token;
    }
    console.warn(`Failed to fetch ID token from metadata server.`);
  } catch (error) {
    console.warn(`Error accessing metadata server:`, error);
  }
  return null;
}

async function secureFetch(serviceUrl: string, fullUrl: string, init?: RequestInit) {
  const token = await getIdToken(serviceUrl);

  const headers: HeadersInit = init?.headers || {};

  if (token) {
    (headers as Record<string, string>)['X-Serverless-Authorization'] = `Bearer ${token}`;
  }

  const finalInit: RequestInit = {
    ...init,
    headers,
  };

  return fetch(fullUrl, finalInit);
}


// Determine if we should use the proxy
function shouldUseProxy(): boolean {
  // In production with IAP, always use the proxy for service-to-service auth
  // In localhost, make direct calls to backend (no auth required in dev)
  if (typeof window === 'undefined') {
    return false; // Server-side rendering
  }

  const isLocalhost = window.location.hostname.includes('localhost');
  return !isLocalhost;
}

export class AuthenticatedAPIClient {
  protected baseUrl: string;
  protected useProxy: boolean;

  constructor(baseUrl?: string) {
    this.baseUrl = baseUrl || API_URL;
    this.useProxy = false; // Will be determined per request
  }

  /**
   * Convert backend URL to proxy URL
   */
  protected getProxyUrl(url: string): string {
    // Extract the API path from the full URL
    // Example: https://backend.run.app/api/v1/assets → /api/proxy/v1/assets
    const apiPath = url.replace(this.baseUrl + '/api/', '');
    return `/api/proxy/${apiPath}`;
  }

  /**
   * Make an authenticated fetch request
   *
   * - Production: Uses proxy (service-to-service + IAP)
   * - Localhost: Direct backend call (no auth)
   */
  protected async authenticatedFetch(
    url: string,
    options: RequestInit = {}
  ): Promise<Response> {
    this.useProxy = shouldUseProxy();

    let headers: HeadersInit = {
      ...options.headers,
    };

    // For direct uploads with FormData, we need to call the backend directly
    if (options.body instanceof FormData) {
        return secureFetch(this.baseUrl, url, options);
    }

    headers = {
      'Content-Type': 'application/json',
      ...options.headers,
    };

    if (this.useProxy) {
      // Use Next.js API proxy route (production with IAP)
      const proxyUrl = this.getProxyUrl(url);
      console.log(`Using proxy route: ${proxyUrl}`);

      const response = await fetch(proxyUrl, {
        ...options,
        headers,
      });

      return response;
    } else {
      // Direct backend call (local development, no auth)
      console.log(`Direct backend call: ${url}`);

      const response = await fetch(url, {
        ...options,
        headers,
      });

      return response;
    }
  }
}
