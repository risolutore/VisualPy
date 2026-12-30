"""Monaco running in a real Chromium page, driven through Studio."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from visualpy_studio.editor import MonacoCodeEditor, PythonCodeEditor, prepare_web_engine
from visualpy_studio.editor.monaco import widget as monaco_widget
from visualpy_studio.models import FormDocument
from visualpy_studio.plugins import PluginManager
from visualpy_studio.runner.process_runner import python_process_environment
from visualpy_studio.studio_window import StudioMainWindow

pytestmark = pytest.mark.skipif(not prepare_web_engine(), reason="Qt WebEngine not available")


@pytest.fixture
def studio(qtbot, tmp_path: Path) -> StudioMainWindow:
    document = FormDocument()
    document.create_new_project(tmp_path, "Demo")
    window = StudioMainWindow(
        initial_project=document.project.project_dir,
        plugin_manager=PluginManager(search_dirs=[], state_file=tmp_path / "plugins.json"),
        editor="monaco",
    )
    qtbot.addWidget(window)
    return window


def _open_code(qtbot, studio: StudioMainWindow) -> MonacoCodeEditor:
    studio.show()
    studio._apply_view_mode("code")
    editor = studio.code_editor
    assert isinstance(editor, MonacoCodeEditor)
    qtbot.waitUntil(editor.is_ready, timeout=30000)
    return editor


def _js(qtbot, editor: MonacoCodeEditor, script: str) -> object:
    result: list[object] = []
    editor._view.page().runJavaScript(script, 0, result.append)
    qtbot.waitUntil(lambda: bool(result), timeout=5000)
    return result[0]


def test_chromium_is_not_started_until_code_is_shown(qtbot, studio) -> None:
    studio.show()
    assert studio.code_editor._view is None
    assert "class " in studio.code_editor.toPlainText()


def test_typing_marks_dirty_undo_cleans_and_save_writes_the_last_key(qtbot, studio) -> None:
    editor = _open_code(qtbot, studio)
    original = editor.toPlainText()
    assert not studio.has_unsaved_changes()

    editor.insertPlainText("# città €\n")
    editor.sync()
    assert editor.toPlainText() == "# città €\n" + original
    assert studio.windowTitle().endswith("*")

    editor.undo()
    qtbot.waitUntil(lambda: not studio.has_unsaved_changes(), timeout=5000)
    assert editor.toPlainText() == original

    editor.insertPlainText("# last\n")  # No wait: saving must collect it by itself
    assert studio.action_save_project()
    saved = studio.document.project.entry_script_path.read_text(encoding="utf-8")
    assert saved.startswith("# last\n")
    assert not studio.has_unsaved_changes()


def test_event_generated_before_first_opening_is_selected_and_undoable(qtbot, studio) -> None:
    original = studio.code_editor.toPlainText()
    button = studio.document.add_control("Button")
    studio.show()
    studio.jump_to_or_create_event(button, "click")
    editor = studio.code_editor
    qtbot.waitUntil(editor.is_ready, timeout=30000)
    editor.sync()
    assert f'@on_event("{button}.click")' in editor.toPlainText()
    selected = "(() => { const e = monaco.editor.getEditors()[0];"
    selected += " return e.getModel().getValueInRange(e.getSelection()); })()"
    qtbot.waitUntil(lambda: _js(qtbot, editor, selected) == "pass", timeout=5000)

    editor.undo()
    qtbot.waitUntil(lambda: editor.toPlainText() == original, timeout=5000)


def test_keyboard_shortcuts_inside_monaco_do_not_reach_the_designer(qtbot, studio) -> None:
    button = studio.document.add_control("Button")
    editor = _open_code(qtbot, studio)
    studio.activateWindow()
    editor.goto_line(1)
    target = editor._view.focusProxy()
    qtbot.waitUntil(lambda: _js(qtbot, editor, "document.hasFocus()") is True, timeout=5000)
    before = editor.toPlainText()

    qtbot.keyClicks(target, "xy")
    qtbot.waitUntil(lambda: "xy" in editor.toPlainText(), timeout=5000)
    qtbot.keyClick(target, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: editor.toPlainText() == before, timeout=5000)
    assert studio.document.schema.find_node(button) is not None  # The designer undo did not run


def test_completions_highlighting_and_no_page_errors(qtbot, studio) -> None:
    editor = _open_code(qtbot, studio)
    studio.document.add_control("Button")
    editor.setPlainText('x = "a # b"\nself.btn')
    editor.goto_line(2)
    _js(qtbot, editor, "monaco.editor.getEditors()[0].trigger('t','editor.action.triggerSuggest')||1")
    rows = "document.querySelector('.suggest-widget.visible')?.innerText || ''"
    qtbot.waitUntil(lambda: "btn_" in str(_js(qtbot, editor, rows)), timeout=8000)
    tokens = "JSON.stringify(monaco.editor.tokenize('x = \"a # b\"', 'python')[0].map(t => t.type))"
    assert "comment" not in str(_js(qtbot, editor, tokens))


def test_crash_falls_back_to_classic_editor_without_losing_code(qtbot, studio) -> None:
    editor = _open_code(qtbot, studio)
    editor.insertPlainText("# keep me\n")
    editor.sync()
    editor._fail("CrashedTerminationStatus")
    assert isinstance(studio.code_editor, PythonCodeEditor)
    assert studio.code_editor.toPlainText().startswith("# keep me\n")
    assert studio.has_unsaved_changes()
    assert studio.action_save_project()


def test_page_cannot_read_files_outside_its_folder() -> None:
    assert monaco_widget._read_asset("/host.html") is not None
    assert monaco_widget._read_asset("/qwebchannel.js") is not None
    assert monaco_widget._read_asset("/../../i18n/en.json") is None
    assert monaco_widget._read_asset("/../code_editor.py") is None
    assert monaco_widget._read_asset("/widget.py") is None


def test_editor_is_classic_when_web_engine_was_not_prepared() -> None:
    code = (
        "from PySide6.QtWidgets import QApplication; app = QApplication([])\n"
        "from visualpy_studio.editor import prepare_web_engine\n"
        "assert prepare_web_engine() is False"
    )
    subprocess.run([sys.executable, "-c", code], check=True, timeout=60)


@pytest.mark.parametrize(("restriction", "expected"), [("1\n", "1"), ("0\n", None), (None, None)])
def test_chromium_sandbox_is_given_up_only_where_linux_forbids_it(
    monkeypatch, tmp_path, restriction, expected
) -> None:
    setting = tmp_path / "restriction"
    if restriction is not None:
        setting.write_text(restriction)
    monkeypatch.setattr(monaco_widget, "_USERNS_RESTRICTION", setting)
    # Set first, so that monkeypatch also restores what the function writes
    monkeypatch.setenv("QTWEBENGINE_DISABLE_SANDBOX", "")
    monkeypatch.delenv("QTWEBENGINE_DISABLE_SANDBOX")
    monkeypatch.setattr(monaco_widget, "_sandbox_given_up", False)
    monaco_widget._adapt_sandbox_to_system()
    assert os.environ.get("QTWEBENGINE_DISABLE_SANDBOX") == expected
    # The user's projects may open real web pages: they keep the sandbox
    assert not python_process_environment().contains("QTWEBENGINE_DISABLE_SANDBOX")


def test_projects_receive_the_sandbox_choice_made_by_the_user(monkeypatch, tmp_path) -> None:
    setting = tmp_path / "restriction"
    setting.write_text("1")
    monkeypatch.setattr(monaco_widget, "_USERNS_RESTRICTION", setting)
    monkeypatch.setattr(monaco_widget, "_sandbox_given_up", False)
    monkeypatch.setenv("QTWEBENGINE_DISABLE_SANDBOX", "1")
    monaco_widget._adapt_sandbox_to_system()
    assert python_process_environment().value("QTWEBENGINE_DISABLE_SANDBOX") == "1"
