"""Automated tests for VisualPy Studio: AST round-trip, Smart Containers, Plugins, AI, i18n, Nuitka, and IDE UI."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QStyle,
    QStyleOptionSlider,
    QWidget,
)
from visualpy.hig import get_hig_profile
from visualpy_studio.ai import (
    AISettings,
    ProviderPreset,
    query_ai_provider,
    register_custom_ai_provider,
)
from visualpy_studio.editor import ensure_event_handler
from visualpy_studio.i18n import i18n, t
from visualpy_studio.models import FormDocument, compute_relative_guides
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


def test_hig_guidelines_snap_and_green_match_across_os() -> None:
    container = QRect(0, 0, 640, 480)

    # 1. Windows 11 (16px window margin, 8px control spacing)
    win_hig = get_hig_profile("windows")
    # Dragging close to right+bottom HIG margin (dist_right=19, dist_bottom=13) -> snaps to 16px & GREEN!
    proposed_win = QRect(640 - 100 - 19, 480 - 36 - 13, 100, 36)
    res_win = compute_relative_guides(proposed_win, container, win_hig, is_window_root=True)
    assert res_win.dist_right == 16
    assert res_win.dist_bottom == 16
    assert res_win.hig_right is True
    assert res_win.hig_bottom is True
    assert res_win.hig_left is False
    right_line = next(ln for ln in res_win.lines if ln.side == "right")
    left_line = next(ln for ln in res_win.lines if ln.side == "left")
    assert right_line.is_hig_match is True and right_line.kind == "hig_edge"
    assert left_line.is_hig_match is False and left_line.kind == "edge"

    # Moving away from HIG margin turns line back to standard non-HIG color
    res_std = compute_relative_guides(QRect(120, 100, 100, 36), container, win_hig, is_window_root=True)
    assert res_std.hig_left is False and res_std.hig_right is False
    assert all(not ln.is_hig_match for ln in res_std.lines if ln.side in ("left", "right", "top", "bottom"))

    # 2. macOS (20px window margin, 12px spacing)
    mac_hig = get_hig_profile("macos")
    proposed_mac = QRect(640 - 100 - 22, 18, 100, 36)
    res_mac = compute_relative_guides(proposed_mac, container, mac_hig, is_window_root=True)
    assert res_mac.dist_right == 20 and res_mac.hig_right is True
    assert res_mac.dist_top == 20 and res_mac.hig_top is True

    # 3. Linux GNOME (18px window margin, 6px spacing)
    linux_hig = get_hig_profile("linux")
    proposed_lin = QRect(20, 480 - 36 - 16, 100, 36)
    res_lin = compute_relative_guides(proposed_lin, container, linux_hig, is_window_root=True)
    assert res_lin.dist_left == 18 and res_lin.hig_left is True
    assert res_lin.dist_bottom == 18 and res_lin.hig_bottom is True

    # 4. Sibling HIG spacing snap (8px on Windows 11)
    sibling = QRect(16, 16, 100, 36)
    near_sib = QRect(16 + 100 + 10, 16, 100, 36)  # 10px gap -> snaps to 8px!
    res_sib = compute_relative_guides(
        near_sib, container, win_hig, is_window_root=True, sibling_rects=[sibling]
    )
    assert res_sib.snapped_rect.left() == sibling.right() + 1 + 8
    assert any(ln.kind == "hig_spacing" and ln.is_hig_match for ln in res_sib.lines)

    # 5. Alt disables snapping, yet exact HIG distance still highlights GREEN
    exact_16 = QRect(640 - 100 - 16, 100, 100, 36)
    res_nosnap = compute_relative_guides(
        exact_16, container, win_hig, is_window_root=True, snap_enabled=False
    )
    assert res_nosnap.dist_right == 16 and res_nosnap.hig_right is True


def test_studio_scratch_relative_canvas_row_drop_and_selection_accuracy(qtbot, tmp_path: Path) -> None:
    pm = PluginManager(search_dirs=[], state_file=tmp_path / "plugins_state.json")
    studio = StudioMainWindow(initial_project=None, plugin_manager=pm)
    qtbot.addWidget(studio)
    studio.resize(1280, 800)
    studio.show()
    qtbot.wait(40)

    # Scratch form starts in Smart Relative mode!
    assert studio.document.schema.root.is_relative_container is True
    studio.document.update_window_meta(target_os="windows")

    # Drop a Button at the bottom-right hitting Windows 11 HIG margin (16px)
    container_rect = studio.canvas._container_inner_rect_in_surface("root")
    hig = studio.document.schema.hig_profile()
    guide = compute_relative_guides(
        QRect(container_rect.width() - 104 - 18, container_rect.height() - 34 - 15, 104, 34),
        container_rect,
        hig,
        is_window_root=True,
    )
    btn_id = studio.document.add_control_relative("Button", "root", guide)
    qtbot.wait(40)

    btn_node = studio.document.schema.find_node(btn_id)
    assert btn_node is not None
    assert btn_node.layout.anchor_right is True
    assert btn_node.layout.anchor_bottom is True
    assert btn_node.layout.margin_right == 16
    assert btn_node.layout.margin_bottom == 16

    # Verify selection overlay tightly matches the real rendered button (NOT a giant 640x480 box!)
    live_btn = studio.canvas._live_controls[btn_id].qt_widget
    sel_rect = studio.canvas._surface.overlay.selection_rect
    assert sel_rect is not None
    assert abs(sel_rect.width() - live_btn.width()) <= 2
    assert abs(sel_rect.height() - live_btn.height()) <= 2
    assert sel_rect.width() < 200 and sel_rect.height() < 80

    # Drop a Row at the bottom-left and add 2 buttons inside it
    row_guide = compute_relative_guides(
        QRect(16, container_rect.height() - 54 - 64, 360, 54),
        container_rect,
        hig,
        is_window_root=True,
    )
    row_id = studio.document.add_control_relative("Row", "root", row_guide)
    b1 = studio.document.add_control("Button", target_id=row_id, zone="into")
    b2 = studio.document.add_control("Button", target_id=row_id, zone="into")
    qtbot.wait(40)

    row_node = studio.document.schema.find_node(row_id)
    assert row_node is not None
    assert [c.id for c in row_node.children] == [b1, b2]

    # Undo/Redo works cleanly for relative placements
    studio.document.undo_stack.undo()
    assert studio.document.schema.find_node(b2) is None
    studio.document.undo_stack.redo()
    assert studio.document.schema.find_node(b2) is not None


def test_compile_dialog_announces_the_first_compiler_download(qtbot, tmp_path, monkeypatch) -> None:
    from visualpy_studio.runner import nuitka_builder

    monkeypatch.setattr(nuitka_builder, "is_nuitka_available", lambda: True)
    monkeypatch.setattr(nuitka_builder, "detect_c_compiler", lambda: None)
    monkeypatch.setattr(nuitka_builder.platform, "system", lambda: "Windows")
    doc = FormDocument()
    doc.create_new_project(tmp_path, "Demo")
    assert doc.project is not None
    dialog = nuitka_builder.NuitkaCompileDialog(doc.project)
    qtbot.addWidget(dialog)
    assert t("nuitka.status.first_download") in dialog._lbl_status.text()
    assert dialog._btn_compile.isEnabled()


def test_installed_studio_ignores_plugins_of_the_current_folder(tmp_path) -> None:
    import subprocess
    import sys

    code = (
        "from pathlib import Path; from visualpy_studio.plugins.manager import PluginManager;"
        "print(Path.cwd() / 'plugins' in PluginManager()._search_dirs)"
    )

    def searches_current_folder(*options: str) -> str:
        command = [sys.executable, *options, "-c", code]
        return subprocess.run(
            command, cwd=tmp_path, capture_output=True, text=True, check=True, timeout=60
        ).stdout.strip()

    assert searches_current_folder() == "True"
    assert searches_current_folder("-P") == "False"


def test_linux_without_a_compiler_uses_the_one_nuitka_downloads(tmp_path, monkeypatch) -> None:
    from visualpy_studio.runner import nuitka_builder

    doc = FormDocument()
    doc.create_new_project(tmp_path, "Demo")
    assert doc.project is not None
    monkeypatch.setattr(nuitka_builder.platform, "system", lambda: "Linux")
    monkeypatch.setattr(nuitka_builder, "detect_c_compiler", lambda: None)
    assert "--zig" in build_nuitka_command(doc.project)
    monkeypatch.setattr(nuitka_builder, "detect_c_compiler", lambda: "/usr/bin/gcc")
    assert "--zig" not in build_nuitka_command(doc.project)
