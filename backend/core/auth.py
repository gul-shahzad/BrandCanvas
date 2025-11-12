# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Service-to-service authentication middleware for Cloud Run."""

import logging

from fastapi import HTTPException, Request, status

from backend.core.config import settings
from backend.core.service_auth import ServiceAuth

logger = logging.getLogger(__name__)


class ServiceToServiceAuth:
  """
  Service-to-service authentication for Cloud Run.

  Validates OIDC tokens from trusted service accounts and extracts user context.
  """

  def __init__(self):
    """Initialize service-to-service authentication."""
    # Configure allowed service accounts for service-to-service auth
    allowed_sas = [settings.FRONTEND_SERVICE_ACCOUNT] if settings.FRONTEND_SERVICE_ACCOUNT else []
    self.service_auth = ServiceAuth(
      expected_audience=settings.BACKEND_SERVICE_URL,
      allowed_service_accounts=allowed_sas,
    )

  async def authenticate(self, request: Request) -> dict:
    """
    Authenticate request using service-to-service authentication.

    Expects:
    - Authorization: Bearer <OIDC_token> (service account identity)
    - OR X-Serverless-Authorization: Bearer <OIDC_token>
    - User-Context: JSON with user information from IAP (optional for direct uploads)

    Args:
        request: The FastAPI request object

    Returns:
        User information dict with uid, email, auth_method, etc.

    Raises:
        HTTPException: If authentication fails
    """
    auth_header = request.headers.get("Authorization") or request.headers.get("X-Serverless-Authorization")
    # Check both 'User-Context' (new) and 'X-User-Context' (legacy) headers
    user_context_header = request.headers.get("User-Context") or request.headers.get("X-User-Context")

    if not auth_header or not auth_header.startswith("Bearer "):
      logger.warning("Missing Authorization or X-Serverless-Authorization header with Bearer token")
      raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Missing Authorization header.",
      )

    if not user_context_header:
      logger.warning("Missing User-Context header, assuming direct call from frontend service.")
      # Create a dummy user context representing the frontend service itself.
      # The user's identity is not known in this flow.
      user_context_header = '{"email": "frontend-service@system.gserviceaccount.com", "uid": "frontend-service"}'

    try:
      logger.debug("Attempting service-to-service authentication")
      token = auth_header[7:]  # Remove "Bearer " prefix
      return self.service_auth.verify_service_to_service_auth(token, user_context_header)
    except HTTPException as e:
      logger.warning(f"Service-to-service auth failed: {e.detail}")
      raise


# Global service-to-service auth instance
_service_auth = ServiceToServiceAuth()


async def get_current_user_multi(request: Request) -> dict:
  """
  FastAPI dependency for service-to-service authentication.

  Validates Cloud Run OIDC tokens from trusted frontend service account.

  Args:
      request: The FastAPI request object

  Returns:
      User information dict with uid, email, auth_method, etc.

  Raises:
      HTTPException: If authentication fails
  """
  if settings.AUTH_DISABLED:
    return {
      "uid": "local-dev-user",
      "email": "dev@local.host",
      "auth_method": "local-dev",
    }
  # Skip authentication for OPTIONS requests (CORS preflight)
  if request.method == "OPTIONS":
    return {
      "uid": "cors-preflight",
      "email": "preflight@cors",
      "auth_method": "none",
      "is_preflight": True,
    }

  return await _service_auth.authenticate(request)
