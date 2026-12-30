"""Operating System Human Interface Guidelines (HIG) margin & spacing profiles."""

from __future__ import annotations

import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class OSHigProfile:
    """Recommended UI margins and spacings for a target desktop operating system."""

    id: str  # "windows" | "macos" | "linux"
    label: str
    window_margin: int
    container_margin: int
    control_spacing: int
    group_spacing: int


OS_HIG_PROFILES: dict[str, OSHigProfile] = {
    "windows": OSHigProfile(
        id="windows",
        label="Windows 11 (Fluent)",
        window_margin=16,
        container_margin=16,
        control_spacing=8,
        group_spacing=12,
    ),
    "macos": OSHigProfile(
        id="macos",
        label="macOS (Apple HIG)",
        window_margin=20,
        container_margin=16,
        control_spacing=12,
        group_spacing=16,
    ),
    "linux": OSHigProfile(
        id="linux",
        label="Linux (GNOME HIG)",
        window_margin=18,
        container_margin=12,
        control_spacing=6,
        group_spacing=12,
    ),
}


def detect_host_os() -> str:
    """Return the normalized HIG profile ID for the current host platform."""
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def get_hig_profile(target_os: str | None = None) -> OSHigProfile:
    """Resolve an OS HIG profile ('auto' or None selects the host platform)."""
    key = (target_os or "auto").strip().lower()
    if key == "auto" or key not in OS_HIG_PROFILES:
        key = detect_host_os()
    return OS_HIG_PROFILES[key]
