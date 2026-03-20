"""
app/bootstrap.py
Application Bootstrap

Constructs dependency graph.
Pure factory logic.
No orchestration.
No side effects.
"""

from types import MappingProxyType
import os
from app.config import config
from app.core.catalog.catalog_service import CatalogService
from app.core.catalog.shop_registry import InMemoryShopRegistry
from app.core.decision.ranking_engine import RankingEngine
from app.core.decision.scoring_policy import ScoringPolicy
from app.core.domains.domain_registry import domain_registry
from app.core.domains.food_domain import FoodDomain
from app.core.domains.shoes_domain import ShoesDomain
from app.core.integration.decision_integration import DecisionIntegration
from app.core.orchestrator.orchestrator import Orchestrator
from app.core.catalog.item_resolver import ItemResolver
from app.core.presentation.confirmation_card_builder import ConfirmationCardBuilder
from app.core.catalog.marketplace_adapter import MarketplaceAdapter
from app.core.recovery.recovery_service import RecoveryService
from app.core.memory.memory_adapter import MemoryAdapter
from app.core.discovery.discovery_service import DiscoveryService
from app.core.discovery.shop_ranker import ShopRanker
from app.core.capabilities.capability_adapter import CapabilityAdapter
from app.core.capabilities.shop_capability_service import ShopCapabilityService
from app.core.queue.queue_manager import queue_manager
from app.core.scheduling.scheduler import Scheduler
from app.core.delivery.rider_assignment_service import RiderAssignmentService
from app.core.delivery.delivery_state_adapter import DeliveryStateAdapter
from app.core.delivery.delivery_failure_handler import DeliveryFailureHandler
from app.core.delivery.delivery_scheduler import DeliveryScheduler
from app.core.delivery.delivery_dispatch_repository import delivery_dispatch_repository
from app.core.delivery.dispatch_worker import DispatchWorker
from app.core.delivery.shop_location_adapter import ShopLocationAdapter
from app.core.delivery.order_location_adapter import OrderLocationAdapter
from app.core.observability.execution_trace_service import execution_trace_service
from app.core.tools.tool_registry import tool_registry
from app.core.tools.tool_guard import tool_guard
from app.core.tools.tool_router import ToolRouter
from app.core.tools.tool_executor import ToolExecutor
from app.core.response.response_formatter import response_formatter
from app.core.context.context_provider import context_repository
from app.core.conversation.conversation_context_service import ConversationContextService
from app.core.prompt.prompt_builder import PromptBuilder
from app.core.guardrails.llm_output_validator import llm_output_validator
from app.core.llm.ollama_adapter import OllamaAdapter
from app.core.llm.llm_client import LLMClient
from app.core.conversation_engine.conversation_engine import ConversationEngine
from app.core.reasoning.reasoning_engine import ReasoningEngine
from app.core.memory.memory_repository import memory_repository
from app.core.memory.embedding_service import EmbeddingService
from app.core.memory.vector_memory_store import VectorMemoryStore
from app.core.memory.memory_retriever import MemoryRetriever
from app.core.memory.memory_writer import MemoryWriter
from app.core.models.model_registry import ModelRegistry
from app.core.models.model_capabilities import MODEL_CAPABILITIES
from app.core.models.model_client_factory import ModelClientFactory
from app.core.models.model_router import ModelRouter
from app.core.learning.learning_repository import learning_repository
from app.core.learning.learning_collector import LearningCollector
from app.core.learning.training_dataset_builder import TrainingDatasetBuilder
from app.core.behavior.behavior_profile_builder import BehaviorProfileBuilder
from app.core.behavior.behavior_profile_cache import BehaviorProfileCache
from app.core.behavior.behavior_service import BehaviorService
from app.core.context.identity_context_resolver import IdentityContextResolver
from app.core.recommendation.trend_service import TrendService
from app.core.recommendation.recommendation_service import RecommendationService
from app.core.reasoning.tool_call_validator import ToolCallValidator


