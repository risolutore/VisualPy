"""Names suggested after `self.`, shared by every editor component."""

from __future__ import annotations

from collections.abc import Sequence

_WINDOW_MEMBERS = (
    "alert",
    "ask_text",
    "asset",
    "close",
    "confirm",
    "icon",
    "pick_open_file",
    "resizable",
    "title",
)


def control_completions(control_ids: Sequence[str]) -> list[str]:
    return sorted({cid for cid in control_ids if cid != "root"} | set(_WINDOW_MEMBERS))
