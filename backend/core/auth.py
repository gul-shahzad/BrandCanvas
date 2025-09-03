"""Firebase Authentication middleware for API protection."""

import logging
import os

import firebase_admin
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth, credentials

logger = logging.getLogger(__name__)


class FirebaseAuth:
  """Firebase authentication service for validating JWT tokens."""

  def __init__(self):
    """Initialize Firebase Admin SDK."""
    self._app = None
    self._initialize_firebase()

  def _initialize_firebase(self) -> None:
    """Initialize Firebase Admin SDK with credentials."""
    try:
      if not firebase_admin._apps:
        cred_path = os.getenv("FIREBASE_CREDENTIALS_PATH")

        if cred_path and os.path.exists(cred_path):
          cred = credentials.Certificate(cred_path)
          self._app = firebase_admin.initialize_app(cred)
          logger.info("Firebase Admin SDK initialized with service account")
        else:
          self._app = firebase_admin.initialize_app()
          logger.info("Firebase Admin SDK initialized with default credentials")
    except Exception as e:
      logger.error(f"Failed to initialize Firebase Admin SDK: {e}")
      raise

  def verify_token(self, token: str) -> dict:
    """
    Verify a Firebase ID token.

    Args:
        token: The Firebase ID token to verify

    Returns:
        Decoded token claims

    Raises:
        HTTPException: If token is invalid or expired
    """
    try:
      decoded_token = auth.verify_id_token(token)
      return decoded_token
    except auth.ExpiredIdTokenError as e:
      logger.warning(f"Expired ID token: {e}")
      raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired"
      ) from e
    except auth.InvalidIdTokenError as e:
      logger.warning(f"Invalid ID token: {e}")
      raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token"
      ) from e
    except Exception as e:
      logger.error(f"Error verifying token: {e}")
      raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
      ) from e


class FirebaseAuthBearer(HTTPBearer):
  """FastAPI dependency for Firebase authentication."""

  def __init__(self, auto_error: bool = True):
    super().__init__(auto_error=auto_error)
    self.firebase_auth = FirebaseAuth()

  async def __call__(self, request: Request) -> dict | None:
    """
    Validate the authorization header and return user claims.

    Args:
        request: The FastAPI request object

    Returns:
        Decoded token claims if valid, None otherwise

    Raises:
        HTTPException: If authentication fails
    """
    credentials: HTTPAuthorizationCredentials = await super().__call__(request)

    if not credentials:
      if self.auto_error:
        raise HTTPException(
          status_code=status.HTTP_401_UNAUTHORIZED,
          detail="Authorization header missing",
        )
      return None

    if credentials.scheme != "Bearer":
      if self.auto_error:
        raise HTTPException(
          status_code=status.HTTP_401_UNAUTHORIZED,
          detail="Invalid authentication scheme",
        )
      return None

    return self.firebase_auth.verify_token(credentials.credentials)


def get_current_user(user_claims: dict = Depends(FirebaseAuthBearer())) -> dict:
  """
  FastAPI dependency to get the current authenticated user.

  Args:
      user_claims: The decoded token claims from FirebaseAuthBearer

  Returns:
      User information extracted from token claims
  """
  return {
    "uid": user_claims.get("uid"),
    "email": user_claims.get("email"),
    "email_verified": user_claims.get("email_verified", False),
    "name": user_claims.get("name"),
    "picture": user_claims.get("picture"),
  }


def get_current_user_optional(
  user_claims: dict | None = Depends(FirebaseAuthBearer(auto_error=False)),
) -> dict | None:
  """
  FastAPI dependency to optionally get the current authenticated user.

  This dependency won't raise an error if authentication is missing.

  Args:
      user_claims: The decoded token claims from FirebaseAuthBearer

  Returns:
      User information if authenticated, None otherwise
  """
  if not user_claims:
    return None

  return {
    "uid": user_claims.get("uid"),
    "email": user_claims.get("email"),
    "email_verified": user_claims.get("email_verified", False),
    "name": user_claims.get("name"),
    "picture": user_claims.get("picture"),
  }