def create_orchestrator() -> Orchestrator:
    """
    Build full application graph.
    Singleton guard — safe to call multiple times.

    Order matters:
    1. Reset + register domains
    2. Create shop registry (Layer 9.5)
    3. Seed shops + seal registry
    4. Create catalog service
    5. Create scoring policy + ranking engine (Layer 10)
    6. Create decision integration (Layer 11)
    7. Inject into orchestrator (Layer 1-5)

    Returns:
        Orchestrator instance (fully wired, ready to use)
    """
    global _orchestrator
    if _orchestrator is not None:
        return _orchestrator

    # ===== DOMAINS: Reset + Register (prevents cross-test pollution) =====
    domain_registry.clear()
    domain_registry.register_domain("food", FoodDomain())
    domain_registry.register_domain("shoes", ShoesDomain())

    # ===== LAYER 9.5: Shop Registry =====
    shop_registry = InMemoryShopRegistry()

    # Food shops
    shop_registry.register_shop(
        shop_id="shop_pizza_01",
        shop_name="Pizza Palace",
        domain="food",
        location="Sector 62, Noida",
        rating=4.5,
        products=MappingProxyType({
            "prod_margherita": "Margherita Pizza",
            "prod_pepperoni": "Pepperoni Pizza"
        }),
        distance_km=2.5
    )

    shop_registry.register_shop(
        shop_id="shop_pizza_02",
        shop_name="Rapid Pizza",
        domain="food",
        location="Sector 63, Noida",
        rating=4.0,
        products=MappingProxyType({
            "prod_margherita": "Margherita Pizza",
            "prod_veggie": "Veggie Pizza"
        }),
        distance_km=3.5
    )

    shop_registry.register_shop(
        shop_id="shop_burger_01",
        shop_name="Burger King",
        domain="food",
        location="Sector 64, Noida",
        rating=4.3,
        products=MappingProxyType({
            "prod_burger": "Classic Burger",
            "prod_chicken": "Chicken Burger"
        }),
        distance_km=1.5
    )

    # Shoe shops
    shop_registry.register_shop(
        shop_id="shop_shoes_01",
        shop_name="Nike Store",
        domain="shoes",
        location="Sector 18, Noida",
        rating=4.8,
        products=MappingProxyType({
            "prod_nike_air": "Nike Air Max",
            "prod_nike_run": "Nike Running Shoe"
        }),
        distance_km=5.0
    )

    shop_registry.register_shop(
        shop_id="shop_shoes_02",
        shop_name="Adidas Store",
        domain="shoes",
        location="Sector 19, Noida",
        rating=4.6,
        products=MappingProxyType({
            "prod_adidas_run": "Adidas Running Shoe",
            "prod_adidas_casual": "Adidas Casual"
        }),
        distance_km=4.5
    )

    # Seal registry (bootstrap boundary enforced)
    shop_registry.seal()

    # ===== LAYER 9.5: Catalog =====
    use_http = config.USE_HTTP_CATALOG

    if use_http:
        from app.core.catalog.http_catalog_adapter import HTTPCatalogAdapter
        http_adapter = HTTPCatalogAdapter(
            base_url=config.EXPRESS_BACKEND_URL,
            internal_api_key=config.INTERNAL_API_KEY
        )
        catalog_service = CatalogService(shop_registry, adapter=http_adapter)
    else:
        catalog_service = CatalogService(shop_registry)

    item_resolver = ItemResolver(catalog_service)
    confirmation_card_builder = ConfirmationCardBuilder()

    # ===== PHASE 5: Recovery =====
    marketplace_adapter = MarketplaceAdapter(
        base_url=config.EXPRESS_BACKEND_URL,
        internal_api_key=config.INTERNAL_API_KEY
    )
    recovery_service = RecoveryService(marketplace_adapter)

    # ===== PHASE 7: Discovery =====
    shop_ranker = ShopRanker()
    discovery_service = DiscoveryService(marketplace_adapter, shop_ranker)

    # ===== PHASE 8.2: Capabilities =====
    capability_adapter = CapabilityAdapter(
        base_url=config.EXPRESS_BACKEND_URL,
        internal_api_key=config.INTERNAL_API_KEY
    )
    shop_capability_service = ShopCapabilityService(capability_adapter)

    # ===== PHASE 8.1: Queue =====
    queue_manager.rebuild_all()

    # ===== PHASE 9: Delivery =====
    rider_assignment_service = RiderAssignmentService(
        backend_url=config.EXPRESS_BACKEND_URL,
        internal_api_key=config.INTERNAL_API_KEY,
    )
    delivery_state_adapter = DeliveryStateAdapter(
        backend_url=config.EXPRESS_BACKEND_URL,
        internal_api_key=config.INTERNAL_API_KEY,
    )
    delivery_failure_handler = DeliveryFailureHandler(
        backend_url=config.EXPRESS_BACKEND_URL,
        internal_api_key=config.INTERNAL_API_KEY,
    )

    # ===== PHASE 11: Location adapters + DeliveryScheduler + DispatchWorker =====
    shop_location_adapter = ShopLocationAdapter(
        backend_url=config.EXPRESS_BACKEND_URL,
        internal_api_key=config.INTERNAL_API_KEY,
    )
    order_location_adapter = OrderLocationAdapter(
        backend_url=config.EXPRESS_BACKEND_URL,
        internal_api_key=config.INTERNAL_API_KEY,
    )
    delivery_scheduler = DeliveryScheduler(
        delivery_dispatch_repository=delivery_dispatch_repository,
    )
    dispatch_worker = DispatchWorker(
        delivery_dispatch_repository=delivery_dispatch_repository,
        rider_assignment_service=rider_assignment_service,
        delivery_state_adapter=delivery_state_adapter,
        delivery_failure_handler=delivery_failure_handler,
    )

    # ===== PHASE 8.3: Scheduler =====
    scheduler = Scheduler(
        shop_capability_service=shop_capability_service,
        queue_manager=queue_manager,
        delivery_scheduler=delivery_scheduler,
        shop_location_adapter=shop_location_adapter,
        order_location_adapter=order_location_adapter,
        execution_trace_service=execution_trace_service,
    )
    # start worker AFTER wiring
    dispatch_worker.start()

    # ===== PHASE 6: Memory =====
    memory_adapter = MemoryAdapter(
        base_url=config.EXPRESS_BACKEND_URL,
        internal_api_key=config.INTERNAL_API_KEY
    )

    # ===== LAYER 10: Scoring & Ranking =====
    scoring_policy = ScoringPolicy()
    ranking_engine = RankingEngine(scoring_policy)

    # ===== LAYER 11: Decision Integration =====
    decision_integration = DecisionIntegration(catalog_service, ranking_engine)

    # ===== LAYER 1-5: Orchestrator (fully injected) =====
    orchestrator = Orchestrator(
        decision_integration=decision_integration,
        item_resolver=item_resolver,
        confirmation_card_builder=confirmation_card_builder,
        recovery_service=recovery_service,
        memory_adapter=memory_adapter,
        discovery_service=discovery_service,
        shop_capability_service=shop_capability_service,
        scheduler=scheduler,
        execution_trace_service=execution_trace_service,
    )

    # ===== GLOBALS =====
    global \
    _tool_executor, \
    _behavior_service, \
    _tool_call_validator, \
    _identity_context_resolver, \
    _recommendation_service, \
    _trend_service, \
    _behavior_profile_builder, \
    _behavior_profile_cache, \
    _conversation_context_service, \
    _prompt_builder, \
    _llm_client, \
    _conversation_engine, \
    _reasoning_engine, \
    _memory_retriever, \
    _memory_writer, \
    _embedding_service, \
    _vector_memory_store, \
    _model_registry, \
    _model_router, \
    _model_client_factory, \
    _learning_collector, \
    _dataset_builder

    _orchestrator = orchestrator

    # ===== PHASE 12.6: Tool Interface Layer =====
    # ===== PHASE 12.7: Structured Response Layer =====
    _tool_executor = ToolExecutor(
        tool_registry=tool_registry,
        tool_guard=tool_guard,
        tool_router=ToolRouter(
            orchestrator=orchestrator,
            catalog_adapter=catalog_service,
            shop_capability_service=shop_capability_service,
            discovery_service=discovery_service,
        ),
        execution_trace_service=execution_trace_service,
        response_formatter=response_formatter,
    )

    # ===== PHASE 12.8: Conversation Context Layer =====
    _conversation_context_service = ConversationContextService(
        context_repository=context_repository,
        max_turns=config.CONVERSATION_MAX_TURNS,
    )

    # ===== PHASE 18: Behavioral Intelligence =====
    _behavior_profile_builder = BehaviorProfileBuilder()
    _behavior_profile_cache   = BehaviorProfileCache(
        ttl_seconds=config.BEHAVIOR_CACHE_TTL,
    )
    _behavior_service = BehaviorService(
        builder=_behavior_profile_builder,
        cache=_behavior_profile_cache,
        min_interactions=config.MIN_BEHAVIOR_INTERACTIONS,
    )

    # ===== PHASE 15: Memory System =====
    memory_repository.clear_expired_sessions()

    _embedding_service = EmbeddingService(
        base_url=config.OLLAMA_BASE_URL,
        model=config.EMBEDDING_MODEL,
    )
    _vector_memory_store = VectorMemoryStore(
        host=config.QDRANT_HOST,
        port=config.QDRANT_PORT,
        collection_name=config.QDRANT_COLLECTION,
        embedding_service=_embedding_service,
    )
    _memory_retriever = MemoryRetriever(
        memory_repository=memory_repository,
        vector_memory_store=_vector_memory_store,
        top_k=config.MEMORY_TOP_K,
    )
    _memory_writer = MemoryWriter(
        memory_repository=memory_repository,
        vector_memory_store=_vector_memory_store,
        behavior_service=_behavior_service,
    )

    # ===== PHASE 21: Recommendation Engine =====
    _trend_service = TrendService()
    _recommendation_service = RecommendationService(
        trend_service=_trend_service,
    )

    # ===== PHASE 12.85: Prompt Assembly Layer =====
    _prompt_builder = PromptBuilder(
        conversation_context_service=_conversation_context_service,
        tool_registry=tool_registry,
        domain="food",
        memory_retriever=_memory_retriever,
        behavior_service=_behavior_service,
        recommendation_service=_recommendation_service,
    )

    # ===== PHASE 12.95: LLM Client =====
    _llm_client = LLMClient(
        adapter=OllamaAdapter(
            base_url=config.OLLAMA_BASE_URL,
            model=config.OLLAMA_MODEL,
        )
    )

    # ===== PHASE 22A: Tool Call Validator =====
    _tool_call_validator = ToolCallValidator()

    # ===== PHASE 14: Reasoning Engine =====
    _reasoning_engine = ReasoningEngine(
        llm_client=_llm_client,
        llm_output_validator=llm_output_validator,
        tool_executor=_tool_executor,
        conversation_context_service=_conversation_context_service,
        prompt_builder=_prompt_builder,
        max_steps=config.MAX_REASONING_STEPS,
        tool_call_validator=_tool_call_validator,
    )

    # ===== PHASE 16: Multi-Model Routing =====
    _model_registry = ModelRegistry()

    _model_client_factory = ModelClientFactory(
        base_url=config.OLLAMA_BASE_URL,
        model_registry=_model_registry,
    )

    _model_router = ModelRouter(
        model_registry=_model_registry,
        reasoning_model=config.MODEL_REASONING,
        fast_model=config.MODEL_FAST,
        cheap_model=config.MODEL_CHEAP,
        fallback_model=config.MODEL_FALLBACK,
    )

    # ===== PHASE 17: Learning Pipeline =====
    _learning_collector = LearningCollector(
        learning_repository=learning_repository,
        enabled=config.LEARNING_ENABLED,
    )
    _dataset_builder = TrainingDatasetBuilder(
        learning_repository=learning_repository,
        output_path=config.DATASET_OUTPUT_PATH,
    )

    # ===== PHASE 19: Multi-Context Identity =====
    _identity_context_resolver = IdentityContextResolver()

    # ===== PHASE 13: Conversation Engine =====
    _conversation_engine = ConversationEngine(
        conversation_context_service=_conversation_context_service,
        prompt_builder=_prompt_builder,
        reasoning_engine=_reasoning_engine,
        memory_writer=_memory_writer,
        model_router=_model_router,
        model_client_factory=_model_client_factory,
        llm_client=_llm_client,
        learning_collector=_learning_collector,
        identity_context_resolver=_identity_context_resolver,
    )

    return orchestrator

