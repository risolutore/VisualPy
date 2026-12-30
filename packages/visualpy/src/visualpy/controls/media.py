"""Picture control and the image-file helpers shared with the window icon."""

from __future__ import annotations

import warnings
from pathlib import Path

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import (
    QImageReader,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QWidget

from visualpy.controls.base import Control
from visualpy.fileio import resolve_project_file

IMAGE_FITS = ("contain", "cover", "stretch", "none")


def resolve_resource(source: str | Path, base_dir: Path | None) -> Path:
    """Locate a file chosen by application code; forms go through `resolve_project_file`."""
    path = Path(source)
    return path if path.is_absolute() or base_dir is None else base_dir / path


def is_readable_image(path: Path) -> bool:
    return path.is_file() and QImageReader(str(path)).canRead()


class _ImageView(QWidget):
    """Paints a pixmap scaled to the widget, whatever size the layout gives it."""

    def __init__(self) -> None:
        super().__init__()
        self.pixmap = QPixmap()
        self.fit = "contain"
        self.placeholder = ""
        self.on_click = lambda: None
        self._scaled = QPixmap()
        self._scaled_key: tuple[int, int, int] | None = None

    def set_pixmap(self, pixmap: QPixmap) -> None:
        self.pixmap = pixmap
        self._scaled_key = None
        self.updateGeometry()
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(48, 48) if self.pixmap.isNull() else self.pixmap.size()

    def minimumSizeHint(self) -> QSize:
        return QSize(16, 16)

    def target_rect(self) -> QRect:
        """Where the whole picture goes; with `cover` and `none` it may exceed the widget."""
        size = self.pixmap.size()
        if self.fit == "stretch":
            size = self.size()
        elif self.fit == "cover":
            size.scale(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding)
        elif self.fit != "none":
            size.scale(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        rect = QRect(0, 0, size.width(), size.height())
        rect.moveCenter(self.rect().center())
        return rect

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        if self.pixmap.isNull():
            if self.placeholder:
                self._paint_placeholder(painter)
            return
        target = self.target_rect()
        if target.isEmpty():
            return
        ratio = self.devicePixelRatioF()
        width, height = round(target.width() * ratio), round(target.height() * ratio)
        key = (width, height, self.pixmap.cacheKey())
        if key != self._scaled_key:  # Smooth scaling is too slow to repeat at every repaint
            self._scaled = self.pixmap.scaled(
                width,
                height,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._scaled_key = key
        painter.drawPixmap(target, self._scaled)

    def _paint_placeholder(self, painter: QPainter) -> None:
        color = self.palette().color(QPalette.ColorRole.PlaceholderText)
        painter.setPen(QPen(color, 1, Qt.PenStyle.DashLine))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        painter.drawText(
            self.rect().adjusted(6, 6, -6, -6),
            Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
            self.placeholder,
        )

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.on_click()


class Image(Control):
    """Picture loaded from a file (PNG, JPEG, SVG, ...) and scaled to the available space."""

    def __init__(
        self,
        source: str | Path = "",
        fit: str = "contain",
        control_id: str = "",
        base_dir: Path | None = None,
        warn_if_missing: bool = True,
        project_only: bool = False,
    ) -> None:
        self._view = _ImageView()
        super().__init__(self._view, control_id=control_id)
        self._source = ""
        self._base_dir = base_dir
        self._project_only = project_only  # Set for sources read from a form file
        self._view.on_click = lambda: self._emit("click")
        self.fit = fit
        self._source = str(source or "")
        # Without a folder this is only a first attempt: the window adopting the control retries
        self._load(warn=warn_if_missing and base_dir is not None)

    @property
    def source(self) -> str:
        """File to show; a relative path starts from the project folder (`assets/logo.png`)."""
        return self._source

    @source.setter
    def source(self, value: str | Path) -> None:
        self._source = str(value or "")
        self._project_only = False  # Application code may use any file
        self._load(warn=True)

    @property
    def fit(self) -> str:
        """`contain` (whole picture), `cover` (fill and crop), `stretch` or `none`."""
        return self._view.fit

    @fit.setter
    def fit(self, value: str) -> None:
        self._view.fit = value if value in IMAGE_FITS else "contain"
        self._view.update()

    @property
    def is_loaded(self) -> bool:
        return not self._view.pixmap.isNull()

    @property
    def placeholder(self) -> str:
        """Text shown inside a dashed frame while there is no picture (empty: nothing)."""
        return self._view.placeholder

    @placeholder.setter
    def placeholder(self, value: str) -> None:
        self._view.placeholder = str(value)
        self._view.update()

    def adopt_base_dir(self, base_dir: Path) -> None:
        """Resolve relative sources from `base_dir`, unless a folder was already given."""
        if self._base_dir is None:
            self._base_dir = base_dir
            self._load(warn=True)

    def _load(self, warn: bool) -> None:
        pixmap = QPixmap()
        if self._source:
            path: Path | None
            if self._project_only:
                path = resolve_project_file(self._source, self._base_dir)
            else:
                path = resolve_resource(self._source, self._base_dir)
            if path is not None and path.is_file():
                reader = QImageReader(str(path))
                reader.setAutoTransform(True)  # Phone photos store their rotation in metadata
                pixmap = QPixmap.fromImage(reader.read())
            if pixmap.isNull() and warn:
                warnings.warn(f"Image '{self.id}': cannot load '{self._source}'.", stacklevel=3)
        self._view.set_pixmap(pixmap)
