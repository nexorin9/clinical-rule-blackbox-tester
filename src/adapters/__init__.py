# Adapters module
from .base import AdapterBase, CDSSResult, RuleMetadata
from .his_mock import HisMockAdapter
from .schema_mapper import SchemaMapper
from .registry import (
    AdapterRegistry,
    get_registry,
    register_adapter,
    get_adapter,
    list_adapters,
    set_default_adapter,
    reset_registry,
)

__all__ = [
    "AdapterBase",
    "CDSSResult",
    "RuleMetadata",
    "HisMockAdapter",
    "SchemaMapper",
    "AdapterRegistry",
    "get_registry",
    "register_adapter",
    "get_adapter",
    "list_adapters",
    "set_default_adapter",
    "reset_registry",
]