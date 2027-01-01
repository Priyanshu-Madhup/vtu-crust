"""Check the Clerk session token sent with each request."""
import base64
import logging
import os
from functools import lru_cache
from pathlib import Path

import jwt
from dotenv import load_dotenv
from fastapi import Header, HTTPException

load_dotenv(Path(__file__).resolve().parent / ".env")

# sites allowed to call the API, e.g. ALLOWED_ORIGINS=https://vtucrust.example
ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")


@lru_cache
def _clerk():
    """(issuer, signing keys), both derived from the publishable key."""
    key = os.getenv("CLERK_PUBLISHABLE_KEY", "")
    if not key.startswith("pk_"):
        logging.error("CLERK_PUBLISHABLE_KEY is missing")
        raise HTTPException(500, "Sign-in is not available right now.")
    encoded = key.split("_", 2)[2]
    host = base64.b64decode(encoded + "=" * (-len(encoded) % 4)).decode().rstrip("$")
    return f"https://{host}", jwt.PyJWKClient(f"https://{host}/.well-known/jwks.json")


def user_id(authorization: str = Header("")):
    """The signed-in Clerk user's id, or 401."""
    scheme, _, token = authorization.partition(" ")
    denied = HTTPException(401, "Sign in to continue.")
    if scheme != "Bearer" or not token:
        raise denied
    issuer, keys = _clerk()
    try:
        claims = jwt.decode(token, keys.get_signing_key_from_jwt(token).key, algorithms=["RS256"],
                            issuer=issuer, leeway=10, options={"require": ["exp", "iss", "sub"]})
    except jwt.PyJWTError as exc:
        raise denied from exc
    if claims.get("azp") and claims["azp"] not in ORIGINS:
        raise denied
    return claims["sub"]
