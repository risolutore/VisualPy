"""Builds the VisualPy Studio app folder and its Windows installer.

    uv run --group installer python installer/windows/build.py

The app folder goes to build/windows/app and the installer to dist/. With `--app-only` the
installer is skipped, and Inno Setup 6 is not needed. The C compiler for VisualPy.exe comes from
the `installer` dependency group. If uv does not know the Python version below, use a newer one:
replace `uv run` with `uvx uv@latest run`.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from visualpy_studio import __version__
from visualpy_studio.ui.app_icon import ico_bytes

PYTHON_VERSION = "3.13.18"
UV = os.environ.get("UV", "uv")  # Set by `uv run` to the uv that is running this script
RUNTIME_DIR = "visualpy-runtime"  # Also named in launcher.c and visualpy.iss

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / "build" / "windows"
APP = WORK / "app"

# Needed to develop or debug Qt itself, never to run or compile a VisualPy project
UNUSED_QT_FILES = (
    "resources/*.debug.pak",
    "resources/*.debug.bin",
    "metatypes",
    "include",
    "typesystems",
    "glue",
)


def run(*cmd: str | Path, **kwargs) -> None:
    print("$", *cmd, flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kwargs)


def remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def build_runtime() -> None:
    """A complete, relocatable Python with the Studio and the packages locked in uv.lock."""
    pythons = WORK / "python"
    run(UV, "python", "install", PYTHON_VERSION, "--install-dir", pythons,
        "--no-bin", "--no-registry")  # fmt: skip
    source = next(pythons.glob(f"cpython-{PYTHON_VERSION}-windows-*"))
    runtime = APP / RUNTIME_DIR
    shutil.copytree(source, runtime)
    # Lets users add packages with `python -m pip install`: this Python belongs to VisualPy
    (runtime / "Lib" / "EXTERNALLY-MANAGED").unlink(missing_ok=True)
    python = runtime / "python.exe"

    requirements = WORK / "requirements.txt"
    run(UV, "export", "--frozen", "--no-dev", "--group", "bundle", "--no-emit-workspace",
        "--format", "requirements-txt", "--quiet", "--output-file", requirements, cwd=ROOT)  # fmt: skip
    wheels = WORK / "wheels"
    for package in ("visualpy", "visualpy-studio"):
        run(UV, "build", "--package", package, "--wheel", "--out-dir", wheels, cwd=ROOT)

    install = (UV, "pip", "install", "--python", python, "--link-mode", "copy")
    run(*install, "--require-hashes", "--requirements", requirements)
    run(*install, "--no-deps", *sorted(wheels.glob("*.whl")))

    pyside = runtime / "Lib" / "site-packages" / "PySide6"
    for pattern in UNUSED_QT_FILES:
        for path in pyside.glob(pattern):
            remove(path)
    # Compiled now, because the first start would otherwise be several seconds slower
    run(python, "-m", "compileall", "-q", "-j", "0", runtime / "Lib" / "site-packages")


RESOURCES = """\
1 ICON "visualpy.ico"
1 VERSIONINFO
FILEVERSION {numbers}
PRODUCTVERSION {numbers}
BEGIN
  BLOCK "StringFileInfo"
  BEGIN
    BLOCK "040904B0"
    BEGIN
      VALUE "FileDescription", "VisualPy Studio"
      VALUE "ProductName", "VisualPy Studio"
      VALUE "FileVersion", "{version}"
      VALUE "ProductVersion", "{version}"
      VALUE "OriginalFilename", "VisualPy.exe"
    END
  END
  BLOCK "VarFileInfo"
  BEGIN
    VALUE "Translation", 0x409, 0x4B0
  END
END
"""


def build_launcher() -> None:
    (WORK / "visualpy.ico").write_bytes(ico_bytes())
    numbers = ",".join((re.findall(r"\d+", __version__) + ["0"] * 4)[:4])
    script = WORK / "launcher.rc"
    script.write_text(RESOURCES.format(numbers=numbers, version=__version__), encoding="utf-8")
    zig = (sys.executable, "-m", "ziglang")
    run(*zig, "rc", "/:no-preprocess", script, WORK / "launcher.res", cwd=WORK)
    run(*zig, "cc", "-target", "x86_64-windows-gnu", "-municode", "-Wl,--subsystem,windows", "-Os", "-s",
        "-Wall", "-Wextra", HERE / "launcher.c", WORK / "launcher.res",
        "-o", APP / "VisualPy.exe")  # fmt: skip


def find_inno_setup() -> str:
    candidates = [shutil.which("iscc")]
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        if base := os.environ.get(variable):
            candidates += [
                f"{base}/Inno Setup 6/ISCC.exe",
                f"{base}/Programs/Inno Setup 6/ISCC.exe",
            ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise SystemExit("Inno Setup 6 not found: https://jrsoftware.org/isinfo.php")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build VisualPy Studio for Windows")
    parser.add_argument("--app-only", action="store_true", help="skip the installer")
    args = parser.parse_args()
    inno = None if args.app_only else find_inno_setup()

    for stale in (APP, WORK / "wheels"):
        remove(stale)
    APP.mkdir(parents=True)

    build_runtime()
    build_launcher()
    shutil.copytree(ROOT / "plugins", APP / "plugins", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(ROOT / "LICENSE", APP / "LICENSE.txt")
    shutil.copy2(HERE.parent / "THIRD_PARTY.md", APP / "THIRD_PARTY.md")
    shutil.copytree(HERE.parent / "licenses", APP / "licenses")

    if inno:
        run(inno, "/Qp", f"/DAppVersion={__version__}", f"/DAppDir={APP}",
            f"/DIconFile={WORK / 'visualpy.ico'}", f"/DRuntimeDir={RUNTIME_DIR}",
            f"/DOutputDir={ROOT / 'dist'}", HERE / "visualpy.iss")  # fmt: skip


if __name__ == "__main__":
    main()
