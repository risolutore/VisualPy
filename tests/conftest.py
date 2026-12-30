"""Shared fixtures: no test may block on a modal dialog or touch the real user config."""

from __future__ import annotations

from pathlib import Path

import pytest
from visualpy_studio.studio_window import StudioMainWindow


@pytest.fixture(autouse=True)
def _isolated_studio(monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory):
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: home))
    # pytest-qt closes windows at teardown: answer "discard" instead of opening a modal prompt.
    monkeypatch.setattr(
        StudioMainWindow, "_ask_unsaved_changes", lambda _self: "discard", raising=False
    )
