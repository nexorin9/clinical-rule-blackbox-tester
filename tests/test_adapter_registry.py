"""
Tests for the adapter registry module.
"""

import pytest
from src.adapters.base import AdapterBase, CDSSResult, RuleMetadata
from src.adapters.registry import (
    AdapterRegistry,
    get_registry,
    register_adapter,
    get_adapter,
    list_adapters,
    set_default_adapter,
    reset_registry,
)
from src.adapters.his_mock import HisMockAdapter


class MockAdapter(AdapterBase):
    """Test adapter implementation."""

    def execute(self, test_case):
        return CDSSResult(warning_level="ok", message="mock")

    def parse_output(self, raw_output):
        return CDSSResult(warning_level="ok", message="mock")

    def get_rule_info(self):
        return RuleMetadata(
            adapter_name="mock",
            adapter_version="1.0.0",
            description="Mock adapter for testing"
        )


def test_registry_register():
    """Test registering an adapter."""
    registry = AdapterRegistry()
    registry.register("mock", MockAdapter)
    assert "mock" in registry.list_adapters()


def test_registry_register_invalid_type():
    """Test that registering a non-AdapterBase class raises TypeError."""
    registry = AdapterRegistry()
    with pytest.raises(TypeError):
        registry.register("invalid", str)


def test_registry_get_adapter():
    """Test getting an adapter by name."""
    registry = AdapterRegistry()
    registry.register("mock", MockAdapter)
    registry.set_default("mock")

    adapter = registry.get_adapter("mock")
    assert isinstance(adapter, MockAdapter)


def test_registry_get_adapter_not_registered():
    """Test that getting a non-registered adapter raises ValueError."""
    registry = AdapterRegistry()
    with pytest.raises(ValueError):
        registry.get_adapter("nonexistent")


def test_registry_get_default_no_default():
    """Test that getting default when multiple adapters exist and none is set raises ValueError."""
    registry = AdapterRegistry()
    registry.register("mock", MockAdapter)
    registry.register("mock2", HisMockAdapter)

    with pytest.raises(ValueError):
        registry.get_adapter()


def test_registry_single_adapter_auto_default():
    """Test that single registered adapter is used as default."""
    registry = AdapterRegistry()
    registry.register("mock", MockAdapter)

    adapter = registry.get_adapter()
    assert isinstance(adapter, MockAdapter)


def test_registry_set_default():
    """Test setting default adapter."""
    registry = AdapterRegistry()
    registry.register("mock", MockAdapter)
    registry.set_default("mock")

    assert registry.get_default_name() == "mock"


def test_registry_set_default_not_registered():
    """Test that setting default to non-registered name raises ValueError."""
    registry = AdapterRegistry()
    with pytest.raises(ValueError):
        registry.set_default("nonexistent")


def test_registry_list_adapters():
    """Test listing all registered adapters."""
    registry = AdapterRegistry()
    registry.register("adapter1", MockAdapter)
    registry.register("adapter2", HisMockAdapter)

    adapters = registry.list_adapters()
    assert "adapter1" in adapters
    assert "adapter2" in adapters


def test_registry_get_adapter_info():
    """Test getting adapter metadata."""
    registry = AdapterRegistry()
    registry.register("mock", MockAdapter)
    registry.set_default("mock")

    info = registry.get_adapter_info()
    assert info is not None
    assert info.adapter_name == "mock"


def test_registry_caches_instances():
    """Test that adapters are cached."""
    registry = AdapterRegistry()
    registry.register("mock", MockAdapter)
    registry.set_default("mock")

    adapter1 = registry.get_adapter()
    adapter2 = registry.get_adapter()

    assert adapter1 is adapter2


def test_registry_clear_instances():
    """Test clearing cached instances."""
    registry = AdapterRegistry()
    registry.register("mock", MockAdapter)
    registry.set_default("mock")

    adapter1 = registry.get_adapter()
    registry.clear_instances()
    adapter2 = registry.get_adapter()

    assert adapter1 is not adapter2


def test_registry_unregister():
    """Test unregistering an adapter."""
    registry = AdapterRegistry()
    registry.register("mock", MockAdapter)
    registry.set_default("mock")

    registry.unregister("mock")
    assert "mock" not in registry.list_adapters()


def test_global_registry_singleton():
    """Test that global registry is a singleton."""
    reset_registry()
    registry1 = get_registry()
    registry2 = get_registry()
    assert registry1 is registry2


def test_global_register_adapter():
    """Test global register_adapter function."""
    reset_registry()
    register_adapter("his_mock", HisMockAdapter)

    assert "his_mock" in list_adapters()


def test_global_get_adapter():
    """Test global get_adapter function."""
    reset_registry()
    register_adapter("his_mock", HisMockAdapter)
    set_default_adapter("his_mock")

    adapter = get_adapter()
    assert isinstance(adapter, HisMockAdapter)


def test_global_list_adapters():
    """Test global list_adapters function."""
    reset_registry()
    register_adapter("his_mock", HisMockAdapter)
    register_adapter("mock", MockAdapter)

    adapters = list_adapters()
    assert "his_mock" in adapters
    assert "mock" in adapters


def test_reset_registry():
    """Test resetting the global registry."""
    reset_registry()
    register_adapter("his_mock", HisMockAdapter)

    reset_registry()
    # After reset, registry should be empty
    assert len(list_adapters()) == 0