_orchestrator = None
_tool_executor = None
_conversation_context_service = None
_prompt_builder = None
_llm_client = None
_conversation_engine = None
_reasoning_engine = None
_memory_retriever = None
_memory_writer = None
_embedding_service = None
_vector_memory_store = None
_model_registry = None
_model_router = None
_model_client_factory = None
_learning_collector = None
_dataset_builder = None
_behavior_service         = None
_behavior_profile_builder = None
_behavior_profile_cache   = None
_identity_context_resolver = None
_recommendation_service = None
_trend_service          = None
_tool_call_validator    = None


def get_orchestrator():
    """Return the wired Orchestrator instance. Available after create_orchestrator() called."""
    if _orchestrator is None:
        raise RuntimeError("Orchestrator not initialized. Call create_orchestrator() first.")
    return _orchestrator


def get_tool_executor():
    """Return the wired ToolExecutor instance. Available after create_orchestrator() called."""
    if _tool_executor is None:
        raise RuntimeError("ToolExecutor not initialized. Call create_orchestrator() first.")
    return _tool_executor

def get_conversation_context_service():
    """Return the wired ConversationContextService. Available after create_orchestrator() called."""
    if _conversation_context_service is None:
        raise RuntimeError("ConversationContextService not initialized. Call create_orchestrator() first.")
    return _conversation_context_service


