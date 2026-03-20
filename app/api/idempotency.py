"""
Idempotency Layer — Phase 13D.

SQLAlchemy migration. Own connection via shared engine.

🔒 DESIGN:
    - Uses shared engine from app.db.engine — no direct sqlite3
    - Composite PK (key, tenant_id) — cross-tenant isolation
    - Fingerprint = SHA256 over method + path + body + tenant_id + user_id
    - TTL = 24 hours, lazy expiration at read time
    - Immutable records — INSERT only, never UPDATE
    - IntegrityError on duplicate INSERT = record already exists, silently ignored
    - Errors never cached — only 200 responses stored
"""

import hashlib
import json
import time
from typing import Optional, Tuple

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db.engine import get_engine

_TTL_SECONDS = 86400  # 24 hours


def compute_fingerprint(method: str, path: str, body: dict, tenant_id: str, user_id: str) -> str:
    """
    Compute deterministic SHA256 fingerprint over request identity.
    sort_keys=True ensures dict ordering does not affect fingerprint.
    """
    raw = json.dumps({
        "method": method,
        "path": path,
        "body": body,
        "tenant_id": tenant_id,
        "user_id": user_id,
    }, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def get_cached_response(
    key: str,
    tenant_id: str,
    fingerprint: str,
) -> Tuple[Optional[dict], Optional[str]]:
    """
    Look up cached response for idempotency key.

    Returns:
        (cached_dict, None)      — cache hit, return cached response
        (None, "MISMATCH")       — key exists but fingerprint differs
        (None, None)             — cache miss or expired
    """
    with get_engine().connect() as conn:
        row = conn.execute(
            text(
                "SELECT fingerprint, status_code, response_body, created_at "
                "FROM idempotency_keys WHERE key = :key AND tenant_id = :tenant_id"
            ),
            {"key": key, "tenant_id": tenant_id}
        ).fetchone()

    if row is None:
        return None, None

    stored_fingerprint, status_code, response_body, created_at = row

    # Lazy TTL expiration
    if time.time() - created_at > _TTL_SECONDS:
        with get_engine().begin() as conn:
            conn.execute(
                text(
                    "DELETE FROM idempotency_keys "
                    "WHERE key = :key AND tenant_id = :tenant_id"
                ),
                {"key": key, "tenant_id": tenant_id}
            )
        return None, None

    if stored_fingerprint != fingerprint:
        return None, "MISMATCH"

    return {"status_code": status_code, "body": json.loads(response_body)}, None


def store_response(
    key: str,
    tenant_id: str,
    fingerprint: str,
    status_code: int,
    response_body: dict,
) -> None:
    """
    Store idempotency record for successful response.

    Immutable — INSERT only, never UPDATE.
    IntegrityError on duplicate = record already exists, silently ignored.
    """
    try:
        with get_engine().begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO idempotency_keys "
                    "(key, tenant_id, fingerprint, status_code, response_body, created_at) "
                    "VALUES (:key, :tenant_id, :fingerprint, :status_code, :response_body, :now)"
                ),
                {
                    "key": key,
                    "tenant_id": tenant_id,
                    "fingerprint": fingerprint,
                    "status_code": status_code,
                    "response_body": json.dumps(response_body),
                    "now": time.time(),
                }
            )
    except IntegrityError:
        # Row already exists — immutability preserved, silently ignored
        pass