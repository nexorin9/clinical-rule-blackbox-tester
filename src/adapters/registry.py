"""
Adapter registry for managing and selecting HIS/CDSS adapters.
"""

from typing import Dict, List, Optional, Type

from .base import AdapterBase, CDSSResult, RuleMetadata


class AdapterRegistry:
    """
    Registry for managing HIS/CDSS rule engine adapters.

    Allows registration, retrieval, and selection of adapters at runtime.
    Supports setting a default adapter for convenience.
    """

    def __init__(self):
        """Initialize an empty adapter registry."""
        self._adapters: Dict[str, Type[AdapterBase]] = {}
        self._instances: Dict[str, AdapterBase] = {}
        self._default_name: Optional[str] = None

    def register(self, name: str, adapter_class: Type[AdapterBase]) -> None:
        """
        Register an adapter class with a given name.

        Args:
            name: Unique identifier for the adapter (e.g., 'his_mock', 'vendor_x')
            adapter_class: The adapter class (must be a subclass of AdapterBase)

        Raises:
            TypeError: If adapter_class is not a subclass of AdapterBase
        """
        if not issubclass(adapter_class, AdapterBase):
            raise TypeError(
                f"Adapter class '{adapter_class.__name__}' must be a subclass of AdapterBase"
            )
        self._adapters[name] = adapter_class

    def get_adapter(self, name: Optional[str] = None) -> AdapterBase:
        """
        Get an adapter instance by name.

        Args:
            name: Adapter name. If None, returns the default adapter.
                  If only one adapter registered, returns that one.

        Returns:
            An instance of the requested adapter

        Raises:
            ValueError: If the requested adapter is not registered
            ValueError: If no default adapter is set and name is None
                       (and multiple adapters are registered)
        """
        # Determine which name to use
        target_name = name or self._default_name

        if target_name is None:
            # If no default and no name specified, but only one adapter, use it
            if len(self._adapters) == 1:
                target_name = next(iter(self._adapters))
            elif len(self._adapters) == 0:
                raise ValueError("No adapters registered")
            else:
                raise ValueError(
                    "No default adapter set. Call set_default() or provide a name. "
                    f"Available adapters: {list(self._adapters.keys())}"
                )

        if target_name not in self._adapters:
            raise ValueError(
                f"Adapter '{target_name}' is not registered. "
                f"Available adapters: {list(self._adapters.keys())}"
            )

        # Return cached instance if available
        if target_name in self._instances:
            return self._instances[target_name]

        # Create and cache new instance
        instance = self._adapters[target_name]()
        self._instances[target_name] = instance
        return instance

    def list_adapters(self) -> List[str]:
        """
        List all registered adapter names.

        Returns:
            List of adapter names
        """
        return list(self._adapters.keys())

    def set_default(self, name: str) -> None:
        """
        Set the default adapter by name.

        Args:
            name: Adapter name to use as default

        Raises:
            ValueError: If the adapter name is not registered
        """
        if name not in self._adapters:
            raise ValueError(
                f"Adapter '{name}' is not registered. "
                f"Available adapters: {list(self._adapters.keys())}"
            )
        self._default_name = name

    def get_default_name(self) -> Optional[str]:
        """
        Get the name of the current default adapter.

        Returns:
            Name of default adapter, or None if not set
        """
        return self._default_name

    def get_adapter_info(self, name: Optional[str] = None) -> Optional[RuleMetadata]:
        """
        Get metadata for an adapter.

        Args:
            name: Adapter name. If None, uses the default adapter.

        Returns:
            RuleMetadata for the adapter, or None if adapter not found
        """
        try:
            adapter = self.get_adapter(name)
            return adapter.get_rule_info()
        except ValueError:
            return None

    def clear_instances(self) -> None:
        """
        Clear all cached adapter instances.
        Useful for testing or when adapter configuration changes.
        """
        self._instances.clear()

    def unregister(self, name: str) -> None:
        """
        Unregister an adapter.

        Args:
            name: Adapter name to unregister

        Raises:
            ValueError: If the adapter name is not registered
        """
        if name not in self._adapters:
            raise ValueError(f"Adapter '{name}' is not registered")
        del self._adapters[name]
        if name in self._instances:
            del self._instances[name]
        if self._default_name == name:
            self._default_name = None


# Global registry instance
_global_registry: Optional[AdapterRegistry] = None


def get_registry() -> AdapterRegistry:
    """
    Get the global adapter registry instance.

    Returns:
        The global AdapterRegistry instance
    """
    global _global_registry
    if _global_registry is None:
        _global_registry = AdapterRegistry()
    return _global_registry


def register_adapter(name: str, adapter_class: Type[AdapterBase]) -> None:
    """
    Register an adapter with the global registry.

    Args:
        name: Unique identifier for the adapter
        adapter_class: The adapter class to register
    """
    get_registry().register(name, adapter_class)


def get_adapter(name: Optional[str] = None) -> AdapterBase:
    """
    Get an adapter from the global registry.

    Args:
        name: Adapter name. If None, returns the default adapter.

    Returns:
        An adapter instance
    """
    return get_registry().get_adapter(name)


def list_adapters() -> List[str]:
    """
    List all registered adapters in the global registry.

    Returns:
        List of adapter names
    """
    return get_registry().list_adapters()


def set_default_adapter(name: str) -> None:
    """
    Set the default adapter in the global registry.

    Args:
        name: Adapter name to use as default
    """
    get_registry().set_default(name)


def reset_registry() -> None:
    """
    Reset the global registry to an empty state.
    Useful for testing.
    """
    global _global_registry
    _global_registry = None