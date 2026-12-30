"""Smart container controls: Panel (Relative/Anchored), Column, Row, Card, Tabs, and Spacer."""

from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtWidgets import (
    QBoxLayout,
    QGroupBox,
    QHBoxLayout,
    QLayout,
    QLayoutItem,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QWidgetItem,
)

from visualpy.controls.base import Control
from visualpy.schema import LayoutProps


class RelativeAnchorLayout(QLayout):
    """Responsive Qt layout positioning children via container-relative anchors and margins."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._entries: list[tuple[QLayoutItem, Control | None]] = []

    def add_control_widget(self, control: Control) -> None:
        w = control.qt_widget
        parent = self.parentWidget()
        if parent is not None and w.parentWidget() is not parent:
            w.setParent(parent)
        # Allow stretching when both opposite anchors are enabled
        lp = control._layout_props
        if lp.anchor_left and lp.anchor_right:
            w.setMinimumWidth(0)
            w.setMaximumWidth(16777215)
        if lp.anchor_top and lp.anchor_bottom:
            w.setMinimumHeight(0)
            w.setMaximumHeight(16777215)
        item = QWidgetItem(w)
        self._entries.append((item, control))
        self.invalidate()

    def addItem(self, item: QLayoutItem) -> None:
        self._entries.append((item, None))
        self.invalidate()

    def count(self) -> int:
        return len(self._entries)

    def itemAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._entries):
            return self._entries[index][0]
        return None

    def takeAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._entries):
            item, _ctrl = self._entries.pop(index)
            return item
        return None

    def sizeHint(self) -> QSize:
        return self._compute_bounds_hint(minimum=False)

    def minimumSize(self) -> QSize:
        return QSize(48, 48)

    def _compute_bounds_hint(self, minimum: bool = False) -> QSize:
        max_w = 120
        max_h = 80
        margins = self.contentsMargins()
        for item, ctrl in self._entries:
            sz = item.minimumSize() if minimum else item.sizeHint()
            if ctrl is not None:
                lp = ctrl._layout_props
                w = lp.fixed_width if lp.width_mode == "fixed" else max(sz.width(), 40)
                h = lp.fixed_height if lp.height_mode == "fixed" else max(sz.height(), 24)
                max_w = max(max_w, lp.margin_left + w + lp.margin_right)
                max_h = max(max_h, lp.margin_top + h + lp.margin_bottom)
            else:
                max_w = max(max_w, sz.width())
                max_h = max(max_h, sz.height())
        return QSize(
            max_w + margins.left() + margins.right(),
            max_h + margins.top() + margins.bottom(),
        )

    @staticmethod
    def compute_child_rect(
        container_rect: QRect,
        lp: LayoutProps,
        size_hint: QSize,
        min_hint: QSize,
    ) -> QRect:
        """Compute a child's exact QRect inside container_rect from its LayoutProps."""
        x0 = container_rect.x()
        y0 = container_rect.y()
        cw = max(1, container_rect.width())
        ch = max(1, container_rect.height())

        # Desired intrinsic size
        if lp.width_mode == "fixed":
            dw = max(16, int(lp.fixed_width))
        else:
            dw = max(size_hint.width(), min_hint.width(), 24)

        if lp.height_mode == "fixed":
            dh = max(16, int(lp.fixed_height))
        else:
            dh = max(size_hint.height(), min_hint.height(), 20)

        # Horizontal axis
        if lp.anchor_left and lp.anchor_right:
            x = x0 + lp.margin_left
            w = max(16, cw - lp.margin_left - lp.margin_right)
        elif lp.anchor_h_center:
            w = min(dw, cw) if lp.width_mode == "fill" else dw
            x = x0 + (cw - w) // 2 + lp.offset_x
        elif lp.anchor_right and not lp.anchor_left:
            w = dw
            x = x0 + cw - lp.margin_right - w
        else:
            w = dw
            x = x0 + lp.margin_left

        # Vertical axis
        if lp.anchor_top and lp.anchor_bottom:
            y = y0 + lp.margin_top
            h = max(16, ch - lp.margin_top - lp.margin_bottom)
        elif lp.anchor_v_center:
            h = min(dh, ch) if lp.height_mode == "fill" else dh
            y = y0 + (ch - h) // 2 + lp.offset_y
        elif lp.anchor_bottom and not lp.anchor_top:
            h = dh
            y = y0 + ch - lp.margin_bottom - h
        else:
            h = dh
            y = y0 + lp.margin_top

        return QRect(int(x), int(y), max(16, int(w)), max(16, int(h)))

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        inner = self.contentsRect()
        if not inner.isValid() or inner.width() <= 0 or inner.height() <= 0:
            inner = rect
        for item, ctrl in self._entries:
            w = item.widget()
            if w is None:
                continue
            if ctrl is None:
                # Non-Control helper widgets (e.g. empty canvas hint label) fill the area
                item.setGeometry(inner)
                continue
            sh = w.sizeHint()
            msh = w.minimumSizeHint()
            child_rect = self.compute_child_rect(inner, ctrl._layout_props, sh, msh)
            item.setGeometry(child_rect)


