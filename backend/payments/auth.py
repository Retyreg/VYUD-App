"""Supabase JWT auth dependency.

VYUD Publisher authenticates with Supabase JWTs. This module provides the
universal local verifier used as a FastAPI dependency.

Supabase is migrating from a single shared HMAC secret to asymmetric signing
keys exposed via JWKS. We must accept BOTH during the migration window:

  * HS256  -> legacy shared secret (SUPABASE_JWT_SECRET). Symmetric.
  * RS256/ES256 -> new asymmetric keys, fetched from the project JWKS endpoint
    at {SUPABASE_URL}/auth/v1/.well-known/jwks.json, selected by the token's
    `kid` header. Public-key verification, no secret needed.

We read the token's algorithm from its UNVERIFIED header and route to the right
verification path. The signature is always verified before we trust any claim.

Env (read lazily, never at import):
  * SUPABASE_JWT_SECRET  -> only needed for legacy HS256 tokens.
  * SUPABASE_URL         -> only needed to build the JWKS URL for RS/ES tokens.

Requires: PyJWT[crypto]  (cryptography backs RS/ES verification).
"""

from __future__ import annotations

import os

import jwt
from jwt import PyJWKClient
from fastapi import Header, HTTPException

# Algorithms we accept on the asymmetric (JWKS) path.
_ASYMMETRIC_ALGS = ("RS256", "ES256")

# Lazy module-level singleton PyJWKClient. We do NOT fetch JWKS at import or at
# module load — only on the first asymmetric verification. The client caches
# signing keys (cache_keys=True) so subsequent tokens don't re-hit the network.
_jwk_client_singleton: PyJWKClient | None = None
_jwk_client_url: str | None = None


def _jwk_client() -> PyJWKClient:
    """Return the cached PyJWKClient for this project's JWKS endpoint.

    Built lazily on first use and reused thereafter. If SUPABASE_URL changes at
    runtime (it shouldn't in prod, but it does between tests) we rebuild. Tests
    can monkeypatch `payments.auth.PyJWKClient` or the returned client's
    `get_signing_key_from_jwt` to avoid any network access.
    """
    global _jwk_client_singleton, _jwk_client_url

    supabase_url = os.environ.get("SUPABASE_URL")
    if not supabase_url:
        # No URL -> cannot resolve asymmetric keys -> treat as unauthorized.
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    jwks_url = f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    if _jwk_client_singleton is None or _jwk_client_url != jwks_url:
        _jwk_client_singleton = PyJWKClient(jwks_url, cache_keys=True)
        _jwk_client_url = jwks_url
    return _jwk_client_singleton


async def get_current_user_id(
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> str:
    """Verify the bearer JWT and return its `sub` (Supabase user id).

    Raises HTTPException(401) on any missing/malformed/invalid/expired token.
    """
    # 1. Require a Bearer token.
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization[len("Bearer "):]

    # 2. Read the algorithm from the UNVERIFIED header to route verification.
    #    A malformed token (not a JWT) fails here.
    try:
        alg = jwt.get_unverified_header(token).get("alg")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    try:
        if alg in _ASYMMETRIC_ALGS:
            # Asymmetric / JWKS path: resolve the signing key by `kid`, then
            # verify against the public key.
            signing_key = _jwk_client().get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=list(_ASYMMETRIC_ALGS),
                audience="authenticated",
            )
        elif alg == "HS256":
            # Legacy shared-secret path.
            secret = os.environ.get("SUPABASE_JWT_SECRET")
            if not secret:
                # Missing secret is a config gap, not a server crash — the
                # token simply can't be verified, so it's unauthorized.
                raise HTTPException(status_code=401, detail="Invalid or expired token")
            payload = jwt.decode(
                token,
                secret,
                algorithms=["HS256"],
                audience="authenticated",
            )
        else:
            # Unknown or missing algorithm -> reject.
            raise HTTPException(status_code=401, detail="Invalid or expired token")
    except jwt.PyJWTError:
        # Invalid signature, expired exp, wrong aud, bad kid, etc.
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    # 3. Require a subject claim.
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Token has no subject")
    return user_id
