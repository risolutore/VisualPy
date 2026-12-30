"""WYSIWYG Smart Visual Canvas with Relative Anchoring, Live 4-Way HIG Guidelines, and Flow Drop Zones."""

from __future__ import annotations

from PySide6.QtCore import (
    QEvent,
    QObject,
    QPoint,
    QRect,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFont,
    QIcon,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPalette,
    QPen,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QTabBar,
    QVBoxLayout,
    QWidget,
)
from visualpy.controls import Control, Image
from visualpy.controls.media import resolve_resource
from visualpy.loader import build_control_tree
from visualpy.schema import LayoutProps, WidgetNode
from visualpy.theme import VARIANT_STYLESHEET, build_palette, is_system_dark

from visualpy_studio.i18n import i18n, t
from visualpy_studio.models import FormDocument
from visualpy_studio.models.guidelines import (
    GuideLine,
    RelativeGuideResult,
    compute_relative_guides,
)
from visualpy_studio.palette import MIME_CONTROL_TYPE

MIME_MOVE_NODE = "application/x-visualpy-move-node"

# Standard & OS HIG guideline colors
COLOR_SELECTION = QColor("#2563EB")
COLOR_GUIDE_STANDARD = QColor("#3B82F6")
COLOR_GUIDE_HIG_GREEN = QColor("#10B981")
COLOR_GUIDE_CENTER = QColor("#8B5CF6")
COLOR_GUIDE_ALIGN = QColor("#06B6D4")
COLOR_CONTAINER_WIRE = QColor(100, 116, 139, 135)

HANDLE_SIZE = 8
HANDLE_CURSORS: dict[str, Qt.CursorShape] = {
    "nw": Qt.CursorShape.SizeFDiagCursor,
    "se": Qt.CursorShape.SizeFDiagCursor,
    "ne": Qt.CursorShape.SizeBDiagCursor,
    "sw": Qt.CursorShape.SizeBDiagCursor,
    "n": Qt.CursorShape.SizeVerCursor,
    "s": Qt.CursorShape.SizeVerCursor,
    "w": Qt.CursorShape.SizeHorCursor,
    "e": Qt.CursorShape.SizeHorCursor,
}

# Default preview sizes when dragging new controls from the Toolbox onto a relative container
DEFAULT_DROP_SIZES: dict[str, tuple[int, int]] = {
    "Button": (104, 34),
    "Label": (160, 26),
    "TextBox": (220, 34),
    "TextArea": (240, 120),
    "DatePicker": (150, 34),
    "Image": (160, 120),
    "NumberBox": (140, 34),
    "CheckBox": (140, 26),
    "ComboBox": (180, 34),
    "Slider": (200, 28),
    "ProgressBar": (220, 26),
    "DialogButtons": (200, 36),
    "ListBox": (220, 150),
    "Table": (320, 180),
    "Row": (320, 54),
    "Column": (220, 160),
    "Card": (260, 160),
    "Panel": (240, 160),
    "Tabs": (320, 200),
    "Spacer": (48, 32),
}


def compute_handle_rects(rect: QRect) -> dict[str, QRect]:
    """Return the 8 interactive resize handle QRects around a selected widget rect."""
    hs = HANDLE_SIZE
    half = hs // 2
    cx = rect.center().x()
    cy = rect.center().y()
    return {
        "nw": QRect(rect.left() - half, rect.top() - half, hs, hs),
        "n": QRect(cx - half, rect.top() - half, hs, hs),
        "ne": QRect(rect.right() - half, rect.top() - half, hs, hs),
        "e": QRect(rect.right() - half, cy - half, hs, hs),
        "se": QRect(rect.right() - half, rect.bottom() - half, hs, hs),
        "s": QRect(cx - half, rect.bottom() - half, hs, hs),
        "sw": QRect(rect.left() - half, rect.bottom() - half, hs, hs),
        "w": QRect(rect.left() - half, cy - half, hs, hs),
    }


