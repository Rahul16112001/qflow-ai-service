"""
app/core/orchestrator/orchestrator.py
"""

import threading
import uuid
import time
import logging
from typing import Dict
from app.config import config

from app.plugins.registry import SYSTEM_PLUGIN_REGISTRY
from app.core.utils.logger import log_info, log_error
from app.core.context.context_provider import context_repository
from app.core.identity.user_identity import UserIdentity
from app.core.orchestrator.transition_rules import TransitionRules
from app.core.orchestrator.slot_manager import slot_manager, SlotManager
from app.core.domains.domain_registry import domain_registry
from app.core.execution.execution_router import execution_router
from app.core.execution.execution_models import ExecutionStatus
from app.core.execution.execution_models import ExecutionPayload
from app.core.execution.execution_audit import execution_audit
from app.plugins.guardrails import validate_plugin_result


logger = logging.getLogger("orchestrator")
from app.metrics.emit_metric import emit_metric

EXECUTION_TIMEOUT_SECONDS = 30

class Orchestrator:
    """
    LAYER 1, 2, 3, 4, 5, 9
    
    Layer 1: Conversation Discipline
    Layer 2: Deterministic Task Engine
    Layer 3: Domain Abstraction Layer
    Layer 4: Execution Handler
    Layer 5: Hybrid Execution (Multi-domain)
    Layer 9: Multi-Tenant Identity Isolation
    
    🔒 IDENTITY RULE:
    - All public methods accept UserIdentity (not str user_id)
    - All internal methods accept UserIdentity
    - Locks keyed by UserIdentity (per-tenant-user pair)
    - Context keyed by UserIdentity
    - Zero cross-tenant contamination
    """
    def __init__(
    self,
    decision_integration=None,
    item_resolver=None,
    confirmation_card_builder=None,
    recovery_service=None,
    memory_adapter=None,
    discovery_service=None,
    shop_capability_service=None,
    scheduler=None,
    execution_trace_service=None,
):
        """
        Initialize Orchestrator with injected Layer 11 dependency.
        
        Args:
            decision_integration: DecisionIntegration instance (Layer 11)
                If None, Layer 11 suggestions disabled
        """
        self.decision_integration = decision_integration
        self.item_resolver = item_resolver
        self.confirmation_card_builder = confirmation_card_builder
        self.recovery_service = recovery_service
        self.memory_adapter = memory_adapter
        self.discovery_service = discovery_service
        self.shop_capability_service = shop_capability_service
        self.scheduler = scheduler
        self.execution_trace_service = execution_trace_service
    
    # ===== CONCURRENCY CONTROL: Per-User-Identity Locking (Layer 9) =====
    _user_locks: Dict[UserIdentity, threading.Lock] = {}
    _locks_guard = threading.Lock()  # 🔒 CRITICAL: Guard dict operations

    CORE_INTENTS = [
        "start_task",
        "provide_info",
        "slot_data",
        "confirm",
        "cancel",
        "system_failure",
        "order_status",
        "same_order",
        "shop_discovery",
        "remove_item",
        ]

    @classmethod
    def _get_or_create_user_lock(cls, identity: UserIdentity) -> threading.Lock:
        """
        Get existing per-user-identity lock or create new one.
        
        🔒 CRITICAL: Minimal lock window (~1ms)
        - Acquire guard (protects dict operation)
        - Check/create user lock
        - Release guard
        - Never call business logic here
        
        🔒 LAYER 9: Lock keyed by UserIdentity
        - Tenant + User pair gets unique lock
        - Different tenants → different locks
        - Perfect isolation even if user_id collides
        
        Args:
            identity: UserIdentity (tenant_id + user_id)
            
        Returns:
            threading.Lock for this identity
        """
        with cls._locks_guard:
            if identity not in cls._user_locks:
                cls._user_locks[identity] = threading.Lock()
            return cls._user_locks[identity]

    @staticmethod
    def _apply_transition(identity: UserIdentity, current_state, current_phase, next_state, next_phase, action_type):
        """Central transition authority."""
        is_valid = TransitionRules.is_valid_transition(current_state, current_phase, next_state, next_phase)
        
        if is_valid:
            context_repository.update_state(identity, next_state, next_phase)
            return True, action_type
        else:
          return False, "NO_TRANSITION"
        
    def handle_message(self, identity: UserIdentity, intent, entities=None):
        """
        Main message handler with strict intent routing.
        Domain-aware. Multi-tenant safe.

        🔒 ATOMIC WINDOW 1:
        - Non-blocking per-user-identity lock
        - Single acquire
        - Single try/finally
        - All state mutation inside

        🔒 LAYER 9: Identity-keyed concurrency
        - Lock per (tenant, user) pair
        - No cross-tenant interference
        
        Args:
            identity: UserIdentity (tenant_id + user_id)
            intent: Engine intent ("start_task", "confirm", etc)
            entities: Parsed entities dict
            
        Returns:
            Dict with action, state, phase, etc
        """

        # ===== LOCK ACQUIRE (NON-BLOCKING) =====
        user_lock = self.__class__._get_or_create_user_lock(identity)

        lock_acquired = user_lock.acquire(blocking=False)
        if not lock_acquired:
            return {
                "action": "REQUEST_IN_PROGRESS",
                "reason": "REQUEST_IN_PROGRESS",
                "state": "BUSY"
            }

        try:
            # ===== LOAD STATE VIA REPOSITORY ACCESSORS =====
            current_state = context_repository.get_state(identity)
            current_phase = context_repository.get_phase(identity)

            # ===== EXECUTION TIMEOUT GUARD =====
            if current_state == "EXECUTING":
                execution_started_at = context_repository.get_execution_started_at(identity)
                if execution_started_at:
                    elapsed = time.time() - execution_started_at
                    if elapsed > EXECUTION_TIMEOUT_SECONDS:
                        from app.core.execution.execution_models import ExecutionLifecycleStatus
                        current_lifecycle = context_repository.get_lifecycle_status(identity)
                        if current_lifecycle != ExecutionLifecycleStatus.INITIATED:
                            print(f"⚠️ Timeout guard skipped — lifecycle already {current_lifecycle}")
                        else:
                            log_error(
                                "Execution timeout detected",
                                execution_id=context_repository.get_execution_id(identity),
                                tenant=identity.tenant_id,
                                user=identity.user_id,
                                elapsed_seconds=round(elapsed, 2)
                            )
                            Orchestrator._apply_transition(
                                identity, "EXECUTING", None,
                                "ACTIVE_TASK", "WAITING_CONFIRMATION",
                                "EXECUTION_TIMEOUT"
                            )
                            context_repository.clear_execution_context(identity)
                            return {
                                "state": context_repository.get_state(identity),
                                "phase": context_repository.get_phase(identity),
                                "action": "EXECUTION_TIMEOUT",
                                "message_context": "SHOW_SUMMARY_CONFIRM"
                            }

            # ===== RE-ENTRY GUARD =====
            if current_state == "EXECUTING" and intent in ["slot_data", "start_task", "confirm"]:
                return {
                    "action": "EXECUTION_IN_PROGRESS",
                    "state": "EXECUTING",
                    "phase": current_phase,
                    "reason": "REQUEST_IN_PROGRESS"
                }

                # slot_data arriving at WAITING_CONFIRMATION is a concurrent collision

            # ===== IDLE AUTO-START =====
            if current_state == "IDLE" and intent == "slot_data":
                items = entities.get("items") if entities else None
                if items and len(items) > 0:
                    self._handle_start_task(
                        identity,
                        current_state,
                        current_phase,
                        entities
                    )
                    return self._handle_slot_data(
                        identity,
                        context_repository.get_state(identity),
                        context_repository.get_phase(identity),
                        entities
                    )    

            # ===== ORIGINAL CORE LOGIC =====

            if intent not in Orchestrator.CORE_INTENTS:
                if current_state == "IDLE":
                    return {
                        "state": current_state,
                        "phase": current_phase,
                        "action": "NO_ENGINE_ACTION"
                    }
                else:
                    return self._block_unrelated_intent(identity, current_state, current_phase)

            if self.execution_trace_service is not None:
                self.execution_trace_service.log_step(
                    execution_id=identity if identity else "unknown",
                    step="intent_detected",
                    data={"intent": intent, "state": current_state}
                )

            if intent == "system_failure":
                return self._handle_system_failure(identity, current_state, current_phase)

            elif intent == "start_task":
                return self._handle_start_task(identity, current_state, current_phase, entities)

            elif intent == "slot_data":
                return self._handle_slot_data(identity, current_state, current_phase, entities)
            
            elif intent == "provide_info":
                if current_state == "SELECTING_SHOP":
                    return self._handle_shop_selection(identity, current_state, current_phase, entities)
                # Invalid guard fires before any state routing
                # Blocks invalid catalog items everywhere — no state mutation allowed
                invalid_items = (entities or {}).get("invalid_items", [])
                if invalid_items:
                    return {
                        "action": "INVALID_ITEM",
                        "state": current_state,
                        "phase": current_phase,
                        "data": {"invalid_items": invalid_items}
                    }
                # Route by state — no lifecycle changes
                if current_state == "IDLE":
                    return self._handle_start_task(identity, current_state, current_phase, entities)
                elif current_state in ("ACTIVE_TASK", "WAITING_CONFIRMATION"):
                    return self._handle_slot_data(identity, current_state, current_phase, entities)
                else:
                    # EXECUTING or FAILURE — deterministic reject
                    return {
                        "action": "NO_TRANSITION",
                        "state": current_state,
                        "phase": current_phase
                    }

            elif intent == "confirm":
                return self._handle_confirm(identity, current_state, current_phase)

            elif intent == "cancel":
                return self._handle_cancel(identity, current_state, current_phase)
            
            elif intent == "order_status":
                return self._handle_order_status(identity, current_state, current_phase)
            
            elif intent == "shop_discovery":
                return self._handle_shop_discovery(identity, current_state, current_phase, entities)

            elif intent == "same_order":
                return self._handle_same_order(identity, current_state, current_phase)

            elif intent == "remove_item":
                return self._handle_remove_item(identity, current_state, current_phase, entities)

            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_TRANSITION"
            }

        finally:
            # ===== LOCK RELEASE =====
            user_lock.release()

    def _handle_start_task(self, identity: UserIdentity, current_state, current_phase, entities):
        """
        Handle start_task intent.
        
        🆕 DOMAIN DETECTION:
        - entities MUST contain "domain" key
        - Domain must be registered
        - If domain missing or invalid → FAILURE
        """
        print("\n--- Start Task Handler ---")
        print(f"Identity: {identity}")
        print(f"Current State: {current_state}")
        
        # Block if task already active
        if current_state != "IDLE":
            print(f"❌ Task already active. Cancel first.")
            print("------------------------\n")
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "TASK_ACTIVE_BLOCK"
            }
        
        # 🔒 DOMAIN IS MANDATORY
        if not entities or "domain" not in entities:
            print(f"❌ Domain missing in entities. Domain is mandatory.")
            print("------------------------\n")
            
            # Transition to FAILURE
            Orchestrator._apply_transition(
                identity, "IDLE", None, "FAILURE", "VALIDATION_FAILURE", "NO_DOMAIN"
            )
            
            return {
                "state": context_repository.get_state(identity),
                "phase": context_repository.get_phase(identity),
                "action": "NO_DOMAIN"
            }
        
        domain_name = entities.get("domain")
        domain = domain_registry.get_domain(domain_name)
        
        # Domain must be registered
        if domain is None:
            print(f"❌ Domain '{domain_name}' not registered.")
            print(f"Available: {domain_registry.list_domains()}")
            print("------------------------\n")
            
            # Transition to FAILURE
            Orchestrator._apply_transition(
                identity, "IDLE", None, "FAILURE", "VALIDATION_FAILURE", "UNKNOWN_DOMAIN"
            )
            
            return {
                "state": context_repository.get_state(identity),
                "phase": context_repository.get_phase(identity),
                "action": "UNKNOWN_DOMAIN"
            }
        
        # Initialize slots
        context_repository.initialize_slots(identity)
        
        # Set domain in slots
        context_repository.update_slot(identity, "domain", domain_name)
        
        # task_type is always "order" — never collected from user
        context_repository.update_slot(identity, "task_type", "order")
        # Store profile flags if provided (enforce context purity - primitives only)
        if entities and "profile" in entities:
            profile_obj = entities["profile"]
            context_repository.update_slot(identity, "profile", {
                "price_sensitive": profile_obj.price_sensitive,
                "prefers_fast_delivery": profile_obj.prefers_fast_delivery,
                "prefers_high_rating": profile_obj.prefers_high_rating,
            })
        
        # Transition to INIT
        is_valid, action = Orchestrator._apply_transition(
            identity, "IDLE", None, "ACTIVE_TASK", "INIT", "STATE_CHANGED"
        )
        
        print(f"Task started with domain: {domain_name}")
        
        # Auto-advance INIT → COLLECTING_SLOT
        if is_valid:
            Orchestrator._apply_transition(
                identity, "ACTIVE_TASK", "INIT", "ACTIVE_TASK", "COLLECTING_SLOT", "STATE_CHANGED"
            )
            print(f"Auto-advanced to COLLECTING_SLOT")
        
        print("------------------------\n")
        
        return {
            "state": context_repository.get_state(identity),
            "phase": context_repository.get_phase(identity),
            "action": action
        }
    
    def _handle_slot_data(self, identity: UserIdentity, current_state, current_phase, entities):
        """
        Handle slot data input in COLLECTING_SLOT.
        
        🆕 DOMAIN-AWARE:
        - Updates slots
        - Gets domain instance
        - Checks domain-aware completeness
        - Delegates validation to domain
        - Transitions based on domain validation
        """
        
        if not ((current_state == "ACTIVE_TASK" and current_phase == "COLLECTING_SLOT") or
        current_state == "WAITING_CONFIRMATION"):
            print("\n--- Slot Data Handler ---")
            print(f"Identity: {identity}")
            print(f"Current State: {current_state} | Phase: {current_phase}")
            print(f"❌ Slot data only allowed in COLLECTING_SLOT")
            print("------------------------\n")
            
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_TRANSITION"
            }
        
        print("\n--- Slot Data Handler ---")
        print(f"Identity: {identity}")
        print(f"Current State: {current_state} | Phase: {current_phase}")
        
        # Update slots with entities — delegated to domain
        if entities:
            current_slots = context_repository.get_slots(identity) or {}
            domain_name = current_slots.get("domain")
            domain = domain_registry.get_domain(domain_name)
            if not domain:
                raise Exception("Unsupported domain")
            try:
                updated_slots = domain.merge_slots(current_slots, entities)
            except ValueError as e:
                print(f"DEBUG ValueError caught: {e}")
                is_valid, action = Orchestrator._apply_transition(
                    identity, current_state, current_phase,
                    "FAILURE", "VALIDATION_FAILURE", "VALIDATION_FAILED"
                )
                return {
                    "state": context_repository.get_state(identity),
                    "phase": context_repository.get_phase(identity),
                    "action": action,
                    "error": str(e)
                }
            context_repository.replace_slots(identity, updated_slots)
        
        # Get current slots and domain
        slots = context_repository.get_slots(identity)
        domain_name = slots.get("domain")
        domain = domain_registry.get_domain(domain_name) if domain_name else None
        
        print(f"Slots Updated: {slots}")
        print(f"DEBUG delivery_type: {slots.get('delivery_type')}")

        # ===== PHASE 2: Item ID Resolution =====
        if self.item_resolver is not None:
            raw_items = slots.get("items", [])
            if raw_items:
                resolved, unresolved, catalog_available = self.item_resolver.resolve(
                    shop_id=identity.tenant_id,
                    raw_items=raw_items
                )
                if not catalog_available:
                    # Catalog unreachable — continue with raw items
                    logger.warning("item_resolver: catalog unreachable, continuing with raw items")
                elif unresolved:
                    # Unresolved items BLOCK execution — fetch best-effort suggestions
                    logger.warning("item_resolver: unresolved items %s, blocking and clarifying", unresolved)

                    domain = slots.get("domain")
                    if not domain:
                        raise ValueError("Domain required for suggestions")

                    suggestions = []

                    if self.decision_integration is not None:
                        try:
                            from app.core.integration.response_formatter import format_suggestions
                        except Exception:
                            format_suggestions = None

                        for item_name in unresolved:
                            try:
                                raw = self.decision_integration.suggest(
                                    domain=domain,
                                    item_name=item_name,
                                    profile=None,
                                    limit=3,
                                    shop_id=identity.tenant_id if config.USE_HTTP_CATALOG else None,
                                )
                                if format_suggestions:
                                    suggestions.extend(format_suggestions(raw))
                            except Exception:
                                continue  # NEVER break orchestrator

                    return {
                        "state": current_state,
                        "phase": current_phase,
                        "action": "CLARIFY_ITEM",
                        "suggestions": suggestions,
                        "data": {"unresolved_items": unresolved},
                    }
                else:
                    # All resolved — replace raw items with enriched items
                    updated_slots = {**slots, "items": resolved}
                    context_repository.replace_slots(identity, updated_slots)
                    slots = updated_slots

                if self.execution_trace_service is not None:
                    self.execution_trace_service.log_step(
                        execution_id=getattr(identity, "user_id", "unknown"),
                        step="slot_extraction_complete",
                        data={
                            "resolved_count":    len(resolved),
                            "unresolved_count":  len(unresolved),
                            "catalog_available": catalog_available,
                        }
                    )
        # ===== END PHASE 2 =====
        
        # Check domain-aware completeness
        is_complete, completeness_error = slot_manager.is_slots_complete(slots, domain)
        print(f"DEBUG is_complete={is_complete}, error={completeness_error}")
        print(f"Slots Complete: {is_complete}")
        
        if not is_complete:
            if completeness_error.startswith("invalid:"):
                # ❌ Hard validation error (duplicates, max items, etc.) → FAILURE
                error_msg = completeness_error[len("invalid:"):]
                print(f"❌ Validation error: {error_msg}")
                is_valid, action = Orchestrator._apply_transition(
                    identity, current_state, current_phase,
                    "FAILURE", "VALIDATION_FAILURE", "VALIDATION_FAILED"
                )
                return {
                    "state": context_repository.get_state(identity),
                    "phase": context_repository.get_phase(identity),
                    "action": action,
                    "error": error_msg
                }
            else:
                # Use structured missing slot list — never parse error strings
                missing_required = SlotManager.get_missing_required_slots(slots, domain)
                if "delivery_type" in missing_required and slots.get("items"):
                    print("Asking for delivery type...")
                    print("------------------------\n")
                    return {
                        "state": current_state,
                        "phase": current_phase,
                        "action": "ASK_DELIVERY_TYPE"
                    }
                print("Awaiting more slot data...")
                print("------------------------\n")
                return {
                    "state": current_state,
                    "phase": current_phase,
                    "action": "SLOT_UPDATED"
                }
        
        # 🔒 Domain None Safety
        if domain is None:
            print("❌ Domain is None! Transitioning to FAILURE...")
            Orchestrator._apply_transition(
                identity, current_state, current_phase,
                "FAILURE", "VALIDATION_FAILURE", "UNKNOWN_DOMAIN"
            )
            print("------------------------\n")
            return {
                "state": context_repository.get_state(identity),
                "phase": context_repository.get_phase(identity),
                "action": "UNKNOWN_DOMAIN"
            }
        
        # ===== PLUGIN HOOK: Slot Validation + Observability =====
        plugin = SYSTEM_PLUGIN_REGISTRY.get_plugin(domain_name)
        if plugin is not None:
            _plugin_start = time.perf_counter()
            _plugin_success = False
            try:
                plugin_valid, plugin_error = plugin.validate_slots(slots)
                if not plugin_valid:
                    logger.warning(
                        "plugin.slot_validation_failed",
                        extra={"domain": domain_name, "error": plugin_error}
                    )
                    is_valid, action = Orchestrator._apply_transition(
                        identity, current_state, current_phase,
                        "FAILURE", "VALIDATION_FAILURE", "VALIDATION_FAILED"
                    )
                    return {
                        "state": context_repository.get_state(identity),
                        "phase": context_repository.get_phase(identity),
                        "action": action,
                        "error": plugin_error,
                        "domain": domain_name
                    }
                _plugin_success = True
            except Exception as e:
                logger.warning(
                    "plugin.validate_slots_error",
                    extra={"domain": domain_name, "error": str(e)}
                )
            finally:
                _duration_ms = round((time.perf_counter() - _plugin_start) * 1000, 2)
                logger.info(
                    "plugin.executed",
                    extra={
                        "plugin_name": type(plugin).__name__,
                        "domain": domain_name,
                        "hook": "validate_slots",
                        "success": _plugin_success,
                        "duration_ms": _duration_ms,
                    }
                )
        # Delegate validation to domain
        is_valid_slots, error_reason = domain.validate(slots)
        
        print(f"Slots Valid: {is_valid_slots}")
        if not is_valid_slots:
            print(f"Validation Error: {error_reason}")
        
        if is_valid_slots:
            # ✅ LAYER 11: Fetch suggestions (if integrated)
            suggestions = []
            formatted_suggestions = []

            # Retrieve profile from context (stored in start_task)
            profile_data = None
            try:
                slots = context_repository.get_slots(identity)
                profile_data = slots.get("profile") if slots else None
            except Exception:
                profile_data = None
            if self.decision_integration is not None:
                items = slots.get("items", [])
                if items:
                    first_item_name = items[0].get("name")
                    if first_item_name:
                        try:
                            # Inside the suggest call:
                            use_http = config.USE_HTTP_CATALOG
                            suggestions = self.decision_integration.suggest(
                                domain=domain_name,
                                item_name=first_item_name,
                                profile=profile_data,
                                limit=3,
                                shop_id=identity.tenant_id if use_http else None
                            )
                            from app.core.integration.response_formatter import format_suggestions
                            formatted_suggestions = format_suggestions(suggestions)
                            print(f"✅ Fetched {len(formatted_suggestions)} suggestions")
                        except Exception as e:
                            # Log but don't fail — suggestions are optional
                            print(f"⚠️ Suggestion fetch failed: {type(e).__name__}: {e}")
                            formatted_suggestions = []
            
            # ✅ Valid → transition to WAITING_CONFIRMATION
            print("Slots valid! Transitioning to WAITING_CONFIRMATION...")
            if current_state != "WAITING_CONFIRMATION":
                    is_valid, action = Orchestrator._apply_transition(
                        identity, current_state, current_phase, "WAITING_CONFIRMATION", None, "CONFIRMATION_REQUIRED"
                    )
            else:
                    is_valid, action = True, "SLOT_UPDATED"
            
            print(f"Transition Valid: {is_valid}")
            print("------------------------\n")
            
            confirmation_card = (
                self.confirmation_card_builder.build(slots)
                if self.confirmation_card_builder is not None
                else {}
            )
            return {
                "state": "WAITING_CONFIRMATION",
                "action": "CONFIRMATION_REQUIRED",
                "phase": None,
                "domain": domain_name,
                "message_context": "SHOW_SUMMARY_CONFIRM",
                "suggestions": formatted_suggestions,
                "confirmation_card": confirmation_card
            }
        
        else:
            # ❌ Invalid → transition to FAILURE
            print("Slots invalid! Transitioning to FAILURE...")
            
            is_valid, action = Orchestrator._apply_transition(
                identity, current_state, current_phase, "FAILURE", "VALIDATION_FAILURE", "VALIDATION_FAILED"
            )
            
            print(f"Transition Valid: {is_valid}")
            print("------------------------\n")
            
            return {
                "state": context_repository.get_state(identity),
                "phase": context_repository.get_phase(identity),
                "action": action,
                "error": error_reason,
                "domain": domain_name
            }
        
    def _handle_confirm(self, identity: UserIdentity, current_state, current_phase):
        """
        Handle explicit confirmation.
        
        🆕 DOMAIN-AWARE:
        - Gets domain from slots
        - Calls domain.prepare_execution()
        - Passes execution payload to caller
        """
        print("\n--- Confirm Handler ---")
        print(f"Identity: {identity}")
        print(f"Current State: {current_state}")

        # Recovery proposal check — must run before WAITING_CONFIRMATION check
        # After rejection state is IDLE but recovery_proposal may exist in meta
        if self.recovery_service is not None:
            recovery_proposal = context_repository.get_meta(identity, "recovery_proposal")
            if recovery_proposal and recovery_proposal.get("source") == "recovery":
                return self._handle_recovery_confirm(
                    identity, current_state, current_phase, recovery_proposal
                )

        # Memory proposal check — same_order replay
        # State is IDLE but memory_proposal exists in meta
        if self.memory_adapter is not None:
            memory_proposal = context_repository.get_meta(identity, "memory_proposal")
            if memory_proposal and memory_proposal.get("source") == "memory":
                return self._handle_memory_confirm(
                    identity, current_state, current_phase, memory_proposal
                )

        if current_state == "WAITING_CONFIRMATION":
            # 🔒 Double-confirm guard
            from app.core.execution.execution_models import ExecutionLifecycleStatus
            current_lifecycle = context_repository.get_lifecycle_status(identity)
            if current_lifecycle == ExecutionLifecycleStatus.INITIATED:
                print(f"⚠️ Double-confirm rejected — execution already INITIATED")
                return {
                    "state": context_repository.get_state(identity),
                    "phase": context_repository.get_phase(identity),
                    "action": "EXECUTION_IN_PROGRESS",
                    "reason": "Execution already in progress"
                }
            if current_lifecycle in {ExecutionLifecycleStatus.FAILED, ExecutionLifecycleStatus.TIMEOUT}:
                attempt = context_repository.get_attempt(identity)
                print(f"🔄 Retry attempt {attempt + 1} — previous lifecycle: {current_lifecycle.value}")
            # None → fresh order, proceed normally

            # Get domain and slots
            slots = context_repository.get_slots(identity)
            domain_name = slots.get("domain")
            domain = domain_registry.get_domain(domain_name)
            
            # 🆕 STEP 3: Split items by domain (hybrid routing)
            from app.core.hybrid.domain_splitter import domain_splitter
            split_result = domain_splitter.split(slots)
            execution_mode = split_result["mode"]
            
            # Store execution mode in context
            context_repository.set_execution_mode(identity, execution_mode)
            
            print(f"Split result: {execution_mode} ({split_result['domain_count']} domain(s))")
            
            # 🔀 BRANCH: Single vs Multi
            if execution_mode == "SINGLE_DOMAIN":
                # ✅ EXACT Layer 4 behavior (unchanged)
                print(f"Single-domain order (domain: {domain_name})")
                
                # Domain prepares execution payload
                raw_payload = domain.prepare_execution(slots)
                # ===== PLUGIN HOOK: Action Resolution + Guardrails + Observability =====
                plugin = SYSTEM_PLUGIN_REGISTRY.get_plugin(domain_name)
                plugin_metadata = {}
                if plugin is not None:
                    _plugin_start = time.perf_counter()
                    _plugin_success = False
                    try:
                        plugin_result = plugin.resolve_action(slots)

                        guardrail = validate_plugin_result(
                            plugin_result,
                            tenant_id=identity.tenant_id,
                        )
                        if not guardrail.passed:
                            logger.warning(
                                "plugin.guardrail_failed",
                                extra={"domain": domain_name, "violation": guardrail.violation}
                            )
                        elif plugin_result.success:
                            plugin_metadata = plugin_result.metadata
                            _plugin_success = True

                    except Exception as e:
                        logger.warning(
                            "plugin.resolve_action_error",
                            extra={"domain": domain_name, "error": str(e)}
                        )
                    finally:
                        _duration_ms = round((time.perf_counter() - _plugin_start) * 1000, 2)
                        logger.info(
                            "plugin.executed",
                            extra={
                                "plugin_name": type(plugin).__name__,
                                "domain": domain_name,
                                "hook": "resolve_action",
                                "success": _plugin_success,
                                "duration_ms": _duration_ms,
                            }
                        )
                execution_payload = ExecutionPayload(
                    domain=domain_name,
                    payload=raw_payload["payload"]
                )
                
                # Transition to EXECUTING
                is_valid, action = Orchestrator._apply_transition(
                    identity, "WAITING_CONFIRMATION", None, "EXECUTING", None, "CONFIRM"
                )
                
                if not is_valid:
                    print(f"Failed to transition to EXECUTING")
                    print("------------------------\n")
                    
                    return {
                        "state": context_repository.get_state(identity),
                        "phase": context_repository.get_phase(identity),
                        "action": "NO_TRANSITION"
                    }
                
                # Initialize execution status
                execution_id = str(uuid.uuid4())
                from app.core.utils.logger import log_info
                log_info("Execution created", execution_id=execution_id, tenant=identity.tenant_id, user=identity.user_id)
                context_repository.set_execution_id(identity, execution_id)
                from app.core.execution.execution_models import ExecutionLifecycleStatus
                # 🔒 CRASH BOUNDARY: INITIATED must be set before started_at.
                # Recovery depends on both fields — this ordering is load-bearing.
                context_repository.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
                context_repository.set_execution_started_at(identity, time.time())
                context_repository.set_execution_status(identity, ExecutionStatus.PENDING.value)
                
                print(f"Domain '{domain_name}' prepared execution payload")
                print("Confirmed → EXECUTING")
                print("Execution status: PENDING")
                print("------------------------\n")
                
                return {
                    "state": context_repository.get_state(identity),
                    "phase": context_repository.get_phase(identity),
                    "action": action,
                    "execution_id": execution_id,
                    "execution_payload": execution_payload,
                    "domain": domain_name,
                    "message_context": "EXECUTION_READY"
                }
            
            else:  # MULTI_DOMAIN
                payloads = []
                for domain_name in split_result["items_by_domain"].keys():
                    domain = domain_registry.get_domain(domain_name)
                    
                    domain_slots = {
                        "domain": domain_name,
                        "items": split_result["items_by_domain"][domain_name],
                        "delivery_type": slots.get("delivery_type"),
                        **{k: v for k, v in slots.items() if k not in ["domain", "items", "delivery_type"]}
                    }
                    
                    # Domain prepares execution payload
                    raw_payload = domain.prepare_execution(domain_slots)
                    
                    # Extract the inner payload and create ExecutionPayload (same as SINGLE_DOMAIN)
                    execution_payload = ExecutionPayload(
                        domain=domain_name,
                        payload=raw_payload["payload"]
                    )
                    payloads.append(execution_payload)
                
                # Transition to EXECUTING
                Orchestrator._apply_transition(
                    identity, "WAITING_CONFIRMATION", None,
                    "EXECUTING", None, "CONFIRM_HYBRID"
                )

                # 🔒 CRASH BOUNDARY: Set once, after transition, outside domain loop.
                # INITIATED before started_at — ordering is load-bearing for Phase 8 recovery.
                # execution_id added to return dict for forward-looking caller tracking
                # (caller does not yet consume it — noted for future update).
                execution_id = str(uuid.uuid4())
                context_repository.set_execution_id(identity, execution_id)
                from app.core.execution.execution_models import ExecutionLifecycleStatus
                context_repository.set_lifecycle_status(identity, ExecutionLifecycleStatus.INITIATED)
                context_repository.set_execution_started_at(identity, time.time())

                return {
                    "state": context_repository.get_state(identity),
                    "phase": context_repository.get_phase(identity),
                    "action": "CONFIRM_HYBRID",
                    "execution_id": execution_id,
                    "execution_mode": execution_mode,
                    "execution_payloads": payloads,
                    "hybrid_payload": split_result,
                    "message_context": "HYBRID_EXECUTION_READY"
                }
        
        else:
            # Reject confirm outside WAITING_CONFIRMATION
            print(f"❌ Confirm only allowed in WAITING_CONFIRMATION, not {current_state}")
            print("------------------------\n")
            
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_TRANSITION",
                "message_context": "CONFIRMATION_REQUIRED"
            }
        
    def _handle_recovery_confirm(self, identity: UserIdentity, current_state, current_phase, proposal: dict):
        """
        Handle confirm when recovery proposal is active.

        🔒 REUSES EXACT SAME PIPELINE AS NORMAL ORDER:
        1. Replace slots with proposal items
        2. Transition IDLE → ACTIVE_TASK(INIT)
        3. Call _handle_slot_data — naturally reaches WAITING_CONFIRMATION
        4. User confirms again → normal _handle_confirm runs

        ❌ Never manually forces WAITING_CONFIRMATION
        ❌ Never jumps IDLE → EXECUTING
        ❌ Never bypasses slot validation

        Only valid from IDLE — after rejection state returns to IDLE.
        """
        from app.core.recovery.recovery_service import MAX_RECOVERY_ATTEMPTS

        print("\n--- Recovery Confirm Handler ---")
        print(f"Identity: {identity}")
        print(f"Proposal shop: {proposal.get('shop_id')}")

        # Must be IDLE
        if current_state != "IDLE":
            print(f"❌ Recovery confirm only valid from IDLE, not {current_state}")
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_TRANSITION"
            }

        # Attempt cap check
        current_attempts = context_repository.get_meta(identity, "recovery_attempts", 0)
        if current_attempts >= MAX_RECOVERY_ATTEMPTS:
            print(f"❌ Recovery attempt cap reached: {current_attempts}")
            context_repository.set_meta(identity, "recovery_proposal", None)
            context_repository.set_meta(identity, "recovery_attempts", 0)
            context_repository.set_meta(identity, "rejection_reason", None)
            context_repository.set_meta(identity, "rejected_shop_id", None)
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "RECOVERY_EXHAUSTED"
            }

        # Get domain from preserved slots
        slots = context_repository.get_slots(identity)
        domain_name = slots.get("domain") if slots else None
        if not domain_name:
            print("❌ No domain in slots — cannot recover")
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_TRANSITION"
            }

        # Replace slots with proposal items
        # Keep domain + delivery_type, replace items + shop_id
        recovery_slots = {
            "domain": domain_name,
            "task_type": "order",
            "items": proposal["items"],
            "delivery_type": proposal["delivery_type"],
            "shop_id": proposal["shop_id"]
        }
        context_repository.replace_slots(identity, recovery_slots)

        # Increment attempt counter
        context_repository.set_meta(identity, "recovery_attempts", current_attempts + 1)

        # Clear only recovery_proposal
        # Keep rejection_reason + rejected_shop_id for audit until execution finalizes
        context_repository.set_meta(identity, "recovery_proposal", None)

        # Transition IDLE → ACTIVE_TASK(INIT) → COLLECTING_SLOT
        Orchestrator._apply_transition(
            identity, "IDLE", None, "ACTIVE_TASK", "INIT", "STATE_CHANGED"
        )
        Orchestrator._apply_transition(
            identity, "ACTIVE_TASK", "INIT", "ACTIVE_TASK", "COLLECTING_SLOT", "STATE_CHANGED"
        )

        print(f"✅ Recovery slots set, calling _handle_slot_data")
        print("------------------------\n")

        # Let _handle_slot_data naturally reach WAITING_CONFIRMATION
        # Slot completeness, ItemResolver, ConfirmationCardBuilder all run normally
        return self._handle_slot_data(
            identity,
            context_repository.get_state(identity),
            context_repository.get_phase(identity),
            entities=None  # slots already replaced — no new entities needed
        )    
    
    def trigger_recovery(self, identity: UserIdentity, reason: str = None):
        """
        Attempt recovery after order rejection.

        Called by order_update.py after finalize_execution("REJECTED").
        Builds recovery proposal and stores in meta if found.

        🔒 BOUNDARY:
        - order_update.py calls this — never builds proposal directly
        - RecoveryService owns strategy
        - Orchestrator owns meta storage
        - Route layer stays thin

        Args:
            identity: UserIdentity
            reason: Raw rejection reason from restaurant
        """
        if self.recovery_service is None:
            return

        slots = context_repository.get_slots(identity)
        if not slots:
            logger.warning("trigger_recovery: no slots found, cannot recover")
            return

        domain = slots.get("domain")
        items = slots.get("items", [])

        if not domain or not items:
            logger.warning("trigger_recovery: missing domain or items, skipping")
            return

        delivery_type = slots.get("delivery_type", "delivery")
        rejected_shop_id = context_repository.get_meta(identity, "rejected_shop_id")
        current_attempts = context_repository.get_meta(identity, "recovery_attempts", 0)

        proposal = self.recovery_service.build_recovery_proposal(
            domain=domain,
            items=items,
            delivery_type=delivery_type,
            rejected_shop_id=rejected_shop_id,
            reason=reason
        )

        if proposal:
            context_repository.set_meta(identity, "recovery_proposal", proposal)
            logger.info("trigger_recovery: proposal found, shop=%s", proposal.get("shop_id"))
            emit_metric("recovery_triggered")
        else:
            logger.info("trigger_recovery: no proposal found")

    def _handle_cancel(self, identity: UserIdentity, current_state, current_phase):
            """
            Handle cancel intent from any state.

            Rules:
            - IDLE → nothing to cancel
            - EXECUTING → reject (cannot cancel during execution)
            - Any other state → transition to IDLE and clear slots
            """

            print("\n--- Cancel Handler ---")
            print(f"Identity: {identity}")
            print(f"Current State: {current_state}")

            # 1️⃣ Nothing to cancel
            if current_state == "IDLE":
                print("❌ Nothing to cancel")
                print("------------------------\n")
                return {
                    "state": current_state,
                    "phase": current_phase,
                    "action": "NO_TRANSITION"
                }

            # 2️⃣ Reject cancel during execution (Step 8 rule)
            # 2️⃣ Cancel during EXECUTING → attempt abort
            if current_state == "EXECUTING":
                print("⚠️ Attempting abort during execution...")
                abort_result = Orchestrator._attempt_execution_abort(identity)

                if abort_result.get("success"):
                    from app.core.execution.execution_models import ExecutionLifecycleStatus
                    context_repository.set_lifecycle_status(identity, ExecutionLifecycleStatus.ABORTED)
                    context_repository.clear_slots(identity)
                    context_repository.clear_execution_context(identity, reset_attempt=True)
                    Orchestrator._apply_transition(
                        identity, "EXECUTING", current_phase, "IDLE", None, "CANCELLED"
                    )
                    print("✅ Abort succeeded → IDLE")
                    print("------------------------\n")
                    return {
                        "state": context_repository.get_state(identity),
                        "phase": context_repository.get_phase(identity),
                        "action": "CANCELLED"
                    }
                else:
                    Orchestrator._apply_transition(
                      identity, "EXECUTING", current_phase, "FAILURE", "REAL_WORLD_FAILURE", "CANCELLED_DURING_EXECUTION")
                    context_repository.clear_execution_context(identity)
                    print("❌ Abort failed → FAILURE")
                    print("------------------------\n")
                    return {
                        "state": context_repository.get_state(identity),
                        "phase": context_repository.get_phase(identity),
                        "action": "CANCELLED_DURING_EXECUTION"
                    }

            # 3️⃣ Cancel from any other state → go to IDLE
            print("Cancel → IDLE")

            # Clear slots before transition
            context_repository.clear_slots(identity)

            next_state = "IDLE"
            next_phase = None
            action_type = "CANCELLED"

            is_valid, action = Orchestrator._apply_transition(
                identity,
                current_state,
                current_phase,
                next_state,
                next_phase,
                action_type
            )

            print(f"Transition Valid: {is_valid}")
            print("------------------------\n")


            return {
                "state": context_repository.get_state(identity),
                "phase": context_repository.get_phase(identity),
                "action": action
            }
    
    @staticmethod
    def _attempt_execution_abort(identity: UserIdentity):
        """
        Attempt to abort ongoing execution.
        
        🔒 LAYER 4: Try to gracefully cancel execution.
        
        In production: Call execution service to cancel order.
        For now: Simulated - always succeeds.
        
        Returns:
            {"success": True/False}
        """
        # 🔒 In production: Call execution service to cancel
        # For now: Simulated
        return {"success": True}
    
    def handle_execution(self, identity: UserIdentity, execution_result):
        """Handle execution completion (success or failure)."""
        
        execution_mode = context_repository.get_execution_mode(identity)
        
        if execution_mode == "SINGLE_DOMAIN":
            if execution_result.success:
                Orchestrator._apply_transition(identity, "EXECUTING", None, "IDLE", None, "EXECUTION_SUCCESS")
                context_repository.clear_execution_context(identity)
                context_repository.clear_slots(identity)
                return {
                    "state": context_repository.get_state(identity),
                    "phase": context_repository.get_phase(identity),
                    "action": "EXECUTION_SUCCESS",
                    "order_id": execution_result.order_id,
                    "eta": execution_result.eta,
                    "delivery_mode": execution_result.delivery_mode
                }
            else:
                Orchestrator._apply_transition(identity, "EXECUTING", None, "FAILURE", "REAL_WORLD_FAILURE", "EXECUTION_FAILED")
                context_repository.clear_execution_context(identity)
                return {
                    "state": context_repository.get_state(identity),
                    "phase": context_repository.get_phase(identity),
                    "action": "EXECUTION_FAILED",
                    "error": execution_result.failure_reason.message,
                    "failure_reason": execution_result.failure_reason.to_dict()
                }
        
        else:  # MULTI_DOMAIN
            # 🆕 STEP 7: Resolve execution strategy
            from app.core.hybrid.commerce_strategy import commerce_strategy
            
            multi_result = execution_result
            
            # 🆕 LAYER 5: Handle multi-domain execution results
            # Format: {overall_success, partial_success, results}
            
            overall_success = multi_result.get("overall_success", False)
            partial_success = multi_result.get("partial_success", False)
            results = multi_result.get("results", [])
            
            # Extract successful and failed domains (CORRECTION 2️⃣)
            # Check controller return structure: results[].success (not .result.success)
            successful_domains = [
                r["domain"] for r in results if r.get("success", False)
            ]
            failed_domains = [
                r["domain"] for r in results if not r.get("success", False)
            ]
            
            # Case 1: All success
            if overall_success:
                # Transition EXECUTING → IDLE (CORRECTION 1️⃣)
                is_valid, action = Orchestrator._apply_transition(
                    identity, "EXECUTING", None,
                    "IDLE", None, "EXECUTION_SUCCESS_MULTI"
                )
                
                # Validate transition
                if not is_valid:
                    return {
                        "state": "ERROR",
                        "action": "NO_TRANSITION",
                        "error": f"Cannot transition from EXECUTING to IDLE: {action}"
                    }
                
                # Clear everything
                context_repository.clear_execution_context(identity)
                context_repository.clear_slots(identity)
                
                # 🆕 STEP 6: Format user response
                from app.core.execution.response_builder import response_builder
                user_response = response_builder.format_multi_execution_success(results)
                
                return {
                    "state": context_repository.get_state(identity),
                    "phase": context_repository.get_phase(identity),
                    "action": "EXECUTION_SUCCESS_MULTI",
                    "multi_success": True,
                    "results": results,
                    "user_response": user_response
                }
            
            # Case 2 & 3: Any failure
            else:
                # Transition EXECUTING → FAILURE (REAL_WORLD_FAILURE) (CORRECTION 1️⃣)
                is_valid, action = Orchestrator._apply_transition(
                    identity, "EXECUTING", None,
                    "FAILURE", "REAL_WORLD_FAILURE", "EXECUTION_FAILED_MULTI"
                )
                
                # Validate transition
                if not is_valid:
                    return {
                        "state": "ERROR",
                        "action": "NO_TRANSITION",
                        "error": f"Cannot transition from EXECUTING to FAILURE: {action}"
                    }
                
                # Clear execution status only (preserve slots)
                context_repository.clear_execution_context(identity)
                
                # Build metadata
                metadata = {
                    "partial_success": partial_success,
                    "successful_domains": successful_domains,
                    "failed_domains": failed_domains,
                    "results": results
                }
                
                # Build failure reason with metadata
                from app.core.execution.execution_models import FailureReason, FailureCode
                
                if partial_success:
                    message = f"Partial execution: {len(successful_domains)} succeeded, {len(failed_domains)} failed"
                    code = FailureCode.SYSTEM_ERROR
                    retry_possible = True
                else:
                    message = f"All domains failed: {', '.join(failed_domains)}"
                    code = FailureCode.SYSTEM_ERROR
                    retry_possible = True
                
                failure_reason = FailureReason(
                    code=code,
                    message=message,
                    retry_possible=retry_possible,
                    metadata=metadata
                )
                
                
                # 🆕 STEP 6: Format user response
                from app.core.execution.response_builder import response_builder
                user_response = response_builder.format_multi_execution_failure(
                    failure_reason.to_dict()
                )
                
                return {
                    "state": context_repository.get_state(identity),
                    "phase": context_repository.get_phase(identity),
                    "action": "EXECUTION_FAILED_MULTI",
                    "error": failure_reason.message,
                    "failure_reason": failure_reason.to_dict(),
                    "partial_success": partial_success,
                    "user_response": user_response
                }
            
    def finalize_execution(self, identity: UserIdentity, execution_id: str, status: str):
        user_lock = self.__class__._get_or_create_user_lock(identity)
        with user_lock:
            try:
                log_info("Execution callback received", execution_id=execution_id, status=status)
                # Guard 1 — must be EXECUTING
                if context_repository.get_state(identity) != "EXECUTING":
                    print(f"⚠️ Stale execution callback ignored: {execution_id}")
                    return
                # Guard 2 — execution_id must match
                if context_repository.get_execution_id(identity) != execution_id:
                    print(f"⚠️ Stale execution callback ignored: {execution_id}")
                    return
                # Guard 3 — terminal lifecycle guard
                from app.core.execution.execution_models import ExecutionLifecycleStatus
                current_lifecycle = context_repository.get_lifecycle_status(identity)
                if current_lifecycle in {
                ExecutionLifecycleStatus.SUCCESS,
                ExecutionLifecycleStatus.FAILED,
                ExecutionLifecycleStatus.TIMEOUT,
                ExecutionLifecycleStatus.ABORTED,
                ExecutionLifecycleStatus.REJECTED
            }:
                    print(f"⚠️ Duplicate or late callback ignored — execution already terminal: {current_lifecycle}")
                    return
                from app.core.execution.execution_models import ExecutionLifecycleStatus
                if status == "SUCCESS":
                    context_repository.set_lifecycle_status(identity, ExecutionLifecycleStatus.SUCCESS)
                    Orchestrator._apply_transition(
                        identity, "EXECUTING", None, "IDLE", None, "EXECUTION_SUCCESS"
                    )
                    # ===== PHASE 8.3: Schedule after acceptance =====
                    if self.scheduler is not None:
                        slots = context_repository.get_slots(identity)
                        if slots:
                            shop_id = slots.get("shop_id")
                            execution_id = context_repository.get_execution_id(identity)
                            if execution_id:
                                # ── Phase 10: parse scheduled_time_text → scheduled_time ─────────
                                scheduled_time_text = slots.get("scheduled_time_text")
                                if scheduled_time_text:
                                    from app.core.scheduling.time_parser import parse_time
                                    from app.core.time.time_service import time_service
                                    parsed = parse_time(
                                        scheduled_time_text,
                                        time_service.now()
                                    )
                                    if parsed:
                                        slots = dict(slots)
                                        slots["scheduled_time"] = parsed.timestamp()

                                if self.execution_trace_service is not None:
                                    self.execution_trace_service.log_step(
                                        execution_id=execution_id,
                                        step="scheduler_called",
                                        data={"shop_id": shop_id}
                                    )
                                schedule_result = self.scheduler.schedule(
                                    execution_id=execution_id,
                                    shop_id=shop_id,
                                    slots=slots
                                )
                                if self.execution_trace_service is not None:
                                    self.execution_trace_service.log_step(
                                        execution_id=execution_id,
                                        step="scheduler_result",
                                        data={
                                            "status": schedule_result.get("status"),
                                            "eta": schedule_result.get("eta"),
                                        }
                                    )
                                log_info(
                                    "Order scheduled — QUEUE_FULL" if schedule_result.get("status") == "QUEUE_FULL" else "Order scheduled",
                                    execution_id=execution_id,
                                    eta=schedule_result.get("eta"),
                                    status=schedule_result.get("status")
                                )
                    context_repository.clear_slots(identity)
                    emit_metric("orders_created")
                elif status == "REJECTED":
                    context_repository.set_lifecycle_status(identity, ExecutionLifecycleStatus.REJECTED)
                    Orchestrator._apply_transition(
                        identity, "EXECUTING", None, "IDLE", None, "ORDER_REJECTED"
                    )
                    emit_metric("orders_rejected")

                    # Do NOT clear slots — Phase 5 recovery needs them
                    # clear_execution_context and audit run below unconditionally
                else:
                    context_repository.set_lifecycle_status(identity, ExecutionLifecycleStatus.FAILED)
                    Orchestrator._apply_transition(
                        identity, "EXECUTING", None, "ACTIVE_TASK", "WAITING_CONFIRMATION", "EXECUTION_FAILURE"
                    )
                context_repository.clear_execution_context(identity, reset_attempt=(status == "SUCCESS"))
                execution_audit.record(
                    execution_id=execution_id,
                    tenant_id=identity.tenant_id,
                    user_id=identity.user_id,
                    status=status
                )
                
                log_info("Execution finalized", execution_id=execution_id, final_state=context_repository.get_state(identity))
            except Exception as e:
                log_error(
                    "Error in finalize_execution",
                    execution_id=execution_id,
                    error=str(e)
                )
                raise

    def _handle_remove_item(self, identity: UserIdentity, current_state, current_phase, entities):
        """
        Remove a named item from current order slots.
        Allowed only in ACTIVE_TASK or WAITING_CONFIRMATION states.
        Read → filter → replace — under per-user lock (called from handle_message).
        Never raises.
        """
        try:
            # ── State guard ───────────────────────────────────────────────────
            if current_state not in ("ACTIVE_TASK", "WAITING_CONFIRMATION"):
                return {
                    "state":  current_state,
                    "phase":  current_phase,
                    "action": "NO_TRANSITION",
                    "error":  "remove_item not allowed in current state",
                }

            item_name = (entities or {}).get("item_name", "")
            if not isinstance(item_name, str) or not item_name.strip():
                return {
                    "state":  current_state,
                    "phase":  current_phase,
                    "action": "NO_TRANSITION",
                    "error":  "item_name required",
                }

            target = item_name.strip().lower()

            # ── Read slots ────────────────────────────────────────────────────
            slots = context_repository.get_slots(identity)
            if not isinstance(slots, dict):
                return {
                    "state":  current_state,
                    "phase":  current_phase,
                    "action": "NO_TRANSITION",
                    "error":  "no active order found",
                }

            items = slots.get("items")
            if not isinstance(items, list) or not items:
                return {
                    "state":  current_state,
                    "phase":  current_phase,
                    "action": "NO_TRANSITION",
                    "error":  "no items in order",
                }

            # ── Filter ────────────────────────────────────────────────────────
            filtered = [
                item for item in items
                if isinstance(item, dict)
                and str(item.get("name", "")).strip().lower() != target
            ]

            if len(filtered) == len(items):
                return {
                    "state":  current_state,
                    "phase":  current_phase,
                    "action": "NO_TRANSITION",
                    "error":  f"item not found: {item_name}",
                }

            # ── Empty cart guard ──────────────────────────────────────────────
            if not filtered:
                context_repository.clear_slots(identity)
                Orchestrator._apply_transition(
                    identity, current_state, current_phase,
                    "IDLE", None, "ORDER_CLEARED"
                )
                return {
                    "state":  context_repository.get_state(identity),
                    "phase":  context_repository.get_phase(identity),
                    "action": "ORDER_CLEARED",
                    "data": {
                        "removed":   item_name,
                        "remaining": 0,
                        "items":     [],
                    }
                }

            # ── Replace slots atomically ──────────────────────────────────────
            updated_slots = {**slots, "items": filtered}
            context_repository.replace_slots(identity, updated_slots)

            if self.execution_trace_service is not None:
                self.execution_trace_service.log_step(
                    execution_id=getattr(identity, "user_id", "unknown"),
                    step="item_removed",
                    data={
                        "item_name": item_name,
                        "remaining": len(filtered),
                    }
                )

            return {
                "state":     current_state,
                "phase":     current_phase,
                "action":    "ITEM_REMOVED",
                "data": {
                    "removed":   item_name,
                    "remaining": len(filtered),
                    "items":     filtered,
                }
            }

        except Exception as e:
            logger.warning(
                "orchestrator: _handle_remove_item failed: %s", str(e)
            )
            return {
                "state":  current_state,
                "phase":  current_phase,
                "action": "NO_TRANSITION",
                "error":  str(e),
            }        

    def _handle_order_status(self, identity: UserIdentity, current_state, current_phase):
        context = context_repository.get_context(identity)
        last_execution_id = context.get("last_execution_id")
        if not last_execution_id:
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_ORDER_FOUND"
            }
        return {
            "state": current_state,
            "phase": current_phase,
            "action": "ORDER_STATUS",
            "data": {"execution_id": last_execution_id}
    }       

    def _handle_same_order(self, identity: UserIdentity, current_state, current_phase):
        """
        Handle same_order intent — replay last order from memory.

        🔒 FLOW:
        1. Only valid from IDLE — active task must be cancelled first
        2. Fetch memory via memory_adapter
        3. Build memory_proposal and store in meta
        4. Return MEMORY_REPLAY_PROPOSED with confirmation card

        Memory proposal stored in meta:
            {
                "source": "memory",
                "domain": "food",
                "items": [{name, quantity, price}],
                "preferred_shop_id": "..." or None
            }

        _handle_confirm checks source == "memory" and replays.
        """
        print("\n--- Same Order Handler ---")
        print(f"Identity: {identity}")
        print(f"Current State: {current_state}")

        # Must be IDLE — active task must be completed or cancelled first
        if current_state != "IDLE":
            print(f"❌ Same order only valid from IDLE, not {current_state}")
            print("------------------------\n")
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_TRANSITION",
                "message_context": "SAME_ORDER_BLOCKED"
            }

        # Fetch memory
        if self.memory_adapter is None:
            print("❌ No memory_adapter configured")
            print("------------------------\n")
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_MEMORY"
            }

        memory = self.memory_adapter.get(
            chat_id=identity.user_id,
            shop_id=identity.tenant_id
        )

        if memory is None:
            print("⚠️ Memory unavailable or not found")
            print("------------------------\n")
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_MEMORY"
            }

        # Extract required fields
        domain = memory.get("domain")
        last_order_items = memory.get("lastOrderItems")
        preferred_shop_id = memory.get("preferredShopId")

        # Validate — domain and items must exist
        if not domain or not last_order_items:
            print(f"❌ Memory incomplete — domain={domain}, items={last_order_items}")
            print("------------------------\n")
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_MEMORY"
            }

        # Build memory proposal
        memory_proposal = {
            "source": "memory",
            "domain": domain,
            "items": last_order_items,
            "shop_id": memory.get("preferredShopId"),
            "delivery_type": memory.get("deliveryType", "delivery")  # Phase 6: default delivery, Node adds field later
        }

        # Store in meta — _handle_confirm reads this
        context_repository.set_meta(identity, "memory_proposal", memory_proposal)

        print(f"✅ Memory proposal built — domain={domain}, items={len(last_order_items)}")

        # Build confirmation card from memory items
        confirmation_card = {}
        if self.confirmation_card_builder is not None:
            # Build minimal slots structure for card builder
            memory_slots = {
                "domain": domain,
                "items": last_order_items,
                "delivery_type": "delivery",
                "task_type": "order"
            }
            confirmation_card = self.confirmation_card_builder.build(memory_slots)

        print("------------------------\n")

        return {
            "state": current_state,
            "phase": current_phase,
            "action": "MEMORY_REPLAY_PROPOSED",
            "confirmation_card": confirmation_card,
            "message_context": "MEMORY_REPLAY_PROPOSED"
        }
    
    def _handle_shop_discovery(self, identity, current_state, current_phase, entities):
        emit_metric("shop_discovery_calls")
        if current_state != "IDLE":
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_TRANSITION"
            }

        if self.discovery_service is None:
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_TRANSITION"
            }

        entities = entities or {}
        slots = context_repository.get_slots(identity) or {}

        # Entities override slots
        domain = entities.get("domain") or slots.get("domain")
        items = entities.get("items") or slots.get("items") or []
        item = None
        if items and isinstance(items[0], dict):
            item = items[0].get("name")

        if not domain or not item:
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_DOMAIN"
            }

        shops = self.discovery_service.discover(domain=domain, item=item)
        if not shops:
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_SHOPS_FOUND"
            }

        valid_shops = [
            s for s in shops
            if isinstance(s, dict)
            and s.get("shop_id")
            and s.get("shop_name")
        ]

        if not valid_shops:
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_SHOPS_FOUND"
            }

        context_repository.set_meta(identity, "shop_options", valid_shops)

        Orchestrator._apply_transition(
            identity, "IDLE", None, "SELECTING_SHOP", None, "SHOP_DISCOVERY_RESULTS"
        )

        return {
            "state": context_repository.get_state(identity),
            "phase": context_repository.get_phase(identity),
            "action": "SHOP_DISCOVERY_RESULTS",
            "data": {"shops": valid_shops}
        }
    
    def _handle_shop_selection(self, identity, current_state, current_phase, entities):
        if current_state != "SELECTING_SHOP":
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_TRANSITION"
            }

        shops = context_repository.get_meta(identity, "shop_options") or []
        if not shops:
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_SHOPS_FOUND"
            }

        entities = entities or {}
        choice = entities.get("shop_choice")

        selected = None

        # Numeric selection
        if isinstance(choice, int) and 1 <= choice <= len(shops):
            selected = shops[choice - 1]

        # Name fallback
        elif isinstance(choice, str):
            text = choice.lower()
            for shop in shops:
                shop_name = shop.get("shop_name")
                if isinstance(shop_name, str) and text in shop_name.lower():
                    selected = shop
                    break

        if not selected:
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "INVALID_SHOP_SELECTION"
            }

        # Defensive key validation
        shop_id = selected.get("shop_id")
        shop_name = selected.get("shop_name")

        if not shop_id or not shop_name:
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "INVALID_SHOP_SELECTION"
            }

        # Update slots safely
        context_repository.update_slot(identity, "shop_id", shop_id)
        context_repository.update_slot(identity, "shop_name", shop_name)

        # Clear discovery options to avoid stale data
        context_repository.set_meta(identity, "shop_options", None)

        # Transition to confirmation
        Orchestrator._apply_transition(
            identity,
            "SELECTING_SHOP",
            None,
            "WAITING_CONFIRMATION",
            None,
            "CONFIRMATION_REQUIRED"
        )

        # Safely load slots
        slots = context_repository.get_slots(identity) or {}

        confirmation_card = (
            self.confirmation_card_builder.build(slots)
            if self.confirmation_card_builder is not None
            else {}
        )

        return {
            "state": context_repository.get_state(identity),
            "phase": context_repository.get_phase(identity),
            "action": "CONFIRMATION_REQUIRED",
            "confirmation_card": confirmation_card,
            "message_context": "SHOW_SUMMARY_CONFIRM"
        }

    def _handle_memory_confirm(self, identity, current_state, current_phase, proposal):

        # Clear proposal immediately
        context_repository.set_meta(identity, "memory_proposal", None)

        slots = {
            "domain": proposal["domain"],
            "items": proposal["items"],
            "delivery_type": "delivery",
            "task_type": "order"
        }

        context_repository.replace_slots(identity, slots)

        # IDLE → ACTIVE_TASK(INIT)
        Orchestrator._apply_transition(
            identity, "IDLE", None, "ACTIVE_TASK", "INIT", "STATE_CHANGED"
        )

        # INIT → COLLECTING_SLOT
        Orchestrator._apply_transition(
            identity, "ACTIVE_TASK", "INIT", "ACTIVE_TASK", "COLLECTING_SLOT", "STATE_CHANGED"
        )

        # COLLECTING_SLOT → WAITING_CONFIRMATION
        Orchestrator._apply_transition(
            identity, "ACTIVE_TASK", "COLLECTING_SLOT", "WAITING_CONFIRMATION", None, "CONFIRMATION_REQUIRED"
        )

        # Reuse confirm pipeline
        return self._handle_confirm(
            identity,
            context_repository.get_state(identity),
            context_repository.get_phase(identity)
        )

    def _block_unrelated_intent(self, identity: UserIdentity, current_state, current_phase):
        """Block unrelated intents when task is active."""
        print("\n--- Block Unrelated Intent ---")
        print(f"Identity: {identity}")
        print(f"Current State: {current_state}")
        print(f"❌ Blocked unrelated intent during active task")
        print("------------------------\n")
        
        return {
            "state": current_state,
            "phase": current_phase,
            "action": "BLOCKED_UNRELATED_INTENT"
        }

    def _handle_system_failure(self, identity: UserIdentity, current_state, current_phase):
        """Handle system_failure event."""
        print("\n--- System Failure Handler ---")
        print(f"Identity: {identity}")
        print(f"Current State: {current_state}")
        
        if current_state != "EXECUTING":
            print(f"❌ System failure only allowed from EXECUTING")
            print("------------------------\n")
            return {
                "state": current_state,
                "phase": current_phase,
                "action": "NO_TRANSITION"
            }
        
        is_valid, action = Orchestrator._apply_transition(
            identity, current_state, current_phase, "FAILURE", "REAL_WORLD_FAILURE", "FAILED"
        )
        
        slots = context_repository.get_slots(identity)
        print(f"System failure detected")
        print(f"Slots preserved: {slots}")
        print("------------------------\n")
        
        return {
            "state": context_repository.get_state(identity),
            "phase": context_repository.get_phase(identity),
            "action": action
        }

    def handle_execution_result(self, identity: UserIdentity, multi_result: Dict[str, any]):
        """
        Handle execution result (Atomic Window 2).
        
        🔒 LAYER 1-5 CONTRACT COMPLIANCE:
        
        CRITICAL RULES:
        1. Re-acquire per-user lock (blocking OK)
        2. Verify state == EXECUTING (guard against late results)
        3. Apply transition via _apply_transition() (ONLY state authority)
        4. _apply_transition() already persists state + phase
        5. Manually clear execution_status (Layer 4 contract)
        6. Clear execution_payloads, execution_mode (caller responsibility)
        7. Persist non-transition fields ONCE
        8. Build response (transition already updated state/phase)
        9. Release lock in finally
        
        VIOLATIONS PREVENTED:
        ❌ Never mutate context["state"] directly
        ❌ Never mutate context["phase"] directly
        ❌ Never duplicate metadata (already in FailureReason)
        ❌ Never persist redundantly after transition
        ❌ execution_status must be cleared to None
        ❌ ResponseBuilder called with multi_result only
        
        Called by: API layer after execution_router completes
        Input: multi_result from MultiExecutionController
        
        Args:
            user_id: User identifier
            multi_result: Result dict from MultiExecutionController
            
        Returns:
            Dict with final response (state, user_response, execution_result)
        """
        
        # ===== ATOMIC WINDOW 2: Lock Acquisition =====
        user_lock = self.__class__._get_or_create_user_lock(identity)
        user_lock.acquire()  # Blocking OK here
        
        try:
            # ===== ATOMIC WINDOW 2: State Mutation Starts =====
            
            # STEP 1: Load Context Fresh
            context = context_repository.get_context(identity)
            current_state = context_repository.get_state(identity)
            
            # STEP 2: State Verification Guard
            if current_state != "EXECUTING":
                return {
                    "action": "STATE_MISMATCH",
                    "reason": f"Expected EXECUTING, got {current_state}",
                    "state": current_state
                }
            
            # STEP 3: Determine Result Type
            overall_success = multi_result.get("overall_success", False)
            
            # STEP 4: Apply Transition (MANDATORY AUTHORITY)
            # _apply_transition() will:
            # - Update context["state"] internally
            # - Update context["phase"] internally
            # - Persist context internally
            # We do NOT modify state/phase after this
            
            from app.core.execution.execution_models import ExecutionLifecycleStatus
            if overall_success:
                context_repository.set_lifecycle_status(identity, ExecutionLifecycleStatus.SUCCESS)
                is_valid, action = Orchestrator._apply_transition(
                    identity=identity,
                    current_state="EXECUTING",
                    current_phase=context_repository.get_phase(identity),
                    next_state="IDLE",
                    next_phase=None,
                    action_type="EXECUTION_SUCCESS"
                )
            else:
                context_repository.set_lifecycle_status(identity, ExecutionLifecycleStatus.FAILED)
                is_valid, action = Orchestrator._apply_transition(
                    identity=identity,
                    current_state="EXECUTING",
                    current_phase=context_repository.get_phase(identity),
                    next_state="FAILURE",
                    next_phase="REAL_WORLD_FAILURE",
                    action_type="EXECUTION_FAILED"
                )
            
            # Check if transition was valid
            if not is_valid:
                return {
                    "action": "TRANSITION_FAILED",
                    "reason": action,
                    "state": current_state
                }
            
            # STEP 5: Load Fresh Context After Transition
            context = context_repository.get_context(identity)

            # STEP 5B: Complete state lifecycle cleanup (Success path only)
            # Slots cleared only on successful EXECUTING → IDLE transition
            # Failure path preserves slots for retry
            if overall_success:
                context_repository.clear_execution_context(identity, reset_attempt=True)
                context_repository.clear_slots(identity)
            else:
                # Failure: preserve slots, preserve attempt for retry
                context_repository.clear_execution_context(identity, reset_attempt=False)
            
            # STEP 7: Reset execution_mode (Caller Responsibility)
            # execution_payloads never written to context — no-op removed
            context_repository.set_execution_mode(identity, "SINGLE_DOMAIN")
            
            # STEP 8: Metadata Already in FailureReason (No Duplication)
            # Metadata lives inside multi_result["results"][i]["failure_reason"]["metadata"]
            # Do NOT copy to context
            # Do NOT restructure
            # ResponseBuilder reads from failure_reason directly
            
            # STEP 10: Build Response Using ResponseBuilder
            # ResponseBuilder is presentation layer - does NOT see state/phase/locks
            # Only gets multi_result and formats it
            if overall_success:
                user_response = {
                    "type": "execution_success",
                    "results": multi_result.get("results", [])
                }
            else:
                user_response = {
                    "type": "execution_failure",
                    "results": multi_result.get("results", []),
                    "failure_reason": "Execution failed"
                }
            
            # STEP 11: Response Structure (Read From Updated Context)
            # State/phase already updated by _apply_transition()
            # We read fresh context values (never mutate directly)
            response = {
                "action": action,
                "state": context_repository.get_state(identity),
                "phase": context_repository.get_phase(identity),
                "user_response": user_response,
                "execution_result": multi_result
            }
            
            return response
        
        finally:
            # ===== ATOMIC WINDOW 2: Lock Release =====
            user_lock.release()                


# ⚠️ LEGACY SINGLETON — P3 TECH DEBT (Safe for production launch)
# Production API uses bootstrap.get_orchestrator() via Depends() — never this instance.
# Used ONLY by ~15+ test files (layer4, layer5, e2e, architecture, concurrency).
# All dependencies are None (no item_resolver, no scheduler, etc.)
# Shares class-level _user_locks with bootstrap instance — safe in single-worker deploy.
# ❌ MUST fix before: multi-worker deploy (Gunicorn/K8s), horizontal scaling, team expansion.
# ❌ DO NOT import in any new code — use bootstrap.get_orchestrator() instead.
orchestrator = Orchestrator()