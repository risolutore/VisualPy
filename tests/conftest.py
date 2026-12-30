"""Shared fixtures: no test may block on a modal dialog or touch the real user config."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from visualpy_studio.editor import prepare_web_engine
from visualpy_studio.studio_window import StudioMainWindow

if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
    if os.name == "nt":  # Without fonts every glyph is a wide box and layouts are unrealistic
        fonts = Path(os.environ.get("SYSTEMROOT", "C:/Windows")) / "Fonts"
        os.environ.setdefault("QT_QPA_FONTDIR", str(fonts))
# Qt accepts custom URL schemes only before pytest-qt creates the QApplication
prepare_web_engine()


@pytest.fixture(autouse=True)
def _isolated_studio(monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory):
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: home))
    # pytest-qt closes windows at teardown: answer "discard" instead of opening a modal prompt.
    monkeypatch.setattr(
        StudioMainWindow, "_ask_unsaved_changes", lambda _self: "discard", raising=False
    )
