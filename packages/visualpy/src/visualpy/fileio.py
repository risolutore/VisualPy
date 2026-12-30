"""Crash-safe file writing shared by the runtime and Studio."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath


def atomic_write_text(path: str | Path, text: str) -> None:
    """Write `text` as UTF-8 so that a crash never leaves a truncated file behind."""
    target = Path(path).resolve()
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        if target.exists():
            tmp.chmod(target.stat().st_mode)
        elif os.name == "posix":
            tmp.chmod(0o644)
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def is_project_relative(source: str) -> bool:
    """True for a plain path below the project folder, judged from the text alone.

    Forms and manifests may come from someone else. On Windows merely looking up a network path
    (`\\\\server\\share`) sends the user's credentials, so it must be refused before any access.
    """
    windows = PureWindowsPath(source)
    return not (
        windows.drive
        or windows.root
        or PurePosixPath(source).is_absolute()
        or ".." in windows.parts
    )


def resolve_project_file(source: str, project_dir: Path | None) -> Path | None:
    """Locate a file named by a form, or None if it is not inside the project folder."""
    if project_dir is None or not source or not is_project_relative(source):
        return None
    path = (project_dir / source).resolve()
    return path if path.is_relative_to(project_dir.resolve()) else None
