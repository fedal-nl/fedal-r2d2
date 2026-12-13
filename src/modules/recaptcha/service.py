import logging

import httpx
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_502_BAD_GATEWAY,
)

from src.core.config import Settings, api_token_matches, get_settings

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


class RecaptchaVerifier:
    def __init__(
        self, settings: Settings | None = None, client: httpx.AsyncClient | None = None
    ):
        self.settings = settings or get_settings()
        self.client = client

    async def verify(self, token: str) -> bool:
        if not self.settings.recaptcha_secret_key:
            raise RuntimeError("RECAPTCHA_SECRET_KEY environment variable is not set")

        owns_client = self.client is None
        client = self.client or httpx.AsyncClient(timeout=5.0)
        try:
            response = await client.post(
                self.settings.recaptcha_verify_url,
                data={"secret": self.settings.recaptcha_secret_key, "response": token},
            )
            response.raise_for_status()
            return bool(response.json().get("success"))
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("reCAPTCHA verification service failed: %s", exc)
            raise HTTPException(
                status_code=HTTP_502_BAD_GATEWAY,
                detail="Captcha verification service unavailable",
            ) from exc
        finally:
            if owns_client:
                await client.aclose()


async def verify_captcha_token(authorization: str = Header(...)) -> str:
    scheme, separator, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not token:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Invalid authorization header format",
        )

    if not await RecaptchaVerifier().verify(token):
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST, detail="Captcha verification failed"
        )
    return token


async def verify_captcha_or_api_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str | None:
    """Accept API_TOKEN or a Google reCAPTCHA token in the Bearer header.

    The API token is only accepted when configured. Other bearer values are
    verified with Google's siteverify endpoint before form submission.
    """
    if credentials is None:
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Provide a Bearer API token or reCAPTCHA token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    if api_token_matches(token):
        return None

    if not await RecaptchaVerifier().verify(token):
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Invalid API token or reCAPTCHA token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token
