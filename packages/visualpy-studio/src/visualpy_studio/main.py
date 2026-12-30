"""CLI entry point for VisualPy Studio with progressive Splash Screen startup."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    # Prevent Qt6 + GNOME Wayland AT-SPI D-Bus 10-second synchronous timeout freeze
    # during rapid widget creation and drag-and-drop (override with VISUALPY_ACCESSIBILITY=1).
    if sys.platform.startswith("linux") and os.environ.get("VISUALPY_ACCESSIBILITY") != "1":
        os.environ["QT_ACCESSIBILITY"] = "0"

    parser = argparse.ArgumentParser(
        prog="visualpy-studio",
        description="VisualPy Studio — Modern Visual RAD IDE for Python desktop applications",
    )
    parser.add_argument(
        "project",
        nargs="?",
        default=None,
        help="Optional path to a VisualPy project directory or visualpy.toml",
    )
    parser.add_argument(
        "--lang",
        choices=("it", "en"),
        default=None,
        help="Force UI language ('it' or 'en')",
    )
    parser.add_argument(
        "--theme",
        choices=("dark", "light"),
        default="dark",
        help="Studio IDE theme ('dark' default, or 'light')",
    )
    parser.add_argument(
        "--no-splash",
        action="store_true",
        help="Disable startup splash screen",
    )
    parser.add_argument(
        "--editor",
        choices=("monaco", "classic"),
        default="monaco",
        help="Code editor component ('monaco' default, or the lightweight 'classic')",
    )
    args = parser.parse_args(argv)

    from PySide6.QtWidgets import QApplication

    from visualpy_studio import __version__
    from visualpy_studio.i18n import i18n, t
    from visualpy_studio.ui.app_icon import app_icon, set_windows_app_id
    from visualpy_studio.ui.splash import VisualPySplashScreen
    from visualpy_studio.ui.studio_theme import apply_studio_ide_theme

    if args.lang:
        i18n.language = args.lang

    if args.editor == "monaco":
        from visualpy_studio.editor.monaco import prepare_web_engine

        prepare_web_engine()  # Must run before the QApplication is created

    set_windows_app_id()
    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(sys.argv)
    app.setApplicationName("VisualPy Studio")
    app.setWindowIcon(app_icon())

    splash: VisualPySplashScreen | None = None
    if not args.no_splash:
        splash = VisualPySplashScreen(version=__version__, subtitle=t("splash.subtitle"))
        splash.show()
        splash.set_progress(0.20, t("splash.loading_theme"))

    apply_studio_ide_theme(app, dark=(args.theme != "light"))

    if splash is not None:
        splash.set_progress(0.55, t("splash.loading_modules"))

    # Lazy-import heavy Studio subsystems while Splash Screen is already visible on screen!
    from visualpy_studio.studio_window import StudioMainWindow

    if splash is not None:
        splash.set_progress(0.85, t("splash.loading_plugins"))

    proj_path = Path(args.project).resolve() if args.project else None
    win = StudioMainWindow(initial_project=proj_path, editor=args.editor)
    win.show()

    if splash is not None:
        splash.set_progress(1.0, t("status.ready"))
        splash.finish(win)

    return int(app.exec())


if __name__ == "__main__":
    raise SystemExit(main())
