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

"""Cloud Run service-to-service authentication module."""

import json
import logging
from typing import Optional

from fastapi import HTTPException, status
from google.auth.transport import requests
from google.oauth2 import id_token

logger = logging.getLogger(__name__)


class ServiceAuth:
  """Service-to-service authentication for Cloud Run."""

  def __init__(
    self,
    expected_audience: Optional[str] = None,
    allowed_service_accounts: Optional[list[str]] = None,
  ):
    """
    Initialize service-to-service authentication.

    Args:
        expected_audience: Expected audience (backend service URL)
        allowed_service_accounts: List of allowed service account emails
    """
    self.expected_audience = expected_audience
    self.allowed_service_accounts = allowed_service_accounts or []

  def verify_service_token(self, bearer_token: str, audience: Optional[str] = None) -> dict:
    """
    Verify a Cloud Run service account OIDC token.

    Args:
        bearer_token: The OIDC token from Authorization: Bearer header
        audience: Expected audience (defaults to configured audience)

    Returns:
        Service account information dict with service_account and auth_method

    Raises:
        HTTPException: If token is invalid or verification fails
    """
    try:
      # Use provided audience or fall back to configured
      aud = audience or self.expected_audience

      if not aud:
        logger.error("No audience configured for service token verification")
        raise HTTPException(
          status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
          detail="Service token audience not configured",
        )

      # Verify the OIDC token
      decoded_token = id_token.verify_token(
        bearer_token,
        requests.Request(),
        audience=aud,
      )

      # Extract service account email
      service_account = decoded_token.get("email")

      if not service_account:
        logger.error("No email claim found in service token")
        raise HTTPException(
          status_code=status.HTTP_401_UNAUTHORIZED,
          detail="Invalid service token: missing email claim",
        )

      # Validate service account is in allowed list (if configured)
      if self.allowed_service_accounts and service_account not in self.allowed_service_accounts:
        logger.warning(f"Unauthorized service account: {service_account}")
        raise HTTPException(
          status_code=status.HTTP_403_FORBIDDEN,
          detail=f"Service account {service_account} not authorized",
        )

      logger.info(f"Successfully verified service token from: {service_account}")

      return {
        "service_account": service_account,
        "auth_method": "service_account",
        "token_claims": decoded_token,
      }

    except ValueError as e:
      logger.warning(f"Invalid service token: {e}")
      raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=f"Invalid service token: {e}",
      ) from e
    except HTTPException:
      # Re-raise HTTPExceptions as-is
      raise
    except Exception as e:
      logger.error(f"Error verifying service token: {e}")
      raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate service credentials",
      ) from e

  def extract_user_context(self, user_context_header: str) -> dict:
    """
    Extract and validate user context from X-User-Context header.

    Args:
        user_context_header: JSON string with user information

    Returns:
        User information dict

    Raises:
        HTTPException: If user context is invalid
    """
    try:
      user_context = json.loads(user_context_header)

      # Validate required fields
      if not user_context.get("email"):
        raise ValueError("User context missing required field: email")

      logger.debug(f"Extracted user context for: {user_context.get('email')}")
      return user_context

    except json.JSONDecodeError as e:
      logger.error(f"Invalid JSON in X-User-Context header: {e}")
      raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid user context format",
      ) from e
    except ValueError as e:
      logger.error(f"Invalid user context: {e}")
      raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=str(e),
      ) from e

  def verify_service_to_service_auth(
    self, bearer_token: str, user_context_header: str, audience: Optional[str] = None
  ) -> dict:
    """
    Verify service-to-service authentication and extract user context.

    This method:
    1. Verifies the service account OIDC token
    2. Extracts user context from the header
    3. Returns combined user information

    Args:
        bearer_token: The OIDC token from Authorization: Bearer header
        user_context_header: JSON string with user information
        audience: Expected audience (defaults to configured audience)

    Returns:
        User information dict with auth_method, calling_service, and user details

    Raises:
        HTTPException: If authentication fails
    """
    # Verify service account token
    service_info = self.verify_service_token(bearer_token, audience)

    # Extract user context
    user_context = self.extract_user_context(user_context_header)

    # Combine service and user information
    return {
      **user_context,
      "auth_method": "service_to_service",
      "calling_service": service_info["service_account"],
    }


def get_service_auth(
  expected_audience: Optional[str] = None,
  allowed_service_accounts: Optional[list[str]] = None,
) -> ServiceAuth:
  """
  Factory function to create a ServiceAuth instance.

  Args:
      expected_audience: Expected audience for service tokens
      allowed_service_accounts: List of allowed service account emails

  Returns:
      Configured ServiceAuth instance
  """
  return ServiceAuth(
    expected_audience=expected_audience,
    allowed_service_accounts=allowed_service_accounts,
  )
