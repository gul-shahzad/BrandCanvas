# Authentication Architecture

Brand Canvas uses a secure service-to-service authentication model combined with Identity-Aware Proxy (IAP) for user identity.

## Overview

The authentication flow follows these steps:

1. **User Authentication**: Users access the frontend through Identity-Aware Proxy (IAP). IAP handles the initial Google login and ensures only authorized users can reach the frontend.
2. **Identity Propagation**: IAP injects identity headers (like `X-Goog-Authenticated-User-Email`) into requests reaching the frontend.
3. **Frontend Proxy**: The Next.js frontend acts as a proxy for all backend API calls. This is handled by the route `/api/proxy/[...path]`.
4. **Service-to-Service Auth**: 
   - The frontend service account requests an OIDC token from the Google Metadata Server, using the Backend URL as the audience.
   - The frontend attaches this OIDC token to the `Authorization: Bearer` header.
   - The frontend extracts the user identity from IAP headers and packages it into a `User-Context` JSON header.
5. **Backend Validation**: The backend receives the request and:
   - Validates the OIDC token to ensure it comes from a trusted service account (the frontend).
   - Extracts the user identity from the `User-Context` header.

## Frontend Implementation

### Identity Extraction

The frontend extracts user information from headers provided by IAP:

```typescript
// frontend/src/app/api/proxy/[...path]/route.ts
const iapEmail = request.headers.get('X-Goog-Authenticated-User-Email');
if (iapEmail) {
  const email = iapEmail.replace('accounts.google.com:', '');
  const userContext = {
    email,
    uid: email,
    email_verified: true,
    auth_method: 'iap',
  };
}
```

### Proxying Requests

All API requests from the browser are made to the local `/api/proxy/v1/...` endpoint, which then forwards them to the backend with appropriate credentials.

## Backend Implementation

### Authentication Middleware

The backend uses a FastAPI dependency to validate incoming requests:

```python
# backend/core/auth.py
async def authenticate(self, request: Request) -> dict:
    auth_header = request.headers.get("Authorization", "")
    user_context_header = request.headers.get("User-Context")

    # 1. Verify service account OIDC token
    # 2. Extract user context from header
    return self.service_auth.verify_service_to_service_auth(token, user_context_header)
```

## Local Development

For local development, authentication can be disabled to simplify the workflow.

### Backend
Set `AUTH_DISABLED=True` in your `.env` file. This will mock a default user for all requests.

### Frontend
Set `NEXT_PUBLIC_AUTH_DISABLED=true` in `frontend/.env.local`. This allows the frontend to bypass IAP header checks and make direct calls (if configured) or handle missing headers gracefully.

## Security Configuration

### IAP Setup
1. Enable IAP for your Cloud Run frontend service.
2. Add the `IAP-secured Web App User` role to users or groups who should have access.

### Service Account Permissions
- The **Frontend Service Account** needs no special roles to call the backend, other than being allowed in the backend's allowed list.
- The **Backend Cloud Run Service** must be configured to allow "Internal and Cloud Load Balancing" traffic if IAP is used through a Load Balancer, or configured to allow authenticated invocations from the frontend service account.

## Troubleshooting

1. **401 Unauthorized**: Usually means the `Authorization` header is missing or the OIDC token is invalid/expired.
2. **Missing User-Context**: The frontend failed to extract IAP headers or failed to forward them.
3. **403 Forbidden**: The service account making the call is not in the backend's `ALLOWED_SERVICE_ACCOUNTS` list.
