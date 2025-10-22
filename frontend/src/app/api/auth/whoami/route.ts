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
