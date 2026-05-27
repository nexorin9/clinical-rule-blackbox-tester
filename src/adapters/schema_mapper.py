"""
Schema mapping module for different HIS/CDSS vendors.
Maps vendor-specific field names to our standard CDSS_RESULT format.
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml


class SchemaMapper:
    """
    Maps vendor-specific output schemas to our standard CDSS_RESULT format.

    Supports:
    - Field name mapping (warning_level -> alert_level)
    - Value transformation (severity code -> standard string)
    - Default values for missing fields
    - Custom mapping rules per vendor
    """

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize the schema mapper.

        Args:
            config_path: Path to schema_mapping.yaml config file.
                        If None, uses default config path.
        """
        if config_path is None:
            # Default to config/schema_mapping.yaml relative to project root
            current_file = Path(__file__).resolve()
            project_root = current_file.parent.parent.parent
            config_path = project_root / "config" / "schema_mapping.yaml"
        else:
            config_path = Path(config_path)

        self.config_path = config_path
        self._config: Dict[str, Any] = {}
        self._default_mapping: Dict[str, Dict[str, Any]] = {}
        self._vendor_mappings: Dict[str, Dict[str, Any]] = {}
        self._conversions: Dict[str, Dict[str, Any]] = {}
        self._current_vendor: Optional[str] = None

        if config_path.exists():
            self._load_config()
        else:
            self._init_default_config()

    def _init_default_config(self) -> None:
        """Initialize with default configuration when config file doesn't exist."""
        self._default_mapping = {
            "warning_level": {
                "standard": "warning_level",
                "alternatives": ["alert_level", "severity", "alert", "level"],
                "default_value": "ok"
            },
            "message": {
                "standard": "message",
                "alternatives": ["msg", "alert_message", "description", "text"],
                "default_value": ""
            },
            "rule_id": {
                "standard": "rule_id",
                "alternatives": ["ruleId", "rule_id", "id", "rule_identifier"],
                "default_value": None
            },
            "contraindication_type": {
                "standard": "contraindication_type",
                "alternatives": ["contraindicationType", "type", "category"],
                "default_value": None
            },
            "triggered_rules": {
                "standard": "triggered_rules",
                "alternatives": ["rules", "triggered_rules_list", "rules_triggered"],
                "default_value": []
            }
        }

        self._conversions = {
            "warning_level": {"to_string": True, "normalize_case": True},
            "rule_id": {"to_string": True, "null_if_empty": True},
            "triggered_rules": {"to_list": True, "split_by": ","}
        }

    def _load_config(self) -> None:
        """Load configuration from YAML file."""
        with open(self.config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)

        self._config = config or {}

        # Load default mapping
        default_config = self._config.get("default", {})
        self._default_mapping = {
            field: self._parse_field_config(field_config)
            for field, field_config in default_config.items()
        }

        # Load vendor-specific mappings
        vendors = self._config.get("vendors", {})
        self._vendor_mappings = {}
        for vendor_name, vendor_config in vendors.items():
            self._vendor_mappings[vendor_name] = {
                field: self._parse_field_config(field_config)
                for field, field_config in vendor_config.items()
                if field != "description"
            }

        # Load conversions
        self._conversions = self._config.get("conversions", {})

    def _parse_field_config(self, field_config: Dict[str, Any]) -> Dict[str, Any]:
        """Parse a field configuration entry."""
        if isinstance(field_config, str):
            # Simple string means just a field name mapping
            return {"field": field_config}
        elif isinstance(field_config, dict):
            result = {"alternatives": [], "default_value": None}
            result.update(field_config)
            return result
        return {}

    def set_vendor(self, vendor: Optional[str]) -> None:
        """
        Set the current vendor for mapping.

        Args:
            vendor: Vendor name (e.g., 'vendor_a', 'vendor_b') or None for default
        """
        self._current_vendor = vendor

    def get_vendor(self) -> Optional[str]:
        """Get the current vendor name."""
        return self._current_vendor

    def list_available_vendors(self) -> List[str]:
        """List all vendors with configured mappings."""
        return list(self._vendor_mappings.keys())

    def get_current_mapping(self) -> Dict[str, Dict[str, Any]]:
        """Get the current field mapping (vendor-specific or default)."""
        if self._current_vendor and self._current_vendor in self._vendor_mappings:
            return self._vendor_mappings[self._current_vendor]
        return self._default_mapping

    def map_field_name(self, field_name: str) -> Optional[str]:
        """
        Map a vendor-specific field name to our standard field name.

        Args:
            field_name: Vendor-specific field name

        Returns:
            Standard field name if found, None otherwise
        """
        mapping = self.get_current_mapping()

        # Direct lookup
        for standard_name, config in mapping.items():
            if field_name == standard_name:
                return standard_name

            # Check alternatives
            alternatives = config.get("alternatives", [])
            if field_name in alternatives:
                return standard_name

            # Check explicit field mapping
            if config.get("field") == field_name:
                return standard_name

        # Also check default mapping as fallback
        for standard_name, config in self._default_mapping.items():
            if field_name == standard_name:
                return standard_name
            alternatives = config.get("alternatives", [])
            if field_name in alternatives:
                return standard_name
            if config.get("field") == field_name:
                return standard_name

        return None

    def map_output(self, raw_output: Dict[str, Any]) -> Dict[str, Any]:
        """
        Map vendor-specific output to our standard CDSS_RESULT format.

        Args:
            raw_output: Vendor-specific output dictionary

        Returns:
            Standardized output dictionary
        """
        result: Dict[str, Any] = {}
        mapping = self.get_current_mapping()

        # Get conversion settings
        conversions = self._conversions or {}

        for standard_name, config in mapping.items():
            # Find the actual field name in raw_output
            actual_field = self._find_field(raw_output, standard_name, config)

            if actual_field is not None:
                value = raw_output[actual_field]
                # Apply conversions (pass config for field-specific value_map)
                value = self._apply_conversions(standard_name, value, conversions, config)
                result[standard_name] = value
            else:
                # Use default value if field not found
                default_value = config.get("default_value")
                if default_value is not None:
                    result[standard_name] = default_value

        # Also include any fields that are already in standard format
        for key, value in raw_output.items():
            if key in ["warning_level", "message", "rule_id", "contraindication_type",
                       "triggered_rules", "metadata"]:
                if key not in result:
                    result[key] = value

        return result

    def _find_field(
        self,
        data: Dict[str, Any],
        standard_name: str,
        config: Dict[str, Any]
    ) -> Optional[str]:
        """
        Find the actual field name in data that maps to the standard field.

        Args:
            data: Raw data dictionary
            standard_name: Standard field name
            config: Field configuration

        Returns:
            Actual field name if found, None otherwise
        """
        # Check standard name first
        if standard_name in data:
            return standard_name

        # Check explicit field mapping
        field_name = config.get("field")
        if field_name and field_name in data:
            return field_name

        # Check alternatives
        alternatives = config.get("alternatives", [])
        for alt in alternatives:
            if alt in data:
                return alt

        return None

    def _apply_conversions(
        self,
        field_name: str,
        value: Any,
        conversions: Dict[str, Any],
        field_config: Optional[Dict[str, Any]] = None
    ) -> Any:
        """
        Apply configured conversions to a field value.

        Args:
            field_name: Name of the field
            value: Raw value
            conversions: Conversion configuration
            field_config: Optional field-specific configuration (may contain value_map)

        Returns:
            Converted value
        """
        # Apply value_map from field_config if available (vendor-specific)
        if field_config:
            value_map = field_config.get("value_map")
            if value_map and value in value_map:
                return value_map[value]

        # Apply global conversions
        conversion = conversions.get(field_name, {})

        # String conversion
        if conversion.get("to_string"):
            value = str(value)

        # Normalize case
        if conversion.get("normalize_case"):
            value = value.lower() if isinstance(value, str) else value

        # Null if empty
        if conversion.get("null_if_empty"):
            if value == "" or value is None:
                value = None

        # To list conversion
        if conversion.get("to_list") and isinstance(value, str):
            split_by = conversion.get("split_by", ",")
            value = [v.strip() for v in value.split(split_by) if v.strip()]

        # Apply value map from conversions (global)
        value_map = conversion.get("value_map")
        if value_map and value in value_map:
            value = value_map[value]

        return value

    def add_custom_mapping(self, vendor: str, field_mappings: Dict[str, Any]) -> None:
        """
        Add a custom mapping for a vendor at runtime.

        Args:
            vendor: Vendor name
            field_mappings: Dictionary of field name mappings
        """
        if vendor not in self._vendor_mappings:
            self._vendor_mappings[vendor] = {}

        for field_name, config in field_mappings.items():
            self._vendor_mappings[vendor][field_name] = self._parse_field_config(config)

    def create_cdss_result(self, raw_output: Dict[str, Any]) -> "CDSSResult":
        """
        Create a CDSSResult object from vendor-specific output.

        Args:
            raw_output: Vendor-specific output dictionary

        Returns:
            CDSSResult in standard format

        Raises:
            ValueError: If output cannot be mapped
        """
        from .base import CDSSResult

        mapped = self.map_output(raw_output)

        # Ensure required fields
        warning_level = mapped.get("warning_level", "ok")
        message = mapped.get("message", "")
        rule_id = mapped.get("rule_id")
        contraindication_type = mapped.get("contraindication_type")
        triggered_rules = mapped.get("triggered_rules", [])
        metadata = mapped.get("metadata", {})

        return CDSSResult(
            warning_level=warning_level,
            message=message,
            rule_id=rule_id,
            contraindication_type=contraindication_type,
            triggered_rules=triggered_rules,
            metadata=metadata
        )

    def get_unmapped_fields(self, raw_output: Dict[str, Any]) -> List[str]:
        """
        Get list of fields in raw_output that are not mapped to standard fields.

        Args:
            raw_output: Vendor-specific output dictionary

        Returns:
            List of unmapped field names
        """
        standard_fields = {
            "warning_level", "message", "rule_id", "contraindication_type",
            "triggered_rules", "metadata"
        }

        unmapped = []
        for field in raw_output.keys():
            if field not in standard_fields:
                if self.map_field_name(field) is None:
                    unmapped.append(field)

        return unmapped