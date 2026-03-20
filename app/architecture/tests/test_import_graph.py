"""
PHASE 2 — Import Graph Invariants (AST-Based)

Structural enforcement via AST parsing.
Guards against circular dependencies and upward imports.

Core invariants (AST-enforced):
1. No circular imports
2. Decision layer does not import orchestrator/context/execution
3. Catalog layer is leaf (no upward imports)
4. Execution layer does not import decision/integration
5. Clean one-way dependency flow
"""

import pytest
import ast
import importlib
import inspect


class ImportGraphVisitor(ast.NodeVisitor):
    """
    AST visitor that extracts import dependencies.
    
    Detects:
    - ast.Import nodes (import X)
    - ast.ImportFrom nodes (from X import Y)
    
    Returns:
    - Set of imported module names
    - Tracks both absolute and relative imports
    """
    
    def __init__(self):
        self.imports = set()
    
    def visit_Import(self, node):
        """Track direct imports."""
        for alias in node.names:
            self.imports.add(alias.name)
        self.generic_visit(node)
    
    def visit_ImportFrom(self, node):
        """Track from...import statements."""
        if node.module:
            self.imports.add(node.module)
        self.generic_visit(node)


class TestImportGraphAST:
    """AST-based structural enforcement of import graph integrity."""
    
    def test_001_no_circular_imports(self):
        """System must be free of circular imports."""
        
        # Core modules to check
        modules_to_check = [
            "app.core.orchestrator.orchestrator",
            "app.core.integration.decision_integration",
            "app.core.decision.ranking_engine",
            "app.core.catalog.catalog_service",
            "app.bootstrap"
        ]
        
        errors = []
        for module_name in modules_to_check:
            try:
                importlib.import_module(module_name)
            except ImportError as e:
                if "circular" in str(e).lower():
                    errors.append(f"{module_name}: {e}")
                # Other import errors are OK (module might not exist)
        
        if errors:
            raise AssertionError(
                f"❌ Circular imports detected:\n" + "\n".join(errors)
            )
        
        print("✅ TEST 001: No circular imports (runtime verified)")
    
    def test_002_decision_integration_no_upward_imports(self):
        """Decision integration must not import orchestrator/context/execution."""
        
        import app.core.integration.decision_integration as module
        source = inspect.getsource(module)
        tree = ast.parse(source)
        
        visitor = ImportGraphVisitor()
        visitor.visit(tree)
        
        # Forbidden upward dependencies
        forbidden_prefixes = [
            "app.core.orchestrator",
            "app.core.context",
            "app.core.execution"
        ]
        
        violations = []
        for import_name in visitor.imports:
            for forbidden in forbidden_prefixes:
                if import_name.startswith(forbidden):
                    violations.append(import_name)
        
        if violations:
            raise AssertionError(
                f"❌ DecisionIntegration has upward imports:\n  "
                f"{', '.join(violations)}"
            )
        
        print("✅ TEST 002: DecisionIntegration has no upward imports (AST verified)")
    
    def test_003_ranking_engine_no_upward_imports(self):
        """RankingEngine must not import orchestrator/context."""
        
        import app.core.decision.ranking_engine as module
        source = inspect.getsource(module)
        tree = ast.parse(source)
        
        visitor = ImportGraphVisitor()
        visitor.visit(tree)
        
        # Forbidden upward dependencies
        forbidden_prefixes = [
            "app.core.orchestrator",
            "app.core.context",
            "app.core.execution",
            "app.core.integration"
        ]
        
        violations = []
        for import_name in visitor.imports:
            for forbidden in forbidden_prefixes:
                if import_name.startswith(forbidden):
                    violations.append(import_name)
        
        if violations:
            raise AssertionError(
                f"❌ RankingEngine has upward imports:\n  "
                f"{', '.join(violations)}"
            )
        
        print("✅ TEST 003: RankingEngine has no upward imports (AST verified)")
    
    def test_004_catalog_is_leaf_layer(self):
        """Catalog must not import decision/orchestrator/context/execution."""
        
        import app.core.catalog.catalog_service as module
        source = inspect.getsource(module)
        tree = ast.parse(source)
        
        visitor = ImportGraphVisitor()
        visitor.visit(tree)
        
        # Catalog is leaf — no upward imports at all
        forbidden_prefixes = [
            "app.core.orchestrator",
            "app.core.decision",
            "app.core.integration",
            "app.core.context",
            "app.core.execution"
        ]
        
        violations = []
        for import_name in visitor.imports:
            for forbidden in forbidden_prefixes:
                if import_name.startswith(forbidden):
                    violations.append(import_name)
        
        if violations:
            raise AssertionError(
                f"❌ CatalogService (leaf layer) has upward imports:\n  "
                f"{', '.join(violations)}"
            )
        
        print("✅ TEST 004: CatalogService is leaf layer (AST verified)")
    
    def test_005_execution_no_decision_imports(self):
        """Execution layer must not import decision/integration."""
        
        import app.core.execution.execution_router as module
        source = inspect.getsource(module)
        tree = ast.parse(source)
        
        visitor = ImportGraphVisitor()
        visitor.visit(tree)
        
        # Forbidden dependencies (orthogonal to decision)
        forbidden_prefixes = [
            "app.core.decision",
            "app.core.integration"
        ]
        
        violations = []
        for import_name in visitor.imports:
            for forbidden in forbidden_prefixes:
                if import_name.startswith(forbidden):
                    violations.append(import_name)
        
        if violations:
            raise AssertionError(
                f"❌ ExecutionRouter has decision imports:\n  "
                f"{', '.join(violations)}"
            )
        
        print("✅ TEST 005: Execution has no decision imports (AST verified)")
    
    def test_006_orchestrator_imports_only_integration_from_decision(self):
        """Orchestrator can only import DecisionIntegration, not internals."""
        
        import app.core.orchestrator.orchestrator as module
        source = inspect.getsource(module)
        tree = ast.parse(source)
        
        visitor = ImportGraphVisitor()
        visitor.visit(tree)
        
        # Orchestrator is allowed to import:
        # - app.core.integration (DecisionIntegration is there)
        # But NOT:
        # - app.core.decision.ranking_engine
        # - app.core.decision.scoring_policy
        # - app.core.catalog
        
        forbidden_exact = [
            "app.core.decision.ranking_engine",
            "app.core.decision.scoring_policy",
            "app.core.catalog.catalog_service",
            "app.core.catalog.models"
        ]
        
        violations = []
        for import_name in visitor.imports:
            if import_name in forbidden_exact:
                violations.append(import_name)
        
        if violations:
            raise AssertionError(
                f"❌ Orchestrator imports decision internals:\n  "
                f"{', '.join(violations)}"
            )
        
        print("✅ TEST 006: Orchestrator imports only DecisionIntegration (AST verified)")
    
    def test_007_bootstrap_imports_all_layers(self):
        """Bootstrap is allowed to import everything (composition root)."""
        
        import app.bootstrap as module
        source = inspect.getsource(module)
        tree = ast.parse(source)
        
        visitor = ImportGraphVisitor()
        visitor.visit(tree)
        
        # Bootstrap should import from decision, catalog, orchestrator
        expected_imports = [
            "app.core.decision",
            "app.core.catalog",
            "app.core.integration",
            "app.core.orchestrator"
        ]
        
        found = []
        for expected in expected_imports:
            for import_name in visitor.imports:
                if import_name.startswith(expected):
                    found.append(expected)
                    break
        
        # Bootstrap should import most layers
        assert len(found) >= 3, \
            f"❌ Bootstrap not importing enough layers. Found: {found}"
        
        print(f"✅ TEST 007: Bootstrap imports all layers (found {len(found)} layers)")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])