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
 * Base API client with IAP authentication support
 *
 * With IAP enabled, all requests go through the Next.js proxy which:
 * 1. Extracts user info from IAP headers
 * 2. Adds service account OIDC token for Cloud Run auth
 * 3. Forwards to backend with user context
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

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

    if (!(options.body instanceof FormData)) {
      headers = {
        'Content-Type': 'application/json',
        ...options.headers,
      };
    }

    const fetchOptions: RequestInit = {
      ...options,
      headers,
    };

    if (this.useProxy) {
      // Use Next.js API proxy route (production with IAP)
      const proxyUrl = this.getProxyUrl(url);
      console.log(`Using proxy route: ${proxyUrl}`);

      const response = await fetch(proxyUrl, fetchOptions);

      return response;
    } else {
      // Direct backend call (local development, no auth)
      console.log(`Direct backend call: ${url}`);

      const response = await fetch(url, fetchOptions);

      return response;
    }
  }
}
