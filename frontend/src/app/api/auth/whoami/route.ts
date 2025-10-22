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
 * WhoAmI API Route
 *
 * This route returns the current user's authentication status for IAP.
 *
 * This endpoint checks for IAP authentication headers and returns:
 * - authenticated: true if IAP headers are present
 * - iap_authenticated: true if IAP headers are present
 * - user: IAP user information
 */

import { NextRequest, NextResponse } from 'next/server';

/**
 * GET /api/auth/whoami
 *
 * Returns IAP authentication status
 */
export async function GET(request: NextRequest) {
  try {
    // Check for IAP authentication
    const iapEmail = request.headers.get('X-Goog-Authenticated-User-Email');
    if (iapEmail) {
      // IAP email format: "accounts.google.com:user@example.com"
      const email = iapEmail.replace('accounts.google.com:', '');

      return new NextResponse(
        JSON.stringify({
          authenticated: true,
          iap_authenticated: true,
          auth_method: 'iap',
          user: {
            email,
            uid: email,
            email_verified: true,
          },
        }),
        {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }
      );
    }

    // No IAP authentication found
    return new NextResponse(
      JSON.stringify({
        authenticated: false,
        iap_authenticated: false,
        auth_method: null,
        user: null,
      }),
      {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }
    );
  } catch (error) {
    console.error('WhoAmI error:', error);

    return new NextResponse(
      JSON.stringify({
        error: error instanceof Error ? error.message : 'Failed to check authentication',
      }),
      {
        status: 500,
        headers: { 'Content-Type': 'application/json' },
      }
    );
  }
}
