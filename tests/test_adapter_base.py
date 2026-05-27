"""
Tests for AdapterBase abstract class.
"""

import pytest
from src.adapters.base import AdapterBase, CDSSResult, RuleMetadata


def test_cdss_result_defaults():
    """Test CDSSResult default values."""
    result = CDSSResult()
    assert result.warning_level == "ok"
    assert result.message == ""
    assert result.rule_id is None
    assert result.contraindication_type is None
    assert result.triggered_rules == []
    assert result.metadata == {}


def test_cdss_result_is_pass():
    """Test CDSSResult is_pass method."""
    result = CDSSResult(warning_level="ok")
    assert result.is_pass() is True
    assert result.is_warning() is False
    assert result.is_contraindication() is False
    assert result.is_error() is False


def test_cdss_result_is_warning():
    """Test CDSSResult warning detection."""
    result = CDSSResult(warning_level="warning", message="Dose exceeds limit")
    assert result.is_warning() is True
    assert result.is_pass() is False


def test_cdss_result_is_contraindication():
    """Test CDSSResult contraindication detection."""
    result = CDSSResult(warning_level="contraindication", message="Drug contraindicated in pregnancy")
    assert result.is_contraindication() is True
    assert result.is_pass() is False


def test_cdss_result_is_error():
    """Test CDSSResult error detection."""
    result = CDSSResult(warning_level="error", message="Rule engine unavailable")
    assert result.is_error() is True
    assert result.is_pass() is False


def test_cdss_result_to_dict():
    """Test CDSSResult serialization to dict."""
    result = CDSSResult(
        warning_level="warning",
        message="Test message",
        rule_id="RULE_001",
        contraindication_type="dose_exceeded",
        triggered_rules=["RULE_001", "RULE_002"],
        metadata={"patient_id": "P123"}
    )
    d = result.to_dict()
    assert d["warning_level"] == "warning"
    assert d["message"] == "Test message"
    assert d["rule_id"] == "RULE_001"
    assert d["contraindication_type"] == "dose_exceeded"
    assert d["triggered_rules"] == ["RULE_001", "RULE_002"]
    assert d["metadata"] == {"patient_id": "P123"}


def test_cdss_result_from_dict():
    """Test CDSSResult deserialization from dict."""
    data = {
        "warning_level": "ok",
        "message": "All good",
        "rule_id": None,
        "contraindication_type": None,
        "triggered_rules": [],
        "metadata": {},
    }
    result = CDSSResult.from_dict(data)
    assert result.warning_level == "ok"
    assert result.message == "All good"


def test_rule_metadata():
    """Test RuleMetadata dataclass."""
    meta = RuleMetadata(
        adapter_name="test_adapter",
        adapter_version="2.0.0",
        rules_count=150,
        description="Test adapter for unit testing",
        capabilities=["drug_safety", "dose_check"]
    )
    assert meta.adapter_name == "test_adapter"
    assert meta.adapter_version == "2.0.0"
    assert meta.rules_count == 150
    assert meta.capabilities == ["drug_safety", "dose_check"]


def test_adapter_base_cannot_instantiate():
    """
    Test that AdapterBase cannot be directly instantiated.
    Abstract base classes should raise TypeError when instantiated directly.
    """
    with pytest.raises(TypeError):
        adapter = AdapterBase()


class ConcreteAdapter(AdapterBase):
    """Concrete implementation of AdapterBase for testing."""

    def execute(self, test_case):
        return CDSSResult(warning_level="ok")

    def parse_output(self, raw_output):
        return CDSSResult(warning_level="ok")

    def get_rule_info(self):
        return RuleMetadata(adapter_name="concrete", capabilities=[])


def test_adapter_base_can_be_subclassed():
    """Test that AdapterBase can be subclassed and instantiated."""
    adapter = ConcreteAdapter()
    assert adapter is not None
    result = adapter.execute(None)
    assert result.is_pass() is True
    meta = adapter.get_rule_info()
    assert meta.adapter_name == "concrete"


def test_concrete_adapter_health_check():
    """Test that concrete adapter health check returns True by default."""
    adapter = ConcreteAdapter()
    assert adapter.health_check() is True