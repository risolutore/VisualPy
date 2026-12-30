"""Built-in Python Code Editor with syntax highlighting, line numbers, and form autocomplete."""

from __future__ import annotations

import keyword
import re
from collections.abc import Sequence

from PySide6.QtCore import QRect, QSize, QStringListModel, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QKeyEvent,
    QPainter,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
)
from PySide6.QtWidgets import QCompleter, QPlainTextEdit, QTextEdit, QWidget

from visualpy_studio.editor.completions import control_completions


class PythonSyntaxHighlighter(QSyntaxHighlighter):
    """Lightweight Python syntax highlighter optimized for VisualPy scripts."""

    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)
        self._rules: list[tuple[re.Pattern[str], QTextCharFormat]] = []

        kw_fmt = QTextCharFormat()
        kw_fmt.setForeground(QColor("#C586C0"))
        kw_fmt.setFontWeight(QFont.Weight.Bold)
        for kw in keyword.kwlist:
            self._rules.append((re.compile(rf"\b{kw}\b"), kw_fmt))

        self_fmt = QTextCharFormat()
        self_fmt.setForeground(QColor("#60A5FA"))
        self_fmt.setFontItalic(True)
        self._rules.append((re.compile(r"\bself\b"), self_fmt))

        dec_fmt = QTextCharFormat()
        dec_fmt.setForeground(QColor("#FBBF24"))
        dec_fmt.setFontWeight(QFont.Weight.Bold)
        self._rules.append((re.compile(r"@[A-Za-z_][A-Za-z0-9_\.]*"), dec_fmt))

        num_fmt = QTextCharFormat()
        num_fmt.setForeground(QColor("#38BDF8"))
        self._rules.append((re.compile(r"\b\d+(\.\d+)?\b"), num_fmt))

        str_fmt = QTextCharFormat()
        str_fmt.setForeground(QColor("#4ADE80"))
        self._rules.append((re.compile(r'"[^"\\]*(\\.[^"\\]*)*"'), str_fmt))
        self._rules.append((re.compile(r"'[^'\\]*(\\.[^'\\]*)*'"), str_fmt))

        self._comment_fmt = QTextCharFormat()
        self._comment_fmt.setForeground(QColor("#6B7280"))
        self._comment_fmt.setFontItalic(True)
        self._comment_re = re.compile(r"#[^\n]*")

    def highlightBlock(self, text: str) -> None:
        for pattern, fmt in self._rules:
            for match in pattern.finditer(text):
                start, end = match.span()
                self.setFormat(start, end - start, fmt)

        for match in self._comment_re.finditer(text):
            start, end = match.span()
            self.setFormat(start, end - start, self._comment_fmt)


class _LineNumberArea(QWidget):
    def __init__(self, editor: PythonCodeEditor) -> None:
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event: object) -> None:
        self._editor._paint_line_numbers(event)  # type: ignore[arg-type]


