"""
Adapter base class and abstract interfaces for HIS/CDSS rule engine testing.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class CDSSResult:
    """
    Standard format for CDSS (Clinical Decision Support System) rule engine output.

    Attributes:
        warning_level: Alert level - 'ok', 'warning', 'contraindication', 'error'
        message: Human-readable message describing the result
        rule_id: Identifier of the rule that triggered (e.g., 'RULE_PEDIA_001')
        contraindication_type: Type of contraindication if applicable
        triggered_rules: List of rule IDs that were evaluated
        metadata: Additional context-specific data
    """
    warning_level: str = "ok"
    message: str = ""
    rule_id: Optional[str] = None
    contraindication_type: Optional[str] = None
    triggered_rules: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def is_pass(self) -> bool:
        """Return True if the result indicates no problem (ok level)."""
        return self.warning_level == "ok"

    def is_warning(self) -> bool:
        """Return True if the result indicates a warning."""
        return self.warning_level == "warning"

    def is_contraindication(self) -> bool:
        """Return True if the result indicates a contraindication (禁忌)."""
        return self.warning_level == "contraindication"

    def is_error(self) -> bool:
        """Return True if the result indicates an error."""
        return self.warning_level == "error"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "warning_level": self.warning_level,
            "message": self.message,
            "rule_id": self.rule_id,
            "contraindication_type": self.contraindication_type,
            "triggered_rules": self.triggered_rules,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CDSSResult":
        """Create CDSSResult from dictionary."""
        return cls(
            warning_level=data.get("warning_level", "ok"),
            message=data.get("message", ""),
            rule_id=data.get("rule_id"),
            contraindication_type=data.get("contraindication_type"),
            triggered_rules=data.get("triggered_rules", []),
            metadata=data.get("metadata", {}),
        )


@dataclass
class RuleMetadata:
    """
    Metadata about a rule engine adapter.

    Attributes:
        adapter_name: Name of the adapter (e.g., 'his_mock', 'vendor_x')
        adapter_version: Version string of the adapter
        rules_count: Approximate number of rules available
        description: Human-readable description
        capabilities: List of supported rule categories
    """
    adapter_name: str
    adapter_version: str = "1.0.0"
    rules_count: int = 0
    description: str = ""
    capabilities: List[str] = field(default_factory=list)


class AdapterBase(ABC):
    """
    Abstract base class for HIS/CDSS rule engine adapters.

    Subclasses must implement the execute, parse_output, and get_rule_info methods
    to provide vendor-specific logic for interacting with different CDSS systems.

    The adapter pattern allows the blackbox tester to work with any HIS/CDSS
    implementation by providing a consistent interface.
    """

    @abstractmethod
    def execute(self, test_case: Any) -> CDSSResult:
        """
        Execute a test case against the CDSS rule engine.

        Args:
            test_case: A test case object (format depends on adapter implementation)

        Returns:
            CDSSResult in standard format
        """
        pass

    @abstractmethod
    def parse_output(self, raw_output: Any) -> CDSSResult:
        """
        Parse raw output from the CDSS into standard CDSSResult format.

        Args:
            raw_output: Raw output from the CDSS system (format depends on adapter)

        Returns:
            CDSSResult in standard format
        """
        pass

    @abstractmethod
    def get_rule_info(self) -> RuleMetadata:
        """
        Get metadata about the rule engine this adapter connects to.

        Returns:
            RuleMetadata describing the adapter and its capabilities
        """
        pass

    def health_check(self) -> bool:
        """
        Perform a health check on the adapter.

        Default implementation returns True.
        Override in subclass if real health checks are needed.

        Returns:
            True if adapter is healthy, False otherwise
        """
        return True