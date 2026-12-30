"""Regression tests for the defects fixed during the December 2026 codebase audit."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QCloseEvent, QKeyEvent
from PySide6.QtWidgets import QAbstractSpinBox, QLineEdit
from visualpy import Button, Column, FormSchema, Label, VisualPyProject, Window, on_event
from visualpy import project as project_module
from visualpy_studio.editor import HandlerInsertionError, PythonCodeEditor, ensure_event_handler
from visualpy_studio.i18n import i18n
from visualpy_studio.inspector import PropertyAndEventInspector
from visualpy_studio.models import FormDocument
from visualpy_studio.plugins import PluginManager
from visualpy_studio.runner import ProjectRunner, build_nuitka_command
from visualpy_studio.studio_window import StudioMainWindow


def _studio(qtbot, tmp_path: Path, project: Path | None = None, plugins: Path | None = None):
    pm = PluginManager(
        search_dirs=[plugins] if plugins else [], state_file=tmp_path / "plugins_state.json"
    )
    studio = StudioMainWindow(initial_project=project, plugin_manager=pm)
    qtbot.addWidget(studio)
    return studio


# --- Runtime -----------------------------------------------------------------------------------


def test_pure_python_window_binds_events_of_controls_added_in_on_load(qtbot) -> None:
    class CounterWindow(Window):
        def on_load(self) -> None:
            self.count = 0
            self.add(Label("0", control_id="lbl_count"))
            box = Column()
            box.add(Button("+", control_id="btn_inc"))
            self.add(box)

        @on_event("btn_inc.click")
        def _increment(self) -> None:
            self.count += 1
            self.lbl_count.text = self.count

    win = CounterWindow()
    qtbot.addWidget(win.qt_window)
    win.btn_inc.click()
    assert win.lbl_count.text == "1"


def test_control_id_cannot_replace_window_members(qtbot) -> None:
    schema = FormSchema()
    schema.root.children.append(schema.create_node("Button", custom_id="show"))
    with pytest.warns(UserWarning, match="show"):
        win = Window(form_schema=schema)
    qtbot.addWidget(win.qt_window)
    win.show()

    doc = FormDocument()
    btn = doc.add_control("Button")
    assert doc.rename_control(btn, "title") is False


def test_orphan_event_handler_is_reported(qtbot) -> None:
    class Orphan(Window):
        @on_event("btn_gone.click")
        def handler(self) -> None: ...

    with pytest.warns(UserWarning, match="btn_gone.click"):
        win = Orphan(form_schema=FormSchema())
    qtbot.addWidget(win.qt_window)


def test_spacer_size_from_form_is_respected(qtbot) -> None:
    schema = FormSchema()
    node = schema.create_node("Spacer", custom_id="gap")
    node.props["size"] = 40
    schema.root.children.append(node)
    win = Window(form_schema=schema)
    qtbot.addWidget(win.qt_window)
    assert win.gap.qt_widget.minimumHeight() == 40


def test_compiled_build_reads_bundled_files_from_unpack_dir(tmp_path: Path, monkeypatch) -> None:
    exe_dir = tmp_path / "exe"
    unpacked = tmp_path / "onefile_123"
    exe_dir.mkdir()
    unpacked.mkdir()
    monkeypatch.setitem(vars(project_module), "__compiled__", object())
    monkeypatch.setattr(sys, "argv", [str(exe_dir / "app.exe")])
    # In a compiled build main.py does not exist on disk, only its folder does.
    assert project_module.get_runtime_base_dir(unpacked / "main.py") == unpacked


def test_manifest_survives_special_characters_and_manual_edits(tmp_path: Path) -> None:
    proj = VisualPyProject(name='Riga 1\nRiga "2"\t\\', project_dir=tmp_path)
    proj.save()
    loaded = VisualPyProject.load(tmp_path)
    assert loaded.name == proj.name

    edited = proj.manifest_path.read_text(encoding="utf-8") + '\n[tool.mine]\nkey = "keep"\n'
    proj.manifest_path.write_text(edited, encoding="utf-8")
    loaded.save()
    assert "[tool.mine]" in proj.manifest_path.read_text(encoding="utf-8")


# --- Event handler generation ------------------------------------------------------------------


@pytest.mark.parametrize(
    "header",
    [
        "from visualpy import (\n    Button,\n    Window,\n)\n",
        "from visualpy import Window  # GUI\n",
        "import visualpy\nfrom visualpy import Window as W\n",
        '"""Doc."""\n\nfrom __future__ import annotations\n\nimport visualpy\n',
    ],
)
def test_on_event_import_is_added_without_breaking_code(header: str) -> None:
    source = f"{header}\n\nclass Main(object):\n    form = 'x'\n"
    updated, line, name = ensure_event_handler(source, "Main", "btn", "click")
    tree = ast.parse(updated)
    assert any(
        isinstance(n, ast.ImportFrom) and any(a.name == "on_event" for a in n.names)
        for n in tree.body
    )
    assert updated.split("\n")[line - 1].strip() == "pass"
    assert name == "on_btn_click"


@pytest.mark.parametrize("indent", ["  ", "\t"])
def test_generated_handler_follows_class_indentation(indent: str) -> None:
    source = f"from visualpy import Window, on_event\n\nclass Main(Window):\n{indent}x = 1\n"
    updated, _line, _name = ensure_event_handler(source, "Main", "btn", "click")
    assert f"\n{indent}def on_btn_click" in updated
    ast.parse(updated)


def test_code_with_syntax_error_is_never_modified(qtbot, tmp_path: Path) -> None:
    broken = "class Main(Window):\n    def x(self:\n"
    with pytest.raises(HandlerInsertionError):
        ensure_event_handler(broken, "Main", "btn", "click")

    studio = _studio(qtbot, tmp_path)
    btn = studio.document.add_control("Button")
    studio.code_editor.setPlainText(broken)
    studio.jump_to_or_create_event(btn, "click")
    assert studio.code_editor.toPlainText() == broken
    assert studio.document.schema.find_node(btn).events == {}


# --- Document model ----------------------------------------------------------------------------


def test_event_binding_survives_undo_redo() -> None:
    doc = FormDocument()
    btn = doc.add_control("Button")
    doc.bind_event(btn, "click", "my_handler")
    doc.undo_stack.undo()
    assert doc.schema.find_node(btn).events == {}
    doc.undo_stack.redo()
    assert doc.schema.find_node(btn).events == {"click": "my_handler"}


def test_control_dropped_beside_a_tab_goes_inside_the_page() -> None:
    doc = FormDocument()
    tabs = doc.add_control("Tabs")
    page = doc.schema.find_node(tabs).children[1].id
    for zone in ("before", "after", "left", "right"):
        btn = doc.add_control("Button", target_id=page, zone=zone)
        assert doc.schema.find_parent(btn)[0].id == page
    assert [c.type for c in doc.schema.find_node(tabs).children] == ["Tab", "Tab"]


def test_new_project_does_not_overwrite_an_existing_one(tmp_path: Path) -> None:
    doc = FormDocument()
    doc.create_new_project(tmp_path, "Demo")
    main = tmp_path / "demo" / "main.py"
    main.write_text("# my work\n", encoding="utf-8")
    with pytest.raises(FileExistsError):
        doc.create_new_project(tmp_path, "Demo")
    assert main.read_text(encoding="utf-8") == "# my work\n"


# --- Studio window -----------------------------------------------------------------------------


def test_code_edits_mark_project_dirty_and_close_can_be_cancelled(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    FormDocument().create_new_project(tmp_path, "Demo")
    studio = _studio(qtbot, tmp_path, project=tmp_path / "demo")
    assert studio.has_unsaved_changes() is False
    studio.code_editor.insertPlainText("# note\n")
    assert studio.has_unsaved_changes() is True
    assert studio.windowTitle().endswith("*")

    with monkeypatch.context() as m:
        m.setattr(StudioMainWindow, "_ask_unsaved_changes", lambda _self: "cancel")
        event = QCloseEvent()
        studio.closeEvent(event)
        assert event.isAccepted() is False

    assert studio.action_save_project() is True
    assert studio.has_unsaved_changes() is False
    assert "# note" in (tmp_path / "demo" / "main.py").read_text(encoding="utf-8")


def test_event_generation_keeps_code_undo_history(qtbot, tmp_path: Path) -> None:
    studio = _studio(qtbot, tmp_path)
    btn = studio.document.add_control("Button")
    before = studio.code_editor.toPlainText()
    studio.jump_to_or_create_event(btn, "click")
    assert studio.code_editor.toPlainText() != before
    studio.code_editor.undo()
    assert studio.code_editor.toPlainText() == before


def test_opening_an_invalid_project_does_not_crash(qtbot, tmp_path: Path) -> None:
    studio = _studio(qtbot, tmp_path, project=tmp_path)
    assert studio.document.project is None
    assert "visualpy.toml" in studio.console._log.toPlainText()


def test_inspector_numbers_are_committed_once_and_table_rows_stay_a_list(qtbot) -> None:
    doc = FormDocument()
    inspector = PropertyAndEventInspector(doc)  # The window itself has size spin boxes
    qtbot.addWidget(inspector)
    spins = inspector.findChildren(QAbstractSpinBox)
    assert spins and all(not s.keyboardTracking() for s in spins)

    table = doc.add_control("Table")
    inspector.refresh()
    editor = inspector.findChild(QLineEdit, "prop_rows")
    editor.setText("a, b; c, d")
    editor.editingFinished.emit()
    assert doc.schema.find_node(table).props["rows"] == [["a", "b"], ["c", "d"]]


def test_tab_key_indents_selection_instead_of_deleting_it(qtbot) -> None:
    editor = PythonCodeEditor()
    qtbot.addWidget(editor)
    editor.setPlainText("a = 1\nb = 2")
    editor.selectAll()
    no_mod = Qt.KeyboardModifier.NoModifier
    editor.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Tab, no_mod, "\t"))
    assert editor.toPlainText() == "    a = 1\n    b = 2"
    editor.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Backtab, no_mod))
    assert editor.toPlainText() == "a = 1\nb = 2"


# --- Plugins -----------------------------------------------------------------------------------


def test_plugin_control_renders_and_plugin_ui_is_removed_on_disable(qtbot, tmp_path: Path) -> None:
    plugin = tmp_path / "plugins" / "gauge"
    plugin.mkdir(parents=True)
    (plugin / "plugin.toml").write_text('[plugin]\nid = "t.gauge"\n', encoding="utf-8")
    (plugin / "extension.py").write_text(
        "from PySide6.QtWidgets import QWidget\n"
        "from visualpy import Label\n"
        "from visualpy.schema import ControlSpec\n"
        "def activate(ctx):\n"
        "    spec = ControlSpec('Gauge', 'display', 'gau', False, None, (), {})\n"
        "    ctx.register_control(spec, lambda n: Label('GAUGE', control_id=n.id))\n"
        "    ctx.register_sidebar_panel('gauge_panel', 'Gauge', QWidget)\n",
        encoding="utf-8",
    )
    studio = _studio(qtbot, tmp_path, plugins=tmp_path / "plugins")
    assert studio.plugin_manager.list_plugins()[0].error == ""
    gauge = studio.document.add_control("Gauge")
    studio.canvas.rebuild_canvas()
    assert studio.canvas._live_controls[gauge].text == "GAUGE"
    assert "gauge_panel" in studio._activity_buttons

    studio.plugin_manager.set_plugin_enabled("t.gauge", False)
    assert "gauge_panel" not in studio._activity_buttons
    studio.canvas.rebuild_canvas()  # The form still uses Gauge: a placeholder is drawn.
    assert gauge in studio.canvas._live_controls
    studio.switch_sidebar("ai")
    assert studio._left_stack.currentWidget() is studio.ai_panel


def test_failed_plugin_activation_leaves_nothing_behind(qtbot, tmp_path: Path) -> None:
    plugin = tmp_path / "plugins" / "bad"
    plugin.mkdir(parents=True)
    (plugin / "plugin.toml").write_text('[plugin]\nid = "t.bad"\n', encoding="utf-8")
    (plugin / "extension.py").write_text(
        "def activate(ctx):\n"
        "    ctx.register_command('bad.cmd', 'Bad', lambda: None)\n"
        "    raise RuntimeError('boom')\n",
        encoding="utf-8",
    )
    studio = _studio(qtbot, tmp_path, plugins=tmp_path / "plugins")
    assert studio.plugin_manager.list_plugins()[0].error == "boom"
    assert "bad.cmd" not in studio.plugin_manager.commands


# --- Run & build -------------------------------------------------------------------------------


def test_runner_shows_unicode_output_and_reports_start_failure(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    script = tmp_path / "main.py"
    script.write_text("print('perché € ✓')\n", encoding="utf-8")
    runner = ProjectRunner()
    chunks: list[str] = []
    runner.output_received.connect(chunks.append)
    with qtbot.waitSignal(runner.finished, timeout=15000) as done:
        runner.start(script)
    assert done.args == [0]
    assert "perché € ✓" in "".join(chunks)

    monkeypatch.setattr(sys, "executable", str(tmp_path / "missing-python"))
    with qtbot.waitSignal(runner.finished, timeout=5000) as failed:
        runner.start(script)
    assert failed.args[0] != 0


def test_windows_icon_is_used_for_console_apps_too(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("visualpy_studio.runner.nuitka_builder.platform.system", lambda: "Windows")
    (tmp_path / "app.ico").write_bytes(b"x")
    proj = VisualPyProject(project_dir=tmp_path, icon="app.ico", windowed=False)
    cmd = build_nuitka_command(proj)
    assert any(a.startswith("--windows-icon-from-ico=") for a in cmd)


def test_language_switch_ignores_destroyed_widgets(qtbot) -> None:
    from shiboken6 import delete

    panel = PropertyAndEventInspector(FormDocument())
    delete(panel)
    previous = i18n.language
    with qtbot.captureExceptions() as errors:
        for language in ("en", "it", previous):
            i18n.language = language
    assert not errors


def test_run_saves_first_and_output_keeps_non_ascii_text(qtbot, tmp_path: Path) -> None:
    document = FormDocument()
    document.create_new_project(tmp_path, "Demo")
    folder = document.project.project_dir
    studio = _studio(qtbot, tmp_path, project=folder)
    studio.code_editor.setPlainText('print("città → €")\n')
    studio.code_editor.document().setModified(True)

    output: list[str] = []
    studio.runner.output_received.connect(output.append)
    with qtbot.waitSignal(studio.runner.finished, timeout=20000) as done:
        studio.action_run_app()
    assert done.args == [0]
    assert "città → €" in "".join(output)
    assert not studio.has_unsaved_changes()


def test_ai_panel_reports_the_reply_on_the_gui_thread(qtbot, monkeypatch) -> None:
    import threading

    from visualpy_studio.ai import assistant_panel as module

    def fake_provider(*_args) -> str:
        assert threading.current_thread() is not threading.main_thread()
        return "risposta"

    monkeypatch.setattr(module, "query_ai_provider", fake_provider)
    query = module._AIQuery(module.AISettings(), "ciao", "")
    with qtbot.waitSignal(query.completed, timeout=5000) as done:
        query.start()
    assert done.args == ["risposta"]


@pytest.mark.parametrize("studio_dark", [True, False])
def test_form_preview_is_readable_whatever_the_studio_theme(
    qtbot, qapp, tmp_path: Path, studio_dark: bool
) -> None:
    from PySide6.QtGui import QPalette
    from visualpy_studio.ui import apply_studio_ide_theme

    before = qapp.palette(), qapp.styleSheet()
    apply_studio_ide_theme(qapp, dark=studio_dark)
    try:
        studio = _studio(qtbot, tmp_path)
        ids = [studio.document.add_control(kind) for kind in ("Label", "TextBox", "Table", "Button")]
        studio.show()
        for mode in ("light", "dark"):
            studio.canvas.set_preview_theme(mode)
            for control_id in ids:
                colors = studio.canvas._live_controls[control_id].qt_widget.palette()
                text = colors.color(QPalette.ColorRole.WindowText).lightness()
                assert (text > 128) == (mode == "dark"), (mode, control_id)
                for role in (QPalette.ColorRole.Base, QPalette.ColorRole.Button):
                    background = colors.color(role).lightness()
                    assert (background < 128) == (mode == "dark"), (mode, control_id, role)
        # Switching the Studio theme afterwards must not recolor the form
        apply_studio_ide_theme(qapp, dark=not studio_dark)
        label = studio.canvas._live_controls[ids[0]].qt_widget
        assert label.palette().color(QPalette.ColorRole.WindowText).lightness() > 128
    finally:
        qapp.setPalette(before[0])
        qapp.setStyleSheet(before[1])


@pytest.mark.parametrize("language", ["it", "en"])
def test_inspector_fields_shrink_with_the_panel(qtbot, qapp, language: str) -> None:
    from visualpy.schema import CONTROL_CATALOG
    from visualpy_studio.ui import apply_studio_ide_theme

    before = qapp.palette(), qapp.styleSheet(), i18n.language
    apply_studio_ide_theme(qapp)
    i18n.language = language
    try:
        doc = FormDocument()
        inspector = PropertyAndEventInspector(doc)
        qtbot.addWidget(inspector)
        inspector.resize(290, 700)  # The narrowest width Studio allows
        inspector.show()
        too_wide = {}
        for mode in ("column", "relative"):
            doc.update_control_layout("root", "container_mode", mode)
            for kind in CONTROL_CATALOG:
                if kind in ("Window", "Tab"):
                    continue
                node_id = doc.add_control(kind)
                doc.update_control_layout_batch(
                    node_id, {"width_mode": "fixed", "height_mode": "fixed"}, "test"
                )
                doc.select(node_id)
                for tab, area in enumerate((inspector._props_scroll, inspector._events_scroll)):
                    inspector._tabs.setCurrentIndex(tab)
                    inspector.refresh()
                    # New fields count only once Qt has shown them: until then the hint is ~0
                    content = area.widget()
                    qtbot.waitUntil(lambda c=content: c.minimumSizeHint().width() > 20)
                    excess = content.minimumSizeHint().width() - area.viewport().width()
                    if excess > 0:
                        too_wide[mode, kind, tab] = excess
        assert not too_wide
    finally:
        i18n.language = before[2]
        qapp.setPalette(before[0])
        qapp.setStyleSheet(before[1])
