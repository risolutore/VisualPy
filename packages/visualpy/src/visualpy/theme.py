"""Cross-platform native styling and Light/Dark color scheme adaptation for VisualPy."""

from __future__ import annotations

import platform

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication, QStyleFactory, QWidget


def detect_preferred_qt_style() -> str | None:
    """Pick the best native or OS-consistent Qt style available on the host OS."""
    available = {k.lower(): k for k in QStyleFactory.keys()}  # noqa: SIM118
    system = platform.system()
    if system == "Windows":
        if "windows11" in available:
            return available["windows11"]
        if "windowsvista" in available:
            return available["windowsvista"]
    elif system == "Darwin":
        if "macos" in available:
            return available["macos"]
    else:
        # On Linux, KDE Breeze if installed looks native; otherwise Fusion handles
        # dark/light palettes cleanly across GNOME/Wayland/X11.
        if "breeze" in available:
            return available["breeze"]
        if "fusion" in available:
            return available["fusion"]
    return available.get("fusion")


def build_palette(dark: bool) -> QPalette:
    """Construct a clean, modern HIG-aligned QPalette for Light or Dark mode."""
    palette = QPalette()
    if dark:
        bg = QColor("#1E1F22")
        surface = QColor("#2B2D30")
        alt_surface = QColor("#252629")
        text = QColor("#E8EAED")
        muted = QColor("#9AA0A6")
        accent = QColor("#3B82F6")
        accent_text = QColor("#FFFFFF")
        button = QColor("#323438")
    else:
        bg = QColor("#F5F6F8")
        surface = QColor("#FFFFFF")
        alt_surface = QColor("#EEF0F4")
        text = QColor("#1F2328")
        muted = QColor("#656D76")
        accent = QColor("#2563EB")
        accent_text = QColor("#FFFFFF")
        button = QColor("#FFFFFF")

    palette.setColor(QPalette.ColorRole.Window, bg)
    palette.setColor(QPalette.ColorRole.WindowText, text)
    palette.setColor(QPalette.ColorRole.Base, surface)
    palette.setColor(QPalette.ColorRole.AlternateBase, alt_surface)
    palette.setColor(QPalette.ColorRole.ToolTipBase, surface)
    palette.setColor(QPalette.ColorRole.ToolTipText, text)
    palette.setColor(QPalette.ColorRole.Text, text)
    palette.setColor(QPalette.ColorRole.PlaceholderText, muted)
    palette.setColor(QPalette.ColorRole.Button, button)
    palette.setColor(QPalette.ColorRole.ButtonText, text)
    palette.setColor(QPalette.ColorRole.BrightText, QColor("#EF4444"))
    palette.setColor(QPalette.ColorRole.Highlight, accent)
    palette.setColor(QPalette.ColorRole.HighlightedText, accent_text)
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, muted)
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, muted)
    return palette


VARIANT_STYLESHEET = """
QPushButton[vpyVariant="primary"] {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
}
QPushButton[vpyVariant="primary"]:hover {
    background-color: #1D4ED8;
}
QPushButton[vpyVariant="primary"]:disabled {
    background-color: #93C5FD;
    border-color: #93C5FD;
}
QPushButton[vpyVariant="danger"] {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #B91C1C;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
}
QPushButton[vpyVariant="danger"]:hover {
    background-color: #B91C1C;
}
QLabel[vpyVariant="title"] {
    font-size: 18px;
    font-weight: 700;
}
QLabel[vpyVariant="subtitle"] {
    font-size: 14px;
    font-weight: 600;
}
QLabel[vpyVariant="muted"] {
    color: #6B7280;
    font-size: 12px;
}
"""


def is_system_dark() -> bool:
    """Return True if the host OS is currently using a dark color scheme."""
    hints = QGuiApplication.styleHints()
    return hints.colorScheme() == Qt.ColorScheme.Dark


def apply_app_theme(app: QApplication, mode: str = "system") -> None:
    """Configure native OS style, Light/Dark color scheme, and semantic control variants."""
    normalized = mode.lower().strip()
    style_name = detect_preferred_qt_style()
    if style_name and platform.system() == "Linux":
        # Fusion on Linux ensures consistent Light/Dark switching across X11/Wayland
        app.setStyle("Fusion" if normalized in ("light", "dark") else style_name)
    elif style_name:
        app.setStyle(style_name)

    hints = QGuiApplication.styleHints()
    if hasattr(hints, "setColorScheme"):
        if normalized == "dark":
            hints.setColorScheme(Qt.ColorScheme.Dark)
        elif normalized == "light":
            hints.setColorScheme(Qt.ColorScheme.Light)
        else:
            hints.setColorScheme(Qt.ColorScheme.Unknown)

    if normalized == "dark":
        app.setPalette(build_palette(dark=True))
    elif normalized == "light":
        app.setPalette(build_palette(dark=False))
    elif platform.system() == "Linux":
        app.setPalette(build_palette(dark=is_system_dark()))

    if VARIANT_STYLESHEET.strip() not in app.styleSheet():
        app.setStyleSheet(app.styleSheet() + "\n" + VARIANT_STYLESHEET)


def refresh_widget_style(widget: QWidget) -> None:
    """Re-polish a widget after updating dynamic style properties."""
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()
