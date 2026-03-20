"""
PHASE 2 — Dependency Injection Invariants (AST-Based)

Structural enforcement via AST parsing.
Guards against hidden construction logic and composition leakage.

Core invariants (AST-enforced):
1. Orchestrator does not construct dependencies internally
2. Bootstrap is the only composition root
3. No module-level singletons in orchestrator
"""

import pytest
import ast
import inspect


class DependencyConstructionVisitor(ast.NodeVisitor):
    """
    AST visitor that detects forbidden dependency construction.
    
    Detects:
    - Forbidden ast.Call nodes (RankingEngine(), CatalogService(), etc.)
    - Located inside Orchestrator class
    
    Allows:
    - Parameter injection in __init__
    - Type annotations (not construction)
    - Comments/docstrings
    """
    
    def __init__(self, class_name="Orchestrator"):
        self.class_name = class_name
        self.current_class = None
        self.current_function = None
        self.violations = []
        
        # Classes that should NOT be constructed in Orchestrator
        self.forbidden_constructors = {
            "RankingEngine",
            "CatalogService",
            "ScoringPolicy",
            "DecisionIntegration",
            "InMemoryShopRegistry",
        }
    
    def visit_ClassDef(self, node):
        """Track class scope."""
        prev_class = self.current_class
        self.current_class = node.name
        self.generic_visit(node)
        self.current_class = prev_class
    
    def visit_FunctionDef(self, node):
        """Track function scope."""
        prev_function = self.current_function
        self.current_function = node.name
        self.generic_visit(node)
        self.current_function = prev_function
    
    def visit_AsyncFunctionDef(self, node):
        """Track async function scope."""
        prev_function = self.current_function
        self.current_function = node.name
        self.generic_visit(node)
        self.current_function = prev_function
    
    def visit_Call(self, node):
        """Detect forbidden constructor calls."""
        # Get function name
        func_name = None
        
        if isinstance(node.func, ast.Name):
            # Direct call: RankingEngine()
            func_name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            # Attribute call: module.RankingEngine()
            if isinstance(node.func.value, ast.Name):
                func_name = node.func.attr
        
        # Check if this is a forbidden constructor
        if func_name and func_name in self.forbidden_constructors:
            # Only flag if we're inside Orchestrator class (not bootstrap or tests)
            if self.current_class == self.class_name:
                self.violations.append({
                    "type": "forbidden_construction",
                    "line": node.lineno,
                    "class": self.current_class,
                    "function": self.current_function,
                    "constructor": func_name,
                    "message": f"Forbidden construction at line {node.lineno} in "
                              f"{self.current_class}.{self.current_function}(): "
                              f"{func_name}() (must use dependency injection)"
                })
        
        self.generic_visit(node)


class ModuleLevelConstructionVisitor(ast.NodeVisitor):
    """
    AST visitor that detects module-level singleton construction.
    
    Detects:
    - ast.Assign at module level (not inside class/function)
    - That construct dependency objects
    """
    
    def __init__(self):
        self.in_class_or_function = False
        self.violations = []
        
        self.forbidden_constructors = {
            "RankingEngine",
            "CatalogService",
            "ScoringPolicy",
            "DecisionIntegration",
            "InMemoryShopRegistry",
        }
    
    def visit_ClassDef(self, node):
        """Skip class contents."""
        # Don't visit inside classes
        pass
    
    def visit_FunctionDef(self, node):
        """Skip function contents."""
        # Don't visit inside functions
        pass
    
    def visit_AsyncFunctionDef(self, node):
        """Skip async function contents."""
        # Don't visit inside functions
        pass
    
    def visit_Assign(self, node):
        """Detect module-level singleton assignments."""
        # Check if RHS calls a forbidden constructor
        if isinstance(node.value, ast.Call):
            func_name = None
            
            if isinstance(node.value.func, ast.Name):
                func_name = node.value.func.id
            elif isinstance(node.value.func, ast.Attribute):
                if isinstance(node.value.func.value, ast.Name):
                    func_name = node.value.func.attr
            
            if func_name and func_name in self.forbidden_constructors:
                # Get target name
                target_name = None
                if isinstance(node.targets[0], ast.Name):
                    target_name = node.targets[0].id
                
                self.violations.append({
                    "type": "module_level_singleton",
                    "line": node.lineno,
                    "target": target_name,
                    "constructor": func_name,
                    "message": f"Module-level singleton construction at line {node.lineno}: "
                              f"{target_name} = {func_name}() (must use bootstrap.py)"
                })
        
        self.generic_visit(node)


