from fastapi import FastAPI
import uuid
import time
from pydantic import BaseModel
from typing import Optional
from app.user_profile import user_profile_manager
from app.recommendation_engine import recommendation_engine
from app.learning_engine import learning_engine
from app.response_generator import response_generator
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain
from app.core.identity.user_identity import UserIdentity
from app.bootstrap import create_orchestrator
from dotenv import load_dotenv
from app.core.utils.logger import log_info, log_error

load_dotenv()

# Create orchestrator with injected dependencies
orchestrator = create_orchestrator()


# Register domains
domain_registry.register_domain("food", FoodDomain())
domain_registry.register_domain("shoes", ShoesDomain())


# Create FastAPI app
app = FastAPI(title="Qflow AI Service - AGI-Like System", version="2.0.0")

# Request model
class MessageRequest(BaseModel):
    text: str
    chatId: str
    context: Optional[dict] = {}
    shopId: Optional[str] = None 

# Response model
class MessageResponse(BaseModel):
    intent: str
    response: str
    confidence: float
    entities: Optional[dict] = {}
    recommendations: Optional[list] = []
    sentiment: Optional[str] = "neutral"
    learning_insights: Optional[str] = ""
    state: Optional[str] = None
    action: Optional[str] = None
    data: Optional[dict] = None

class ExecutionResultRequest(BaseModel):
    tenant_id: str
    user_id: str
    execution_id: str
    status: str

@app.post("/ai/execution-result")
async def execution_result(payload: ExecutionResultRequest):
    identity = UserIdentity(
        tenant_id=payload.tenant_id,
        user_id=payload.user_id
    )
    orchestrator.finalize_execution(
        identity=identity,
        execution_id=payload.execution_id,
        status=payload.status
    )
    return {"status": "ok"}

# Health check endpoint
@app.get("/")
async def root():
    return {
        "service": "Qflow AI Service - AGI-Like",
        "status": "running",
        "version": "2.0.0",
        "features": [
            "Layer 7 NLU Adapter",
            "Intent Classification",
            "Context Memory",
            "Smart Recommendations",
            "Self-Learning",
            "Hinglish Support",
            "Mood Detection"
        ]
    }