class Container(Control):
    """Abstract base class for all container controls (Panel, Column, Row, Card)."""

    def __init__(self, qt_widget: QWidget, control_id: str = "") -> None:
        super().__init__(qt_widget, control_id=control_id)
        self.children_controls: list[Control] = []

    def add(self, control: Control) -> Control:
        raise NotImplementedError


class Panel(Container):
    """Relative/Anchored container allowing free positioning with responsive edge anchors."""

    def __init__(self, control_id: str = "", padding: int = 0) -> None:
        widget = QWidget()
        layout = RelativeAnchorLayout(widget)
        layout.setContentsMargins(padding, padding, padding, padding)
        super().__init__(widget, control_id=control_id)
        self._rel_layout = layout

    @property
    def relative_layout(self) -> RelativeAnchorLayout:
        return self._rel_layout

    def apply_layout_props(self, layout: LayoutProps) -> None:
        super().apply_layout_props(layout)
        pad = max(0, int(layout.padding))
        self._rel_layout.setContentsMargins(pad, pad, pad, pad)

    def add(self, control: Control) -> Control:
        self.children_controls.append(control)
        self._rel_layout.add_control_widget(control)
        return control


class _BoxContainer(Container):
    """Shared implementation for Column and Row smart flow containers."""

    def __init__(
        self,
        qt_widget: QWidget,
        box_layout: QBoxLayout,
        control_id: str = "",
    ) -> None:
        super().__init__(qt_widget, control_id=control_id)
        self._box_layout = box_layout
        self._apply_content_alignment("start")

    @property
    def box_layout(self) -> QBoxLayout:
        return self._box_layout

    def _apply_content_alignment(self, content_align: str) -> None:
        is_vertical = isinstance(self._box_layout, QVBoxLayout)
        if is_vertical:
            if content_align == "center":
                self._box_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
            elif content_align == "end":
                self._box_layout.setAlignment(Qt.AlignmentFlag.AlignBottom)
            else:
                self._box_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        else:
            if content_align == "center":
                self._box_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            elif content_align == "end":
                self._box_layout.setAlignment(Qt.AlignmentFlag.AlignRight)
            else:
                self._box_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)

    def apply_layout_props(self, layout: LayoutProps) -> None:
        super().apply_layout_props(layout)
        pad = max(0, int(layout.padding))
        self._box_layout.setContentsMargins(pad, pad, pad, pad)
        self._box_layout.setSpacing(max(0, int(layout.spacing)))
        self._apply_content_alignment(layout.content_align)

    def add(self, control: Control) -> Control:
        """Add a child control respecting its fill/alignment preferences."""
        self.children_controls.append(control)
        is_vertical = isinstance(self._box_layout, QVBoxLayout)
        lp = control._layout_props
        stretch = 1 if (lp.height_mode == "fill" if is_vertical else lp.width_mode == "fill") else 0
        if is_vertical:
            align = control.qt_alignment() if lp.width_mode != "fill" else Qt.AlignmentFlag(0)
        else:
            # In a Row, keep non-stretching items vertically centered cleanly unless stretched
            align = (
                Qt.AlignmentFlag.AlignVCenter
                if lp.height_mode != "fill"
                else Qt.AlignmentFlag(0)
            )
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


