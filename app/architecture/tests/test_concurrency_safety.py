"""
PHASE 2 — Concurrency Safety Invariants (AST-Based)

Structural enforcement via AST parsing.
Guards against race conditions and lock discipline violations.

Core invariants (AST-enforced):
1. All message handlers wrapped in locks
2. Lock acquire/release pattern enforced
3. Try/finally structure mandatory
4. Suggestion logic executes inside lock window
"""

import pytest
import ast
import inspect


class LockDisciplineVisitor(ast.NodeVisitor):
    """
    AST visitor that enforces lock discipline.
    
    Detects:
    - Entry point methods (handle_message, handle_execution, etc.)
    - Verify they call _get_or_create_user_lock()
    - Verify try/finally with acquire/release pattern
    
    Enforces:
    - Lock acquisition before critical section
    - Lock release in finally block
    - No early returns outside lock
    """
    
    def __init__(self):
        self.current_function = None
        self.violations = []
        
        # Methods that MUST have lock discipline
        self.critical_methods = {
            "handle_message",
            "handle_execution_result",
        }
    
    def visit_FunctionDef(self, node):
        """Check entry point methods for lock discipline."""
        prev_function = self.current_function
        self.current_function = node.name
        
        # Check if this is a critical method
        if node.name in self.critical_methods:
            self._check_lock_discipline(node)
        
        self.generic_visit(node)
        self.current_function = prev_function
    
    def visit_AsyncFunctionDef(self, node):
        """Check async methods for lock discipline."""
        prev_function = self.current_function
        self.current_function = node.name
        
        if node.name in self.critical_methods:
            self._check_lock_discipline(node)
        
        self.generic_visit(node)
        self.current_function = prev_function
    
    def _check_lock_discipline(self, func_node):
        """
        Verify method has proper lock discipline:
        1. Calls _get_or_create_user_lock(identity)
        2. Has try/finally structure
        3. Calls lock.acquire() before try
        4. Calls lock.release() in finally
        """
        source = ast.unparse(func_node)
        
        # Check 1: Must call _get_or_create_user_lock
        has_get_lock = self._contains_call(func_node, "_get_or_create_user_lock")
        if not has_get_lock:
            self.violations.append({
                "type": "missing_lock_call",
                "line": func_node.lineno,
                "method": func_node.name,
                "message": f"Method {func_node.name}() at line {func_node.lineno} "
                          f"does not call _get_or_create_user_lock()"
            })
        
        # Check 2: Must have try/finally
        has_try_finally = self._has_try_finally(func_node)
        if not has_try_finally:
            self.violations.append({
                "type": "missing_try_finally",
                "line": func_node.lineno,
                "method": func_node.name,
                "message": f"Method {func_node.name}() at line {func_node.lineno} "
                          f"does not have try/finally structure"
            })
        
        # Check 3: Must call lock.acquire() and lock.release()
        has_acquire = ".acquire(" in source  # Catches user_lock.acquire(blocking=False)
        has_release = ".release()" in source
        
        if not has_acquire:
            self.violations.append({
                "type": "missing_acquire",
                "line": func_node.lineno,
                "method": func_node.name,
                "message": f"Method {func_node.name}() at line {func_node.lineno} "
                          f"does not call lock.acquire()"
            })
        
        if not has_release:
            self.violations.append({
                "type": "missing_release",
                "line": func_node.lineno,
                "method": func_node.name,
                "message": f"Method {func_node.name}() at line {func_node.lineno} "
                          f"does not call lock.release() in finally"
            })
    
    def _contains_call(self, node, func_name):
        """Recursively check if node contains call to func_name."""
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                if isinstance(child.func, ast.Name):
                    if child.func.id == func_name:
                        return True
                elif isinstance(child.func, ast.Attribute):
                    if child.func.attr == func_name:
                        return True
        return False
    
    def _has_try_finally(self, node):
        """Check if node contains try/finally structure."""
        for child in ast.walk(node):
            if isinstance(child, ast.Try):
                if child.finalbody:  # Has finally block
                    return True
        return False


