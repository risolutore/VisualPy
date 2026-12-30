"""Modern VS Code / JetBrains Islands-inspired UI stylesheet for VisualPy Studio."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

_ARROWS_DIR = Path(__file__).resolve().parent / "arrows"


def apply_studio_ide_theme(app: QApplication, dark: bool = True) -> None:
    """Apply a modern, flat, border-refined IDE design system to VisualPy Studio."""
    app.setStyle("Fusion")

    if dark:
        tokens = {
            "bg_root": "#131417",
            "bg_activity": "#18191D",
            "bg_sidebar": "#1C1D22",
            "bg_surface": "#23252B",
            "bg_editor": "#16171B",
            "bg_hover": "#2B2E37",
            "bg_selected": "#2563EB",
            "bg_selected_subtle": "rgba(59, 130, 246, 0.18)",
            "border": "#2D3039",
            "border_focus": "#3B82F6",
            "text_main": "#F3F4F6",
            "text_muted": "#9CA3AF",
            "accent": "#3B82F6",
            "accent_hover": "#2563EB",
            "run_bg": "#16A34A",
            "run_hover": "#15803D",
            "scrollbar": "#383C47",
            "scrollbar_hover": "#4E5463",
        }
    else:
        tokens = {
            "bg_root": "#F3F4F6",
            "bg_activity": "#E5E7EB",
            "bg_sidebar": "#F9FAFB",
            "bg_surface": "#FFFFFF",
            "bg_editor": "#FFFFFF",
            "bg_hover": "#E5E7EB",
            "bg_selected": "#2563EB",
            "bg_selected_subtle": "rgba(37, 99, 235, 0.12)",
            "border": "#E2E5EC",
            "border_focus": "#2563EB",
            "text_main": "#111827",
            "text_muted": "#6B7280",
            "accent": "#2563EB",
            "accent_hover": "#1D4ED8",
            "run_bg": "#16A34A",
            "run_hover": "#15803D",
            "scrollbar": "#CBD5E1",
            "scrollbar_hover": "#94A3B8",
        }

    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(tokens["bg_sidebar"]))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(tokens["text_main"]))
    pal.setColor(QPalette.ColorRole.Base, QColor(tokens["bg_editor"]))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(tokens["bg_sidebar"]))
    pal.setColor(QPalette.ColorRole.Text, QColor(tokens["text_main"]))
    pal.setColor(QPalette.ColorRole.Button, QColor(tokens["bg_surface"]))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(tokens["text_main"]))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(tokens["text_muted"]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(tokens["accent"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    app.setPalette(pal)

    # A styled spin box loses its native arrows, and Qt stylesheets draw them only from files
    theme = "dark" if dark else "light"
    arrow_up = (_ARROWS_DIR / f"up_{theme}.svg").as_posix()
    arrow_down = (_ARROWS_DIR / f"down_{theme}.svg").as_posix()

    qss = f"""
    /* --- Global Typography & Surfaces --- */
    QMainWindow {{
        background-color: {tokens["bg_root"]};
        color: {tokens["text_main"]};
    }}

    /* --- Menu Bar & Menus --- */
    QMenuBar {{
        background-color: {tokens["bg_activity"]};
        color: {tokens["text_main"]};
        border-bottom: 1px solid {tokens["border"]};
        padding: 2px 6px;
        font-size: 13px;
    }}
    QMenuBar::item {{
        padding: 5px 10px;
        border-radius: 5px;
        background: transparent;
    }}
    QMenuBar::item:selected {{
        background-color: {tokens["bg_hover"]};
    }}
    QMenu {{
        background-color: {tokens["bg_surface"]};
        color: {tokens["text_main"]};
        border: 1px solid {tokens["border"]};
        border-radius: 8px;
        padding: 6px;
    }}
    QMenu::item {{
        padding: 6px 26px 6px 12px;
        border-radius: 5px;
    }}
    QMenu::item:selected {{
        background-color: {tokens["accent"]};
        color: #FFFFFF;
    }}
    QMenu::separator {{
        height: 1px;
        background: {tokens["border"]};
        margin: 5px 8px;
    }}

    /* --- Modern Top Header Bar --- */
    QWidget#vpyHeaderBar {{
        background-color: {tokens["bg_activity"]};
        border-bottom: 1px solid {tokens["border"]};
    }}
    QWidget#vpySegmentedPill {{
        background-color: {tokens["bg_root"]};
        border: 1px solid {tokens["border"]};
        border-radius: 8px;
    }}
    QToolButton[vpyRole="segment"] {{
        background: transparent;
        color: {tokens["text_muted"]};
        border: none;
        border-radius: 6px;
        padding: 5px 12px;
        font-weight: 600;
        font-size: 12px;
    }}
    QToolButton[vpyRole="segment"]:hover {{
        color: {tokens["text_main"]};
    }}
    QToolButton[vpyRole="segment"]:checked {{
        background-color: {tokens["bg_surface"]};
        color: {tokens["text_main"]};
        border: 1px solid {tokens["border"]};
    }}

    QToolButton[vpyRole="iconBtn"] {{
        background: transparent;
        border: 1px solid transparent;
        border-radius: 6px;
        padding: 5px;
    }}
    QToolButton[vpyRole="iconBtn"]:hover {{
        background-color: {tokens["bg_hover"]};
        border-color: {tokens["border"]};
    }}
    QToolButton[vpyRole="iconBtn"]:disabled {{
        opacity: 0.35;
    }}

    QPushButton[vpyRole="runBtn"] {{
        background-color: {tokens["run_bg"]};
        color: #FFFFFF;
        border: none;
        border-radius: 6px;
        padding: 6px 14px;
        font-weight: 600;
        font-size: 12px;
    }}
    QPushButton[vpyRole="runBtn"]:hover {{
        background-color: {tokens["run_hover"]};
    }}
    QPushButton[vpyRole="runBtn"]:disabled {{
        background-color: {tokens["bg_surface"]};
        color: {tokens["text_muted"]};
    }}

    QPushButton[vpyRole="toolbarBtn"] {{
        background-color: {tokens["bg_surface"]};
        color: {tokens["text_main"]};
        border: 1px solid {tokens["border"]};
        border-radius: 6px;
        padding: 5px 11px;
        font-weight: 500;
        font-size: 12px;
    }}
    QPushButton[vpyRole="toolbarBtn"]:hover {{
        background-color: {tokens["bg_hover"]};
    }}

    /* --- VS Code-style Left Activity Bar --- */
    QWidget#vpyActivityBar {{
        background-color: {tokens["bg_activity"]};
        border-right: 1px solid {tokens["border"]};
    }}
    QToolButton[vpyRole="activityBtn"] {{
        background: transparent;
        border: none;
        border-left: 3px solid transparent;
        border-radius: 0px;
        padding: 10px 0px;
    }}
    QToolButton[vpyRole="activityBtn"]:hover {{
        background-color: {tokens["bg_hover"]};
    }}
    QToolButton[vpyRole="activityBtn"]:checked {{
        border-left: 3px solid {tokens["accent"]};
        background-color: {tokens["bg_sidebar"]};
    }}

    /* --- Sidebars, Panels & Splitters --- */
    QWidget[vpyRole="sidebarPanel"] {{
        background-color: {tokens["bg_sidebar"]};
    }}
    QSplitter::handle {{
        background-color: {tokens["border"]};
    }}
    QSplitter::handle:horizontal {{
        width: 1px;
    }}
    QSplitter::handle:vertical {{
        height: 1px;
    }}

    /* --- Trees (Toolbox & Hierarchy) --- */
    QTreeWidget {{
        background-color: {tokens["bg_sidebar"]};
        border: 1px solid {tokens["border"]};
        border-radius: 8px;
        padding: 4px;
        outline: none;
        font-size: 12.5px;
    }}
    QTreeWidget::item {{
        padding: 5px 6px;
        border-radius: 5px;
        margin: 1px 2px;
    }}
    QTreeWidget::item:hover {{
        background-color: {tokens["bg_hover"]};
    }}
    QTreeWidget::item:selected {{
        background-color: {tokens["bg_selected_subtle"]};
        color: {tokens["text_main"]};
        border: 1px solid {tokens["border_focus"]};
    }}

    /* --- Modern Flat Section Cards (Replaces retro 3D QGroupBox!) --- */
    QGroupBox[vpyInspectorCard="true"] {{
        background-color: {tokens["bg_surface"]};
        border: 1px solid {tokens["border"]};
        border-radius: 8px;
        margin-top: 10px;
        padding-top: 18px;
        font-weight: 700;
        font-size: 11.5px;
        color: {tokens["text_muted"]};
    }}
    QGroupBox[vpyInspectorCard="true"]::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 10px;
        top: 2px;
        padding: 0px 4px;
        color: {tokens["text_muted"]};
    }}

    /* --- Modern Tabs (Inspector) --- */
    QTabWidget#vpyInspectorTabs::pane {{
        border: none;
        background: transparent;
    }}
    QTabWidget#vpyInspectorTabs > QTabBar::tab {{
        background: transparent;
        color: {tokens["text_muted"]};
        padding: 7px 14px;
        border: none;
        border-bottom: 2px solid transparent;
        font-weight: 600;
        font-size: 12.5px;
    }}
    QTabWidget#vpyInspectorTabs > QTabBar::tab:hover {{
        color: {tokens["text_main"]};
    }}
    QTabWidget#vpyInspectorTabs > QTabBar::tab:selected {{
        color: {tokens["accent"]};
        border-bottom: 2px solid {tokens["accent"]};
    }}

    /* --- Inputs inside Studio Sidebars & Dialogs --- */
    QWidget[vpyRole="sidebarPanel"] QLineEdit,
    QWidget[vpyRole="sidebarPanel"] QSpinBox,
    QWidget[vpyRole="sidebarPanel"] QDoubleSpinBox,
    QWidget[vpyRole="sidebarPanel"] QComboBox,
    QWidget#vpyHeaderBar QComboBox,
    QDialog QLineEdit,
    QDialog QComboBox {{
        background-color: {tokens["bg_root"]};
        color: {tokens["text_main"]};
        border: 1px solid {tokens["border"]};
        border-radius: 6px;
        padding: 5px 8px;
        min-height: 20px;
    }}
    QWidget[vpyRole="sidebarPanel"] QLineEdit:focus,
    QWidget[vpyRole="sidebarPanel"] QSpinBox:focus,
    QWidget[vpyRole="sidebarPanel"] QDoubleSpinBox:focus,
    QWidget[vpyRole="sidebarPanel"] QComboBox:focus,
    QDialog QLineEdit:focus {{
        border: 1px solid {tokens["border_focus"]};
    }}

    QWidget[vpyRole="sidebarPanel"] QAbstractSpinBox {{
        padding-right: 24px;
    }}
    QWidget[vpyRole="sidebarPanel"] QAbstractSpinBox::up-button,
    QWidget[vpyRole="sidebarPanel"] QAbstractSpinBox::down-button {{
        subcontrol-origin: border;
        width: 20px;
        border: none;
        border-left: 1px solid {tokens["border"]};
        background: transparent;
    }}
    QWidget[vpyRole="sidebarPanel"] QAbstractSpinBox::up-button {{
        subcontrol-position: top right;
        border-top-right-radius: 5px;
        margin: 1px 1px 0px 0px;
    }}
    QWidget[vpyRole="sidebarPanel"] QAbstractSpinBox::down-button {{
        subcontrol-position: bottom right;
        border-bottom-right-radius: 5px;
        margin: 0px 1px 1px 0px;
    }}
    QWidget[vpyRole="sidebarPanel"] QAbstractSpinBox::up-button:hover,
    QWidget[vpyRole="sidebarPanel"] QAbstractSpinBox::down-button:hover {{
        background-color: {tokens["bg_hover"]};
    }}
    QWidget[vpyRole="sidebarPanel"] QAbstractSpinBox::up-arrow {{
        image: url("{arrow_up}");
        width: 10px;
        height: 10px;
    }}
    QWidget[vpyRole="sidebarPanel"] QAbstractSpinBox::down-arrow {{
        image: url("{arrow_down}");
        width: 10px;
        height: 10px;
    }}

    /* --- Code Editor & Output Console --- */
    QPlainTextEdit#vpyCodeEditor,
    QPlainTextEdit#vpyConsoleLog {{
        background-color: {tokens["bg_editor"]};
        color: {tokens["text_main"]};
        border: none;
        selection-background-color: {tokens["accent"]};
        selection-color: #FFFFFF;
    }}
    QScrollArea#vpyCanvasScroll {{
        background-color: {tokens["bg_root"]};
        border: none;
    }}
    QWidget#vpyCanvasBackdrop {{
        background-color: {tokens["bg_root"]};
    }}

    /* --- Sleek Draggable Modern Scrollbars --- */
    QScrollBar:vertical {{
        background-color: {tokens["bg_editor"]};
        border: none;
        width: 14px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background-color: {tokens["scrollbar"]};
        min-height: 36px;
        border-radius: 4px;
        margin: 2px 3px 2px 2px;
    }}
    QScrollBar::handle:vertical:hover {{
        background-color: {tokens["scrollbar_hover"]};
    }}
    QScrollBar::handle:vertical:pressed {{
        background-color: {tokens["accent"]};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
        width: 0px;
        border: none;
        background: none;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none;
    }}
    QScrollBar:horizontal {{
        background-color: {tokens["bg_editor"]};
        border: none;
        height: 14px;
        margin: 0px;
    }}
    QScrollBar::handle:horizontal {{
        background-color: {tokens["scrollbar"]};
        min-width: 36px;
        border-radius: 4px;
        margin: 2px 2px 3px 2px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background-color: {tokens["scrollbar_hover"]};
    }}
    QScrollBar::handle:horizontal:pressed {{
        background-color: {tokens["accent"]};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
        height: 0px;
        border: none;
        background: none;
    }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: none;
    }}

    /* --- Status Bar --- */
    QStatusBar {{
        background-color: {tokens["bg_activity"]};
        color: {tokens["text_muted"]};
        border-top: 1px solid {tokens["border"]};
        font-size: 12px;
    }}

    /* --- Semantic Action Buttons --- */
    QPushButton[vpyVariant="primary"] {{
        background-color: {tokens["accent"]};
        color: #FFFFFF;
        border: none;
        border-radius: 6px;
        padding: 6px 12px;
        font-weight: 600;
    }}
    QPushButton[vpyVariant="primary"]:hover {{
        background-color: {tokens["accent_hover"]};
    }}
    QLabel[vpyVariant="subtitle"] {{
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 0.2px;
    }}
    QLabel[vpyVariant="muted"] {{
        color: {tokens["text_muted"]};
        font-size: 11.5px;
    }}
    """
    app.setStyleSheet(qss)
