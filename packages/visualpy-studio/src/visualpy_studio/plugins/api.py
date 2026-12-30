"""Public Extension API for VisualPy Studio plugins (inspired by VS Code ExtensionContext)."""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QWidget
from visualpy.controls import Control
from visualpy.loader import register_control_builder, unregister_control_builder
from visualpy.schema import CONTROL_CATALOG, ControlSpec, WidgetNode

from visualpy_studio.models import FormDocument


@dataclass
class PluginManifest:
    """Metadata loaded from a plugin's `plugin.toml` or Python entry point."""

    id: str
    name: str
    version: str = "0.1.0"
    author: str = ""
    description: str = ""
    entry_point: str = "extension:activate"
    enabled_by_default: bool = True
    plugin_dir: Path | None = None

    @classmethod
    def from_toml(cls, toml_path: Path) -> PluginManifest:
        raw = tomllib.loads(toml_path.read_text(encoding="utf-8"))
        p = raw.get("plugin", raw)
        return cls(
            id=str(p["id"]),
            name=str(p.get("name", p["id"])),
            version=str(p.get("version", "0.1.0")),
            author=str(p.get("author", "")),
            description=str(p.get("description", "")),
            entry_point=str(p.get("entry_point", "extension:activate")),
            enabled_by_default=bool(p.get("enabled_by_default", True)),
            plugin_dir=toml_path.parent,
        )


@dataclass
class CommandContribution:
    command_id: str
    title: str
    callback: Callable[[], Any]
    shortcut: str | None = None
    plugin_id: str = ""


@dataclass
class SidebarContribution:
    panel_id: str
    title: str
    icon_name: str
    widget_factory: Callable[[], QWidget]
    plugin_id: str = ""


@dataclass
class StudioExtensionContext:
    """Context passed to a plugin's `activate(ctx)` function to extend VisualPy Studio."""

    plugin_id: str
    document: FormDocument
    _get_code: Callable[[], str]
    _set_code: Callable[[str], None]
    _log_console: Callable[[str], None]
    _on_register_command: Callable[[CommandContribution], None]
    _on_register_sidebar: Callable[[SidebarContribution], None]
    _disposables: list[Callable[[], None]] = field(default_factory=list)

    def get_code(self) -> str:
        """Return the current Python code open in Studio's editor."""
        return self._get_code()

    def set_code(self, code: str) -> None:
        """Replace the Python code open in Studio's editor."""
        self._set_code(code)

    def log(self, message: str) -> None:
        """Write a message to Studio's Output Console."""
        self._log_console(f"[{self.plugin_id}] {message}\n")

    def register_command(
        self,
        command_id: str,
        title: str,
        callback: Callable[[], Any],
        shortcut: str | None = None,
    ) -> None:
        """Register a command exposed in Studio's Extensions menu."""
        contrib = CommandContribution(
            command_id=command_id,
            title=title,
            callback=callback,
            shortcut=shortcut,
            plugin_id=self.plugin_id,
        )
        self._on_register_command(contrib)

    def register_sidebar_panel(
        self,
        panel_id: str,
        title: str,
        widget_factory: Callable[[], QWidget],
        icon_name: str = "plugins",
    ) -> None:
        """Add a custom sidebar panel to Studio's left Activity Bar."""
        contrib = SidebarContribution(
            panel_id=panel_id,
            title=title,
            icon_name=icon_name,
            widget_factory=widget_factory,
            plugin_id=self.plugin_id,
        )
        self._on_register_sidebar(contrib)

    def register_control(
        self,
        spec: ControlSpec,
        builder: Callable[[WidgetNode], Control],
    ) -> None:
        """Register a custom GUI control type into the Toolbox and Canvas."""
        CONTROL_CATALOG[spec.type_name] = spec
        register_control_builder(spec.type_name, builder)
        self._disposables.append(lambda: unregister_control_builder(spec.type_name))
        self._disposables.append(lambda: CONTROL_CATALOG.pop(spec.type_name, None))

    def on_dispose(self, cleanup: Callable[[], None]) -> None:
        """Register a cleanup callback invoked if the plugin is deactivated."""
        self._disposables.append(cleanup)

    def dispose(self) -> None:
        while self._disposables:
            fn = self._disposables.pop()
            fn()
