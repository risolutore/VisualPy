"""Qt widget that hosts Monaco and mirrors its text on the Python side.

The rest of Studio needs synchronous access to the code (save, run, event generation), while a web
page is asynchronous. The widget therefore keeps a mirror of the text: the page reports every
change, and `sync()` waits for reports still in flight before an operation that must not miss them.
"""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import (
    QBuffer,
    QByteArray,
    QCoreApplication,
    QEvent,
    QEventLoop,
    QFile,
    QIODevice,
    QObject,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QPalette, QShowEvent
from PySide6.QtWidgets import QVBoxLayout, QWidget

from visualpy_studio.editor.completions import control_completions

_SCHEME = b"vpy-editor"
_ASSETS = Path(__file__).resolve().parent
_MIME = {".html": b"text/html", ".js": b"text/javascript", ".css": b"text/css", ".ttf": b"font/ttf"}
_LOAD_TIMEOUT_MS = 20_000
_SYNC_TIMEOUT_MS = 1_000

# Ubuntu 23.10 and later: "1" forbids Chromium's sandbox to programs without an AppArmor profile
_USERNS_RESTRICTION = Path("/proc/sys/kernel/apparmor_restrict_unprivileged_userns")

_NO_SANDBOX = "QTWEBENGINE_DISABLE_SANDBOX"

_prepared = False
_sandbox_given_up = False


def _adapt_sandbox_to_system() -> None:
    """Chromium refuses to start where it cannot create its sandbox.

    Giving it up is acceptable here: the page shows only the files shipped with the Studio, and
    every other address is refused.
    """
    try:
        restricted = _USERNS_RESTRICTION.read_text().strip() == "1"
    except OSError:
        return
    if restricted and _NO_SANDBOX not in os.environ:
        global _sandbox_given_up
        _sandbox_given_up = True
        os.environ[_NO_SANDBOX] = "1"


def variables_private_to_studio() -> tuple[str, ...]:
    """Variables set for Monaco only: the user's projects may open real web pages."""
    return (_NO_SANDBOX,) if _sandbox_given_up else ()


def prepare_web_engine() -> bool:
    """Register the private URL scheme. Qt requires this before the QApplication exists.

    Returns False when Monaco cannot be used in this process.
    """
    global _prepared
    if _prepared:
        return True
    if QCoreApplication.instance() is not None:
        return False
    try:
        from PySide6.QtWebEngineCore import QWebEngineUrlScheme
    except ImportError:
        return False
    _adapt_sandbox_to_system()
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    scheme = QWebEngineUrlScheme(_SCHEME)
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Path)
    flags = QWebEngineUrlScheme.Flag
    scheme.setFlags(flags.SecureScheme | flags.LocalAccessAllowed | flags.CorsEnabled)
    QWebEngineUrlScheme.registerScheme(scheme)
    _prepared = True
    return True


class _Bridge(QObject):
    """The only Python object the page can reach."""

    text_reported = Signal(int, str)
    ready = Signal()

    @Slot(int, str)
    def report_text(self, epoch: int, text: str) -> None:
        self.text_reported.emit(epoch, text)

    @Slot()
    def page_ready(self) -> None:
        self.ready.emit()


def _read_asset(path: str) -> tuple[bytes, bytes] | None:
    """Return (content, mime) for a file of the editor folder, never for anything outside it."""
    if path == "/qwebchannel.js":
        source = QFile(":/qtwebchannel/qwebchannel.js")
        if not source.open(QIODevice.OpenModeFlag.ReadOnly):
            return None
        return bytes(source.readAll().data()), _MIME[".js"]
    target = (_ASSETS / path.lstrip("/")).resolve()
    mime = _MIME.get(target.suffix)
    if mime is None or not target.is_relative_to(_ASSETS) or not target.is_file():
        return None
    return target.read_bytes(), mime


