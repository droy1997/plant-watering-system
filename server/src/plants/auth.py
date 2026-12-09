"""Verifies the Cloudflare Access token so requests that bypass Access are refused."""

import jwt
from fastapi import HTTPException, Request

from .config import Settings


class AccessVerifier:
    def __init__(self, settings: Settings):
        self._disabled = settings.auth_disabled
        if self._disabled:
            return
        team = f"https://{settings.cf_access_team_domain}"
        self._issuer = team
        self._audience = settings.cf_access_aud
        self._keys = jwt.PyJWKClient(f"{team}/cdn-cgi/access/certs", cache_keys=True)

    def __call__(self, request: Request) -> str:
        """Return the logged-in email, or raise 403."""
        if self._disabled:
            return "local"
        token = request.headers.get("cf-access-jwt-assertion")
        if not token:
            raise HTTPException(403, "Missing Cloudflare Access token")
        try:
            key = self._keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token, key, algorithms=["RS256"], audience=self._audience, issuer=self._issuer
            )
        except jwt.PyJWTError as e:
            raise HTTPException(403, "Invalid Cloudflare Access token") from e
        return claims.get("email", "")
