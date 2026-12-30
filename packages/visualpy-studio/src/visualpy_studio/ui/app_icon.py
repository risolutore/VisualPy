"""VisualPy emblem: drawn once, used by the splash screen, the windows and the installer."""

from __future__ import annotations

import sys

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QLinearGradient, QPainter, QPen, QPixmap

_UNIT = 54  # The emblem is designed on a 54x54 grid
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)
APP_USER_MODEL_ID = "VisualPy.Studio"  # Also set on the shortcuts created by the installer


def paint_emblem(painter: QPainter, rect: QRectF) -> None:
    """Paint the rounded blue window-grid emblem inside `rect`."""
    painter.save()
    painter.translate(rect.topLeft())
    painter.scale(rect.width() / _UNIT, rect.height() / _UNIT)

    gradient = QLinearGradient(0, 0, _UNIT, _UNIT)
    gradient.setColorAt(0.0, QColor("#3B82F6"))
    gradient.setColorAt(1.0, QColor("#6366F1"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(QRectF(0, 0, _UNIT, _UNIT), 12, 12)

    painter.setPen(QPen(QColor("#FFFFFF"), 2.0))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(12, 13, 30, 28), 4, 4)
    painter.drawLine(12, 22, 42, 22)
    painter.drawLine(22, 22, 22, 41)
    painter.restore()


def emblem_image(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    paint_emblem(painter, QRectF(0, 0, size, size))
    painter.end()
    return image


def app_icon() -> QIcon:
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(QPixmap.fromImage(emblem_image(size)))
    return icon


def ico_bytes() -> bytes:
    """The emblem as a Windows .ico file holding one PNG per size."""
    pngs = []
    for size in ICON_SIZES:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        emblem_image(size).save(buffer, "PNG")
        pngs.append(bytes(buffer.data()))

    header = b"\x00\x00\x01\x00" + len(pngs).to_bytes(2, "little")
    offset = len(header) + 16 * len(pngs)
    entries = b""
    for size, png in zip(ICON_SIZES, pngs, strict=True):
        side = size % 256  # The format stores 256 as 0
        entries += bytes((side, side, 0, 0, 1, 0, 32, 0))
        entries += len(png).to_bytes(4, "little") + offset.to_bytes(4, "little")
        offset += len(png)
    return header + entries + b"".join(pngs)


def set_windows_app_id() -> None:
    """Group the Studio under its own taskbar button instead of the Python interpreter's."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
