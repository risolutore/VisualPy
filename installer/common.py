"""Steps shared by the installers of every operating system."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PYTHON_VERSION = "3.13.18"
UV = os.environ.get("UV", "uv")  # Set by `uv run` to the uv that is running this script
RUNTIME_DIR = "visualpy-runtime"  # Also named in the launchers and in visualpy.iss

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DIST = ROOT / "dist"

# Needed to develop or debug Qt itself, never to run or compile a VisualPy project
UNUSED_QT_FILES = (
    "**/*.debug.pak",
    "**/*.debug.bin",
    "**/metatypes",
    "include",
    "typesystems",
    "glue",
)


def run(*cmd: str | Path, **kwargs) -> None:
    print("$", *cmd, flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kwargs)


def remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def download(url: str, sha256: str, target: Path) -> Path:
    """Fetch a build tool and refuse it if it is not exactly the expected file."""
    if not target.exists():
        print("Downloading", url, flush=True)
        with urllib.request.urlopen(url) as response:
            target.write_bytes(response.read())
    if hashlib.sha256(target.read_bytes()).hexdigest() != sha256:
        target.unlink()
        raise SystemExit(f"Unexpected content: {url}")
    return target


def runtime_python(runtime: Path) -> Path:
    return runtime / ("python.exe" if sys.platform == "win32" else "bin/python3")


def build_runtime(work: Path, parent: Path) -> Path:
    """A complete, relocatable Python with the Studio and the packages locked in uv.lock."""
    pythons = work / "python"
    run(UV, "python", "install", PYTHON_VERSION, "--install-dir", pythons,
        "--no-bin", "--no-registry")  # fmt: skip
    source = next(p for p in pythons.glob(f"cpython-{PYTHON_VERSION}-*") if not p.is_symlink())
    runtime = parent / RUNTIME_DIR
    shutil.copytree(source, runtime, symlinks=True)
    python = runtime_python(runtime)
    stdlib = runtime / "Lib" if sys.platform == "win32" else next(runtime.glob("lib/python3.*"))
    site_packages = stdlib / "site-packages"
    # Lets users add packages with `python -m pip install`: this Python belongs to VisualPy
    (stdlib / "EXTERNALLY-MANAGED").unlink(missing_ok=True)

    requirements = work / "requirements.txt"
    run(UV, "export", "--frozen", "--no-dev", "--group", "bundle", "--no-emit-workspace",
        "--format", "requirements-txt", "--quiet", "--output-file", requirements, cwd=ROOT)  # fmt: skip
    wheels = work / "wheels"
    remove(wheels)
    for package in ("visualpy", "visualpy-studio"):
        run(UV, "build", "--package", package, "--wheel", "--out-dir", wheels, cwd=ROOT)

    install = (UV, "pip", "install", "--python", python, "--link-mode", "copy")
    run(*install, "--require-hashes", "--requirements", requirements)
    run(*install, "--no-deps", *sorted(wheels.glob("*.whl")))

    for pattern in UNUSED_QT_FILES:
        for path in list((site_packages / "PySide6").glob(pattern)):
            remove(path)
    # Compiled now, because the first start would otherwise be several seconds slower and, on
    # macOS, writing these files later would break the signature of the app. The files are never
    # compared with their sources, whose dates may change while they are copied.
    # The other copy of the same Python does it: this one would be replacing files it is using.
    run(runtime_python(source), "-W", "ignore", "-m", "compileall", "-q", "-f", "-j", "0",
        "--invalidation-mode", "unchecked-hash", stdlib)  # fmt: skip

    # Where the plugin manager of the Studio looks for the plugins shipped with it
    shutil.copytree(
        ROOT / "plugins",
        site_packages.parents[2] / "plugins",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return runtime


def copy_licenses(target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "LICENSE", target / "LICENSE.txt")
    shutil.copy2(HERE / "THIRD_PARTY.md", target / "THIRD_PARTY.md")
    shutil.copytree(HERE / "licenses", target / "licenses")