class Card(Container):
    """Titled visual section container (OS-styled GroupBox) supporting Column, Row, or Relative."""

    def __init__(
        self,
        title: str = "Section",
        control_id: str = "",
        padding: int = 12,
        spacing: int = 10,
        layout_mode: str = "column",
    ) -> None:
        group = QGroupBox(title)
        super().__init__(group, control_id=control_id)
        self._group = group
        self._layout_mode = layout_mode
        self._box_layout: QBoxLayout | None = None
        self._rel_layout: RelativeAnchorLayout | None = None

        if layout_mode == "relative":
            rel = RelativeAnchorLayout(group)
            rel.setContentsMargins(padding, padding, padding, padding)
            self._rel_layout = rel
        elif layout_mode == "row":
            box = QHBoxLayout(group)
            box.setContentsMargins(padding, padding, padding, padding)
            box.setSpacing(spacing)
            box.setAlignment(Qt.AlignmentFlag.AlignLeft)
            self._box_layout = box
        else:
            box = QVBoxLayout(group)
            box.setContentsMargins(padding, padding, padding, padding)
            box.setSpacing(spacing)
            box.setAlignment(Qt.AlignmentFlag.AlignTop)
            self._box_layout = box

    @property
    def title(self) -> str:
        return self._group.title()

    @title.setter
    def title(self, value: str) -> None:
        self._group.setTitle(str(value))

    def apply_layout_props(self, layout: LayoutProps) -> None:
        super().apply_layout_props(layout)
        pad = max(0, int(layout.padding))
        if self._rel_layout is not None:
            self._rel_layout.setContentsMargins(pad, pad, pad, pad)
        elif self._box_layout is not None:
            self._box_layout.setContentsMargins(pad, pad, pad, pad)
            self._box_layout.setSpacing(max(0, int(layout.spacing)))
            is_vertical = isinstance(self._box_layout, QVBoxLayout)
            if is_vertical:
                if layout.content_align == "center":
                    self._box_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
                elif layout.content_align == "end":
                    self._box_layout.setAlignment(Qt.AlignmentFlag.AlignBottom)
                else:
                    self._box_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            else:
                if layout.content_align == "center":
                    self._box_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)
                elif layout.content_align == "end":
                    self._box_layout.setAlignment(Qt.AlignmentFlag.AlignRight)
                else:
                    self._box_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)

    def add(self, control: Control) -> Control:
        self.children_controls.append(control)
        if self._rel_layout is not None:
            self._rel_layout.add_control_widget(control)
            return control
        assert self._box_layout is not None
        is_vertical = isinstance(self._box_layout, QVBoxLayout)
        lp = control._layout_props
        stretch = 1 if (lp.height_mode == "fill" if is_vertical else lp.width_mode == "fill") else 0
        if is_vertical:
            align = control.qt_alignment() if lp.width_mode != "fill" else Qt.AlignmentFlag(0)
        else:
            align = (
                Qt.AlignmentFlag.AlignVCenter
                if lp.height_mode != "fill"
                else Qt.AlignmentFlag(0)
            )
        if align:
            self._box_layout.addWidget(control.qt_widget, stretch, align)
        else:
            self._box_layout.addWidget(control.qt_widget, stretch)
        return control


class Tabs(Control):
    """Tabbed container supporting multiple named pages."""

    def __init__(self, control_id: str = "") -> None:
        self._tabs = QTabWidget()
        super().__init__(self._tabs, control_id=control_id)
        self.pages: list[Container] = []
        self._tabs.currentChanged.connect(lambda _idx: self._emit("change"))

    def add_tab(self, title: str, page: Container | None = None) -> Container:
        container: Container = page or Column(padding=12, spacing=10)
        self.pages.append(container)
        self._tabs.addTab(container.qt_widget, title)
        return container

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

    def apply_layout_props(self, layout: LayoutProps) -> None:
        # The base class resets minimum sizes, which would silently drop `size`.
        super().apply_layout_props(layout)
        if layout.width_mode != "fixed":
            self._widget.setMinimumWidth(self._size)
        if layout.height_mode != "fixed":
            self._widget.setMinimumHeight(self._size)

    @property
    def size(self) -> int:
        return self._size

    @size.setter
    def size(self, value: int) -> None:
        self._size = max(0, int(value))
        self._widget.setMinimumSize(self._size, self._size)
