"""Plugin discovery, lifecycle activation, and persistent state management."""

from __future__ import annotations

import importlib
import importlib.metadata
import importlib.util
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from visualpy_studio.plugins.api import (
    CommandContribution,
    PluginManifest,
    SidebarContribution,
    StudioExtensionContext,
)


def default_user_config_dir() -> Path:
    return Path.home() / ".config" / "visualpy"


@dataclass
class LoadedPluginRecord:
    manifest: PluginManifest
    enabled: bool
    active: bool = False
    error: str = ""
    context: StudioExtensionContext | None = None
    deactivate_fn: Callable[[], Any] | None = None


class PluginManager(QObject):
    """Discovers and manages VisualPy Studio extensions (directory plugins + entry_points)."""

    plugins_changed = Signal()

    def __init__(
        self,
        search_dirs: list[Path] | None = None,
        state_file: Path | None = None,
    ) -> None:
        super().__init__()
        cfg_dir = default_user_config_dir()
        self._state_file = state_file or (cfg_dir / "plugins_state.json")
        default_dirs = [
            Path(__file__).resolve().parents[5] / "plugins",
            cfg_dir / "plugins",
        ]
        # The installed Studio starts Python with -P: no code may come from the current folder,
        # which can be any folder the user happened to be in
        if not sys.flags.safe_path:
            default_dirs.insert(0, Path.cwd() / "plugins")
        self._search_dirs = search_dirs if search_dirs is not None else default_dirs
        self._records: dict[str, LoadedPluginRecord] = {}
        self._context_factory: Callable[[str], StudioExtensionContext] | None = None
        self.commands: dict[str, CommandContribution] = {}
        self.sidebars: dict[str, SidebarContribution] = {}

    def _load_enabled_map(self) -> dict[str, bool]:
        if not self._state_file.exists():
            return {}
        try:
            data = json.loads(self._state_file.read_text(encoding="utf-8"))
            return {str(k): bool(v) for k, v in data.items()}
        except (OSError, ValueError):
            return {}

    def _save_enabled_map(self) -> None:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        state = {pid: rec.enabled for pid, rec in self._records.items()}
        self._state_file.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

    def discover(self) -> list[LoadedPluginRecord]:
        """Scan plugin directories and Python entry_points for VisualPy extensions."""
        enabled_map = self._load_enabled_map()

        for base_dir in self._search_dirs:
            if not base_dir.exists() or not base_dir.is_dir():
                continue
            for manifest_path in sorted(base_dir.glob("*/plugin.toml")):
                try:
                    manifest = PluginManifest.from_toml(manifest_path)
                except (OSError, ValueError, KeyError):
                    continue
                if manifest.id not in self._records:
                    enabled = enabled_map.get(manifest.id, manifest.enabled_by_default)
                    self._records[manifest.id] = LoadedPluginRecord(
                        manifest=manifest, enabled=enabled
                    )

        # Also support pip/uv-installed packages declaring `[project.entry-points."visualpy.plugins"]`
        for ep in importlib.metadata.entry_points(group="visualpy.plugins"):
            if ep.name not in self._records:
                manifest = PluginManifest(
                    id=ep.name,
                    name=ep.name.replace("_", " ").title(),
                    entry_point=ep.value,
                    plugin_dir=None,
                )
                enabled = enabled_map.get(manifest.id, True)
                self._records[manifest.id] = LoadedPluginRecord(manifest=manifest, enabled=enabled)

        return self.list_plugins()

    def list_plugins(self) -> list[LoadedPluginRecord]:
        return list(self._records.values())

    def bind_host(self, context_factory: Callable[[str], StudioExtensionContext]) -> None:
        self._context_factory = context_factory

    def activate_enabled_plugins(self) -> None:
        for pid, rec in self._records.items():
            if rec.enabled and not rec.active:
                self._activate_single(pid)
        self.plugins_changed.emit()

    def set_plugin_enabled(self, plugin_id: str, enabled: bool) -> None:
        rec = self._records.get(plugin_id)
        if rec is None or rec.enabled == enabled:
            return
        rec.enabled = enabled
        if enabled:
            self._activate_single(plugin_id)
        else:
            self._deactivate_single(plugin_id)
        self._save_enabled_map()
        self.plugins_changed.emit()

    def _activate_single(self, plugin_id: str) -> bool:
        rec = self._records.get(plugin_id)
        if rec is None or self._context_factory is None:
            return False
        rec.error = ""
        ctx: StudioExtensionContext | None = None
        try:
            activate_fn, deactivate_fn = self._resolve_callable(rec.manifest)
            ctx = self._context_factory(plugin_id)
            activate_fn(ctx)
            rec.context = ctx
            rec.deactivate_fn = deactivate_fn
            rec.active = True
            return True
        except Exception as exc:  # noqa: BLE001 — Isolate faulty third-party plugin cleanly
            rec.error = str(exc) or type(exc).__name__
            rec.active = False
            self._remove_contributions(plugin_id, ctx)
            return False

    def _deactivate_single(self, plugin_id: str) -> None:
        rec = self._records.get(plugin_id)
        if rec is None or not rec.active:
            return
        if rec.deactivate_fn is not None:
            try:
                rec.deactivate_fn()
            except Exception as exc:  # noqa: BLE001
                rec.error = str(exc)
        self._remove_contributions(plugin_id, rec.context)
        rec.context = None
        rec.deactivate_fn = None
        rec.active = False

    def _remove_contributions(self, plugin_id: str, ctx: StudioExtensionContext | None) -> None:
        if ctx is not None:
            try:
                ctx.dispose()
            except Exception as exc:  # noqa: BLE001 — a faulty cleanup must not block Studio
                self._records[plugin_id].error = str(exc)
        self.commands = {cid: c for cid, c in self.commands.items() if c.plugin_id != plugin_id}
        self.sidebars = {sid: s for sid, s in self.sidebars.items() if s.plugin_id != plugin_id}

    def _resolve_callable(
        self, manifest: PluginManifest
    ) -> tuple[Callable[[StudioExtensionContext], Any], Callable[[], Any] | None]:
        mod_part, _, func_part = manifest.entry_point.partition(":")
        func_name = func_part or "activate"

        if manifest.plugin_dir is not None:
            py_file = manifest.plugin_dir / f"{mod_part.replace('.', '/')}.py"
            spec = importlib.util.spec_from_file_location(f"vpy_plugin_{manifest.id}", py_file)
            if spec is None or spec.loader is None:
                raise ImportError(f"Cannot load plugin module: {py_file}")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        else:
            module = importlib.import_module(mod_part)

        activate_fn = getattr(module, func_name)
        deactivate_fn = getattr(module, "deactivate", None)
        return activate_fn, deactivate_fn
