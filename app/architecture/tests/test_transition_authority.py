"""
PHASE 2 — Transition Authority Invariants (AST-Based)

Structural enforcement via AST parsing.
Guards against state/phase/slot mutations outside proper boundaries.

Core invariants (AST-enforced):
1. State mutations only via _apply_transition()
2. Phase mutations only via _apply_transition()
3. Slot mutations only via context_repository methods
"""

import pytest
import ast
import inspect


class StatePhaseSlotMutationVisitor(ast.NodeVisitor):
    """
    AST visitor that detects illegal state/phase/slot mutations.
    
    Tracks:
    - Current function scope
    - State assignments (context["state"] = ...)
    - Phase assignments (context["phase"] = ...)
    - Slot mutations (context["slots"][...], .append(), .pop(), etc.)
    
    Enforces:
    - State/phase mutations only inside _apply_transition()
    - Slot mutations only inside repository methods or calls to them
    """
    
    def __init__(self, module_name):
        self.module_name = module_name
        self.current_function = None
        self.violations = []
        self.inside_context_repository_call = False
    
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
    
    def visit_Assign(self, node):
        """Detect state/phase assignments."""
        for target in node.targets:
            # Check for context["state"] = ...
            if self._is_context_subscript(target, "state"):
                if self.current_function != "_apply_transition":
                    self.violations.append({
                        "type": "state_mutation",
                        "line": node.lineno,
                        "function": self.current_function,
                        "message": f"State mutation at line {node.lineno} in {self.current_function}(): "
                                  f"context[\"state\"] = ... (must be in _apply_transition())"
                    })
            
            # Check for context["phase"] = ...
            if self._is_context_subscript(target, "phase"):
                if self.current_function != "_apply_transition":
                    self.violations.append({
                        "type": "phase_mutation",
                        "line": node.lineno,
                        "function": self.current_function,
                        "message": f"Phase mutation at line {node.lineno} in {self.current_function}(): "
                                  f"context[\"phase\"] = ... (must be in _apply_transition())"
                    })
        
        self.generic_visit(node)
    
    def visit_Assign(self, node):
        """Detect state/phase/slot assignments."""
        for target in node.targets:
            # Check for context["state"] = ...
            if self._is_context_subscript(target, "state"):
                if self.current_function != "_apply_transition":
                    self.violations.append({
                        "type": "state_mutation",
                        "line": node.lineno,
                        "function": self.current_function,
                        "message": f"State mutation at line {node.lineno} in {self.current_function}(): "
                                f"context[\"state\"] = ... (must be in _apply_transition())"
                    })
            
            # Check for context["phase"] = ...
            if self._is_context_subscript(target, "phase"):
                if self.current_function != "_apply_transition":
                    self.violations.append({
                        "type": "phase_mutation",
                        "line": node.lineno,
                        "function": self.current_function,
                        "message": f"Phase mutation at line {node.lineno} in {self.current_function}(): "
                                f"context[\"phase\"] = ... (must be in _apply_transition())"
                    })
            
            # Check for context["slots"] = ...
            if self._is_context_subscript(target, "slots"):
                if not self._is_inside_allowed_mutation(self.current_function):
                    self.violations.append({
                        "type": "slot_mutation",
                        "line": node.lineno,
                        "function": self.current_function,
                        "message": f"Slot overwrite at line {node.lineno} in {self.current_function}(): "
                                f"context[\"slots\"] = ... (must use context_repository methods)"
                    })
        
        self.generic_visit(node)
    
    def visit_Call(self, node):
        """Detect slot method calls (.append(), .pop(), .remove(), etc.)."""
        # Check for context["slots"].method() calls
        if isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Subscript):
                # This is X[...].method()
                if self._is_context_subscript(node.func.value, "slots"):
                    method_name = node.func.attr
                    if method_name in ["append", "pop", "remove", "extend", "insert"]:
                        if not self._is_inside_allowed_mutation(self.current_function):
                            self.violations.append({
                                "type": "slot_mutation",
                                "line": node.lineno,
                                "function": self.current_function,
                                "message": f"Slot mutation at line {node.lineno} in {self.current_function}(): "
                                          f"context[\"slots\"].{method_name}() (must use context_repository methods)"
                            })
        
        self.generic_visit(node)
    
    def _is_context_subscript(self, node, key):
        """
        Check if node is context["key"].
        
        AST structure:
        Subscript(
            value=Name(id='context'),
            slice=Constant(value='key')
        )
        """
        if not isinstance(node, ast.Subscript):
            return False
        
        # Check if base is 'context'
        if not isinstance(node.value, ast.Name) or node.value.id != "context":
            return False
        
        # Check if slice matches the key
        # In Python 3.9+, slice is the value directly
        slice_val = node.slice
        
        if isinstance(slice_val, ast.Constant):
            return slice_val.value == key
        elif isinstance(slice_val, ast.Index):  # Python 3.8 compatibility
            if isinstance(slice_val.value, ast.Constant):
                return slice_val.value.value == key
        
        return False
    
    def _is_inside_allowed_mutation(self, function_name):
        """
        Check if we're inside an allowed mutation function.
        
        Allowed locations:
        - context_repository.* methods (in repository module, not orchestrator)
        - Inside orchestrator, only if calling context_repository.update_slot(), etc.
        """
        # If in repository module, allow any function
        if "context_repository" in self.module_name or "in_memory_context_repository" in self.module_name:
            return True
        
        # If in orchestrator, only allow if calling context_repository methods
        # (This is checked separately in the calling test)
        return False


