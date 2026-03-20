#app/api/routes/message.py

from fastapi import APIRouter, Depends, HTTPException, Header
from fastapi.responses import JSONResponse
from typing import Optional

import logging
from app.ai.parser import parse
from app.api.dependencies import get_identity, get_orchestrator, get_tenant_config
from app.api.idempotency import compute_fingerprint, get_cached_response, store_response
from app.api.rate_limit import check_and_increment
from app.api.models.requests import MessageRequest
from app.api.models.responses import MessageResponse
from app.core.identity.user_identity import UserIdentity
from app.core.orchestrator.orchestrator import Orchestrator
from app.core.presentation.response_builder import build_message_context
from app.config import config

logger = logging.getLogger("api.message")

router = APIRouter()


@router.post("/message")
def post_message(
    body: MessageRequest,
    identity: UserIdentity = Depends(get_identity),
    orchestrator: Orchestrator = Depends(get_orchestrator),
    tenant_config: dict = Depends(get_tenant_config),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):

    # 0. Idempotency + rate limit — shared by both LLM and parser paths
    fingerprint = None
    if idempotency_key:
        fingerprint = compute_fingerprint(
            method="POST",
            path="/message",
            body=body.model_dump(),
            tenant_id=identity.tenant_id,
            user_id=identity.user_id,
        )
        cached, flag = get_cached_response(idempotency_key, identity.tenant_id, fingerprint)
        if flag == "MISMATCH":
            raise HTTPException(status_code=409, detail="Idempotency key reused with different request")
        if cached:
            return JSONResponse(status_code=cached["status_code"], content=cached["body"])

    # 1. Route: LLM path or parser path
    if config.ENABLE_LLM and body.raw_text:
        # ── LLM path — ConversationEngine ────────────────────────────────────
        try:
            from app.bootstrap import get_conversation_engine
            from app.core.context.context_provider import context_repository
            conversation_engine = get_conversation_engine()
            domain = (
                    (body.entities or {}).get("domain")
                    or tenant_config.get("domain")
                    or "food"
                )
            logger.info(
                "message: identity user_id=%s tenant_id=%s identity_type=%s",
                getattr(identity, "user_id", "?"),
                getattr(identity, "tenant_id", "?"),
                getattr(identity, "identity_type", "NOT SET"),
            )
            # Apply identity_type from request body — rebuild identity (frozen dataclass)
            if body.identity_type:
                identity = UserIdentity(
                    tenant_id=identity.tenant_id,
                    user_id=identity.user_id,
                    identity_type=body.identity_type.strip().lower(),
                )

            llm_result = conversation_engine.process(identity, body.raw_text, domain)

            # Normalize to MessageResponse shape
            if llm_result.get("success") and llm_result.get("type") == "text":
                llm_action = "LLM_RESPONSE"
            else:
                llm_action = "LLM_ERROR"
            llm_state = context_repository.get_state(identity) or "IDLE"
            llm_phase   = context_repository.get_phase(identity)
            llm_message = llm_result.get("message") or "Sorry, I couldn't process that."

            response_body = MessageResponse(
                action=llm_action,
                state=llm_state,
                phase=llm_phase,
                message_context=llm_message,
                data=llm_result.get("data"),
                execution_id=None,
                execution_payload=None,
            ).model_dump()

            # Store idempotency on success
            if idempotency_key and fingerprint:
                store_response(
                    key=idempotency_key,
                    tenant_id=identity.tenant_id,
                    fingerprint=fingerprint,
                    status_code=200,
                    response_body=response_body,
                )

            return JSONResponse(status_code=200, content=response_body)

        except Exception as e:
            logger.warning("message: LLM path failed, falling back to parser: %s", str(e))
            # Fall through to parser path below

    # ── Parser path — rules → orchestrator (fallback or ENABLE_LLM=false) ────
    if body.raw_text and not body.intent:
        parsed = parse(body.raw_text)
        body = body.model_copy(update={
            "intent": parsed["intent"],
            "entities": parsed.get("entities") or body.entities or {},
        })

    # 1. Idempotency — already handled above for both paths

    # 2. Domain check for start_task — only for real requests
    if body.intent == "start_task":
        domain = (body.entities or {}).get("domain")
        if domain and domain not in tenant_config["allowed_domains"]:
            raise HTTPException(status_code=403, detail="Domain not allowed for tenant")

    # 3. Rate limit — use tenant quota
    if check_and_increment(identity.tenant_id, identity.user_id, tenant_config["max_requests_per_minute"]):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    # 4. Orchestrator execution
    result = orchestrator.handle_message(identity, body.intent, body.entities)
    action = result.get("action", "")

    if action == "REQUEST_IN_PROGRESS":
        raise HTTPException(status_code=409, detail="Request already in progress")
    if action == "NO_TRANSITION":
        raise HTTPException(status_code=409, detail="Invalid action for current state")
    if action == "NO_DOMAIN":
        raise HTTPException(status_code=400, detail="Domain is required")
    if action == "TASK_ACTIVE_BLOCK":
        raise HTTPException(status_code=409, detail="Task already active")

    # 5. Build human message text ← LINE 2
    human_message = build_message_context(
        action=action,
        state=result.get("state", ""),
        message_context=result.get("message_context"),
        domain=(body.entities or {}).get("domain"),
        data=result.get("data"),
        confirmation_card=result.get("confirmation_card"),
    )

    response_body = MessageResponse(
        action=action,
        state=result.get("state", ""),
        phase=result.get("phase"),
        message_context=human_message,
        data=result.get("data"),
        execution_id=result.get("execution_id"),
        execution_payload=result.get("execution_payload"),
    ).model_dump()
    status_code = 200

    # 6. Store idempotency on success only
    if idempotency_key and fingerprint:
        store_response(
            key=idempotency_key,
            tenant_id=identity.tenant_id,
            fingerprint=fingerprint,
            status_code=status_code,
            response_body=response_body,
        )

    return JSONResponse(status_code=status_code, content=response_body)