def get_llm_output_validator():
    """Return the llm_output_validator singleton."""
    return llm_output_validator


def get_prompt_builder():
    """Return the wired PromptBuilder. Available after create_orchestrator() called."""
    if _prompt_builder is None:
        raise RuntimeError("PromptBuilder not initialized. Call create_orchestrator() first.")
    return _prompt_builder


def get_model_registry():
    if _model_registry is None:
        raise RuntimeError("ModelRegistry not initialized.")
    return _model_registry


def get_model_router():
    if _model_router is None:
        raise RuntimeError("ModelRouter not initialized.")
    return _model_router


def get_model_client_factory():
    if _model_client_factory is None:
        raise RuntimeError("ModelClientFactory not initialized.")
    return _model_client_factory


def get_memory_retriever():
    if _memory_retriever is None:
        raise RuntimeError("MemoryRetriever not initialized.")
    return _memory_retriever


def get_memory_writer():
    if _memory_writer is None:
        raise RuntimeError("MemoryWriter not initialized.")
    return _memory_writer


def get_reasoning_engine():
    if _reasoning_engine is None:
        raise RuntimeError("ReasoningEngine not initialized.")
    return _reasoning_engine


def get_conversation_engine():
    if _conversation_engine is None:
        raise RuntimeError("ConversationEngine not initialized.")
    return _conversation_engine