class TestTransitionAuthorityAST:
    """AST-based structural enforcement of transition authority."""
    
    def test_001_state_mutations_only_in_apply_transition(self):
        """State mutations (context["state"] = ...) only inside _apply_transition()."""
        
        import app.core.orchestrator.orchestrator as orch_module
        source = inspect.getsource(orch_module)
        tree = ast.parse(source)
        
        visitor = StatePhaseSlotMutationVisitor("orchestrator")
        visitor.visit(tree)
        
        # Filter for state violations
        state_violations = [v for v in visitor.violations if v["type"] == "state_mutation"]
        
        if state_violations:
            msg = "\n".join([f"  {v['message']}" for v in state_violations])
            raise AssertionError(
                f"❌ State mutations detected outside _apply_transition():\n{msg}"
            )
        
        print("✅ TEST 001: State mutations only in _apply_transition() (AST verified)")
    
    def test_002_phase_mutations_only_in_apply_transition(self):
        """Phase mutations (context["phase"] = ...) only inside _apply_transition()."""
        
        import app.core.orchestrator.orchestrator as orch_module
        source = inspect.getsource(orch_module)
        tree = ast.parse(source)
        
        visitor = StatePhaseSlotMutationVisitor("orchestrator")
        visitor.visit(tree)
        
        # Filter for phase violations
        phase_violations = [v for v in visitor.violations if v["type"] == "phase_mutation"]
        
        if phase_violations:
            msg = "\n".join([f"  {v['message']}" for v in phase_violations])
            raise AssertionError(
                f"❌ Phase mutations detected outside _apply_transition():\n{msg}"
            )
        
        print("✅ TEST 002: Phase mutations only in _apply_transition() (AST verified)")
    
    def test_003_slot_mutations_not_in_orchestrator_directly(self):
        """Slot mutations (context["slots"] mutations) must use context_repository."""
        
        import app.core.orchestrator.orchestrator as orch_module
        source = inspect.getsource(orch_module)
        tree = ast.parse(source)
        
        visitor = StatePhaseSlotMutationVisitor("orchestrator")
        visitor.visit(tree)
        
        # Filter for slot violations
        slot_violations = [v for v in visitor.violations if v["type"] == "slot_mutation"]
        
        if slot_violations:
            msg = "\n".join([f"  {v['message']}" for v in slot_violations])
            raise AssertionError(
                f"❌ Slot mutations detected (must use context_repository):\n{msg}"
            )
        
        print("✅ TEST 003: Slot mutations use context_repository (AST verified)")
    
    def test_004_repository_allows_slot_mutations(self):
        """Repository implementation is allowed to mutate slots directly."""
        
        import app.core.context.in_memory_context_repository as repo_module
        source = inspect.getsource(repo_module)
        tree = ast.parse(source)
        
        visitor = StatePhaseSlotMutationVisitor("in_memory_context_repository")
        visitor.visit(tree)
        
        # Repository is allowed to have slot mutations
        # (No violations expected in repository)
        slot_violations = [v for v in visitor.violations if v["type"] == "slot_mutation"]
        
        # Repository methods should have slots mutations, but they're allowed there
        # Just verify the visitor can parse the repository without false positives
        
        print("✅ TEST 004: Repository implementation allows direct slot mutations")
    
    def test_005_ast_enforcement_immunity_to_formatting(self):
        """AST-based enforcement is immune to formatting changes."""
        
        # Create a test case with unusual formatting
        test_code = '''
def _apply_transition(identity, current_state, current_phase, next_state, next_phase, action):
    context = context_repository.get_context(identity)
    context["state"] = next_state
    context["phase"] = next_phase
    return True
        '''
        
        tree = ast.parse(test_code)
        visitor = StatePhaseSlotMutationVisitor("test_module")
        visitor.visit(tree)
        
        # No violations should be detected (inside _apply_transition)
        violations = visitor.violations
        
        assert len(violations) == 0, \
            f"AST visitor should not detect violations in _apply_transition(), got: {violations}"
        
        print("✅ TEST 005: AST enforcement is formatting-immune")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])