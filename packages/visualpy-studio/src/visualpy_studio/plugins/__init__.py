"""Plugin extension architecture for VisualPy Studio."""

from visualpy_studio.plugins.api import (
    CommandContribution,
    PluginManifest,
    SidebarContribution,
    StudioExtensionContext,
)
from visualpy_studio.plugins.manager import LoadedPluginRecord, PluginManager
from visualpy_studio.plugins.plugins_panel import PluginsSidebarPanel

__all__ = [
    "CommandContribution",
    "LoadedPluginRecord",
    "PluginManager",
    "PluginManifest",
    "PluginsSidebarPanel",
    "SidebarContribution",
    "StudioExtensionContext",
]
