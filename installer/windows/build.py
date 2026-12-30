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
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from common import DIST, ROOT, RUNTIME_DIR, build_runtime, copy_licenses, remove, run
from visualpy_studio import __version__
from visualpy_studio.ui.app_icon import ico_bytes

WORK = ROOT / "build" / "windows"
APP = WORK / "app"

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

    remove(APP)
    APP.mkdir(parents=True)
    build_runtime(WORK, APP)
    build_launcher()
    copy_licenses(APP)

    if inno:
        run(inno, "/Qp", f"/DAppVersion={__version__}", f"/DAppDir={APP}",
            f"/DIconFile={WORK / 'visualpy.ico'}", f"/DRuntimeDir={RUNTIME_DIR}",
            f"/DOutputDir={DIST}", HERE / "visualpy.iss")  # fmt: skip


if __name__ == "__main__":
    main()