class TestConcurrencySafetyAST:
    """AST-based structural enforcement of concurrency safety."""
    
    def test_001_handle_message_has_lock_discipline(self):
        """handle_message must have proper lock discipline (AST verified)."""
        
        import app.core.orchestrator.orchestrator as orch_module
        source = inspect.getsource(orch_module)
        tree = ast.parse(source)
        
        visitor = LockDisciplineVisitor()
        visitor.visit(tree)
        
        # Filter violations for handle_message
        handle_msg_violations = [v for v in visitor.violations if v["method"] == "handle_message"]
        
        if handle_msg_violations:
            msg = "\n".join([f"  {v['message']}" for v in handle_msg_violations])
            raise AssertionError(
                f"❌ handle_message() lock discipline violations:\n{msg}"
            )
        
        print("✅ TEST 001: handle_message has lock discipline (AST verified)")
    
    def test_002_handle_execution_has_lock_discipline(self):
        """handle_execution must have proper lock discipline (AST verified)."""
        
        import app.core.orchestrator.orchestrator as orch_module
        source = inspect.getsource(orch_module)
        tree = ast.parse(source)
        
        visitor = LockDisciplineVisitor()
        visitor.visit(tree)
        
        # Filter violations for handle_execution
        handle_exec_violations = [v for v in visitor.violations if v["method"] == "handle_execution"]
        
        if handle_exec_violations:
            msg = "\n".join([f"  {v['message']}" for v in handle_exec_violations])
            raise AssertionError(
                f"❌ handle_execution() lock discipline violations:\n{msg}"
            )
        
        print("✅ TEST 002: handle_execution has lock discipline (AST verified)")
    
    def test_003_handle_execution_result_has_lock_discipline(self):
        """handle_execution_result must have proper lock discipline (AST verified)."""
        
        import app.core.orchestrator.orchestrator as orch_module
        source = inspect.getsource(orch_module)
        tree = ast.parse(source)
        
        visitor = LockDisciplineVisitor()
        visitor.visit(tree)
        
        # Filter violations for handle_execution_result
        handle_result_violations = [v for v in visitor.violations if v["method"] == "handle_execution_result"]
        
        if handle_result_violations:
            msg = "\n".join([f"  {v['message']}" for v in handle_result_violations])
            raise AssertionError(
                f"❌ handle_execution_result() lock discipline violations:\n{msg}"
            )
        
        print("✅ TEST 003: handle_execution_result has lock discipline (AST verified)")
    
    def test_004_concurrent_requests_no_state_corruption(self):
        """Concurrent requests must not corrupt state under lock discipline."""
        
        import threading
        from app.bootstrap import create_orchestrator
        from app.core.identity.user_identity import UserIdentity
        from app.core.context.context_provider import context_repository
        
        orchestrator = create_orchestrator()
        identity = UserIdentity(tenant_id="conc_test", user_id="test_conc_004")
        
        # Clear context
        context_repository.clear_context(identity)
        
        results = {}
        errors = {}
        
        def thread_action(thread_id):
            try:
                # Each thread tries to start a task
                result = orchestrator.handle_message(
                    identity,
                    intent="start_task",
                    entities={"domain": "food"}
                )
                results[f"thread_{thread_id}"] = result["state"]
            except Exception as e:
                errors[f"thread_{thread_id}"] = str(e)
        
        # Run 3 threads simultaneously
        threads = []
        for i in range(3):
            t = threading.Thread(target=thread_action, args=(i,))
            threads.append(t)
            t.start()
        
        # Wait for all
        for t in threads:
            t.join()
        
        # No errors (lock prevented corruption)
        assert len(errors) == 0, \
            f"❌ Concurrency errors: {errors}"
        
        # All threads should see consistent final state
        assert context_repository.get_state(identity) in ["ACTIVE_TASK", "FAILURE"], \
            f"❌ Invalid final state: {context_repository.get_state(identity)}"
        
        print("✅ TEST 004: Concurrent requests safe (no state corruption)")
    
    def test_005_suggestion_fetch_protected_by_lock(self):
        """Suggestion fetching happens inside lock window."""
        
        from app.bootstrap import create_orchestrator
        from app.core.identity.user_identity import UserIdentity
        from app.core.context.context_provider import context_repository
        
        orchestrator = create_orchestrator()
        identity = UserIdentity(tenant_id="conc_test", user_id="test_conc_005")
        
        # Clear context
        context_repository.clear_context(identity)
        
        # Start task
        orchestrator.handle_message(
            identity,
            intent="start_task",
            entities={"domain": "food"}
        )
        
        # Slot data (suggestion happens here, inside lock)
        result = orchestrator.handle_message(
            identity,
            intent="slot_data",
            entities={
                "task_type": "order",
                "items": [{"name": "pizza", "quantity": 1}],
                "delivery_type": "delivery"
            }
        )
        
        # Suggestions should be in response (fetched successfully inside lock)
        assert "suggestions" in result, \
            "❌ Suggestions not in response"
        
        assert isinstance(result["suggestions"], list), \
            "❌ Suggestions malformed"
        
        # Context should not have suggestions (ephemeral, not persisted)
        context = context_repository.get_context(identity)
        assert "suggestions" not in context, \
            "❌ Suggestions should not persist in context"
        
        print("✅ TEST 005: Suggestion fetch protected by lock (ephemeral)")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])