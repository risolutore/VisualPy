"""WYSIWYG Smart Visual Canvas with magnetic side-by-side drop zones and live preview."""

from __future__ import annotations

from PySide6.QtCore import (
    QByteArray,
    QEvent,
    QMimeData,
    QObject,
    QPoint,
    QRect,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDrag,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFont,
    QKeyEvent,
    QMouseEvent,
    QPainter,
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
from visualpy.controls import Control
from visualpy.loader import build_control_tree
from visualpy.theme import build_palette

from visualpy_studio.i18n import i18n, t
from visualpy_studio.models import FormDocument
from visualpy_studio.palette import MIME_CONTROL_TYPE

MIME_MOVE_NODE = "application/x-visualpy-move-node"


class _DesignOverlay(QWidget):
    """Transparent overlay painting selection outlines, control badges, and magnetic drop guides."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.selection_rect: QRect | None = None
        self.selection_label: str = ""
        self.drop_rect: QRect | None = None
        self.drop_zone: str = ""
        self.drop_label: str = ""

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 1. Selected control outline + badge
        if self.selection_rect is not None and self.selection_rect.isValid():
            r = self.selection_rect.adjusted(1, 1, -1, -1)
            pen = QPen(QColor("#2563EB"), 2, Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            painter.setBrush(QColor(37, 99, 235, 18))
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
                by = r.top() - th if r.top() >= th + 2 else r.top() + 2
                badge_rect = QRect(bx, by, tw, th)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#2563EB"))
                painter.drawRoundedRect(badge_rect, 3, 3)
                painter.setPen(QColor("#FFFFFF"))
                painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, self.selection_label)

        # 2. Active magnetic drop-zone indicator
        if self.drop_rect is not None and self.drop_zone:
            dr = self.drop_rect
            guide_color = (
                QColor("#10B981") if self.drop_zone in ("left", "right") else QColor("#F59E0B")
            )
            if self.drop_zone == "into":
                pen = QPen(guide_color, 2, Qt.PenStyle.DashLine)
                painter.setPen(pen)
                painter.setBrush(QColor(245, 158, 11, 28))
                painter.drawRoundedRect(dr.adjusted(2, 2, -2, -2), 6, 6)
            elif self.drop_zone == "before":
                bar = QRect(dr.left(), max(1, dr.top() - 2), dr.width(), 4)
                painter.fillRect(bar, guide_color)
            elif self.drop_zone == "after":
                bar = QRect(dr.left(), min(self.height() - 5, dr.bottom() - 2), dr.width(), 4)
                painter.fillRect(bar, guide_color)
            elif self.drop_zone == "left":
                bar = QRect(max(1, dr.left() - 2), dr.top(), 5, dr.height())
                painter.fillRect(bar, guide_color)
                painter.fillRect(
                    QRect(dr.left(), dr.top(), max(12, dr.width() // 4), dr.height()),
                    QColor(16, 185, 129, 36),
                )
            elif self.drop_zone == "right":
                bar = QRect(min(self.width() - 6, dr.right() - 3), dr.top(), 5, dr.height())
                painter.fillRect(bar, guide_color)
                w_quarter = max(12, dr.width() // 4)
                painter.fillRect(
                    QRect(dr.right() - w_quarter, dr.top(), w_quarter, dr.height()),
                    QColor(16, 185, 129, 36),
                )

            if self.drop_label:
                font = QFont()
                font.setPointSize(9)
                font.setBold(True)
                painter.setFont(font)
                fm = painter.fontMetrics()
                pw = fm.horizontalAdvance(self.drop_label) + 16
                ph = fm.height() + 8
                px = max(4, min(dr.center().x() - pw // 2, self.width() - pw - 4))
                py = max(4, min(dr.center().y() - ph // 2, self.height() - ph - 4))
                pill = QRect(px, py, pw, ph)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(guide_color)
                painter.drawRoundedRect(pill, 4, 4)
                painter.setPen(QColor("#FFFFFF"))
                painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, self.drop_label)

        painter.end()


class _FormSurface(QWidget):
    """Drop-enabled design surface hosting the live PySide6 widgets."""

    def __init__(self, canvas: SmartDesignCanvas) -> None:
        super().__init__()
        self._canvas = canvas
        self.setAcceptDrops(True)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self.overlay = _DesignOverlay(self)

    def resizeEvent(self, event: object) -> None:
        super().resizeEvent(event)  # type: ignore[arg-type]
        self.overlay.setGeometry(self.rect())
        self.overlay.raise_()
        self._canvas._update_selection_overlay()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        md = event.mimeData()
        if md.hasFormat(MIME_CONTROL_TYPE) or md.hasFormat(MIME_MOVE_NODE):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        pos = event.position().toPoint()
        exclude_id: str | None = None
        if event.mimeData().hasFormat(MIME_MOVE_NODE):
            exclude_id = bytes(event.mimeData().data(MIME_MOVE_NODE)).decode("utf-8")
        self._canvas._handle_drag_hover(pos, exclude_id=exclude_id)
        event.acceptProposedAction()

    def dragLeaveEvent(self, _event: QDragLeaveEvent) -> None:
        self._canvas._clear_drop_indicator()

    def dropEvent(self, event: QDropEvent) -> None:
        pos = event.position().toPoint()
        md = event.mimeData()
        if md.hasFormat(MIME_CONTROL_TYPE):
            ctrl_type = bytes(md.data(MIME_CONTROL_TYPE)).decode("utf-8")
            target_id, zone = self._canvas.compute_drop_target(pos)
            self._canvas._clear_drop_indicator()
            event.acceptProposedAction()
            # Defer widget mutation until Wayland/X11 finishes QDrag handshake
            QTimer.singleShot(
                0,
                lambda ct=ctrl_type, tid=target_id, z=zone: self._canvas.document.add_control(
                    ct, target_id=tid, zone=z
                ),
            )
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
    """Scrollable WYSIWYG design workspace simulating the user's live window."""

    control_double_clicked = Signal(str)

    def __init__(self, document: FormDocument) -> None:
        super().__init__()
        self.setObjectName("vpyCanvasScroll")
        self.document = document
        self.setWidgetResizable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._live_controls: dict[str, Control] = {}
        self._widget_to_id: dict[QWidget, str] = {}
        self._drag_origin: QPoint | None = None
        self._drag_node_id: str | None = None
        self._preview_theme: str = "light"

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

        # Simulated Title Bar
        self._title_bar = QWidget()
        self._title_bar.setFixedHeight(34)
        self._title_bar.setStyleSheet(
            "background-color: #374151; color: #F9FAFB;"
            "border-top-left-radius: 7px; border-top-right-radius: 7px;"
        )
        tb_layout = QHBoxLayout(self._title_bar)
        tb_layout.setContentsMargins(12, 0, 12, 0)
        dots = QLabel("● ● ●")
        dots.setStyleSheet("color: #9CA3AF; font-size: 11px;")
        self._lbl_window_title = QLabel()
        self._lbl_window_title.setStyleSheet("font-weight: 600; color: #F9FAFB;")
        self._lbl_window_size = QLabel()
        self._lbl_window_size.setStyleSheet("color: #D1D5DB; font-size: 11px;")
        tb_layout.addWidget(dots)
        tb_layout.addSpacing(8)
        tb_layout.addWidget(self._lbl_window_title, 1)
        tb_layout.addWidget(self._lbl_window_size)
        self._title_bar.installEventFilter(self)

        # Live form surface (defaults to clean light desktop window surface)
        self._surface = _FormSurface(self)
        self._surface.setPalette(build_palette(dark=False))
        self._surface.setAutoFillBackground(True)

        frame_layout.addWidget(self._title_bar)
        frame_layout.addWidget(self._surface, 1)
        ws_layout.addWidget(self._window_frame)
        self.setWidget(self._workspace)

        self._rebuild_timer = QTimer(self)
        self._rebuild_timer.setSingleShot(True)
        self._rebuild_timer.setInterval(0)
        self._rebuild_timer.timeout.connect(self.rebuild_canvas)

        self.document.schema_changed.connect(self.schedule_rebuild)
        self.document.selection_changed.connect(lambda _id: self._update_selection_overlay())
        i18n.language_changed.connect(lambda _lang: self.schedule_rebuild())

        self.rebuild_canvas()

    def schedule_rebuild(self) -> None:
        """Coalesce multiple rapid schema updates into a single next-tick canvas rebuild."""
        if not self._rebuild_timer.isActive():
            self._rebuild_timer.start()

    def set_preview_theme(self, mode: str) -> None:
        """Preview Light or Dark palette directly on the simulated window surface."""
        self._preview_theme = mode
        if mode == "dark":
            self._surface.setPalette(build_palette(dark=True))
            self._surface.setAutoFillBackground(True)
        elif mode == "light":
            self._surface.setPalette(build_palette(dark=False))
            self._surface.setAutoFillBackground(True)
        else:
            self._surface.setPalette(QApplication.palette())
            self._surface.setAutoFillBackground(True)
        self.rebuild_canvas()

    def rebuild_canvas(self) -> None:
        """Re-render the live widget tree from FormDocument.schema."""
        schema = self.document.schema
        self._lbl_window_title.setText(schema.title)
        self._lbl_window_size.setText(f"{schema.width} × {schema.height}")
        self._window_frame.setFixedSize(schema.width, schema.height + 34)

        # Clear previous rendered root
        while self._surface._layout.count():
            item = self._surface._layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        self._live_controls.clear()
        self._widget_to_id.clear()

        root_ctrl = build_control_tree(schema.root, registry=self._live_controls)
        if not schema.root.children:
            hint = QLabel(t("canvas.empty_hint"))
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hint.setWordWrap(True)
            hint.setProperty("vpyVariant", "muted")
            hint.setMinimumHeight(140)
            root_ctrl.qt_widget.layout().addWidget(hint)  # type: ignore[union-attr]

        self._surface._layout.addWidget(root_ctrl.qt_widget)

        for cid, ctrl in self._live_controls.items():
            self._register_design_widget(ctrl.qt_widget, cid)

        self._surface.overlay.setGeometry(self._surface.rect())
        self._surface.overlay.raise_()
        self._update_selection_overlay()

    def _register_design_widget(self, widget: QWidget, control_id: str) -> None:
        self._widget_to_id[widget] = control_id
        self._install_filter_recursive(widget)

    def _install_filter_recursive(self, widget: QWidget) -> None:
        widget.installEventFilter(self)
        # Prevent text inputs from stealing keyboard focus while dragging in design mode
        if widget is not self._surface:
            widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for child in widget.findChildren(QWidget):
            child.installEventFilter(self)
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

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._title_bar and event.type() == QEvent.Type.MouseButtonPress:
            self.document.select("root")
            self.setFocus()
            return True

        # QAbstractScrollArea internally installs `self` as eventFilter on its scrollbars
        # and viewport; never intercept events outside the simulated form surface!
        if not self._is_inside_surface(watched):
            return super().eventFilter(watched, event)

        et = event.type()
        if et == QEvent.Type.MouseButtonPress and isinstance(event, QMouseEvent):
            if event.button() == Qt.MouseButton.LeftButton:
                cid = self._resolve_control_id(watched) or "root"
                self.document.select(cid)
                self.setFocus()
                self._drag_origin = event.globalPosition().toPoint()
                self._drag_node_id = cid if cid != "root" else None
                # Let QTabBar process click so users can switch tabs in design mode!
                return not isinstance(watched, QTabBar)

        elif et == QEvent.Type.MouseMove and isinstance(event, QMouseEvent):
            if (
                self._drag_origin is not None
                and self._drag_node_id is not None
                and (event.buttons() & Qt.MouseButton.LeftButton)
            ):
                dist = (event.globalPosition().toPoint() - self._drag_origin).manhattanLength()
                if dist >= QApplication.startDragDistance():
                    node_id = self._drag_node_id
                    self._drag_origin = None
                    self._drag_node_id = None
                    mime = QMimeData()
                    mime.setData(MIME_MOVE_NODE, QByteArray(node_id.encode("utf-8")))
                    drag = QDrag(self)
                    drag.setMimeData(mime)
                    drag.exec(Qt.DropAction.MoveAction)
                    return True

        elif et == QEvent.Type.MouseButtonRelease:
            self._drag_origin = None
            self._drag_node_id = None

        elif et == QEvent.Type.MouseButtonDblClick and isinstance(event, QMouseEvent):
            self._drag_origin = None
            self._drag_node_id = None
            cid = self._resolve_control_id(watched)
            if cid and cid != "root":
                # Defer view switch & focus transfer until mouse event dispatch finishes cleanly
                QTimer.singleShot(0, lambda target=cid: self._emit_double_click(target))
                return True

        return super().eventFilter(watched, event)

    def _emit_double_click(self, control_id: str) -> None:
        self.document.select(control_id)
        self.control_double_clicked.emit(control_id)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if (
            event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace)
            and self.document.selected_id != "root"
        ):
            self.document.delete_control(self.document.selected_id)
            event.accept()
            return
        super().keyPressEvent(event)

    def _widget_rect_in_surface(self, widget: QWidget) -> QRect:
        top_left = widget.mapTo(self._surface, QPoint(0, 0))
        return QRect(top_left, widget.size())

    def compute_drop_target(
        self, surface_pos: QPoint, exclude_id: str | None = None
    ) -> tuple[str, str]:
        """Determine (target_control_id, smart_drop_zone) at surface_pos."""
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

        if target_node and target_node.is_container and 0.20 < rx < 0.80 and 0.24 < ry < 0.76:
            return (best_id, "into")
        if rx <= 0.20:
            return (best_id, "left")
        if rx >= 0.80:
            return (best_id, "right")
        if ry < 0.50:
            return (best_id, "before")
        return (best_id, "after")

    def _handle_drag_hover(self, surface_pos: QPoint, exclude_id: str | None = None) -> None:
        target_id, zone = self.compute_drop_target(surface_pos, exclude_id=exclude_id)
        ctrl = self._live_controls.get(target_id)
        if ctrl is None:
            self._clear_drop_indicator()
            return
        self._surface.overlay.drop_rect = self._widget_rect_in_surface(ctrl.qt_widget)
        self._surface.overlay.drop_zone = zone
        self._surface.overlay.drop_label = t(f"canvas.zone.{zone}")
        self._surface.overlay.update()

    def _clear_drop_indicator(self) -> None:
        self._surface.overlay.drop_rect = None
        self._surface.overlay.drop_zone = ""
        self._surface.overlay.drop_label = ""
        self._surface.overlay.update()

    def _update_selection_overlay(self) -> None:
        sel_id = self.document.selected_id
        ctrl = self._live_controls.get(sel_id)
        if ctrl is None or sel_id == "root":
            self._surface.overlay.selection_rect = self._surface.rect()
            self._surface.overlay.selection_label = f"{self.document.schema.name} (Window)"
        else:
            node = self.document.schema.find_node(sel_id)
            type_label = node.type if node else ""
            self._surface.overlay.selection_rect = self._widget_rect_in_surface(ctrl.qt_widget)
            self._surface.overlay.selection_label = f"{sel_id} : {type_label}"
        self._surface.overlay.raise_()
        self._surface.overlay.update()
