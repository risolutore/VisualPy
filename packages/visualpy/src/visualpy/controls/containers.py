"""Smart container controls: Column, Row, Card, Tabs, and Spacer."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QBoxLayout,
    QGroupBox,
    QHBoxLayout,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from visualpy.controls.base import Control
from visualpy.schema import LayoutProps


class _BoxContainer(Control):
    """Shared implementation for Column and Row smart containers."""

    def __init__(
        self,
        qt_widget: QWidget,
        box_layout: QBoxLayout,
        control_id: str = "",
    ) -> None:
        super().__init__(qt_widget, control_id=control_id)
        self._box_layout = box_layout
        self.children_controls: list[Control] = []

    @property
    def box_layout(self) -> QBoxLayout:
        return self._box_layout

    def apply_layout_props(self, layout: LayoutProps) -> None:
        super().apply_layout_props(layout)
        pad = max(0, int(layout.padding))
        self._box_layout.setContentsMargins(pad, pad, pad, pad)
        self._box_layout.setSpacing(max(0, int(layout.spacing)))

    def add(self, control: Control) -> Control:
        """Add a child control respecting its fill/alignment preferences."""
        self.children_controls.append(control)
        is_vertical = isinstance(self._box_layout, QVBoxLayout)
        lp = control._layout_props
        stretch = 1 if (lp.height_mode == "fill" if is_vertical else lp.width_mode == "fill") else 0
        align = control.qt_alignment() if is_vertical and lp.width_mode != "fill" else 0
        if align:
            self._box_layout.addWidget(control.qt_widget, stretch, align)
        else:
            self._box_layout.addWidget(control.qt_widget, stretch)
        return control


class Column(_BoxContainer):
    """Vertical smart container stacking children top-to-bottom."""

    def __init__(
        self,
        control_id: str = "",
        padding: int = 0,
        spacing: int = 10,
    ) -> None:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(padding, padding, padding, padding)
        layout.setSpacing(spacing)
        super().__init__(widget, layout, control_id=control_id)


class Row(_BoxContainer):
    """Horizontal smart container arranging children side-by-side."""

    def __init__(
        self,
        control_id: str = "",
        padding: int = 0,
        spacing: int = 10,
    ) -> None:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(padding, padding, padding, padding)
        layout.setSpacing(spacing)
        super().__init__(widget, layout, control_id=control_id)


class Card(_BoxContainer):
    """Titled visual section container (OS-styled GroupBox)."""

    def __init__(
        self,
        title: str = "Section",
        control_id: str = "",
        padding: int = 12,
        spacing: int = 10,
    ) -> None:
        group = QGroupBox(title)
        layout = QVBoxLayout(group)
        layout.setContentsMargins(padding, padding, padding, padding)
        layout.setSpacing(spacing)
        super().__init__(group, layout, control_id=control_id)
        self._group = group

    @property
    def title(self) -> str:
        return self._group.title()

    @title.setter
    def title(self, value: str) -> None:
        self._group.setTitle(str(value))


class Tabs(Control):
    """Tabbed container supporting multiple named pages."""

    def __init__(self, control_id: str = "") -> None:
        self._tabs = QTabWidget()
        super().__init__(self._tabs, control_id=control_id)
        self.pages: list[Column] = []
        self._tabs.currentChanged.connect(lambda _idx: self._emit("change"))

    def add_tab(self, title: str, page: Column | None = None) -> Column:
        col = page or Column(padding=12, spacing=10)
        self.pages.append(col)
        self._tabs.addTab(col.qt_widget, title)
        return col

    @property
    def current_index(self) -> int:
        return self._tabs.currentIndex()

    @current_index.setter
    def current_index(self, index: int) -> None:
        self._tabs.setCurrentIndex(int(index))

    @property
    def current_title(self) -> str:
        idx = self._tabs.currentIndex()
        return self._tabs.tabText(idx) if idx >= 0 else ""


class Spacer(Control):
    """Flexible or fixed empty space between controls."""

    def __init__(self, size: int = 16, control_id: str = "") -> None:
        widget = QWidget()
        widget.setMinimumSize(size, size)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        super().__init__(widget, control_id=control_id)
        self._size = size

    @property
    def size(self) -> int:
        return self._size

    @size.setter
    def size(self, value: int) -> None:
        self._size = max(0, int(value))
        self._widget.setMinimumSize(self._size, self._size)