class PythonCodeEditor(QPlainTextEdit):
    """Integrated Python editor featuring 4-space indent, line numbers, and `self.` completer."""

    modification_changed = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("vpyCodeEditor")
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        mono.setPointSize(11)
        self.setFont(mono)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)

        self._line_area = _LineNumberArea(self)
        self._highlighter = PythonSyntaxHighlighter(self.document())

        # Autocompletion popup for `self.<control_id>`
        self._completion_model = QStringListModel([], self)
        self._completer = QCompleter(self._completion_model, self)
        self._completer.setWidget(self)
        self._completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.activated.connect(self._insert_completion)

        self.blockCountChanged.connect(self._update_line_area_width)
        self.updateRequest.connect(self._update_line_area)
        self.cursorPositionChanged.connect(self._highlight_current_line)

        self.document().modificationChanged.connect(self.modification_changed)

        self._update_line_area_width(0)
        self._highlight_current_line()

    def is_modified(self) -> bool:
        return self.document().isModified()

    def mark_saved(self) -> None:
        self.document().setModified(False)

    def sync(self) -> None:
        """Nothing to wait for: the text lives in this widget."""

    def set_control_completions(self, control_ids: Sequence[str]) -> None:
        """Update `self.<id>` suggestions whenever the form schema changes."""
        self._completion_model.setStringList(control_completions(control_ids))

    def line_number_area_width(self) -> int:
        digits = max(2, len(str(max(1, self.blockCount()))))
        return 14 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_line_area_width(self, _count: int) -> None:
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_area(self, rect: QRect, dy: int) -> None:
        if dy:
            self._line_area.scroll(0, dy)
        else:
            self._line_area.update(0, rect.y(), self._line_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_area_width(0)

    def resizeEvent(self, event: object) -> None:
        super().resizeEvent(event)  # type: ignore[arg-type]
        cr = self.contentsRect()
        self._line_area.setGeometry(
            QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height())
        )

    def _paint_line_numbers(self, event: object) -> None:
        painter = QPainter(self._line_area)
        painter.fillRect(event.rect(), self.palette().alternateBase())  # type: ignore[attr-defined]

        block = self.firstVisibleBlock()
        block_num = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())

        painter.setPen(QColor("#6B7280"))
        while block.isValid() and top <= event.rect().bottom():  # type: ignore[attr-defined]
            if block.isVisible() and bottom >= event.rect().top():  # type: ignore[attr-defined]
                painter.drawText(
                    0,
                    top,
                    self._line_area.width() - 6,
                    self.fontMetrics().height(),
                    Qt.AlignmentFlag.AlignRight,
                    str(block_num + 1),
                )
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            block_num += 1
        painter.end()

    def _highlight_current_line(self) -> None:
        selection = QTextEdit.ExtraSelection()
        line_color = QColor(37, 99, 235, 22)
        selection.format.setBackground(line_color)
        selection.format.setProperty(QTextCharFormat.Property.FullWidthSelection, True)
        selection.cursor = self.textCursor()
        selection.cursor.clearSelection()
        self.setExtraSelections([selection])

    def _insert_completion(self, completion: str) -> None:
        tc = self.textCursor()
        prefix_len = len(self._completer.completionPrefix())
        for _ in range(prefix_len):
            tc.deletePreviousChar()
        tc.insertText(completion)
        self.setTextCursor(tc)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        popup = self._completer.popup()
        if popup.isVisible() and event.key() in (
            Qt.Key.Key_Enter,
            Qt.Key.Key_Return,
            Qt.Key.Key_Escape,
            Qt.Key.Key_Tab,
            Qt.Key.Key_Backtab,
        ):
            event.ignore()
            return

        if event.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            dedent = event.key() == Qt.Key.Key_Backtab or bool(
                event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            )
            if dedent or self.textCursor().hasSelection():
                self._shift_selected_lines(dedent=dedent)
            else:
                self.insertPlainText("    ")
            return

        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            cursor = self.textCursor()
            line_text = cursor.block().text()
            leading = len(line_text) - len(line_text.lstrip(" "))
            extra = 4 if line_text.rstrip().endswith(":") else 0
            super().keyPressEvent(event)
            self.insertPlainText(" " * (leading + extra))
            return

        super().keyPressEvent(event)

        # Trigger `self.<control>` autocomplete popup
        cursor = self.textCursor()
        line_prefix = cursor.block().text()[: cursor.positionInBlock()]
        m = re.search(r"\bself\.([A-Za-z0-9_]*)$", line_prefix)
        if m:
            prefix = m.group(1)
            self._completer.setCompletionPrefix(prefix)
            if self._completer.completionCount() > 0:
                cr = self.cursorRect()
                cr.setWidth(
                    popup.sizeHintForColumn(0) + popup.verticalScrollBar().sizeHint().width() + 24
                )
                self._completer.complete(cr)
            else:
                popup.hide()
        else:
            popup.hide()

    def replace_code(self, code: str) -> None:
        """Replace the whole text as one undoable edit (setPlainText would erase the history)."""
        cursor = QTextCursor(self.document())
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.insertText(code)

    def _shift_selected_lines(self, *, dedent: bool) -> None:
        cursor = self.textCursor()
        doc = self.document()
        first = doc.findBlock(cursor.selectionStart()).blockNumber()
        end_block = doc.findBlock(cursor.selectionEnd())
        last = end_block.blockNumber()
        if last > first and cursor.selectionEnd() == end_block.position():
            last -= 1  # The selection stops before the first character of the last line
        edit = QTextCursor(doc)
        edit.beginEditBlock()
        for number in range(first, last + 1):
            block = doc.findBlockByNumber(number)
            edit.setPosition(block.position())
            if dedent:
                text = block.text()
                count = 1 if text.startswith("\t") else min(4, len(text) - len(text.lstrip(" ")))
                for _ in range(count):
                    edit.deleteChar()
            elif block.text().strip():
                edit.insertText("    ")
        edit.endEditBlock()

    def goto_line(self, line_1based: int) -> None:
        """Jump cursor to `line_1based`, selecting `pass` if on that line."""
        block = self.document().findBlockByLineNumber(max(0, line_1based - 1))
        if not block.isValid():
            return
        cursor = QTextCursor(block)
        text = block.text()
        stripped = text.strip()
        if stripped == "pass":
            indent = text.index("pass")
            cursor.movePosition(
                QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.MoveAnchor, indent
            )
            cursor.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, 4)
        else:
            cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        self.setTextCursor(cursor)
        self.centerCursor()
        self.setFocus()
