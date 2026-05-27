"""
Unit tests for schema_mapper module.
"""

import os
import sys
from pathlib import Path

import pytest

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.adapters.schema_mapper import SchemaMapper
from src.adapters.base import CDSSResult


class TestSchemaMapper:
    """Test cases for SchemaMapper class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.mapper = SchemaMapper()

    def test_default_initialization(self):
        """Test that mapper initializes with default config."""
        assert self.mapper is not None
        assert self.mapper.get_vendor() is None

    def test_set_vendor(self):
        """Test setting vendor."""
        self.mapper.set_vendor("vendor_a")
        assert self.mapper.get_vendor() == "vendor_a"

    def test_get_current_mapping_default(self):
        """Test getting current mapping when no vendor is set."""
        mapping = self.mapper.get_current_mapping()
        assert "warning_level" in mapping
        assert "message" in mapping
        assert "rule_id" in mapping

    def test_list_available_vendors(self):
        """Test listing available vendors."""
        vendors = self.mapper.list_available_vendors()
        # Should include vendors from config
        assert isinstance(vendors, list)

    def test_map_field_name_standard(self):
        """Test mapping standard field names."""
        # Standard field should return itself
        result = self.mapper.map_field_name("warning_level")
        assert result == "warning_level"

    def test_map_field_name_alternative(self):
        """Test mapping alternative field names."""
        # "alert_level" should map to "warning_level"
        result = self.mapper.map_field_name("alert_level")
        assert result == "warning_level"

    def test_map_field_name_unknown(self):
        """Test mapping unknown field names."""
        result = self.mapper.map_field_name("unknown_field_xyz")
        assert result is None

    def test_map_output_with_standard_format(self):
        """Test mapping output that is already in standard format."""
        raw_output = {
            "warning_level": "warning",
            "message": "Test message",
            "rule_id": "RULE_001",
            "triggered_rules": ["RULE_001"]
        }
        result = self.mapper.map_output(raw_output)
        assert result["warning_level"] == "warning"
        assert result["message"] == "Test message"
        assert result["rule_id"] == "RULE_001"

    def test_map_output_with_alternative_fields(self):
        """Test mapping output with vendor-specific field names."""
        raw_output = {
            "alert_level": "warning",
            "alert_message": "Test message",
            "ruleId": "RULE_001",
            "rules_triggered": ["RULE_001"]
        }
        result = self.mapper.map_output(raw_output)
        assert result["warning_level"] == "warning"
        assert result["message"] == "Test message"
        assert result["rule_id"] == "RULE_001"

    def test_map_output_with_missing_fields(self):
        """Test mapping output with missing fields uses defaults."""
        raw_output = {
            "warning_level": "ok"
        }
        result = self.mapper.map_output(raw_output)
        assert result["warning_level"] == "ok"
        assert "message" in result  # Should have default empty string

    def test_map_output_with_value_mapping(self):
        """Test that value mapping is applied for vendors with value maps."""
        # Set vendor_b which has severity value mapping
        self.mapper.set_vendor("vendor_b")

        raw_output = {
            "severity": 2,  # Should map to "warning"
            "msg": "Test"
        }
        result = self.mapper.map_output(raw_output)
        assert result["warning_level"] == "warning"

    def test_create_cdss_result(self):
        """Test creating CDSSResult from raw output."""
        raw_output = {
            "warning_level": "warning",
            "message": "Test warning",
            "rule_id": "RULE_001",
            "triggered_rules": ["RULE_001"]
        }
        result = self.mapper.create_cdss_result(raw_output)

        assert isinstance(result, CDSSResult)
        assert result.warning_level == "warning"
        assert result.message == "Test warning"
        assert result.rule_id == "RULE_001"

    def test_create_cdss_result_from_vendor_output(self):
        """Test creating CDSSResult from vendor-specific output."""
        self.mapper.set_vendor("vendor_b")

        raw_output = {
            "severity": 2,
            "msg": "Test message",
            "rule_identifier": "RULE_001"
        }
        result = self.mapper.create_cdss_result(raw_output)

        assert isinstance(result, CDSSResult)
        assert result.warning_level == "warning"
        assert result.message == "Test message"

    def test_get_unmapped_fields(self):
        """Test identifying unmapped fields."""
        raw_output = {
            "warning_level": "ok",
            "message": "Test",
            "custom_field": "value",
            "another_custom": 123
        }
        unmapped = self.mapper.get_unmapped_fields(raw_output)
        assert "custom_field" in unmapped
        assert "another_custom" in unmapped

    def test_add_custom_mapping(self):
        """Test adding custom vendor mapping at runtime."""
        custom_mapping = {
            "warning_level": {"field": "alert"},
            "message": {"field": "text"},
            "rule_id": {"field": "id"},
        }
        self.mapper.add_custom_mapping("custom_vendor", custom_mapping)

        self.mapper.set_vendor("custom_vendor")
        mapping = self.mapper.get_current_mapping()

        assert mapping["warning_level"]["field"] == "alert"
        assert mapping["message"]["field"] == "text"

    def test_normalize_case_conversion(self):
        """Test that case normalization works."""
        raw_output = {
            "warning_level": "WARNING",  # uppercase
            "message": "Test"
        }
        result = self.mapper.map_output(raw_output)
        # Should be normalized to lowercase
        assert result["warning_level"] == "warning"

    def test_to_list_conversion(self):
        """Test converting comma-separated string to list."""
        raw_output = {
            "warning_level": "ok",
            "message": "Test",
            "triggered_rules": "RULE_001,RULE_002,RULE_003"  # string instead of list
        }
        result = self.mapper.map_output(raw_output)
        assert result["triggered_rules"] == ["RULE_001", "RULE_002", "RULE_003"]


class TestSchemaMapperWithConfig:
    """Test SchemaMapper with specific config file."""

    def test_load_config_from_file(self, tmp_path):
        """Test loading config from a specific file."""
        config_content = """
default:
  warning_level:
    standard: "warning_level"
    alternatives: ["alert_level", "severity"]
    default_value: "ok"
  message:
    standard: "message"
    alternatives: ["msg"]
    default_value: ""

vendors:
  test_vendor:
    description: "Test vendor"
    warning_level:
      field: "alert_level"
    message:
      field: "msg"

conversions:
  warning_level:
    to_string: true
    normalize_case: true
"""
        config_file = tmp_path / "schema_mapping.yaml"
        config_file.write_text(config_content)

        mapper = SchemaMapper(str(config_file))
        assert mapper is not None

        # Test vendor-specific mapping
        mapper.set_vendor("test_vendor")
        raw_output = {
            "alert_level": "warning",
            "msg": "Test message"
        }
        result = mapper.map_output(raw_output)
        assert result["warning_level"] == "warning"
        assert result["message"] == "Test message"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])