def get_llm_client():
    """Return the wired LLMClient. Available after create_orchestrator() called."""
    if _llm_client is None:
        raise RuntimeError("LLMClient not initialized. Call create_orchestrator() first.")
    return _llm_client


def get_learning_collector():
    if _learning_collector is None:
        raise RuntimeError("LearningCollector not initialized.")
    return _learning_collector


def get_dataset_builder():
    if _dataset_builder is None:
        raise RuntimeError("TrainingDatasetBuilder not initialized.")
    return _dataset_builder

def get_behavior_service():
    if _behavior_service is None:
        raise RuntimeError("BehaviorService not initialized.")
    return _behavior_service

def get_identity_context_resolver():
    if _identity_context_resolver is None:
        raise RuntimeError("IdentityContextResolver not initialized.")
    return _identity_context_resolver

def get_recommendation_service():
    if _recommendation_service is None:
        raise RuntimeError("RecommendationService not initialized.")
    return _recommendation_service

def get_tool_call_validator():
    if _tool_call_validator is None:
        raise RuntimeError("ToolCallValidator not initialized.")
    return _tool_call_validator

__all__ = ["create_orchestrator",
           "get_orchestrator",
           "get_tool_executor", 
           "get_conversation_context_service", 
           "get_prompt_builder", 
           "get_llm_output_validator", 
           "get_llm_client", 
           "get_conversation_engine",
           "get_reasoning_engine",
           "get_memory_retriever",
           "get_memory_writer",
           "get_model_registry",
           "get_model_router",
           "get_model_client_factory",
           "get_learning_collector",
           "get_dataset_builder",
           "get_behavior_service",
           "get_identity_context_resolver",
           "get_recommendation_service",
           "get_tool_call_validator"
           ]