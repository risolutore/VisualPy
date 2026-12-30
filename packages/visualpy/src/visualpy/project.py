"""Project manifest (visualpy.toml) and Nuitka/frozen-safe asset resolution."""

from __future__ import annotations

import json
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from visualpy.fileio import atomic_write_text, is_project_relative


def get_runtime_base_dir(anchor_file: str | Path | None = None) -> Path:
    """Resolve the base directory reliably in normal Python and Nuitka/frozen builds."""
    if getattr(sys, "frozen", False) or "__compiled__" in globals():
        # Bundled data files live next to the *unpacked* modules. In onefile mode that is a
        # temporary folder, not the folder of the .exe (sys.argv[0]). The anchor source file
        # itself does not exist in a compiled build, only its folder does.
        if anchor_file is not None:
            anchor_dir = Path(anchor_file).resolve().parent
            if anchor_dir.is_dir():
                return anchor_dir
        bundle_dir = Path(__file__).resolve().parent.parent
        if bundle_dir.is_dir():
            return bundle_dir
        exe_dir = Path(sys.argv[0]).resolve().parent
        if exe_dir.exists():
            return exe_dir
    if anchor_file is not None:
        anchor_path = Path(anchor_file).resolve()
        return anchor_path.parent if anchor_path.is_file() else anchor_path
    return Path.cwd()


@dataclass
class VisualPyProject:
    """Represents a managed VisualPy project directory and its visualpy.toml manifest."""

    name: str = "MyVisualPyApp"
    version: str = "0.1.0"
    author: str = ""
    entry_script: str = "main.py"
    main_form: str = "main_window.vpy.json"
    window_class: str = "MainWindow"
    assets_dir: str = "assets"
    icon: str = ""
    windowed: bool = True
    extra_packages: list[str] = field(default_factory=list)
    project_dir: Path = field(default_factory=Path.cwd)

    @property
    def manifest_path(self) -> Path:
        return self.project_dir / "visualpy.toml"

    @property
    def entry_script_path(self) -> Path:
        return self.project_dir / self.entry_script

    @property
    def main_form_path(self) -> Path:
        return self.project_dir / self.main_form

    @property
    def assets_path(self) -> Path:
        return self.project_dir / self.assets_dir

    def asset(self, relative_path: str) -> Path:
        """Resolve an asset file safely across dev mode and compiled Nuitka builds."""
        return (self.assets_path / relative_path).resolve()

    def to_toml(self) -> str:
        def _esc(val: str) -> str:
            # JSON string escapes are a subset of TOML basic-string escapes (except raw DEL).
            return json.dumps(val, ensure_ascii=False)[1:-1].replace("\x7f", "\\u007f")

        pkgs = ", ".join(f'"{_esc(p)}"' for p in self.extra_packages)
        lines = [
            "[project]",
            f'name = "{_esc(self.name)}"',
            f'version = "{_esc(self.version)}"',
            f'author = "{_esc(self.author)}"',
            f'entry_script = "{_esc(self.entry_script)}"',
            f'main_form = "{_esc(self.main_form)}"',
            f'window_class = "{_esc(self.window_class)}"',
            f'assets_dir = "{_esc(self.assets_dir)}"',
            "",
            "[build]",
            f'icon = "{_esc(self.icon)}"',
            f"windowed = {'true' if self.windowed else 'false'}",
            f"extra_packages = [{pkgs}]",
            "",
        ]
        return "\n".join(lines)

    def save(self, target_dir: str | Path | None = None) -> Path:
        if target_dir is not None:
            self.project_dir = Path(target_dir).resolve()
        self.project_dir.mkdir(parents=True, exist_ok=True)
        self.assets_path.mkdir(parents=True, exist_ok=True)
        if not self._manifest_is_current():
            atomic_write_text(self.manifest_path, self.to_toml())
        return self.manifest_path

    def _manifest_is_current(self) -> bool:
        """True if the file already holds these values: keeps the user's comments and extra keys."""
        try:
            on_disk = VisualPyProject.load(self.project_dir)
        except (OSError, ValueError):
            return False
        return on_disk.to_toml() == self.to_toml()

    @classmethod
    def load(cls, path_or_dir: str | Path) -> VisualPyProject:
        target = Path(path_or_dir).resolve()
        manifest = target / "visualpy.toml" if target.is_dir() else target
        raw = tomllib.loads(manifest.read_text(encoding="utf-8"))
        proj = raw.get("project", {})
        build = raw.get("build", {})
        assets_dir = str(proj.get("assets_dir", "assets"))
        if not is_project_relative(assets_dir):
            raise ValueError(f"assets_dir must be inside the project folder: '{assets_dir}'")
        return cls(
            name=str(proj.get("name", "MyVisualPyApp")),
            version=str(proj.get("version", "0.1.0")),
            author=str(proj.get("author", "")),
            entry_script=str(proj.get("entry_script", "main.py")),
            main_form=str(proj.get("main_form", "main_window.vpy.json")),
            window_class=str(proj.get("window_class", "MainWindow")),
            assets_dir=assets_dir,
            icon=str(build.get("icon", "")),
            windowed=bool(build.get("windowed", True)),
            extra_packages=[str(p) for p in build.get("extra_packages", [])],
            project_dir=manifest.parent,
        )
