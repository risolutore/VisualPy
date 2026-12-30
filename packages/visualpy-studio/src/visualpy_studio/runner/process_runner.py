"""Live subprocess runner and Output Console dock for VisualPy Studio."""

from __future__ import annotations

import codecs
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from visualpy_studio.editor.monaco.widget import variables_private_to_studio
from visualpy_studio.i18n import i18n, t


def python_process_environment() -> QProcessEnvironment:
    """Environment for child Python processes: unbuffered and UTF-8 also on Windows pipes."""
    env = QProcessEnvironment.systemEnvironment()
    for name in variables_private_to_studio():
        env.remove(name)
    env.insert("PYTHONUNBUFFERED", "1")
    env.insert("PYTHONIOENCODING", "utf-8")
    return env


class Utf8StreamDecoder:
    """Decodes chunked output without breaking characters split between two chunks."""

    def __init__(self) -> None:
        self._decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")

    def feed(self, data: bytes) -> str:
        return self._decoder.decode(data)


class ProjectRunner(QObject):
    """Executes the user's VisualPy script in an isolated Python subprocess."""

    output_received = Signal(str)
    started = Signal()
    finished = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self._proc = QProcess(self)
        self._proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._proc.readyReadStandardOutput.connect(self._on_ready_read)
        self._proc.started.connect(self.started)
        self._proc.finished.connect(lambda code, _status: self.finished.emit(int(code)))
        self._proc.errorOccurred.connect(self._on_error)
        self._decoder = Utf8StreamDecoder()

    @property
    def is_running(self) -> bool:
        return self._proc.state() != QProcess.ProcessState.NotRunning

    def start(self, script_path: Path, working_dir: Path | None = None) -> None:
        if self.is_running:
            self.stop()
        cwd = working_dir or script_path.parent
        self._proc.setWorkingDirectory(str(cwd))
        self._proc.setProcessEnvironment(python_process_environment())
        self._decoder = Utf8StreamDecoder()
        self._proc.start(sys.executable, ["-u", str(script_path)])

    def stop(self) -> None:
        if not self.is_running:
            return
        self._proc.terminate()
        if not self._proc.waitForFinished(1500):
            self._proc.kill()
            self._proc.waitForFinished(1000)

    def _on_error(self, error: QProcess.ProcessError) -> None:
        # Qt never emits `finished` when the program could not be started at all
        if error == QProcess.ProcessError.FailedToStart:
            self.output_received.emit(f"{self._proc.errorString()}\n")
            self.finished.emit(-1)

    def _on_ready_read(self) -> None:
        raw = self._decoder.feed(bytes(self._proc.readAllStandardOutput()))
        if raw:
            self.output_received.emit(raw)


class OutputConsolePanel(QWidget):
    """Bottom output console displaying live stdout/stderr from running applications."""

    def __init__(self) -> None:
        super().__init__()
        self.setProperty("vpyRole", "sidebarPanel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 8)
        layout.setSpacing(6)

        header = QHBoxLayout()
        self._lbl_title = QLabel()
        self._lbl_title.setProperty("vpyVariant", "subtitle")
        self._btn_clear = QPushButton()
        self._btn_clear.setProperty("vpyRole", "toolbarBtn")
        header.addWidget(self._lbl_title)
        header.addStretch(1)
        header.addWidget(self._btn_clear)

        self._log = QPlainTextEdit()
        self._log.setObjectName("vpyConsoleLog")
        self._log.setReadOnly(True)
        self._log.setMaximumBlockCount(5000)
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        mono.setPointSize(10)
        self._log.setFont(mono)

        self._btn_clear.clicked.connect(self._log.clear)
        layout.addLayout(header)
        layout.addWidget(self._log, 1)

        i18n.language_changed.connect(self.retranslate_ui)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self._lbl_title.setText(t("console.title"))
        self._btn_clear.setText(t("console.clear"))

    def append_text(self, text: str) -> None:
        self._log.moveCursor(self._log.textCursor().MoveOperation.End)
        self._log.insertPlainText(text)
        self._log.ensureCursorVisible()

    def clear(self) -> None:
        self._log.clear()
