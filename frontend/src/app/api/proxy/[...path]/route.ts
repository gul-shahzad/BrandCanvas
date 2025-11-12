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
 * Next.js API Proxy Route for IAP Authentication
 *
 * This route proxies requests to the backend API with service account authentication.
 * It handles service-to-service authentication for IAP by:
 * 1. Extracting user context from IAP headers
 * 2. Getting an OIDC token for the backend service (Cloud Run auth)
 * 3. Forwarding the request with both the service token and user context
 */

import { NextRequest, NextResponse } from 'next/server';

export const config = {
  api: {
    bodyParser: {
      sizeLimit: '1000mb',
    },
  },
};

const BACKEND_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

/**
 * Extract user context from IAP headers.
 */
async function extractUserContext(request: NextRequest): Promise<any> {
  // Check for IAP headers
  const iapEmail = request.headers.get('X-Goog-Authenticated-User-Email');
  if (iapEmail) {
    // IAP email format: "accounts.google.com:user@example.com"
    const email = iapEmail.replace('accounts.google.com:', '');
    return {
      email,
      uid: email,
      email_verified: true,
      auth_method: 'iap',
    };
  }

  // No IAP headers found
  throw new Error('IAP authentication required. This proxy only handles IAP mode.');
}

/**
 * Get OIDC token for service-to-service authentication.
 * This uses the frontend service account to authenticate with the backend.
 */
async function getServiceToken(): Promise<string> {
  // In Cloud Run, we can use the metadata server to get OIDC tokens
  // For local development, this will fail gracefully

  if (process.env.NODE_ENV === 'development') {
    // In development, skip service account auth (backend is also in dev mode)
    console.log('Development mode: skipping service token');
    return '';
  }

  try {
    console.debug('Attempting to get service account OIDC token for:', BACKEND_URL);
    const { GoogleAuth } = await import('google-auth-library');
    const auth = new GoogleAuth();

    // Get an OIDC token with the backend URL as the audience
    const client = await auth.getIdTokenClient(BACKEND_URL);
    const token = await client.idTokenProvider.fetchIdToken(BACKEND_URL);

    if (!token) {
      console.error('Service token is empty!');
      throw new Error('Failed to get service account token');
    }

    console.debug('Successfully obtained service token (length:', token.length, ')');
    return token;
  } catch (error) {
    console.error('Failed to get service token:', error);
    // In production, this is a critical error
    throw new Error(`Service account authentication failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
  }
}

/**
 * Proxy the request to the backend API
 */
async function proxyRequest(
  request: NextRequest,
  method: string,
  pathSegments: string[]
): Promise<NextResponse> {
  try {
    // Extract user context from IAP headers
    const userContext = await extractUserContext(request);

    // Get service account token (for service-to-service auth with Cloud Run)
    const serviceToken = await getServiceToken();

    // Build the backend URL
    const path = pathSegments.join('/');
    const backendUrl = `${BACKEND_URL}/api/${path}`;

    // Copy query parameters
    const url = new URL(backendUrl);
    request.nextUrl.searchParams.forEach((value, key) => {
      url.searchParams.set(key, value);
    });

    // Build headers
    const headers = new Headers();

    // Add Context & Auth
    headers.set('User-Context', JSON.stringify(userContext));
    if (serviceToken) {
      headers.set('Authorization', `Bearer ${serviceToken}`);
    }

    const incomingContentType = request.headers.get('Content-Type');
    if (incomingContentType) {
      headers.set('Content-Type', incomingContentType);
    }

    // Handle Body
    const body = (method !== 'GET' && method !== 'HEAD') ? request.body : undefined;

    // Make the proxied request
    const response = await fetch(url.toString(), {
      method,
      headers,
      body,
      // @ts-expect-error: 'duplex' is required for streaming bodies in Node envs
      duplex: body ? 'half' : undefined,
    });

    // 1. Check for No Content status (204)
    if (response.status === 204) {
      return new NextResponse(null, {
        status: 204,
        statusText: response.statusText,
      });
    }

    // 2. Read as Buffer (Prevents corruption of images/files)
    const responseBody = await response.arrayBuffer();

    // 3. Determine correct response Content-Type
    const responseContentType = response.headers.get('Content-Type') || 'application/json';

    return new NextResponse(responseBody, {
      status: response.status,
      statusText: response.statusText,
      headers: {
        'Content-Type': responseContentType,
      },
    });

  } catch (error) {
    console.error('Proxy error:', error);

    // Return a valid JSON error so the frontend doesn't crash with "Unexpected token <"
    return new NextResponse(
      JSON.stringify({
        detail: error instanceof Error ? error.message : 'Proxy request failed',
      }),
      {
        status: 500,
        headers: { 'Content-Type': 'application/json' },
      }
    );
  }
}

// Export HTTP method handlers
export async function GET(
  request: NextRequest,
  { params }: { params: { path: string[] } }
) {
  return proxyRequest(request, 'GET', params.path);
}

export async function POST(
  request: NextRequest,
  { params }: { params: { path: string[] } }
) {
  return proxyRequest(request, 'POST', params.path);
}

export async function PUT(
  request: NextRequest,
  { params }: { params: { path: string[] } }
) {
  return proxyRequest(request, 'PUT', params.path);
}

export async function PATCH(
  request: NextRequest,
  { params }: { params: { path: string[] } }
) {
  return proxyRequest(request, 'PATCH', params.path);
}

export async function DELETE(
  request: NextRequest,
  { params }: { params: { path: string[] } }
) {
  return proxyRequest(request, 'DELETE', params.path);
}