# Main AI processing endpoint
@app.post("/ai/process")
async def process_message(request: MessageRequest):
    """
    AGI-Like AI Processing with Layer 7 NLU Adapter + Layer 9 Identity Isolation
    
    Flow:
    1. Create UserIdentity from request (tenant + user)
    2. Parse text via NLU Adapter (Layer 7)
    3. Route to Orchestrator (Layer 1-5) with identity
    4. Execute if EXECUTING state (Layer 4-5)
    5. Return response
    
    🔒 DISCIPLINE:
    - Identity created once at entry
    - Passed everywhere (orchestrator, repository)
    - NLU adapter is only interpretation entry point
    - Orchestrator is only state authority
    - No context mutation in this layer
    """
    
    # ===== CREATE IDENTITY =====
    tenant_id = request.shopId or "default"  # Fallback to default if shopId missing
    user_id = request.chatId
    identity = UserIdentity(tenant_id=tenant_id, user_id=user_id)
    
    text = request.text
    
    # STEP 1: Get user profile (memory)
    user_profile = user_profile_manager.get_or_create_profile(identity.user_id)

    # STEP 1B: Get context snapshot for Layer 8 (read-only)
    from app.core.context.context_provider import context_repository
    context_snapshot = context_repository.get_context(identity)
    context_snapshot_minimal = {
        "state": context_snapshot.get("state"),
        "phase": context_snapshot.get("phase"),
        "slots": context_snapshot.get("slots")
    }

    # STEP 2: CALL NLU ADAPTER (Layer 7 Translation) + Layer 8 (Contextual)
    # Single entry point for all text interpretation
    from app.core.nlu import nlu_adapter

    parsed = nlu_adapter.parse(text, context_snapshot_minimal)

    # STEP 2: CALL NLU ADAPTER (Layer 7 Translation) + Layer 8 (Contextual)
    # Single entry point for all text interpretation
    from app.core.nlu import nlu_adapter

    parsed = nlu_adapter.parse(text, context_snapshot_minimal)
    orchestrator_intent = parsed["intent"]
    orchestrator_entities = parsed["entities"]
    meta = parsed["meta"]
    
    print("\n🧠 NLU ADAPTER LOG:")
    print(f"   Raw Intent: {meta['raw_intent']}")
    print(f"   Engine Intent: {orchestrator_intent}")
    print(f"   Domain: {orchestrator_entities.get('domain')}")
    print(f"   Items: {orchestrator_entities.get('items')}")
    print(f"   Sentiment: {meta['sentiment']}")
    print(f"   Confidence: {meta['confidence']}")
    print("   ---\n")
    
    # STEP 3: CALL ORCHESTRATOR (Atomic Window 1)
    if orchestrator_intent is not None:
        try:
            orchestrator_result = orchestrator.handle_message(
                identity,
                orchestrator_intent,
                orchestrator_entities
            )
        except Exception as e:
            log_error(
                "Unhandled exception in handle_message",
                execution_id=None,
                error=str(e)
            )
            raise
        
        state = orchestrator_result.get("state")
        action = orchestrator_result.get("action")
        phase = orchestrator_result.get("phase")
        
        # ===== EXECUTION OUTSIDE LOCK =====
        if state == "EXECUTING":
            execution_payload = orchestrator_result.get("execution_payload")
            if execution_payload:
                return MessageResponse(
                    intent=meta["raw_intent"],
                    response="✅ Order confirmed! Creating your order...",
                    confidence=meta["confidence"],
                    entities=orchestrator_entities,
                    state="EXECUTING",
                    action="CREATE_ORDER",
                    data={
                            "execution_id": orchestrator_result.get("execution_id"),
                            "version": "1.0",
                            "domain": execution_payload.domain,
                            "tenant_id": identity.tenant_id,
                            "user_id": identity.user_id,
                            "business_payload": execution_payload.payload,
                            "metadata": {
                                "source": "QFLOW_AI",
                                "created_at": time.time()
                            }
                        },
                    sentiment=meta["sentiment"],
                    learning_insights=learning_engine.get_learning_insights(identity)
                )

    else:
        # Intent requires no engine action
        state = "LISTENING"
        action = "NO_ENGINE_ACTION"
        phase = None
        orchestrator_result = {
            "state": state,
            "action": action,
            "phase": phase
        }
    
    print("\n🤖 ORCHESTRATOR LOG:")
    print(f"   NLU Intent: {meta['raw_intent']}")
    print(f"   Engine Intent: {orchestrator_intent}")
    print(f"   State: {state}")
    print(f"   Action: {action}")
    print(f"   Phase: {phase}")
    print("   ---\n")
    
    # STEP 4: GENERATE RESPONSE BASED ON STATE + ACTION
    # Pure response generation from state/action
    if action == "NO_TRANSITION":
        response_text = "❌ Can't do that right now. Current state doesn't allow this action."
    elif action == "REQUEST_IN_PROGRESS":
        response_text = "⏳ Request already in progress. Please wait..."
    elif action == "EXECUTION_IN_PROGRESS":
        response_text = "⚙️ Execution in progress. Please wait..."
    elif state == "IDLE":
        response_text = "✅ Ready to help! What would you like to do?"
    elif state == "ACTIVE_TASK":
        response_text = "✅ Task started. Tell me what you need..."
    elif state == "WAITING_CONFIRMATION":
        response_text = "📋 Please confirm your order to proceed."
    elif state == "EXECUTING":
        response_text = "⚙️ Executing task... Please wait."
    elif state == "LISTENING":
        response_text = "👂 I'm listening. What do you need?"
    elif state == "FAILURE":
        response_text = "❌ Something went wrong. Please try again."
    else:
        response_text = f"State: {state} | Action: {action}"
    
    # STEP 5: Get learning insights (optional enhancement)
    learning_insights = learning_engine.get_learning_insights(identity)
    
    # STEP 6: Return response to user
    return MessageResponse(
        intent=meta["raw_intent"],
        response=response_text,
        confidence=meta["confidence"],
        entities=orchestrator_entities,
        recommendations=[],
        sentiment=meta["sentiment"],
        learning_insights=learning_insights,
        state=state,
        action=action,
        data=orchestrator_result.get("data")
    )

# Feedback endpoint (for learning)
@app.post("/ai/feedback")
async def record_feedback(chat_id: str, accepted: bool, rating: int = 0):
    """
    Record user feedback on AI suggestions
    Helps the system learn and improve
    """
    learning_engine.record_feedback(chat_id, accepted, rating)
    user_profile_manager.update_suggestion_feedback(chat_id, accepted)
    
    metrics = learning_engine.get_success_metrics(chat_id)
    
    return {
        "success": True,
        "message": "Feedback recorded!",
        "metrics": metrics
    }

# User profile endpoint
@app.get("/ai/profile/{chat_id}")
async def get_user_profile(chat_id: str):
    """
    Get user profile data
    Shows what AI knows about the user
    """
    profile = user_profile_manager.get_or_create_profile(chat_id)
    metrics = learning_engine.get_success_metrics(chat_id)
    
    return {
        "profile": profile,
        "metrics": metrics
    }

# Reset context endpoint
@app.post("/ai/reset/{chat_id}")
async def reset_context(chat_id: str):
    """
    Clear conversation context
    Start fresh conversation
    """
    user_profile_manager.reset_profile(chat_id)
    
    return {
        "success": True,
        "message": "Context cleared! Starting fresh."
    }

# Run with: uvicorn app.main:app --reload --port 5001