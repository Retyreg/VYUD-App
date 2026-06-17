"""Supabase JWT auth dependency.

VYUD Publisher already authenticates with Supabase JWTs. If you have an existing
`get_current_user` dependency, use it instead and have it return the user id —
just replace `get_current_user_id` imports in deps.py / routes_credits.py.

This standalone version verifies the access token signature with the project's
JWT secret (Supabase → Project Settings → API → JWT Secret).

Required env: SUPABASE_JWT_SECRET
Requires: PyJWT  (pip install pyjwt)
"""

from __future__ import annotations

import os
import jwt
from fastapi import Header, HTTPException

JWT_SECRET = os.environ["SUPABASE_JWT_SECRET"]


async def get_current_user_id(authorization: str | None = Header(default=None, alias="Authorization")) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization[len("Bearer "):]
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=["HS256"],
            audience="authenticated",
        )
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Token has no subject")
    return user_id
