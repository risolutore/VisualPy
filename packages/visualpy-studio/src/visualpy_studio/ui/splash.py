"""Modern frameless vector-painted Splash Screen for VisualPy Studio."""

from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QApplication, QWidget


class VisualPySplashScreen(QWidget):
    """Sleek custom-painted IDE splash screen displaying live startup progress."""

    def __init__(self, version: str = "0.1.0", subtitle: str = "") -> None:
        super().__init__(
            None,
            Qt.WindowType.SplashScreen
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(480, 270)
        self._version = version
        self._subtitle = subtitle or "Modern Visual RAD IDE for Python"
        self._status_text = "Starting..."
        self._progress = 0.1  # 0.0 .. 1.0
        self._center_on_screen()

    def _center_on_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(
                geo.center().x() - self.width() // 2,
                geo.center().y() - self.height() // 2,
            )

    def set_progress(self, fraction: float, message: str) -> None:
        """Update the progress bar (0.0..1.0) and status message immediately."""
        self._progress = max(0.0, min(1.0, float(fraction)))
        self._status_text = message
        self.repaint()
        app = QApplication.instance()
        if app is not None:
            app.processEvents()

    def finish(self, main_window: QWidget) -> None:
        """Close the splash screen cleanly once the main IDE window is visible."""
        main_window.raise_()
        main_window.activateWindow()
        self.close()
        self.deleteLater()

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        card_rect = QRectF(4, 4, self.width() - 8, self.height() - 8)
        path = QPainterPath()
        path.addRoundedRect(card_rect, 14, 14)

        # Dark Studio gradient card background
        bg_grad = QLinearGradient(0, 0, self.width(), self.height())
        bg_grad.setColorAt(0.0, QColor("#181920"))
        bg_grad.setColorAt(1.0, QColor("#111217"))
        painter.fillPath(path, bg_grad)

        # Subtle top-left accent glow
        glow = QLinearGradient(0, 0, 220, 140)
        glow.setColorAt(0.0, QColor(59, 130, 246, 42))
        glow.setColorAt(1.0, QColor(59, 130, 246, 0))
        painter.fillPath(path, glow)

        # Outer hairline border
        painter.setPen(QPen(QColor("#2D313B"), 1.2))
        painter.drawPath(path)

        # Vector VisualPy window-grid emblem
        emblem_rect = QRectF(36, 46, 54, 54)
        emblem_grad = QLinearGradient(emblem_rect.topLeft(), emblem_rect.bottomRight())
        emblem_grad.setColorAt(0.0, QColor("#3B82F6"))
        emblem_grad.setColorAt(1.0, QColor("#6366F1"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(emblem_grad)
        painter.drawRoundedRect(emblem_rect, 12, 12)

        # Inner vector grid marks inside emblem
        painter.setPen(QPen(QColor("#FFFFFF"), 2.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        inner = emblem_rect.adjusted(12, 13, -12, -13)
        painter.drawRoundedRect(inner, 4, 4)
        painter.drawLine(
            int(inner.left()),
            int(inner.top() + 9),
            int(inner.right()),
            int(inner.top() + 9),
        )
        painter.drawLine(
            int(inner.left() + 10),
            int(inner.top() + 9),
            int(inner.left() + 10),
            int(inner.bottom()),
        )

        # Title & Version pill
        title_font = QFont()
        title_font.setPointSize(20)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(QColor("#F9FAFB"))
        painter.drawText(
            QRect(108, 44, 340, 34),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "VisualPy Studio",
        )

        sub_font = QFont()
        sub_font.setPointSize(10)
        painter.setFont(sub_font)
        painter.setPen(QColor("#9CA3AF"))
        painter.drawText(
            QRect(108, 78, 340, 22),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._subtitle,
        )

        # Version & license tag
        badge_font = QFont()
        badge_font.setPointSize(8)
        badge_font.setBold(True)
        painter.setFont(badge_font)
        badge_text = f"v{self._version}  ·  OPEN SOURCE MIT"
        bw = painter.fontMetrics().horizontalAdvance(badge_text) + 18
        badge_rect = QRectF(108, 108, bw, 22)
        painter.setPen(QPen(QColor("#2E3A59"), 1))
        painter.setBrush(QColor(37, 99, 235, 38))
        painter.drawRoundedRect(badge_rect, 6, 6)
        painter.setPen(QColor("#93C5FD"))
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, badge_text)

        # Status stage text
        status_font = QFont()
        status_font.setPointSize(9)
        painter.setFont(status_font)
        painter.setPen(QColor("#9CA3AF"))
        painter.drawText(
            QRect(36, 206, self.width() - 72, 20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._status_text,
        )

        # Bottom sleek progress track
        track_rect = QRectF(36, 232, self.width() - 72, 5)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#232630"))
        painter.drawRoundedRect(track_rect, 2.5, 2.5)

        if self._progress > 0:
            fill_w = max(10.0, track_rect.width() * self._progress)
            fill_rect = QRectF(track_rect.left(), track_rect.top(), fill_w, track_rect.height())
            bar_grad = QLinearGradient(fill_rect.topLeft(), fill_rect.topRight())
            bar_grad.setColorAt(0.0, QColor("#3B82F6"))
            bar_grad.setColorAt(1.0, QColor("#8B5CF6"))
            painter.setBrush(bar_grad)
            painter.drawRoundedRect(fill_rect, 2.5, 2.5)

        painter.end()
