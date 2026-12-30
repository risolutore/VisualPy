"""The icon used by the windows, the taskbar and the installer."""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize
from PySide6.QtGui import QImageReader
from visualpy_studio.ui.app_icon import ICON_SIZES, app_icon, ico_bytes


def test_ico_file_holds_every_size(qapp) -> None:
    buffer = QBuffer()
    buffer.setData(QByteArray(ico_bytes()))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, b"ico")
    sizes = []
    for index in range(reader.imageCount()):
        reader.jumpToImage(index)
        image = reader.read()
        assert not image.isNull(), reader.errorString()
        assert image.pixelColor(image.width() // 2, 1).alpha() > 0
        sizes.append(image.width())
    assert tuple(sizes) == ICON_SIZES


def test_window_icon_has_small_and_large_sizes(qapp) -> None:
    sizes = app_icon().availableSizes()
    assert QSize(16, 16) in sizes and QSize(256, 256) in sizes
