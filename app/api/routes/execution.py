#app/api/routes/execution.py

from fastapi import APIRouter, Depends, HTTPException, Header
from fastapi.responses import JSONResponse
from typing import Optional

from app.api.dependencies import get_identity, get_orchestrator, get_tenant_config
from app.api.idempotency import compute_fingerprint, get_cached_response, store_response
from app.api.rate_limit import check_and_increment
from app.api.models.requests import ExecutionResultRequest
from app.api.models.responses import ExecutionResultResponse
from app.core.identity.user_identity import UserIdentity
from app.core.orchestrator.orchestrator import Orchestrator

router = APIRouter()


@router.post("/execution/result")
def post_execution_result(
    body: ExecutionResultRequest,
    identity: UserIdentity = Depends(get_identity),
    orchestrator: Orchestrator = Depends(get_orchestrator),
    tenant_config: dict = Depends(get_tenant_config),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    # 1. Idempotency check — cache hit exits before rate limiter
    fingerprint = None
    if idempotency_key:
        fingerprint = compute_fingerprint(
            method="POST",
            path="/execution/result",
            body=body.model_dump(),
            tenant_id=identity.tenant_id,
            user_id=identity.user_id,
        )
        cached, flag = get_cached_response(idempotency_key, identity.tenant_id, fingerprint)
        if flag == "MISMATCH":
            raise HTTPException(status_code=409, detail="Idempotency key reused with different request")
        if cached:
            return JSONResponse(status_code=cached["status_code"], content=cached["body"])

    # 2. Rate limit — use tenant quota
    if check_and_increment(identity.tenant_id, identity.user_id, tenant_config["max_requests_per_minute"]):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    # 3. Orchestrator execution
    multi_result = {
        "overall_success": body.overall_success,
        "partial_success": body.partial_success,
        "results": body.results,
    }

    result = orchestrator.handle_execution_result(identity, multi_result)
    action = result.get("action", "")

    if action == "NO_TRANSITION":
        raise HTTPException(status_code=422, detail="No valid transition for current state")
    if action == "STATE_MISMATCH":
        raise HTTPException(status_code=409, detail=result.get("reason", "State mismatch"))

    response_body = ExecutionResultResponse(
        action=action,
        state=result.get("state", ""),
        phase=result.get("phase"),
        user_response=result.get("user_response"),
    ).model_dump()
    status_code = 200

    # 4. Store idempotency on success only
    if idempotency_key and fingerprint:
        store_response(
            key=idempotency_key,
            tenant_id=identity.tenant_id,
            fingerprint=fingerprint,
            status_code=status_code,
            response_body=response_body,
        )

    return JSONResponse(status_code=status_code, content=response_body)