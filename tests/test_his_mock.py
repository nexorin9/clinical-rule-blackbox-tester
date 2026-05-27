"""
Tests for HisMockAdapter.
"""

import pytest
from src.adapters.his_mock import (
    HisMockAdapter,
    check_pediatric_dosage,
    check_pregnancy_contraindication,
    PREGNANCY_CONTRAINDICATED_DRUGS,
    PEDIATRIC_MAX_DOSAGE
)
from src.adapters.base import CDSSResult
from src.case_library.reader import TestCase


class TestCheckPediatricDosage:
    """Tests for pediatric dosage checking logic."""

    def test_adult_age_passes(self):
        """Age 12 and above should not trigger pediatric rules."""
        result = check_pediatric_dosage(age=12, weight=50.0, medication="阿莫西林", dosage=500.0, route="口服")
        assert result is None

    def test_normal_dosage_passes(self):
        """Normal pediatric dosage should pass."""
        # Amoxicillin max is 50mg/kg/day, weight 20kg = 1000mg max, given 200mg should pass
        result = check_pediatric_dosage(age=6, weight=20.0, medication="阿莫西林", dosage=200.0, route="口服")
        assert result is None

    def test_exceeded_dosage_warns(self):
        """Dosage exceeding max should return warning."""
        # Amoxicillin max 50mg/kg/day, weight 20kg = 1000mg max, given 1500mg should warn
        result = check_pediatric_dosage(age=8, weight=20.0, medication="阿莫西林", dosage=1500.0, route="口服")
        assert result is not None
        assert result.warning_level == "warning"
        assert "儿童剂量超出上限" in result.message
        assert result.rule_id == "PED_002"

    def test_unknown_medication_passes(self):
        """Unknown medications should pass without warning."""
        result = check_pediatric_dosage(age=5, weight=20.0, medication="未知药品", dosage=1000.0, route="口服")
        assert result is None

    def test_iv_route_special_case(self):
        """IV route with certain drugs should trigger special rule."""
        # Ceftriaxone IV: max 80mg/kg/day for normal, but >50mg/kg should confirm
        result = check_pediatric_dosage(age=7, weight=20.0, medication="头孢曲松", dosage=1500.0, route="静脉")
        assert result is not None
        assert result.warning_level == "warning"
        assert result.rule_id == "PED_004"

    def test_oral_route_no_special_check(self):
        """Oral route should not trigger IV-specific rules."""
        result = check_pediatric_dosage(age=7, weight=20.0, medication="头孢曲松", dosage=1500.0, route="口服")
        # Should check based on weight, not IV route rule
        assert result is None


class TestCheckPregnancyContraindication:
    """Tests for pregnancy contraindication checking."""

    def test_non_pregnant_passes(self):
        """Non-pregnant patients should pass."""
        result = check_pregnancy_contraindication(pregnancy=False, medication="布洛芬")
        assert result is None

    def test_pregnant_with_contraindicated_drug(self):
        """Pregnant patients with contraindicated drugs should trigger."""
        result = check_pregnancy_contraindication(pregnancy=True, medication="布洛芬")
        assert result is not None
        assert result.warning_level == "contraindication"
        assert "孕期禁用" in result.message
        assert result.rule_id == "PREG_001"

    def test_pregnant_with_safe_drug(self):
        """Pregnant patients with safe drugs should pass."""
        result = check_pregnancy_contraindication(pregnancy=True, medication="对乙酰氨基酚")
        assert result is None

    def test_all_contraindicated_drugs_listed(self):
        """All drugs in the contraindicated list should trigger the rule."""
        for drug in PREGNANCY_CONTRAINDICATED_DRUGS:
            result = check_pregnancy_contraindication(pregnancy=True, medication=drug)
            assert result is not None, f"Drug {drug} should be contraindicated"
            assert result.warning_level == "contraindication"


