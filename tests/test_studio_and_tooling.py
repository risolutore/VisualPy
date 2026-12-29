"""Automated tests for VisualPy Studio: AST round-trip, Smart Containers, Plugins, AI, i18n, Nuitka, and IDE UI."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QStyle,
    QStyleOptionSlider,
    QWidget,
)
from visualpy_studio.ai import (
    AISettings,
    ProviderPreset,
    query_ai_provider,
    register_custom_ai_provider,
)
from visualpy_studio.editor import ensure_event_handler
from visualpy_studio.i18n import i18n, t
from visualpy_studio.models import FormDocument
from visualpy_studio.plugins import PluginManager
from visualpy_studio.runner import build_nuitka_command
from visualpy_studio.studio_window import StudioMainWindow
from visualpy_studio.ui import VisualPySplashScreen, apply_studio_ide_theme, studio_icon


def test_ast_roundtrip_event_injection_is_idempotent() -> None:
    initial_code = """from visualpy import Window


class CalcWindow(Window):
    form = "main_window.vpy.json"

    def on_load(self) -> None:
        self.ready = True


if __name__ == "__main__":
    CalcWindow.run()
"""
    updated, line_no, handler = ensure_event_handler(
        source_code=initial_code,
        class_name="CalcWindow",
        control_id="btn_save",
        event_name="click",
    )
    assert handler == "on_btn_save_click"
    assert "from visualpy import Window, on_event" in updated
    assert '@on_event("btn_save.click")' in updated
    assert "def on_btn_save_click(self) -> None:" in updated
    assert updated.splitlines()[line_no - 1].strip() == "pass"
    assert updated.strip().endswith("CalcWindow.run()")

    updated_again, line_again, handler_again = ensure_event_handler(
        source_code=updated,
        class_name="CalcWindow",
        control_id="btn_save",
        event_name="click",
    )
    assert updated_again == updated
    assert line_again == line_no
    assert handler_again == handler


def test_smart_container_side_by_side_auto_row_and_undo() -> None:
    doc = FormDocument()
    first_id = doc.add_control("TextBox")
    assert len(doc.schema.root.children) == 1
    assert doc.schema.root.children[0].id == first_id

    second_id = doc.add_control("Button", target_id=first_id, zone="right")
    assert len(doc.schema.root.children) == 1
    auto_row = doc.schema.root.children[0]
    assert auto_row.type == "Row"
    assert [c.id for c in auto_row.children] == [first_id, second_id]

    doc.undo_stack.undo()
    assert len(doc.schema.root.children) == 1
    assert doc.schema.root.children[0].id == first_id

    doc.undo_stack.redo()
    assert doc.schema.root.children[0].type == "Row"


def test_bilingual_i18n_switching() -> None:
    i18n.language = "it"
    assert "Casella Strumenti" in t("palette.title")
    i18n.language = "en"
    assert "Toolbox" in t("palette.title")


def test_nuitka_command_generation(tmp_path: Path) -> None:
    doc = FormDocument()
    doc.create_new_project(tmp_path, "Inventory Manager")
    assert doc.project is not None
    sample_asset = doc.project.assets_path / "icon.txt"
    sample_asset.write_text("asset", encoding="utf-8")

    cmd = build_nuitka_command(doc.project, onefile=False)
    joined = " ".join(cmd)
    assert "-m nuitka" in joined
    assert "--standalone" in cmd
    assert "--enable-plugin=pyside6" in cmd
    assert any(
        arg.startswith("--include-data-files=") and "main_window.vpy.json" in arg for arg in cmd
    )
    assert any(arg.startswith("--include-data-dir=") and "assets" in arg for arg in cmd)


def test_ai_settings_and_custom_provider_dispatch(tmp_path: Path) -> None:
    cfg_file = tmp_path / "ai_settings.json"
    ollama_cfg = AISettings(
        provider="ollama",
        model="qwen2.5-coder:7b",
        base_url="http://localhost:11434/v1",
        api_key="",
    )
    assert ollama_cfg.is_ready is True
    ollama_cfg.save(cfg_file)
    reloaded = AISettings.load(cfg_file)
    assert reloaded.provider == "ollama"

    gemini_no_key = AISettings(provider="gemini", api_key="")
    assert gemini_no_key.is_ready is False

    register_custom_ai_provider(
        ProviderPreset(
            id="mock_ai",
            label="Mock Test AI",
            default_model="mock-v1",
            default_base_url="http://mock",
            requires_api_key=False,
        ),
        lambda settings, sys_p, usr_p: f"[{settings.model}] Echo: {usr_p}",
    )
    mock_cfg = AISettings(provider="mock_ai", model="mock-v1", base_url="http://mock")
    reply = query_ai_provider(mock_cfg, "Write a click event", project_context="Form: Main")
    assert "[mock-v1] Echo:" in reply
    assert "Write a click event" in reply


def test_studio_modern_ui_plugins_activity_bar_and_header(qtbot, tmp_path: Path) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    apply_studio_ide_theme(app, dark=True)

    icon = studio_icon("components")
    assert not icon.isNull()

    splash = VisualPySplashScreen(version="0.1.0", subtitle="Test Splash")
    qtbot.addWidget(splash)
    splash.show()
    splash.set_progress(0.5, "Loading modules...")

    repo_root = Path(__file__).resolve().parent.parent
    example_dir = repo_root / "examples" / "smart_discount_calc"
    pm = PluginManager(
        search_dirs=[repo_root / "plugins"],
        state_file=tmp_path / "plugins_state.json",
    )

    studio = StudioMainWindow(initial_project=example_dir, plugin_manager=pm)
    qtbot.addWidget(studio)

    # 1. Verify header bar has NO File actions (New/Open/Save) and NO Canvas/Lang ComboBoxes
    header = studio.findChild(QWidget, "vpyHeaderBar")
    assert header is not None
    assert len(header.findChildren(QComboBox)) == 0
    header_texts = [
        b.text().strip().lower() for b in header.findChildren(QAbstractButton) if b.text().strip()
    ]
    for forbidden in ("new", "open", "save", "nuovo", "apri", "salva"):
        assert forbidden not in header_texts

    # 1b. Verify main canvas verticalScrollBar drags smoothly with the mouse
    studio.resize(1100, 480)
    studio.show()
    app.processEvents()
    sb = studio.canvas.verticalScrollBar()
    assert sb.maximum() > 0
    opt = QStyleOptionSlider()
    sb.initStyleOption(opt)
    sr = sb.style().subControlRect(
        QStyle.ComplexControl.CC_ScrollBar,
        opt,
        QStyle.SubControl.SC_ScrollBarSlider,
        sb,
    )
    p1 = QPointF(sr.center())
    p2 = QPointF(sr.center() + QPoint(0, 60))
    QApplication.sendEvent(
        sb,
        QMouseEvent(
            QEvent.Type.MouseButtonPress,
            p1,
            sb.mapToGlobal(p1),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        ),
    )
    assert sb.isSliderDown() is True
    QApplication.sendEvent(
        sb,
        QMouseEvent(
            QEvent.Type.MouseMove,
            p2,
            sb.mapToGlobal(p2),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        ),
    )
    assert sb.value() > 0
    QApplication.sendEvent(
        sb,
        QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            p2,
            sb.mapToGlobal(p2),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        ),
    )

    # 2. Verify sample plugin was discovered, activated, and executes cleanly
    assert "form_metrics.audit" in studio.plugin_manager.commands
    studio.plugin_manager.commands["form_metrics.audit"].callback()

    # Toggle plugin off and back on
    studio.plugin_manager.set_plugin_enabled("visualpy.form_inspector_tools", False)
    assert "form_metrics.audit" not in studio.plugin_manager.commands
    studio.plugin_manager.set_plugin_enabled("visualpy.form_inspector_tools", True)
    assert "form_metrics.audit" in studio.plugin_manager.commands

    # 3. Verify VS Code-style Activity Bar switches panels
    studio.switch_sidebar("plugins")
    assert studio._left_stack.currentWidget() is studio.plugins_panel
    studio.switch_sidebar("ai")
    assert studio._left_stack.currentWidget() is studio.ai_panel
    studio.switch_sidebar("components")
    assert studio._left_stack.currentWidget() is studio.toolbox_panel

    # 4. Double-clicking btn_add switches view from 'design' to 'split' and jumps to handler
    studio._on_canvas_double_click("btn_add")
    assert studio._view_mode == "split"
    assert "on_btn_add_click" in studio.code_editor.toPlainText()