class MonacoCodeEditor(QWidget):
    """Monaco editor with the same interface as `PythonCodeEditor`."""

    modification_changed = Signal(bool)
    failed = Signal(str)  # The page cannot be used any more; `toPlainText()` is still valid

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("vpyMonacoEditor")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._view = None
        self._ready = False
        self._broken = False
        self._epoch = 0
        self._text = ""
        self._loaded_text = ""  # Last whole document, the starting point of the undo history
        self._saved_text = ""
        self._was_modified = False
        self._controls: list[str] = []
        self._pending_line: int | None = None

        self._load_timer = QTimer(self)
        self._load_timer.setSingleShot(True)
        self._load_timer.setInterval(_LOAD_TIMEOUT_MS)
        self._load_timer.timeout.connect(lambda: self._fail("timeout"))

    # --- Common editor interface ---

    def toPlainText(self) -> str:
        return self._text

    def setPlainText(self, code: str) -> None:
        self._text = self._loaded_text = self._saved_text = code
        self._epoch += 1
        self._call("load", self._epoch, code)
        self._notify_modified()

    def replace_code(self, code: str) -> None:
        """Replace the text as one undoable edit."""
        self._text = code
        self._epoch += 1
        self._call("replace", self._epoch, code)
        self._notify_modified()

    def insertPlainText(self, text: str) -> None:
        self._call("insert", text)

    def undo(self) -> None:
        self._call("undo")

    def is_modified(self) -> bool:
        return self._text != self._saved_text

    def mark_saved(self) -> None:
        self._saved_text = self._text
        self._notify_modified()

    def goto_line(self, line_1based: int) -> None:
        self._pending_line = None if self._ready else line_1based
        if self._view is not None:
            self._view.setFocus()
        self._call("goto", line_1based)

    def set_control_completions(self, control_ids: Sequence[str]) -> None:
        self._controls = control_completions(control_ids)
        self._call("setControls", self._controls)

    def sync(self) -> None:
        """Wait (briefly) until the mirror includes everything typed so far."""
        if not self._ready or self._view is None:
            return
        loop = QEventLoop()
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(loop.quit)

        def on_snapshot(raw: object) -> None:
            if isinstance(raw, str) and raw:
                epoch, text = json.loads(raw)
                self._on_text_reported(epoch, text)
            loop.quit()

        self._view.page().runJavaScript("window.vpy.snapshot()", 0, on_snapshot)
        timer.start(_SYNC_TIMEOUT_MS)
        loop.exec(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    # --- Page life cycle ---

    def is_ready(self) -> bool:
        return self._ready

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        # Chromium starts only when the code is first shown: design-only sessions never pay for it
        if self._view is None and not self._broken:
            self._create_view()

    def _create_view(self) -> None:
        from PySide6.QtWebChannel import QWebChannel
        from PySide6.QtWebEngineCore import (
            QWebEnginePage,
            QWebEngineProfile,
            QWebEngineSettings,
            QWebEngineUrlRequestJob,
            QWebEngineUrlSchemeHandler,
        )
        from PySide6.QtWebEngineWidgets import QWebEngineView

        class AssetHandler(QWebEngineUrlSchemeHandler):
            def requestStarted(self, job: QWebEngineUrlRequestJob) -> None:
                asset = _read_asset(job.requestUrl().path())
                if asset is None:
                    job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
                    return
                buffer = QBuffer(job)
                buffer.setData(QByteArray(asset[0]))
                buffer.open(QIODevice.OpenModeFlag.ReadOnly)
                job.reply(asset[1], buffer)

        class EditorPage(QWebEnginePage):
            def acceptNavigationRequest(self, url: QUrl, *_args: object) -> bool:
                return url.scheme().encode() == _SCHEME

        view = QWebEngineView(self)
        view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)  # Monaco draws its own
        profile = QWebEngineProfile(view)  # Unnamed: nothing is written to disk
        self._handler = AssetHandler(profile)
        profile.installUrlSchemeHandler(_SCHEME, self._handler)
        page = EditorPage(profile, view)
        page.setBackgroundColor(self.palette().color(QPalette.ColorRole.Base))
        settings = page.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanPaste, True)

        self._bridge = _Bridge(page)
        self._bridge.text_reported.connect(self._on_text_reported)
        self._bridge.ready.connect(self._on_page_ready)
        channel = QWebChannel(page)
        channel.registerObject("bridge", self._bridge)
        page.setWebChannel(channel)
        page.renderProcessTerminated.connect(lambda status, _code: self._fail(status.name))
        view.setPage(page)

        self._view = view
        self._layout.addWidget(view)
        self._load_timer.start()
        view.load(QUrl("vpy-editor:/host.html"))

    def _on_page_ready(self) -> None:
        self._load_timer.stop()
        self._ready = True
        self._apply_theme()
        self._call("setControls", self._controls)
        if self._text == self._loaded_text:
            self._call("load", self._epoch, self._text)
        else:
            # Generated before the page existed: replay it so that it can still be undone.
            # The older epoch keeps the page from reporting the starting text as current.
            self._call("load", self._epoch - 1, self._loaded_text)
            self._call("replace", self._epoch, self._text)
        if self._pending_line is not None:
            self.goto_line(self._pending_line)

    def _fail(self, reason: str) -> None:
        if self._broken:
            return
        self._broken = True
        self._ready = False
        self._load_timer.stop()
        self.failed.emit(reason)

    def _call(self, function: str, *args: object) -> None:
        if self._ready and self._view is not None:
            arguments = ", ".join(json.dumps(arg) for arg in args)
            self._view.page().runJavaScript(f"window.vpy.{function}({arguments})")

    def _on_text_reported(self, epoch: int, text: str) -> None:
        if epoch != self._epoch:
            return  # Sent before Python replaced the document
        self._text = text
        self._notify_modified()

    def _notify_modified(self) -> None:
        modified = self.is_modified()
        if modified != self._was_modified:
            self._was_modified = modified
            self.modification_changed.emit(modified)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.StyleChange):
            self._apply_theme()

    def _apply_theme(self) -> None:
        self._call("setDark", self.palette().color(QPalette.ColorRole.Window).lightness() < 128)
