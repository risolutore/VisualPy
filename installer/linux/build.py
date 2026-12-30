"""Builds the VisualPy Studio AppImage, one file that runs on most Linux distributions.

    uv run python installer/linux/build.py

The result goes to dist/. It must run on Linux, x86_64.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from common import DIST, ROOT, build_runtime, copy_licenses, download, remove, run
from visualpy_studio import __version__
from visualpy_studio.ui.app_icon import emblem_image

WORK = ROOT / "build" / "linux"
APP = WORK / "VisualPy.AppDir"

APPIMAGE = "https://github.com/AppImage"
TOOL = (
    f"{APPIMAGE}/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage",
    "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0",
)
# The part that opens the AppImage on the user's computer. It needs no libfuse2.
LOADER = (
    f"{APPIMAGE}/type2-runtime/releases/download/20251108/runtime-x86_64",
    "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d",
)


def main() -> None:
    remove(APP)
    APP.mkdir(parents=True)
    DIST.mkdir(exist_ok=True)

    build_runtime(WORK, APP)
    copy_licenses(APP)
    shutil.copy2(HERE / "visualpy.desktop", APP)
    shutil.copy2(HERE / "AppRun", APP)
    (APP / "AppRun").chmod(0o755)
    emblem_image(256).save(str(APP / "visualpy.png"))

    tool = download(*TOOL, WORK / "appimagetool.AppImage")
    tool.chmod(0o755)
    loader = download(*LOADER, WORK / "appimage-loader")
    target = DIST / f"VisualPy-{__version__}-linux-x86_64.AppImage"
    env = os.environ | {"ARCH": "x86_64", "APPIMAGE_EXTRACT_AND_RUN": "1"}
    run(tool, "--no-appstream", "--runtime-file", loader, APP, target, env=env)


if __name__ == "__main__":
    main()
