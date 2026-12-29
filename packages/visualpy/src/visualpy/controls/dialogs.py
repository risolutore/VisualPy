"""OS HIG-aware DialogButtons and native message/file dialog helpers."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QDialogButtonBox,
    QFileDialog,
    QInputDialog,
    QMessageBox,
    QWidget,
)

from visualpy.controls.base import Control


class DialogButtons(Control):
    """OS-native OK/Cancel button bar that automatically orders buttons per Windows/Linux/macOS HIG."""

    def __init__(
        self,
        ok_text: str = "OK",
        cancel_text: str = "Cancel",
        show_cancel: bool = True,
        control_id: str = "",
    ) -> None:
        self._box = QDialogButtonBox()
        super().__init__(self._box, control_id=control_id)
        self._ok_text = ok_text
        self._cancel_text = cancel_text
        self._show_cancel = show_cancel
        self._rebuild_buttons()
        self._box.accepted.connect(lambda: self._emit("accept"))
        self._box.rejected.connect(lambda: self._emit("reject"))

    def _rebuild_buttons(self) -> None:
        flags = QDialogButtonBox.StandardButton.Ok
        if self._show_cancel:
            flags |= QDialogButtonBox.StandardButton.Cancel
        self._box.setStandardButtons(flags)
        ok_btn = self._box.button(QDialogButtonBox.StandardButton.Ok)
        if ok_btn is not None:
            ok_btn.setText(self._ok_text)
        cancel_btn = self._box.button(QDialogButtonBox.StandardButton.Cancel)
        if cancel_btn is not None:
            cancel_btn.setText(self._cancel_text)

    @property
    def ok_text(self) -> str:
        return self._ok_text

    @ok_text.setter
    def ok_text(self, value: str) -> None:
        self._ok_text = str(value)
        self._rebuild_buttons()

    @property
    def cancel_text(self) -> str:
        return self._cancel_text

    @cancel_text.setter
    def cancel_text(self, value: str) -> None:
        self._cancel_text = str(value)
        self._rebuild_buttons()

    @property
    def show_cancel(self) -> bool:
        return self._show_cancel

    @show_cancel.setter
    def show_cancel(self, value: bool) -> None:
        self._show_cancel = bool(value)
        self._rebuild_buttons()


# --- Native OS Dialog Helpers ---


def alert(message: str, title: str = "Information", parent: QWidget | None = None) -> None:
    """Show an OS-native information alert dialog."""
    QMessageBox.information(parent, title, str(message))


def confirm(question: str, title: str = "Confirm", parent: QWidget | None = None) -> bool:
    """Show an OS-native Yes/No confirmation dialog and return True if confirmed."""
    reply = QMessageBox.question(
        parent,
        title,
        str(question),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.Yes,
    )
    return reply == QMessageBox.StandardButton.Yes


def ask_text(
    prompt: str,
    title: str = "Input",
    default: str = "",
    parent: QWidget | None = None,
) -> str | None:
    """Prompt the user for a single line of text; return None if cancelled."""
    text, ok = QInputDialog.getText(parent, title, prompt, text=default)
    return text if ok else None


def pick_open_file(
    title: str = "Open File",
    file_filter: str = "All Files (*)",
    start_dir: str | Path = "",
    parent: QWidget | None = None,
) -> Path | None:
    """Open native OS file picker and return the chosen Path or None."""
    chosen, _ = QFileDialog.getOpenFileName(parent, title, str(start_dir), file_filter)
    return Path(chosen) if chosen else None


def pick_save_file(
    title: str = "Save File",
    file_filter: str = "All Files (*)",
    start_dir: str | Path = "",
    parent: QWidget | None = None,
) -> Path | None:
    """Open native OS save file dialog and return the target Path or None."""
    chosen, _ = QFileDialog.getSaveFileName(parent, title, str(start_dir), file_filter)
    return Path(chosen) if chosen else None


def pick_folder(
    title: str = "Select Folder",
    start_dir: str | Path = "",
    parent: QWidget | None = None,
) -> Path | None:
    """Open native OS folder picker and return the chosen Path or None."""
    chosen = QFileDialog.getExistingDirectory(parent, title, str(start_dir))
    return Path(chosen) if chosen else None
