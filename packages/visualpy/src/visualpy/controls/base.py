"""Base control abstraction wrapping PySide6 QWidget with simple Python properties."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSizePolicy, QWidget

from visualpy.schema import LayoutProps


class Control:
    """Base class for all VisualPy UI controls."""

    def __init__(self, qt_widget: QWidget, control_id: str = "") -> None:
        self._widget = qt_widget
        self.id = control_id
        if control_id:
            self._widget.setObjectName(control_id)
        self._event_handlers: dict[str, list[Callable[..., Any]]] = {}
        self._layout_props = LayoutProps()

    @property
    def qt_widget(self) -> QWidget:
        """Underlying PySide6 QWidget (accessible for advanced customization)."""
        return self._widget

    @property
    def enabled(self) -> bool:
        return self._widget.isEnabled()

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._widget.setEnabled(bool(value))

    @property
    def visible(self) -> bool:
        return not self._widget.isHidden()

    @visible.setter
    def visible(self, value: bool) -> None:
        self._widget.setVisible(bool(value))

    @property
    def tooltip(self) -> str:
        return self._widget.toolTip()

    @tooltip.setter
    def tooltip(self, value: str) -> None:
        self._widget.setToolTip(str(value))

    def focus(self) -> None:
        self._widget.setFocus()

    def apply_base_props(self, props: dict[str, Any]) -> None:
        if "enabled" in props:
            self.enabled = bool(props["enabled"])
        if "visible" in props:
            self.visible = bool(props["visible"])
        if props.get("tooltip"):
            self.tooltip = str(props["tooltip"])

    def apply_layout_props(self, layout: LayoutProps) -> None:
        """Translate human-friendly VisualPy layout modes into Qt size policies."""
        self._layout_props = layout
        w = self._widget

        # Reset min/max constraints before applying new policy
        w.setMinimumSize(0, 0)
        w.setMaximumSize(16777215, 16777215)

        h_policy = QSizePolicy.Policy.Preferred
        if layout.width_mode == "fill":
            h_policy = QSizePolicy.Policy.Expanding
        elif layout.width_mode == "auto":
            h_policy = QSizePolicy.Policy.Maximum
        elif layout.width_mode == "fixed":
            h_policy = QSizePolicy.Policy.Fixed
            w.setFixedWidth(max(16, int(layout.fixed_width)))

        v_policy = QSizePolicy.Policy.Preferred
        if layout.height_mode == "fill":
            v_policy = QSizePolicy.Policy.Expanding
        elif layout.height_mode == "auto":
            v_policy = QSizePolicy.Policy.Maximum
        elif layout.height_mode == "fixed":
            v_policy = QSizePolicy.Policy.Fixed
            w.setFixedHeight(max(16, int(layout.fixed_height)))

        w.setSizePolicy(h_policy, v_policy)

    def qt_alignment(self) -> Qt.AlignmentFlag:
        align = self._layout_props.align
        if align == "left":
            return Qt.AlignmentFlag.AlignLeft
        if align == "center":
            return Qt.AlignmentFlag.AlignHCenter
        if align == "right":
            return Qt.AlignmentFlag.AlignRight
        return Qt.AlignmentFlag(0)

    def on(self, event_name: str, callback: Callable[..., Any]) -> None:
        """Register an event callback (e.g. `btn.on('click', handler)`)."""
        self._event_handlers.setdefault(event_name, []).append(callback)

    def _emit(self, event_name: str) -> None:
        for handler in self._event_handlers.get(event_name, []):
            handler()
