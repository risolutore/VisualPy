"""Names suggested after `self.`, shared by every editor component."""

from __future__ import annotations

from collections.abc import Sequence

_WINDOW_MEMBERS = ("alert", "confirm", "ask_text", "asset", "close", "title", "pick_open_file")


def control_completions(control_ids: Sequence[str]) -> list[str]:
    return sorted({cid for cid in control_ids if cid != "root"} | set(_WINDOW_MEMBERS))
