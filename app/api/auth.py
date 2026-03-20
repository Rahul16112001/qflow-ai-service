"""
JWT Auth Utility — Phase 11.
Single responsibility: decode and validate JWT. Return claims or raise 401.
"""
import jwt  # PyJWT
from fastapi import HTTPException
from app.config import config

JWT_SECRET = config.JWT_SECRET
JWT_ALGORITHM = "HS256"

def decode_token(token: str) -> dict:
    """
    Decode and validate JWT.
    Returns claims dict with tenant_id and user_id.
    Raises 401 on any validation failure.
    """
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

    if not claims.get("tenant_id") or not claims.get("user_id"):
        raise HTTPException(status_code=401, detail="Missing required claims")

    return claims