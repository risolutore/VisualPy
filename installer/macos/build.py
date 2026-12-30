"""Builds VisualPy.app and the disk image that contains it.

    uv run python installer/macos/build.py

The result goes to dist/. It must run on macOS with the Command Line Tools, and it works only on
Macs with the same processor as the one that builds it.
"""

from __future__ import annotations

import platform
import plistlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from common import DIST, ROOT, build_runtime, copy_licenses, remove, run
from visualpy_studio import __version__
from visualpy_studio.ui.app_icon import emblem_image

WORK = ROOT / "build" / "macos"
IMAGE = WORK / "image"  # What the user sees after opening the disk image
APP = IMAGE / "VisualPy.app"
CONTENTS = APP / "Contents"
MINIMUM_MACOS = "13.0"  # Required by PySide6


def build_icon() -> None:
    iconset = WORK / "visualpy.iconset"
    remove(iconset)
    iconset.mkdir(parents=True)
    for size in (16, 32, 128, 256, 512):
        emblem_image(size).save(str(iconset / f"icon_{size}x{size}.png"))
        emblem_image(size * 2).save(str(iconset / f"icon_{size}x{size}@2x.png"))
    run("iconutil", "-c", "icns", iconset, "-o", CONTENTS / "Resources" / "visualpy.icns")


def build_launcher(runtime: Path) -> None:
    library = next(runtime.glob("lib/libpython3.*.dylib"))
    # uv writes its own absolute path into the library
    run("install_name_tool", "-id", f"@rpath/{library.name}", library)
    run("codesign", "--force", "--sign", "-", library)
    include = next(runtime.glob("include/python3.*"))
    run("clang", "-Os", "-Wall", "-Wextra", f"-mmacosx-version-min={MINIMUM_MACOS}",
        f"-I{include}", HERE / "launcher.c", library,
        "-Wl,-rpath,@executable_path/../Resources/visualpy-runtime/lib",
        "-o", CONTENTS / "MacOS" / "VisualPy")  # fmt: skip


def main() -> None:
    remove(IMAGE)
    for folder in ("MacOS", "Resources"):
        (CONTENTS / folder).mkdir(parents=True)
    DIST.mkdir(exist_ok=True)

    runtime = build_runtime(WORK, CONTENTS / "Resources")
    copy_licenses(CONTENTS / "Resources")
    build_icon()
    build_launcher(runtime)
    info = {
        "CFBundleIdentifier": "io.github.risolutore.visualpy",
        "CFBundleName": "VisualPy Studio",
        "CFBundleDisplayName": "VisualPy Studio",
        "CFBundleExecutable": "VisualPy",
        "CFBundleIconFile": "visualpy",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": __version__,
        "CFBundleVersion": __version__,
        "LSMinimumSystemVersion": MINIMUM_MACOS,
        "LSApplicationCategoryType": "public.app-category.developer-tools",
        "NSHighResolutionCapable": True,
    }
    (CONTENTS / "Info.plist").write_bytes(plistlib.dumps(info))

    # A local signature without an identity: free, and Apple processors run nothing without it
    run("codesign", "--force", "--sign", "-", APP)
    run("codesign", "--verify", "--strict", APP)

    (IMAGE / "Applications").symlink_to("/Applications")
    target = DIST / f"VisualPy-{__version__}-macos-{platform.machine()}.dmg"
    run("hdiutil", "create", "-volname", "VisualPy Studio", "-srcfolder", IMAGE,
        "-ov", "-format", "ULFO", target)  # fmt: skip


if __name__ == "__main__":
    main()
