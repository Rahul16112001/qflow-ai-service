"""
Layer 11 — Decision Integration Layer

Connects Catalog + Ranking to Orchestrator.
Pure enrichment. No state mutations.
"""

from app.core.integration.decision_integration import DecisionIntegration
from app.core.integration.response_formatter import format_suggestions

__all__ = ["DecisionIntegration", "format_suggestions"]