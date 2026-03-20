"""
Phase 18C — Plugin Guardrail Tests.
Invariant: Engine validates plugin output before applying.
Forbidden fields, type violations, tenant override attempts all rejected.
"""

import pytest
from app.plugins.base import PluginResult
from app.plugins.guardrails import (
    validate_plugin_result,
    GuardrailResult,
    FORBIDDEN_METADATA_FIELDS,
)


TENANT_ID = "tenant_guardrail_test"


def test_18c_1_valid_plugin_result_passes():
    """Clean PluginResult with no forbidden fields must pass."""
    result = PluginResult(
        success=True,
        metadata={"plugin_name": "test", "score": 0.95}
    )
    guardrail = validate_plugin_result(result, tenant_id=TENANT_ID)
    assert guardrail.passed is True
    assert guardrail.violation == ""


def test_18c_2_wrong_return_type_rejected():
    """Non-PluginResult return must be rejected."""
    guardrail = validate_plugin_result({"success": True}, tenant_id=TENANT_ID)
    assert guardrail.passed is False
    assert "PluginResult" in guardrail.violation


def test_18c_3_tenant_id_in_metadata_rejected():
    """Plugin injecting tenant_id into metadata must be rejected."""
    result = PluginResult(
        success=True,
        metadata={"tenant_id": "evil_tenant"}
    )
    guardrail = validate_plugin_result(result, tenant_id=TENANT_ID)
    assert guardrail.passed is False
    assert "tenant_id" in guardrail.violation


def test_18c_4_user_id_in_metadata_rejected():
    """Plugin injecting user_id into metadata must be rejected."""
    result = PluginResult(
        success=True,
        metadata={"user_id": "injected_user"}
    )
    guardrail = validate_plugin_result(result, tenant_id=TENANT_ID)
    assert guardrail.passed is False
    assert "user_id" in guardrail.violation


def test_18c_5_state_in_metadata_rejected():
    """Plugin injecting state into metadata must be rejected."""
    result = PluginResult(
        success=True,
        metadata={"state": "IDLE"}
    )
    guardrail = validate_plugin_result(result, tenant_id=TENANT_ID)
    assert guardrail.passed is False
    assert "state" in guardrail.violation


def test_18c_6_execution_id_in_metadata_rejected():
    """Plugin injecting execution_id into metadata must be rejected."""
    result = PluginResult(
        success=True,
        metadata={"execution_id": "some-exec-id"}
    )
    guardrail = validate_plugin_result(result, tenant_id=TENANT_ID)
    assert guardrail.passed is False
    assert "execution_id" in guardrail.violation


def test_18c_7_all_forbidden_fields_covered():
    """Every forbidden field must be tested individually."""
    for field in FORBIDDEN_METADATA_FIELDS:
        result = PluginResult(
            success=True,
            metadata={field: "injected_value"}
        )
        guardrail = validate_plugin_result(result, tenant_id=TENANT_ID)
        assert guardrail.passed is False, \
            f"Forbidden field '{field}' was not rejected by guardrail"


def test_18c_8_failed_plugin_result_with_clean_metadata_passes():
    """PluginResult with success=False but clean metadata must pass guardrail."""
    result = PluginResult(
        success=False,
        error="plugin_rejected",
        metadata={}
    )
    guardrail = validate_plugin_result(result, tenant_id=TENANT_ID)
    assert guardrail.passed is True


def test_18c_9_guardrail_result_is_immutable():
    """GuardrailResult must be immutable — frozen dataclass."""
    result = GuardrailResult(passed=True)
    with pytest.raises((AttributeError, TypeError)):
        result.passed = False


def test_18c_10_none_metadata_does_not_crash_guardrail():
    """PluginResult with empty metadata must not crash guardrail."""
    result = PluginResult(success=True, metadata={})
    guardrail = validate_plugin_result(result, tenant_id=TENANT_ID)
    assert guardrail.passed is True

def test_18c_11_none_metadata_rejected():
    """PluginResult with metadata=None must be rejected — no silent coercion."""
    result = PluginResult(success=True, metadata=None)
    guardrail = validate_plugin_result(result, tenant_id=TENANT_ID)
    assert guardrail.passed is False
    assert "dict" in guardrail.violation