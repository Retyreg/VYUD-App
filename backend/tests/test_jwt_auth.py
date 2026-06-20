"""Unit tests for the universal Supabase JWT verifier in payments.auth.

Exercises BOTH the legacy HS256 shared-secret path and the asymmetric JWKS
path (RS256, ES256) WITHOUT any network access. Key pairs are generated in-test
with `cryptography`; the JWKS resolution is monkeypatched so no HTTP call is
made.

We call the dependency directly as a coroutine via asyncio.run, so we don't
need the conftest `client` fixture (which overrides get_current_user_id) nor
pytest-asyncio.
"""

import asyncio
import types
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi import HTTPException

from payments import auth


def _run(token_header: str | None) -> str:
    """Invoke the dependency coroutine and return its result (the sub)."""
    return asyncio.run(auth.get_current_user_id(authorization=token_header))


def _future() -> int:
    return int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())


def _past() -> int:
    return int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp())


def _iat() -> int:
    return int(datetime.now(timezone.utc).timestamp())


def _patch_jwks(monkeypatch, public_key) -> None:
    """Make the JWKS resolver return a signing key wrapping `public_key`.

    No network: we replace _jwk_client() so the singleton is never built and
    no HTTP request is issued.
    """
    fake_client = types.SimpleNamespace(
        get_signing_key_from_jwt=lambda token: types.SimpleNamespace(key=public_key)
    )
    monkeypatch.setattr(auth, "_jwk_client", lambda: fake_client)


# --------------------------------------------------------------------------- #
# 1. HS256 happy path
# --------------------------------------------------------------------------- #
def test_hs256_happy_path(monkeypatch):
    secret = "legacy-shared-secret"
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    token = jwt.encode(
        {"sub": "user-123", "aud": "authenticated", "exp": _future(), "iat": _iat()},
        secret,
        algorithm="HS256",
    )
    assert _run("Bearer " + token) == "user-123"


# --------------------------------------------------------------------------- #
# 2. ES256 happy path (EC P-256), JWKS resolution monkeypatched
# --------------------------------------------------------------------------- #
def test_es256_happy_path(monkeypatch):
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    _patch_jwks(monkeypatch, public_key)

    token = jwt.encode(
        {"sub": "user-es", "aud": "authenticated", "exp": _future(), "iat": _iat()},
        private_key,
        algorithm="ES256",
        headers={"kid": "test-ec-key"},
    )
    assert _run("Bearer " + token) == "user-es"


# --------------------------------------------------------------------------- #
# 3. RS256 happy path (2048-bit RSA), JWKS resolution monkeypatched
# --------------------------------------------------------------------------- #
def test_rs256_happy_path(monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    _patch_jwks(monkeypatch, public_key)

    token = jwt.encode(
        {"sub": "user-rs", "aud": "authenticated", "exp": _future(), "iat": _iat()},
        private_key,
        algorithm="RS256",
        headers={"kid": "test-rsa-key"},
    )
    assert _run("Bearer " + token) == "user-rs"


# --------------------------------------------------------------------------- #
# 4. Expired token (HS256) -> 401
# --------------------------------------------------------------------------- #
def test_expired_token_401(monkeypatch):
    secret = "legacy-shared-secret"
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    token = jwt.encode(
        {"sub": "user-123", "aud": "authenticated", "exp": _past(), "iat": _past()},
        secret,
        algorithm="HS256",
    )
    with pytest.raises(HTTPException) as exc:
        _run("Bearer " + token)
    assert exc.value.status_code == 401


# --------------------------------------------------------------------------- #
# 5. Wrong audience (HS256) -> 401
# --------------------------------------------------------------------------- #
def test_wrong_audience_401(monkeypatch):
    secret = "legacy-shared-secret"
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    token = jwt.encode(
        {"sub": "user-123", "aud": "anon", "exp": _future(), "iat": _iat()},
        secret,
        algorithm="HS256",
    )
    with pytest.raises(HTTPException) as exc:
        _run("Bearer " + token)
    assert exc.value.status_code == 401


# --------------------------------------------------------------------------- #
# 6. Missing / empty / non-Bearer header -> 401
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("header", [None, "", "Token abc", "abc"])
def test_missing_or_non_bearer_header_401(header):
    with pytest.raises(HTTPException) as exc:
        _run(header)
    assert exc.value.status_code == 401


# --------------------------------------------------------------------------- #
# 7. HS256 token but no SUPABASE_JWT_SECRET set -> 401, not a crash
# --------------------------------------------------------------------------- #
def test_hs256_no_secret_returns_401_not_crash(monkeypatch):
    # Sign with some secret, then ensure the env var is absent at verify time.
    token = jwt.encode(
        {"sub": "user-123", "aud": "authenticated", "exp": _future(), "iat": _iat()},
        "some-secret",
        algorithm="HS256",
    )
    monkeypatch.delenv("SUPABASE_JWT_SECRET", raising=False)
    with pytest.raises(HTTPException) as exc:
        _run("Bearer " + token)
    assert exc.value.status_code == 401


# --------------------------------------------------------------------------- #
# Bonus: malformed token (not a JWT) -> 401
# --------------------------------------------------------------------------- #
def test_malformed_token_401():
    with pytest.raises(HTTPException) as exc:
        _run("Bearer not-a-jwt")
    assert exc.value.status_code == 401
