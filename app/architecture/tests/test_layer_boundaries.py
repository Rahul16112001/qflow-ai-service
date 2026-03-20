"""
PHASE 2 — Layer Boundary Invariants

Guard against layer leakage.
Enforce one-way dependencies.
Prevent future breakage.

Tests ensure:
- Orchestrator does not import decision internals
- Decision layer does not import orchestrator
- Execution layer does not import decision layer
"""

import pytest
import inspect
import ast


class TestOrchestratorBoundaries:
    """Orchestrator must NOT import decision internals."""
    
    def test_001_orchestrator_imports_only_decision_integration(self):
        """Orchestrator imports DecisionIntegration, nothing else from decision layer."""
        
        # Import orchestrator module
        import app.core.orchestrator.orchestrator as orchestrator_module
        
        # Get source code
        source = inspect.getsource(orchestrator_module)
        
        # Forbidden imports (decision internals)
        forbidden_imports = [
            "from app.core.decision.ranking_engine",
            "from app.core.decision.scoring_policy",
            "from app.core.decision.models import",
            "import app.core.decision.ranking_engine",
            "import app.core.decision.scoring_policy"
        ]
        
        for forbidden in forbidden_imports:
            assert forbidden not in source, \
                f"❌ Orchestrator must NOT import: {forbidden}"
        
        print("✅ TEST 001: Orchestrator boundaries intact (decision internals not imported)")
    
    def test_002_orchestrator_can_import_decision_integration(self):
        """Orchestrator __init__ accepts decision_integration parameter."""
        
        from app.core.orchestrator.orchestrator import Orchestrator
        
        # Verify __init__ signature
        sig = inspect.signature(Orchestrator.__init__)
        assert 'decision_integration' in sig.parameters, \
            "Orchestrator.__init__ must accept decision_integration parameter"
        
        # Verify parameter is stored
        params = sig.parameters['decision_integration']
        assert params.default is None or params.annotation, \
            "decision_integration parameter should have default or annotation"
        
        print("✅ TEST 002: Orchestrator accepts DecisionIntegration injection")


class TestDecisionLayerBoundaries:
    """Decision layer must NOT import orchestrator."""
    
    def test_003_decision_integration_no_orchestrator(self):
        """DecisionIntegration must NOT import Orchestrator or context (AST verified)."""
        
        import app.core.integration.decision_integration as integration_module
        
        source = inspect.getsource(integration_module)
        tree = ast.parse(source)
        
        forbidden_modules = [
            "app.core.orchestrator",
            "app.core.context"
        ]
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module_name = node.module or ""
                for forbidden in forbidden_modules:
                    assert not module_name.startswith(forbidden), \
                        f"❌ DecisionIntegration must NOT import: {module_name}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    for forbidden in forbidden_modules:
                        assert not alias.name.startswith(forbidden), \
                            f"❌ DecisionIntegration must NOT import: {alias.name}"
        
        print("✅ TEST 003: DecisionIntegration boundaries intact (AST verified)")
    
    def test_004_ranking_engine_no_orchestrator(self):
        """RankingEngine must NOT import Orchestrator or context (AST verified)."""
        
        import app.core.decision.ranking_engine as ranking_module
        
        source = inspect.getsource(ranking_module)
        tree = ast.parse(source)
        
        forbidden_modules = [
            "app.core.orchestrator",
            "app.core.context"
        ]
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module_name = node.module or ""
                for forbidden in forbidden_modules:
                    assert not module_name.startswith(forbidden), \
                        f"❌ RankingEngine must NOT import: {module_name}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    for forbidden in forbidden_modules:
                        assert not alias.name.startswith(forbidden), \
                            f"❌ RankingEngine must NOT import: {alias.name}"
        
        print("✅ TEST 004: RankingEngine boundaries intact (AST verified)")
    
    def test_005_scoring_policy_no_context(self):
        """ScoringPolicy must NOT access context (AST verified)."""
        
        import app.core.decision.scoring_policy as policy_module
        
        source = inspect.getsource(policy_module)
        tree = ast.parse(source)
        
        forbidden_modules = [
            "app.core.context"
        ]
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module_name = node.module or ""
                for forbidden in forbidden_modules:
                    assert not module_name.startswith(forbidden), \
                        f"❌ ScoringPolicy must NOT import: {module_name}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    for forbidden in forbidden_modules:
                        assert not alias.name.startswith(forbidden), \
                            f"❌ ScoringPolicy must NOT import: {alias.name}"
        
        print("✅ TEST 005: ScoringPolicy boundaries intact (AST verified)")


class TestExecutionLayerBoundaries:
    """Execution layer must NOT import decision layer."""
    
    def test_006_execution_router_no_decision_import(self):
        """Execution router must NOT import decision or integration layer (AST verified)."""
        
        import app.core.execution.execution_router as router_module
        
        source = inspect.getsource(router_module)
        tree = ast.parse(source)
        
        forbidden_modules = [
            "app.core.decision",
            "app.core.integration"
        ]
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module_name = node.module or ""
                for forbidden in forbidden_modules:
                    assert not module_name.startswith(forbidden), \
                        f"❌ Execution router must NOT import: {module_name}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    for forbidden in forbidden_modules:
                        assert not alias.name.startswith(forbidden), \
                            f"❌ Execution router must NOT import: {alias.name}"
        
        print("✅ TEST 006: Execution router boundaries intact (AST verified)")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])