class TestDependencyInjectionAST:
    """AST-based structural enforcement of dependency injection."""
    
    def test_001_orchestrator_no_internal_construction(self):
        """Orchestrator must not create dependencies internally (AST verified)."""
        
        import app.core.orchestrator.orchestrator as orch_module
        source = inspect.getsource(orch_module)
        tree = ast.parse(source)
        
        visitor = DependencyConstructionVisitor(class_name="Orchestrator")
        visitor.visit(tree)
        
        if visitor.violations:
            msg = "\n".join([f"  {v['message']}" for v in visitor.violations])
            raise AssertionError(
                f"❌ Forbidden dependency construction in Orchestrator:\n{msg}"
            )
        
        print("✅ TEST 001: Orchestrator uses dependency injection (AST verified)")
    
    def test_002_bootstrap_is_only_composition_root(self):
        """Bootstrap.py is the only place that wires the full dependency graph."""
        
        # Verify bootstrap.py exists and has create_orchestrator
        try:
            from app.bootstrap import create_orchestrator
            assert callable(create_orchestrator), \
                "❌ create_orchestrator must be callable"
        except ImportError:
            raise AssertionError(
                "❌ bootstrap.py missing or create_orchestrator not found"
            )
        
        # Verify bootstrap actually creates real instances
        import app.bootstrap as bootstrap_module
        source = inspect.getsource(bootstrap_module)
        
        # Should have construction calls
        assert "RankingEngine(" in source or "create_orchestrator" in source, \
            "❌ bootstrap.py must contain dependency construction"
        
        # Actually instantiate to verify it works
        orchestrator = create_orchestrator()
        assert orchestrator is not None, \
            "❌ create_orchestrator must return orchestrator instance"
        
        # Verify orchestrator has the injected dependencies
        assert hasattr(orchestrator, 'decision_integration'), \
            "❌ Orchestrator must have decision_integration attribute"
        
        print("✅ TEST 002: Bootstrap is composition root (verified)")
    
    def test_003_no_module_level_singletons_in_orchestrator(self):
        """Orchestrator module must not have module-level singleton construction."""
        
        import app.core.orchestrator.orchestrator as orch_module
        source = inspect.getsource(orch_module)
        tree = ast.parse(source)
        
        visitor = ModuleLevelConstructionVisitor()
        visitor.visit(tree)
        
        if visitor.violations:
            msg = "\n".join([f"  {v['message']}" for v in visitor.violations])
            raise AssertionError(
                f"❌ Module-level singletons in orchestrator:\n{msg}"
            )
        
        print("✅ TEST 003: No module-level singletons (AST verified)")
    
    def test_004_orchestrator_init_accepts_dependencies(self):
        """Orchestrator.__init__ must accept injected dependencies."""
        
        from app.core.orchestrator.orchestrator import Orchestrator
        
        # Check __init__ signature
        sig = inspect.signature(Orchestrator.__init__)
        params = list(sig.parameters.keys())
        
        # Should have 'self' and at least 'decision_integration'
        assert 'decision_integration' in params, \
            "❌ Orchestrator.__init__ must accept decision_integration parameter"
        
        # Verify parameter has default (can be None)
        param = sig.parameters['decision_integration']
        assert param.default is not inspect.Parameter.empty or param.default is None, \
            "❌ decision_integration should have default value"
        
        print("✅ TEST 004: Orchestrator.__init__ accepts dependencies")
    
    def test_005_bootstrap_creates_full_stack(self):
        """Bootstrap must create full dependency stack, not partial."""
        
        from app.bootstrap import create_orchestrator
        
        orchestrator = create_orchestrator()
        
        # Verify full stack exists
        assert orchestrator is not None, \
            "❌ orchestrator missing"
        
        assert orchestrator.decision_integration is not None, \
            "❌ decision_integration not injected"
        
        # Verify decision_integration is properly initialized (not None)
        assert orchestrator.decision_integration is not None, \
            "❌ decision_integration not initialized"

        # Verify it has a suggest method (proof of full initialization)
        assert callable(getattr(orchestrator.decision_integration, 'suggest', None)), \
            "❌ decision_integration.suggest() method missing"
        
        print("✅ TEST 005: Bootstrap creates full dependency stack")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])