class _DesignOverlay(QWidget):
    """Transparent overlay painting container wireframes, selection, resize handles, and HIG guides."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

        self.container_outlines: list[tuple[QRect, str]] = []
        self.selection_rect: QRect | None = None
        self.selection_label: str = ""
        self.selection_is_relative_child: bool = False
        self.selection_anchors: LayoutProps | None = None
        self.selection_parent_rect: QRect | None = None

        # Flow drop indicator
        self.drop_rect: QRect | None = None
        self.drop_zone: str = ""
        self.drop_label: str = ""

        # Live relative drag / resize preview + 4-way distance guidelines
        self.relative_guide: RelativeGuideResult | None = None
        self.relative_container_rect: QRect | None = None
        self.relative_ghost_label: str = ""
        self.relative_is_flash: bool = False  # True when briefly flashing after keyboard nudge

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 1. Subtle dashed wireframes for all non-root containers
        if self.container_outlines:
            wire_pen = QPen(COLOR_CONTAINER_WIRE, 1, Qt.PenStyle.DashLine)
            tag_font = QFont()
            tag_font.setPointSize(7)
            for crect, ctag in self.container_outlines:
                if not crect.isValid():
                    continue
                painter.setPen(wire_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(crect.adjusted(1, 1, -1, -1), 4, 4)
                if ctag and crect.width() >= 64 and crect.height() >= 24:
                    painter.setFont(tag_font)
                    fm = painter.fontMetrics()
                    tw = fm.horizontalAdvance(ctag) + 8
                    th = fm.height() + 2
                    tr = QRect(crect.right() - tw - 2, crect.top() + 2, tw, th)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(100, 116, 139, 150))
                    painter.drawRoundedRect(tr, 2, 2)
                    painter.setPen(QColor("#FFFFFF"))
                    painter.drawText(tr, Qt.AlignmentFlag.AlignCenter, ctag)

        # 2. Selected control outline + anchor indicators + resize handles
        # (Hidden during active drag/resize so the live ghost & 4-way distance pills stay unobstructed)
        is_actively_dragging = self.relative_guide is not None and not self.relative_is_flash
        if self.selection_rect is not None and self.selection_rect.isValid() and not is_actively_dragging:
            r = self.selection_rect.adjusted(1, 1, -1, -1)

            # Subtle anchor lines from selected widget to its relative container edges
            if (
                self.selection_is_relative_child
                and self.selection_anchors is not None
                and self.selection_parent_rect is not None
                and self.relative_guide is None
            ):
                self._paint_anchor_pins(painter, r, self.selection_parent_rect, self.selection_anchors)

            pen = QPen(COLOR_SELECTION, 2, Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            painter.setBrush(QColor(37, 99, 235, 16))
            painter.drawRoundedRect(r, 4, 4)

            if self.selection_label:
                font = QFont()
                font.setPointSize(8)
                font.setBold(True)
                painter.setFont(font)
                fm = painter.fontMetrics()
                tw = fm.horizontalAdvance(self.selection_label) + 10
                th = fm.height() + 4
                bx = max(2, min(r.left(), self.width() - tw - 2))
                by = r.top() - th - 2 if r.top() >= th + 4 else r.top() + 2
                badge_rect = QRect(bx, by, tw, th)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(COLOR_SELECTION)
                painter.drawRoundedRect(badge_rect, 3, 3)
                painter.setPen(QColor("#FFFFFF"))
                painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, self.selection_label)

            # 8 interactive resize handles for relative children
            if self.selection_is_relative_child and self.relative_guide is None:
                painter.setPen(QPen(COLOR_SELECTION, 1.5))
                painter.setBrush(QColor("#FFFFFF"))
                for hrect in compute_handle_rects(self.selection_rect).values():
                    painter.drawRect(hrect)

        # 3. Live Relative Drag / Resize Ghost + 4-Way Distance Guidelines (Green = OS HIG!)
        if self.relative_guide is not None:
            self._paint_relative_guides(painter, self.relative_guide)

        # 4. Active Flow Container drop-zone indicator
        if self.drop_rect is not None and self.drop_zone:
            self._paint_flow_drop(painter, self.drop_rect, self.drop_zone, self.drop_label)

        painter.end()

    def _paint_anchor_pins(
        self, painter: QPainter, r: QRect, parent_rect: QRect, lp: LayoutProps
    ) -> None:
        pin_pen = QPen(QColor(37, 99, 235, 130), 1.2, Qt.PenStyle.DotLine)
        painter.setPen(pin_pen)
        cx = r.center().x()
        cy = r.center().y()
        if lp.anchor_left:
            painter.drawLine(parent_rect.left(), cy, r.left(), cy)
        if lp.anchor_right:
            painter.drawLine(r.right(), cy, parent_rect.right(), cy)
        if lp.anchor_top:
            painter.drawLine(cx, parent_rect.top(), cx, r.top())
        if lp.anchor_bottom:
            painter.drawLine(cx, r.bottom(), cx, parent_rect.bottom())
        if lp.anchor_h_center:
            painter.setPen(QPen(QColor(139, 92, 246, 130), 1.2, Qt.PenStyle.DotLine))
            painter.drawLine(cx, parent_rect.top(), cx, parent_rect.bottom())
        if lp.anchor_v_center:
            painter.setPen(QPen(QColor(139, 92, 246, 130), 1.2, Qt.PenStyle.DotLine))
            painter.drawLine(parent_rect.left(), cy, parent_rect.right(), cy)

    def _paint_relative_guides(self, painter: QPainter, guide: RelativeGuideResult) -> None:
        # Highlight target relative container
        if self.relative_container_rect is not None and self.relative_container_rect.isValid():
            any_hig = guide.hig_left or guide.hig_right or guide.hig_top or guide.hig_bottom
            frame_color = (
                QColor(16, 185, 129, 130) if any_hig else QColor(59, 130, 246, 110)
            )
            painter.setPen(QPen(frame_color, 1.5, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(self.relative_container_rect.adjusted(1, 1, -1, -1))

        # Draw all computed guide lines (4 container distances + center + sibling HIG spacing)
        for line in guide.lines:
            self._paint_single_guide_line(painter, line)

        # Draw live snapped ghost preview (unless merely flashing guides after nudge)
        if not self.relative_is_flash:
            gr = guide.snapped_rect
            any_hig = guide.hig_left or guide.hig_right or guide.hig_top or guide.hig_bottom
            border_col = COLOR_GUIDE_HIG_GREEN if any_hig else COLOR_SELECTION
            fill_col = QColor(16, 185, 129, 34) if any_hig else QColor(37, 99, 235, 34)
            painter.setPen(QPen(border_col, 2, Qt.PenStyle.SolidLine))
            painter.setBrush(fill_col)
            painter.drawRoundedRect(gr, 4, 4)

            # Size + label pill inside/above ghost
            info = (
                f"{self.relative_ghost_label}  {gr.width()}×{gr.height()}"
                if self.relative_ghost_label
                else f"{gr.width()}×{gr.height()}"
            )
            font = QFont()
            font.setPointSize(8)
            font.setBold(True)
            painter.setFont(font)
            fm = painter.fontMetrics()
            pw = fm.horizontalAdvance(info) + 12
            ph = fm.height() + 4
            px = max(2, min(gr.center().x() - pw // 2, self.width() - pw - 2))
            py = gr.center().y() - ph // 2
            pill = QRect(px, py, pw, ph)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(17, 24, 39, 215))
            painter.drawRoundedRect(pill, 4, 4)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, info)

    def _paint_single_guide_line(self, painter: QPainter, line: GuideLine) -> None:
        if line.is_hig_match:
            color = COLOR_GUIDE_HIG_GREEN
            pen = QPen(color, 2.0, Qt.PenStyle.SolidLine)
        elif line.kind == "center":
            color = COLOR_GUIDE_CENTER
            pen = QPen(color, 1.3, Qt.PenStyle.DashLine)
        elif line.kind == "align":
            color = COLOR_GUIDE_ALIGN
            pen = QPen(color, 1.1, Qt.PenStyle.DotLine)
        else:
            color = COLOR_GUIDE_STANDARD
            pen = QPen(color, 1.4, Qt.PenStyle.DashLine)

        painter.setPen(pen)
        painter.drawLine(line.x1, line.y1, line.x2, line.y2)

        # Draw subtle perpendicular end-caps on edge & HIG spacing measurement lines
        is_horiz = line.y1 == line.y2
        if line.kind in ("edge", "hig_edge", "hig_spacing"):
            cap_pen = QPen(color, 1.6, Qt.PenStyle.SolidLine)
            painter.setPen(cap_pen)
            cap = 4
            if is_horiz:
                painter.drawLine(line.x1, line.y1 - cap, line.x1, line.y1 + cap)
                painter.drawLine(line.x2, line.y2 - cap, line.x2, line.y2 + cap)
            else:
                painter.drawLine(line.x1 - cap, line.y1, line.x1 + cap, line.y1)
                painter.drawLine(line.x2 - cap, line.y2, line.x2 + cap, line.y2)

        # Measurement pill badge
        if line.label:
            font = QFont()
            font.setPointSize(8)
            font.setBold(line.is_hig_match)
            painter.setFont(font)
            fm = painter.fontMetrics()
            pw = fm.horizontalAdvance(line.label) + 10
            ph = fm.height() + 4

            mx = (line.x1 + line.x2) // 2
            my = (line.y1 + line.y2) // 2
            if is_horiz:
                seg_len = abs(line.x2 - line.x1)
                if seg_len < pw + 6:
                    # Short horizontal edge gap (e.g. 16px right/left margin): place pill neatly above
                    px = max(2, min(mx - pw // 2, self.width() - pw - 2))
                    py = max(2, my - ph - 8)
                else:
                    px = max(2, min(mx - pw // 2, self.width() - pw - 2))
                    py = max(2, min(my - ph - 4, self.height() - ph - 2))
            else:
                seg_len = abs(line.y2 - line.y1)
                if seg_len < ph + 4:
                    # Short vertical edge gap (e.g. 16px bottom/top margin): place pill to the left of the line
                    px = max(2, min(mx - pw - 6, self.width() - pw - 2))
                    py = max(2, min(my - ph // 2, self.height() - ph - 2))
                else:
                    px = max(2, min(mx + 6, self.width() - pw - 2))
                    py = max(2, min(my - ph // 2, self.height() - ph - 2))

            pill = QRect(px, py, pw, ph)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(pill, 4, 4)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, line.label)

    def _paint_flow_drop(
        self, painter: QPainter, dr: QRect, zone: str, label: str
    ) -> None:
        guide_color = (
            COLOR_GUIDE_HIG_GREEN if zone in ("left", "right") else QColor("#F59E0B")
        )
        if zone == "into":
            pen = QPen(guide_color, 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(QColor(245, 158, 11, 28))
            painter.drawRoundedRect(dr.adjusted(2, 2, -2, -2), 6, 6)
        elif zone == "before":
            bar = QRect(dr.left(), max(1, dr.top() - 2), dr.width(), 4)
            painter.fillRect(bar, guide_color)
        elif zone == "after":
            bar = QRect(dr.left(), min(self.height() - 5, dr.bottom() - 2), dr.width(), 4)
            painter.fillRect(bar, guide_color)
        elif zone == "left":
            bar = QRect(max(1, dr.left() - 2), dr.top(), 5, dr.height())
            painter.fillRect(bar, guide_color)
            painter.fillRect(
                QRect(dr.left(), dr.top(), max(12, dr.width() // 4), dr.height()),
                QColor(16, 185, 129, 36),
            )
        elif zone == "right":
            bar = QRect(min(self.width() - 6, dr.right() - 3), dr.top(), 5, dr.height())
            painter.fillRect(bar, guide_color)
            w_quarter = max(12, dr.width() // 4)
            painter.fillRect(
                QRect(dr.right() - w_quarter, dr.top(), w_quarter, dr.height()),
                QColor(16, 185, 129, 36),
            )

        if label:
            font = QFont()
            font.setPointSize(9)
            font.setBold(True)
            painter.setFont(font)
            fm = painter.fontMetrics()
            pw = fm.horizontalAdvance(label) + 16
            ph = fm.height() + 8
            px = max(4, min(dr.center().x() - pw // 2, self.width() - pw - 4))
            py = max(4, min(dr.center().y() - ph // 2, self.height() - ph - 4))
            pill = QRect(px, py, pw, ph)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(guide_color)
            painter.drawRoundedRect(pill, 4, 4)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, label)


class _FormSurface(QWidget):
    """Drop-enabled design surface hosting live PySide6 widgets + design overlay."""

    def __init__(self, canvas: SmartDesignCanvas) -> None:
        super().__init__()
        self._canvas = canvas
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self.overlay = _DesignOverlay(self)

    def resizeEvent(self, event: object) -> None:
        super().resizeEvent(event)  # type: ignore[arg-type]
        self.overlay.setGeometry(self.rect())
        self.overlay.raise_()
        self._canvas._schedule_overlay_sync()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        md = event.mimeData()
        if md.hasFormat(MIME_CONTROL_TYPE) or md.hasFormat(MIME_MOVE_NODE):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        pos = event.position().toPoint()
        md = event.mimeData()
        snap = not bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.AltModifier)
        if md.hasFormat(MIME_CONTROL_TYPE):
            ctrl_type = bytes(md.data(MIME_CONTROL_TYPE)).decode("utf-8")
            self._canvas._handle_toolbox_drag_hover(pos, ctrl_type, snap_enabled=snap)
            event.acceptProposedAction()
        elif md.hasFormat(MIME_MOVE_NODE):
            exclude_id = bytes(md.data(MIME_MOVE_NODE)).decode("utf-8")
            self._canvas._handle_flow_drag_hover(pos, exclude_id=exclude_id)
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, _event: QDragLeaveEvent) -> None:
        self._canvas._clear_drop_indicator()

    def dropEvent(self, event: QDropEvent) -> None:
        pos = event.position().toPoint()
        md = event.mimeData()
        snap = not bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.AltModifier)
        if md.hasFormat(MIME_CONTROL_TYPE):
            ctrl_type = bytes(md.data(MIME_CONTROL_TYPE)).decode("utf-8")
            self._canvas._handle_toolbox_drop(pos, ctrl_type, snap_enabled=snap)
            event.acceptProposedAction()
        elif md.hasFormat(MIME_MOVE_NODE):
            dragged_id = bytes(md.data(MIME_MOVE_NODE)).decode("utf-8")
            target_id, zone = self._canvas.compute_drop_target(pos, exclude_id=dragged_id)
            self._canvas._clear_drop_indicator()
            event.acceptProposedAction()
            QTimer.singleShot(
                0,
                lambda did=dragged_id, tid=target_id, z=zone: self._canvas.document.move_control(
                    did, target_id=tid, zone=z
                ),
            )
        else:
            event.ignore()


class SmartDesignCanvas(QScrollArea):
    """Scrollable WYSIWYG design workspace with relative HIG snapping and flow containers."""

    control_double_clicked = Signal(str)

    def __init__(self, document: FormDocument) -> None:
        super().__init__()
        self.setObjectName("vpyCanvasScroll")
        self.document = document
        self.setWidgetResizable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._live_controls: dict[str, Control] = {}
        self._widget_to_id: dict[QWidget, str] = {}
        self._preview_theme: str = "light"

        # Interactive direct pointer move / resize state
        self._press_global: QPoint | None = None
        self._press_node_id: str | None = None
        self._grab_offset: QPoint = QPoint(0, 0)
        self._drag_start_rect: QRect = QRect()
        self._is_moving: bool = False
        self._resize_handle: str | None = None
        self._active_rel_container_id: str | None = None
        self._active_rel_guide: RelativeGuideResult | None = None
        self._active_flow_target: tuple[str, str] | None = None

        # Outer workspace background
        self._workspace = QWidget()
        self._workspace.setObjectName("vpyCanvasBackdrop")
        ws_layout = QVBoxLayout(self._workspace)
        ws_layout.setContentsMargins(28, 24, 28, 28)
        ws_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        # Simulated OS Window Frame
        self._window_frame = QFrame()
        self._window_frame.setObjectName("vpyPreviewFrame")
        self._window_frame.setFrameShape(QFrame.Shape.StyledPanel)
        self._window_frame.setStyleSheet(
            "QFrame#vpyPreviewFrame { border: 1px solid #3F3F46; border-radius: 10px; }"
        )
        frame_layout = QVBoxLayout(self._window_frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        frame_layout.setSpacing(0)

        # Simulated Title Bar with OS HIG indicator badge
        self._title_bar = QWidget()
        self._title_bar.setFixedHeight(34)
        self._title_bar.setStyleSheet(
            "background-color: #374151; color: #F9FAFB;"
            "border-top-left-radius: 7px; border-top-right-radius: 7px;"
        )
        tb_layout = QHBoxLayout(self._title_bar)
        tb_layout.setContentsMargins(12, 0, 12, 0)
        tb_layout.setSpacing(8)
        dots = QLabel("● ● ●")
        dots.setStyleSheet("color: #9CA3AF; font-size: 11px;")
        self._lbl_window_icon = QLabel()
        self._lbl_window_title = QLabel()
        self._lbl_window_title.setStyleSheet("font-weight: 600; color: #F9FAFB;")
        self._lbl_hig_badge = QLabel()
        self._lbl_hig_badge.setStyleSheet(
            "background-color: rgba(16, 185, 129, 0.22); color: #6EE7B7;"
            "border: 1px solid rgba(16, 185, 129, 0.5); border-radius: 4px;"
            "padding: 1px 6px; font-size: 10px; font-weight: 600;"
        )
        self._lbl_window_size = QLabel()
        self._lbl_window_size.setStyleSheet("color: #D1D5DB; font-size: 11px;")
        tb_layout.addWidget(dots)
        tb_layout.addWidget(self._lbl_window_icon)
        tb_layout.addWidget(self._lbl_window_title, 1)
        tb_layout.addWidget(self._lbl_hig_badge)
        tb_layout.addWidget(self._lbl_window_size)
        self._title_bar.installEventFilter(self)

        # Live form surface
        self._surface = _FormSurface(self)
        self._surface.setAutoFillBackground(True)

        frame_layout.addWidget(self._title_bar)
        frame_layout.addWidget(self._surface, 1)
        ws_layout.addWidget(self._window_frame)
        self.setWidget(self._workspace)

        self._rebuild_timer = QTimer(self)
        self._rebuild_timer.setSingleShot(True)
        self._rebuild_timer.setInterval(0)
        self._rebuild_timer.timeout.connect(self.rebuild_canvas)

        self._overlay_timer = QTimer(self)
        self._overlay_timer.setSingleShot(True)
        self._overlay_timer.setInterval(0)
        self._overlay_timer.timeout.connect(self._update_selection_overlay)

        self._nudge_flash_timer = QTimer(self)
        self._nudge_flash_timer.setSingleShot(True)
        self._nudge_flash_timer.setInterval(750)
        self._nudge_flash_timer.timeout.connect(self._clear_drop_indicator)

        self.document.schema_changed.connect(self.schedule_rebuild)
        self.document.selection_changed.connect(lambda _id: self._schedule_overlay_sync())
        i18n.language_changed.connect(self.schedule_rebuild)

        self.rebuild_canvas()

    def schedule_rebuild(self) -> None:
        if not self._rebuild_timer.isActive():
            self._rebuild_timer.start()

    def _schedule_overlay_sync(self) -> None:
        if not self._overlay_timer.isActive():
            self._overlay_timer.start()

    def set_preview_theme(self, mode: str) -> None:
        self._preview_theme = mode
        self.rebuild_canvas()

    def _apply_preview_palette(self) -> None:
        """Give the form its own colors, independent of the Studio theme.

        While an application stylesheet is active Qt neither propagates a parent's palette nor
        keeps the text color set through it: backgrounds need the palette on every widget, text
        needs a stylesheet rule. The runtime variants (title, primary, danger...) come last so
        that they look as in the generated app, not as in Studio.
        """
        dark = self._preview_theme == "dark" or (
            self._preview_theme == "system" and is_system_dark()
        )
        palette = build_palette(dark)
        text = palette.color(QPalette.ColorRole.Text).name()
        muted = palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text).name()
        sheet = (
            f"QWidget {{ color: {text}; }}\nQWidget:disabled {{ color: {muted}; }}\n"
            f"{VARIANT_STYLESHEET}"
        )
        if self._surface.styleSheet() != sheet:
            self._surface.setStyleSheet(sheet)
        for widget in (self._surface, *self._surface.findChildren(QWidget)):
            widget.ensurePolished()  # Polishing later would bring the Studio palette back
            widget.setPalette(palette)

    def rebuild_canvas(self) -> None:
        """Re-render the live widget tree from FormDocument.schema with design-mode aids."""
        self._cancel_pointer_interaction()
        schema = self.document.schema
        hig = schema.hig_profile()
        mode_tag = (
            t("canvas.mode.relative")
            if schema.root.is_relative_container
            else t("canvas.mode.flow")
        )
        self._lbl_window_title.setText(schema.title)
        self._show_window_icon()
        self._lbl_hig_badge.setText(
            f"{hig.label} · {hig.window_margin}px / {hig.control_spacing}px · {mode_tag}"
        )
        self._lbl_window_size.setText(f"{schema.width} × {schema.height}")
        self._window_frame.setFixedSize(schema.width, schema.height + 34)

        while self._surface._layout.count():
            item = self._surface._layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        self._live_controls.clear()
        self._widget_to_id.clear()

        root_ctrl = build_control_tree(
            schema.root,
            registry=self._live_controls,
            placeholder_unknown=True,
            base_dir=self.document.project_dir,
        )
        for ctrl in self._live_controls.values():
            if isinstance(ctrl, Image) and not ctrl.is_loaded:
                key = "canvas.image_missing" if ctrl.source else "canvas.image_empty"
                ctrl.placeholder = t(key, source=ctrl.source)

        # Design-time empty placeholders so empty Row/Column/Card/Panel are always visible & droppable
        if not schema.root.children:
            hint = QLabel(t("canvas.empty_hint"))
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hint.setWordWrap(True)
            hint.setProperty("vpyVariant", "muted")
            hint.setMinimumHeight(140)
            lay = root_ctrl.qt_widget.layout()
            if lay is not None:
                lay.addWidget(hint)
        else:
            self._decorate_empty_containers(schema.root)

        self._surface._layout.addWidget(root_ctrl.qt_widget)
        self._apply_preview_palette()

        for cid, ctrl in self._live_controls.items():
            self._register_design_widget(ctrl.qt_widget, cid)

        # Force Qt layout pass immediately AND schedule next-tick sync so overlay is NEVER stale
        self._surface._layout.activate()
        root_ctrl.qt_widget.adjustSize()
        self._surface.overlay.setGeometry(self._surface.rect())
        self._surface.overlay.raise_()
        self._update_selection_overlay()
        self._schedule_overlay_sync()

    def _show_window_icon(self) -> None:
        source = self.document.schema.icon
        icon = QIcon()
        if source:
            icon = QIcon(str(resolve_resource(source, self.document.project_dir)))
        pixmap = icon.pixmap(QSize(16, 16), self.devicePixelRatioF())
        self._lbl_window_icon.setPixmap(pixmap)
        self._lbl_window_icon.setVisible(not pixmap.isNull())

    def _decorate_empty_containers(self, node: WidgetNode) -> None:
        for child in node.children:
            if child.is_container and child.type != "Tabs":
                ctrl = self._live_controls.get(child.id)
                if ctrl is not None and len(child.children) == 0:
                    w = ctrl.qt_widget
                    w.setMinimumSize(max(w.minimumWidth(), 110), max(w.minimumHeight(), 48))
                    placeholder = QLabel(f"{child.type} · {t('canvas.drop_here')}")
                    placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    placeholder.setStyleSheet(
                        "color: #64748B; font-size: 11px; background: transparent;"
                    )
                    lay = w.layout()
                    if lay is not None:
                        lay.addWidget(placeholder)
            self._decorate_empty_containers(child)

    def _register_design_widget(self, widget: QWidget, control_id: str) -> None:
        self._widget_to_id[widget] = control_id
        self._install_filter_recursive(widget)

    def _install_filter_recursive(self, widget: QWidget) -> None:
        widget.installEventFilter(self)
        widget.setMouseTracking(True)
        if widget is not self._surface:
            widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for child in widget.findChildren(QWidget):
            child.installEventFilter(self)
            child.setMouseTracking(True)
            if not isinstance(child, QTabBar):
                child.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def _resolve_control_id(self, obj: QObject) -> str | None:
        curr: QObject | None = obj
        while curr is not None and isinstance(curr, QWidget):
            if curr in self._widget_to_id:
                return self._widget_to_id[curr]
            if curr is self._surface:
                break
            curr = curr.parentWidget()
        return None

    def _is_inside_surface(self, obj: QObject) -> bool:
        return isinstance(obj, QWidget) and (
            obj is self._surface or self._surface.isAncestorOf(obj)
        )

    def _widget_rect_in_surface(self, widget: QWidget) -> QRect:
        top_left = widget.mapTo(self._surface, QPoint(0, 0))
        return QRect(top_left, widget.size())

    def _container_inner_rect_in_surface(self, container_id: str) -> QRect:
        ctrl = self._live_controls.get(container_id)
        if ctrl is None:
            return self._surface.rect()
        w = ctrl.qt_widget
        lay = w.layout()
        inner = lay.contentsRect() if lay is not None and lay.contentsRect().isValid() else w.rect()
        top_left = w.mapTo(self._surface, inner.topLeft())
        return QRect(top_left, inner.size())

    def _is_selected_relative_child(self, node_id: str) -> tuple[bool, WidgetNode | None]:
        if node_id == "root":
            return (False, None)
        parent_info = self.document.schema.find_parent(node_id)
        if parent_info is None:
            return (False, None)
        parent_node, _ = parent_info
        return (parent_node.is_relative_container, parent_node)

    def _hit_test_resize_handle(self, surface_pos: QPoint) -> str | None:
        sel_id = self.document.selected_id
        is_rel, _parent = self._is_selected_relative_child(sel_id)
        if not is_rel:
            return None
        ctrl = self._live_controls.get(sel_id)
        if ctrl is None:
            return None
        sel_rect = self._widget_rect_in_surface(ctrl.qt_widget)
        for handle_name, hrect in compute_handle_rects(sel_rect).items():
            if hrect.adjusted(-3, -3, 3, 3).contains(surface_pos):
                return handle_name
        return None

    def _sibling_rects_in_container(
        self, container_id: str, exclude_id: str | None = None
    ) -> list[QRect]:
        node = self.document.schema.find_node(container_id)
        if node is None:
            return []
        rects: list[QRect] = []
        for child in node.children:
            if child.id == exclude_id:
                continue
            ctrl = self._live_controls.get(child.id)
            if ctrl is not None and ctrl.qt_widget.isVisible():
                rects.append(self._widget_rect_in_surface(ctrl.qt_widget))
        return rects

    def _find_container_at(
        self, surface_pos: QPoint, exclude_id: str | None = None
    ) -> WidgetNode:
        """Find the innermost visible container enclosing surface_pos (excluding dragged subtree)."""
        schema = self.document.schema
        excluded: set[str] = set()
        if exclude_id:
            ex_node = schema.find_node(exclude_id)
            if ex_node:
                excluded = {n.id for n in schema.iter_nodes(ex_node)}

        best_node = schema.root
        best_area = 10**12
        for cid, ctrl in self._live_controls.items():
            if cid == "root" or cid in excluded:
                continue
            node = schema.find_node(cid)
            if node is None or not node.is_container or node.type == "Tabs":
                continue
            w = ctrl.qt_widget
            if not w.isVisible():
                continue
            rect = self._widget_rect_in_surface(w)
            if rect.contains(surface_pos):
                area = rect.width() * rect.height()
                if area <= best_area:
                    best_area = area
                    best_node = node
        return best_node

    def _cancel_pointer_interaction(self) -> None:
        self._press_global = None
        self._press_node_id = None
        self._is_moving = False
        self._resize_handle = None
        self._active_rel_container_id = None
        self._active_rel_guide = None
        self._active_flow_target = None
        self._surface.unsetCursor()
        self._clear_drop_indicator()

    # --- Event Filter: Selection, Direct Relative Move/Resize, Flow Move, & Layout Sync ---

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._title_bar and event.type() == QEvent.Type.MouseButtonPress:
            self.document.select("root")
            self.setFocus()
            return True

        if not self._is_inside_surface(watched):
            return super().eventFilter(watched, event)

        et = event.type()

        # Keep selection & container wireframes pixel-accurate after any Qt layout pass
        if et in (QEvent.Type.LayoutRequest, QEvent.Type.Resize, QEvent.Type.Move):
            if not self._is_moving and self._resize_handle is None:
                self._schedule_overlay_sync()
            return False

        if et == QEvent.Type.MouseButtonPress and isinstance(event, QMouseEvent):
            if event.button() == Qt.MouseButton.LeftButton:
                surface_pos = self._surface.mapFromGlobal(event.globalPosition().toPoint())
                # 1. Check resize handles on currently selected relative control first
                handle = self._hit_test_resize_handle(surface_pos)
                if handle is not None and self.document.selected_id != "root":
                    sel_id = self.document.selected_id
                    ctrl = self._live_controls.get(sel_id)
                    if ctrl is not None:
                        self._resize_handle = handle
                        self._press_node_id = sel_id
                        self._press_global = event.globalPosition().toPoint()
                        self._drag_start_rect = self._widget_rect_in_surface(ctrl.qt_widget)
                        self.setFocus()
                        return True

                # 2. Normal click: select control & arm potential move
                cid = self._resolve_control_id(watched) or "root"
                self.document.select(cid)
                self.setFocus()
                self._press_global = event.globalPosition().toPoint()
                self._press_node_id = cid if cid != "root" else None
                self._is_moving = False
                self._resize_handle = None
                if self._press_node_id and self._press_node_id in self._live_controls:
                    wrect = self._widget_rect_in_surface(
                        self._live_controls[self._press_node_id].qt_widget
                    )
                    self._drag_start_rect = wrect
                    self._grab_offset = surface_pos - wrect.topLeft()
                return not isinstance(watched, QTabBar)

        elif et == QEvent.Type.MouseMove and isinstance(event, QMouseEvent):
            surface_pos = self._surface.mapFromGlobal(event.globalPosition().toPoint())
            snap = not bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)

            # Active resize drag
            if (
                self._resize_handle is not None
                and self._press_node_id is not None
                and (event.buttons() & Qt.MouseButton.LeftButton)
            ):
                self._update_active_resize(surface_pos, snap_enabled=snap)
                return True

            # Active or starting move drag
            if (
                self._press_global is not None
                and self._press_node_id is not None
                and (event.buttons() & Qt.MouseButton.LeftButton)
            ):
                if not self._is_moving:
                    dist = (event.globalPosition().toPoint() - self._press_global).manhattanLength()
                    if dist >= QApplication.startDragDistance():
                        self._is_moving = True
                        self._surface.setCursor(Qt.CursorShape.ClosedHandCursor)
                if self._is_moving:
                    self._update_active_move(surface_pos, snap_enabled=snap)
                    return True

            # Hover cursor feedback for resize handles
            if not (event.buttons() & Qt.MouseButton.LeftButton):
                handle = self._hit_test_resize_handle(surface_pos)
                if handle is not None:
                    self._surface.setCursor(HANDLE_CURSORS[handle])
                else:
                    self._surface.unsetCursor()

        elif et == QEvent.Type.MouseButtonRelease and isinstance(event, QMouseEvent):
            if self._resize_handle is not None and self._press_node_id is not None:
                node_id = self._press_node_id
                cid = self._active_rel_container_id
                guide = self._active_rel_guide
                self._cancel_pointer_interaction()
                if cid is not None and guide is not None:
                    self.document.move_control_relative(node_id, cid, guide, resized=True)
                return True

            if self._is_moving and self._press_node_id is not None:
                node_id = self._press_node_id
                rel_cid = self._active_rel_container_id
                rel_guide = self._active_rel_guide
                flow_target = self._active_flow_target
                self._cancel_pointer_interaction()
                if rel_cid is not None and rel_guide is not None:
                    self.document.move_control_relative(node_id, rel_cid, rel_guide, resized=False)
                elif flow_target is not None:
                    self.document.move_control(node_id, flow_target[0], flow_target[1])
                return True

            self._press_global = None
            self._press_node_id = None

        elif et == QEvent.Type.MouseButtonDblClick and isinstance(event, QMouseEvent):
            self._cancel_pointer_interaction()
            cid = self._resolve_control_id(watched)
            if cid and cid != "root":
                QTimer.singleShot(0, lambda target=cid: self._emit_double_click(target))
                return True

        return super().eventFilter(watched, event)

    def _update_active_resize(self, surface_pos: QPoint, *, snap_enabled: bool) -> None:
        assert self._press_node_id is not None and self._resize_handle is not None
        is_rel, parent_node = self._is_selected_relative_child(self._press_node_id)
        if not is_rel or parent_node is None:
            return

        r = QRect(self._drag_start_rect)
        h = self._resize_handle
        if "w" in h:
            r.setLeft(min(surface_pos.x(), r.right() - 20))
        if "e" in h:
            r.setRight(max(surface_pos.x(), r.left() + 20))
        if "n" in h:
            r.setTop(min(surface_pos.y(), r.bottom() - 20))
        if "s" in h:
            r.setBottom(max(surface_pos.y(), r.top() + 20))

        container_rect = self._container_inner_rect_in_surface(parent_node.id)
        siblings = self._sibling_rects_in_container(parent_node.id, exclude_id=self._press_node_id)
        guide = compute_relative_guides(
            r,
            container_rect,
            self.document.schema.hig_profile(),
            is_window_root=(parent_node.id == "root"),
            sibling_rects=siblings,
            snap_enabled=snap_enabled,
            resize_handle=h,
        )
        self._active_rel_container_id = parent_node.id
        self._active_rel_guide = guide
        self._active_flow_target = None

        self._surface.overlay.drop_rect = None
        self._surface.overlay.drop_zone = ""
        self._surface.overlay.relative_guide = guide
        self._surface.overlay.relative_container_rect = container_rect
        self._surface.overlay.relative_ghost_label = self._press_node_id
        self._surface.overlay.relative_is_flash = False
        self._surface.overlay.update()

    def _update_active_move(self, surface_pos: QPoint, *, snap_enabled: bool) -> None:
        assert self._press_node_id is not None
        dragged_id = self._press_node_id
        target_container = self._find_container_at(surface_pos, exclude_id=dragged_id)

        if target_container.is_relative_container:
            proposed = QRect(surface_pos - self._grab_offset, self._drag_start_rect.size())
            container_rect = self._container_inner_rect_in_surface(target_container.id)
            siblings = self._sibling_rects_in_container(
                target_container.id, exclude_id=dragged_id
            )
            guide = compute_relative_guides(
                proposed,
                container_rect,
                self.document.schema.hig_profile(),
                is_window_root=(target_container.id == "root"),
                sibling_rects=siblings,
                snap_enabled=snap_enabled,
            )
            self._active_rel_container_id = target_container.id
            self._active_rel_guide = guide
            self._active_flow_target = None

            self._surface.overlay.drop_rect = None
            self._surface.overlay.drop_zone = ""
            self._surface.overlay.relative_guide = guide
            self._surface.overlay.relative_container_rect = container_rect
            self._surface.overlay.relative_ghost_label = dragged_id
            self._surface.overlay.relative_is_flash = False
            self._surface.overlay.update()
        else:
            # Target container is a Flow container (Column / Row / Card / Tab)
            self._active_rel_container_id = None
            self._active_rel_guide = None
            target_id, zone = self.compute_drop_target(surface_pos, exclude_id=dragged_id)
            self._active_flow_target = (target_id, zone)
            self._show_flow_drop_indicator(target_id, zone)

    # --- Toolbox External QDrag Handlers (Relative & Flow) ---

    def _default_drop_size_for(self, ctrl_type: str, container_rect: QRect, is_root: bool) -> QSize:
        hig = self.document.schema.hig_profile()
        m = hig.window_margin if is_root else hig.container_margin
        dw, dh = DEFAULT_DROP_SIZES.get(ctrl_type, (140, 36))
        if ctrl_type in ("Row", "DialogButtons"):
            dw = min(max(160, container_rect.width() - 2 * m), max(dw, container_rect.width() - 2 * m))
        dw = min(dw, max(40, container_rect.width() - 8))
        dh = min(dh, max(28, container_rect.height() - 8))
        return QSize(dw, dh)

    def _handle_toolbox_drag_hover(
        self, surface_pos: QPoint, ctrl_type: str, *, snap_enabled: bool
    ) -> None:
        container = self._find_container_at(surface_pos)
        if container.is_relative_container:
            container_rect = self._container_inner_rect_in_surface(container.id)
            sz = self._default_drop_size_for(
                ctrl_type, container_rect, is_root=(container.id == "root")
            )
            proposed = QRect(
                surface_pos.x() - sz.width() // 2,
                surface_pos.y() - sz.height() // 2,
                sz.width(),
                sz.height(),
            )
            siblings = self._sibling_rects_in_container(container.id)
            guide = compute_relative_guides(
                proposed,
                container_rect,
                self.document.schema.hig_profile(),
                is_window_root=(container.id == "root"),
                sibling_rects=siblings,
                snap_enabled=snap_enabled,
            )
            self._surface.overlay.drop_rect = None
            self._surface.overlay.drop_zone = ""
            self._surface.overlay.relative_guide = guide
            self._surface.overlay.relative_container_rect = container_rect
            self._surface.overlay.relative_ghost_label = ctrl_type
            self._surface.overlay.relative_is_flash = False
            self._surface.overlay.update()
        else:
            self._handle_flow_drag_hover(surface_pos)

    def _handle_toolbox_drop(
        self, surface_pos: QPoint, ctrl_type: str, *, snap_enabled: bool
    ) -> None:
        container = self._find_container_at(surface_pos)
        if container.is_relative_container:
            container_rect = self._container_inner_rect_in_surface(container.id)
            sz = self._default_drop_size_for(
                ctrl_type, container_rect, is_root=(container.id == "root")
            )
            proposed = QRect(
                surface_pos.x() - sz.width() // 2,
                surface_pos.y() - sz.height() // 2,
                sz.width(),
                sz.height(),
            )
            siblings = self._sibling_rects_in_container(container.id)
            guide = compute_relative_guides(
                proposed,
                container_rect,
                self.document.schema.hig_profile(),
                is_window_root=(container.id == "root"),
                sibling_rects=siblings,
                snap_enabled=snap_enabled,
            )
            self._clear_drop_indicator()
            cid = container.id
            QTimer.singleShot(
                0,
                lambda ct=ctrl_type, c=cid, g=guide: self.document.add_control_relative(
                    ct, c, g
                ),
            )
        else:
            target_id, zone = self.compute_drop_target(surface_pos)
            self._clear_drop_indicator()
            QTimer.singleShot(
                0,
                lambda ct=ctrl_type, tid=target_id, z=zone: self.document.add_control(
                    ct, target_id=tid, zone=z
                ),
            )

    def _emit_double_click(self, control_id: str) -> None:
        self.document.select(control_id)
        self.control_double_clicked.emit(control_id)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Escape and (self._is_moving or self._resize_handle is not None):
            self._cancel_pointer_interaction()
            event.accept()
            return

        if (
            key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace)
            and self.document.selected_id != "root"
        ):
            self.document.delete_control(self.document.selected_id)
            event.accept()
            return

        # Arrow-key nudging for controls inside relative containers (Shift = 8px, plain = 1px)
        if key in (
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
            Qt.Key.Key_Up,
            Qt.Key.Key_Down,
        ):
            sel_id = self.document.selected_id
            is_rel, parent_node = self._is_selected_relative_child(sel_id)
            if is_rel and parent_node is not None and sel_id in self._live_controls:
                step = 8 if (event.modifiers() & Qt.KeyboardModifier.ShiftModifier) else 1
                dx = -step if key == Qt.Key.Key_Left else (step if key == Qt.Key.Key_Right else 0)
                dy = -step if key == Qt.Key.Key_Up else (step if key == Qt.Key.Key_Down else 0)
                cur_rect = self._widget_rect_in_surface(self._live_controls[sel_id].qt_widget)
                moved = cur_rect.translated(dx, dy)
                container_rect = self._container_inner_rect_in_surface(parent_node.id)
                siblings = self._sibling_rects_in_container(parent_node.id, exclude_id=sel_id)
                guide = compute_relative_guides(
                    moved,
                    container_rect,
                    self.document.schema.hig_profile(),
                    is_window_root=(parent_node.id == "root"),
                    sibling_rects=siblings,
                    snap_enabled=False,  # Exact 1px/8px keyboard nudge, still highlights green at HIG!
                )
                self.document.move_control_relative(sel_id, parent_node.id, guide, resized=False)
                # Briefly flash the 4-way distance guidelines so user sees exact pixel distances
                QTimer.singleShot(
                    10,
                    lambda g=guide, cr=container_rect: self._flash_nudge_guides(g, cr),
                )
                event.accept()
                return

        super().keyPressEvent(event)

    def _flash_nudge_guides(self, guide: RelativeGuideResult, container_rect: QRect) -> None:
        self._surface.overlay.relative_guide = guide
        self._surface.overlay.relative_container_rect = container_rect
        self._surface.overlay.relative_is_flash = True
        self._surface.overlay.update()
        self._nudge_flash_timer.start()

    # --- Improved Flow Container Drop Target Resolution ---

    def compute_drop_target(
        self, surface_pos: QPoint, exclude_id: str | None = None
    ) -> tuple[str, str]:
        """Determine (target_control_id, smart_drop_zone) for flow containers."""
        schema = self.document.schema
        excluded_ids: set[str] = set()
        if exclude_id:
            ex_node = schema.find_node(exclude_id)
            if ex_node:
                excluded_ids = {n.id for n in schema.iter_nodes(ex_node)}

        best_id = "root"
        best_area = 10**12

        for cid, ctrl in self._live_controls.items():
            if cid == "root" or cid in excluded_ids:
                continue
            w = ctrl.qt_widget
            if not w.isVisible():
                continue
            rect = self._widget_rect_in_surface(w)
            if rect.contains(surface_pos):
                area = rect.width() * rect.height()
                if area <= best_area:
                    best_area = area
                    best_id = cid

        if best_id == "root":
            return ("root", "into")

        target_node = schema.find_node(best_id)
        target_ctrl = self._live_controls[best_id]
        rect = self._widget_rect_in_surface(target_ctrl.qt_widget)
        rx = (surface_pos.x() - rect.left()) / max(1, rect.width())
        ry = (surface_pos.y() - rect.top()) / max(1, rect.height())

        if target_node and target_node.is_container:
            # Empty containers accept drop anywhere inside them (never wrap an empty Row/Column!)
            if len(target_node.children) == 0:
                return (best_id, "into")
            # Non-empty container empty interior drops directly inside it
            return (best_id, "into")

        # Target is a leaf control: adapt drop zones to its parent flow orientation!
        parent_info = schema.find_parent(best_id)
        parent_mode = parent_info[0].effective_container_mode() if parent_info else "column"

        if parent_mode == "row":
            # Inside a Row: left half inserts left, right half inserts right
            return (best_id, "left" if rx < 0.50 else "right")

        # Inside a Column / Card / Tab: outer 18% left/right creates Auto-Row; center splits above/below
        if rx <= 0.18:
            return (best_id, "left")
        if rx >= 0.82:
            return (best_id, "right")
        if ry < 0.50:
            return (best_id, "before")
        return (best_id, "after")

    def _show_flow_drop_indicator(self, target_id: str, zone: str) -> None:
        ctrl = self._live_controls.get(target_id)
        if ctrl is None:
            self._clear_drop_indicator()
            return
        self._surface.overlay.relative_guide = None
        self._surface.overlay.relative_container_rect = None
        self._surface.overlay.relative_is_flash = False
        self._surface.overlay.drop_rect = self._widget_rect_in_surface(ctrl.qt_widget)
        self._surface.overlay.drop_zone = zone
        self._surface.overlay.drop_label = t(f"canvas.zone.{zone}")
        self._surface.overlay.update()

    def _handle_flow_drag_hover(
        self, surface_pos: QPoint, exclude_id: str | None = None
    ) -> None:
        target_id, zone = self.compute_drop_target(surface_pos, exclude_id=exclude_id)
        self._show_flow_drop_indicator(target_id, zone)

    def _clear_drop_indicator(self) -> None:
        self._surface.overlay.drop_rect = None
        self._surface.overlay.drop_zone = ""
        self._surface.overlay.drop_label = ""
        self._surface.overlay.relative_guide = None
        self._surface.overlay.relative_container_rect = None
        self._surface.overlay.relative_ghost_label = ""
        self._surface.overlay.relative_is_flash = False
        self._surface.overlay.update()

    def _update_selection_overlay(self) -> None:
        # Collect subtle wireframes for all visible non-root containers
        outlines: list[tuple[QRect, str]] = []
        schema = self.document.schema
        for cid, ctrl in self._live_controls.items():
            if cid == "root":
                continue
            node = schema.find_node(cid)
            if node is not None and node.is_container and ctrl.qt_widget.isVisible():
                outlines.append(
                    (self._widget_rect_in_surface(ctrl.qt_widget), f"{cid} · {node.type}")
                )
        self._surface.overlay.container_outlines = outlines

        sel_id = self.document.selected_id
        ctrl = self._live_controls.get(sel_id)
        if ctrl is None or sel_id == "root":
            self._surface.overlay.selection_rect = self._surface.rect()
            self._surface.overlay.selection_label = f"{schema.name} (Window)"
            self._surface.overlay.selection_is_relative_child = False
            self._surface.overlay.selection_anchors = None
            self._surface.overlay.selection_parent_rect = None
        else:
            node = schema.find_node(sel_id)
            type_label = node.type if node else ""
            is_rel, parent_node = self._is_selected_relative_child(sel_id)
            self._surface.overlay.selection_rect = self._widget_rect_in_surface(ctrl.qt_widget)
            self._surface.overlay.selection_label = f"{sel_id} : {type_label}"
            self._surface.overlay.selection_is_relative_child = is_rel
            self._surface.overlay.selection_anchors = node.layout if node else None
            self._surface.overlay.selection_parent_rect = (
                self._container_inner_rect_in_surface(parent_node.id)
                if is_rel and parent_node is not None
                else None
            )
        self._surface.overlay.raise_()
        self._surface.overlay.update()
