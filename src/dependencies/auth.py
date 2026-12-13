"""
This module contains the auth dependencies like the token validation.
"""

import logging
import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from src.auth.models import User
from src.auth.services import decode_access_token
from src.core.config import api_token_matches, get_email_api_token
from src.core.database import get_db
from src.modules.recaptcha.service import verify_captcha_token

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


def validate_token(authorization: str = Header(None)):
    """Validate the provided API token."""
    logger.info("Validating legacy API token")
    scheme, separator, token = (authorization or "").partition(" ")
    if (
        not separator
        or scheme.lower() != "bearer"
        or not token
        or not api_token_matches(token)
    ):
        # logger.warning(f"Invalid API token provided: {authorization}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return True


def require_api_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> bool:
    """Validate API_TOKEN using a Swagger-visible HTTP Bearer security scheme."""
    if credentials is None or not api_token_matches(credentials.credentials):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return True


def validate_email_application_token(
    application: str, authorization: str | None
) -> None:
    """Authenticate an API client against its application-scoped email token."""
    scheme, separator, supplied_token = (authorization or "").partition(" ")
    if separator != " " or scheme.lower() != "bearer" or not supplied_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid application token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    expected_token = get_email_api_token(application)
    if not secrets.compare_digest(supplied_token, expected_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid application token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Session = Depends(get_db),
) -> User:
    """Resolve a locally issued access token to its active database user."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.get(User, decode_access_token(credentials.credentials))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


__all__ = [
    "api_token_matches",
    "get_current_user",
    "require_api_token",
    "validate_email_application_token",
    "validate_token",
    "verify_captcha_token",
]