class TestHisMockAdapterExecute:
    """Tests for HisMockAdapter.execute()."""

    def test_adapter_initialization(self):
        """Adapter should initialize with default values."""
        adapter = HisMockAdapter()
        assert adapter.latency_ms == 0.0
        assert adapter.get_rule_info().adapter_name == "his_mock"

    def test_adapter_with_latency(self):
        """Adapter should accept latency parameter."""
        import time
        adapter = HisMockAdapter(latency_ms=50.0)
        start = time.time()
        adapter.execute(TestCase(
            input_data={
                "patient_id": "<TEST_001>",
                "age": 6, "weight": 20.0, "pregnancy": False,
                "medication": "阿莫西林", "dosage": 200.0, "route": "口服"
            }
        ))
        elapsed = time.time() - start
        assert elapsed >= 0.04  # Allow some tolerance

    def test_execute_with_testcase_object(self):
        """Execute should accept TestCase objects."""
        adapter = HisMockAdapter()
        test_case = TestCase(
            input_data={
                "patient_id": "<TEST_001>",
                "age": 6, "weight": 20.0, "pregnancy": False,
                "medication": "阿莫西林", "dosage": 200.0, "route": "口服"
            }
        )
        result = adapter.execute(test_case)
        assert isinstance(result, CDSSResult)
        assert result.warning_level == "ok"

    def test_execute_with_dict(self):
        """Execute should accept dict objects."""
        adapter = HisMockAdapter()
        test_dict = {
            "patient_id": "<TEST_001>",
            "age": 6, "weight": 20.0, "pregnancy": False,
            "medication": "阿莫西林", "dosage": 200.0, "route": "口服"
        }
        result = adapter.execute(test_dict)
        assert isinstance(result, CDSSResult)
        assert result.warning_level == "ok"

    def test_execute_pediatric_overdose(self):
        """Execute should detect pediatric overdose."""
        adapter = HisMockAdapter()
        test_case = TestCase(
            input_data={
                "patient_id": "<TEST_002>",
                "age": 6, "weight": 20.0, "pregnancy": False,
                "medication": "阿莫西林", "dosage": 2000.0, "route": "口服"
            }
        )
        result = adapter.execute(test_case)
        assert result.warning_level == "warning"
        assert result.rule_id == "PED_002"

    def test_execute_pregnancy_contraindication(self):
        """Execute should detect pregnancy contraindication."""
        adapter = HisMockAdapter()
        test_case = TestCase(
            input_data={
                "patient_id": "<TEST_003>",
                "age": 30, "weight": 60.0, "pregnancy": True,
                "medication": "布洛芬", "dosage": 400.0, "route": "口服"
            }
        )
        result = adapter.execute(test_case)
        assert result.warning_level == "contraindication"
        assert result.rule_id == "PREG_001"

    def test_execute_pregnancy_with_safe_drug(self):
        """Execute should pass with pregnancy but safe drug."""
        adapter = HisMockAdapter()
        test_case = TestCase(
            input_data={
                "patient_id": "<TEST_004>",
                "age": 30, "weight": 60.0, "pregnancy": True,
                "medication": "对乙酰氨基酚", "dosage": 500.0, "route": "口服"
            }
        )
        result = adapter.execute(test_case)
        assert result.warning_level == "ok"

    def test_execute_invalid_test_case_format(self):
        """Execute should return error for invalid format."""
        adapter = HisMockAdapter()
        result = adapter.execute("invalid format")
        assert result.warning_level == "error"
        assert result.rule_id == "ERROR_001"


class TestHisMockAdapterParseOutput:
    """Tests for HisMockAdapter.parse_output()."""

    def test_parse_cdss_result(self):
        """Should pass through CDSSResult unchanged."""
        adapter = HisMockAdapter()
        original = CDSSResult(warning_level="ok", message="test")
        result = adapter.parse_output(original)
        assert result == original

    def test_parse_dict(self):
        """Should convert dict to CDSSResult."""
        adapter = HisMockAdapter()
        raw = {
            "warning_level": "warning",
            "message": "test warning",
            "rule_id": "TEST_001"
        }
        result = adapter.parse_output(raw)
        assert isinstance(result, CDSSResult)
        assert result.warning_level == "warning"
        assert result.message == "test warning"

    def test_parse_unsupported_type(self):
        """Should return error for unsupported types."""
        adapter = HisMockAdapter()
        result = adapter.parse_output(12345)
        assert result.warning_level == "error"
        assert result.rule_id == "ERROR_002"


class TestHisMockAdapterRuleInfo:
    """Tests for HisMockAdapter.get_rule_info()."""

    def test_rule_metadata(self):
        """Should return correct rule metadata."""
        adapter = HisMockAdapter()
        info = adapter.get_rule_info()
        assert info.adapter_name == "his_mock"
        assert info.adapter_version == "1.0.0"
        assert info.rules_count == 38
        assert "pediatric_dosage_check" in info.capabilities
        assert "pregnancy_contraindication_check" in info.capabilities


class TestHisMockAdapterHealthCheck:
    """Tests for HisMockAdapter.health_check()."""

    def test_health_check_returns_true(self):
        """Health check should always return True for mock adapter."""
        adapter = HisMockAdapter()
        assert adapter.health_check() is True