"""Standard input and display controls with beginner-friendly properties."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

from PySide6.QtCore import QDate, QLocale, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSlider,
)

from visualpy.controls.base import Control
from visualpy.theme import refresh_widget_style


class Label(Control):
    """Text display label with semantic typography variants."""

    def __init__(
        self,
        text: str = "Label",
        variant: str = "body",
        bold: bool = False,
        control_id: str = "",
    ) -> None:
        self._label = QLabel(text)
        self._label.setWordWrap(True)
        super().__init__(self._label, control_id=control_id)
        self._variant = "body"
        self._bold = False
        self.variant = variant
        if bold:
            self.bold = bold

    @property
    def text(self) -> str:
        return self._label.text()

    @text.setter
    def text(self, value: object) -> None:
        self._label.setText(str(value))

    @property
    def variant(self) -> str:
        return self._variant

    @variant.setter
    def variant(self, value: str) -> None:
        self._variant = str(value)
        self._label.setProperty("vpyVariant", self._variant)
        refresh_widget_style(self._label)

    @property
    def bold(self) -> bool:
        return self._bold

    @bold.setter
    def bold(self, value: bool) -> None:
        self._bold = bool(value)
        font = self._label.font()
        font.setBold(self._bold)
        self._label.setFont(font)


class Button(Control):
    """Clickable push button supporting default, primary, and danger styles."""

    def __init__(
        self,
        text: str = "Button",
        variant: str = "default",
        control_id: str = "",
    ) -> None:
        self._button = QPushButton(text)
        self._button.setCursor(Qt.CursorShape.PointingHandCursor)
        super().__init__(self._button, control_id=control_id)
        self._variant = "default"
        self.variant = variant
        self._button.clicked.connect(lambda _checked=False: self._emit("click"))

    @property
    def text(self) -> str:
        return self._button.text()

    @text.setter
    def text(self, value: object) -> None:
        self._button.setText(str(value))

    @property
    def variant(self) -> str:
        return self._variant

    @variant.setter
    def variant(self, value: str) -> None:
        self._variant = str(value)
        self._button.setProperty("vpyVariant", self._variant)
        refresh_widget_style(self._button)

    def click(self) -> None:
        """Programmatically trigger a click."""
        self._button.click()


class TextBox(Control):
    """Single-line text input box."""

    def __init__(
        self,
        text: str = "",
        placeholder: str = "",
        password: bool = False,
        read_only: bool = False,
        control_id: str = "",
    ) -> None:
        self._edit = QLineEdit(text)
        super().__init__(self._edit, control_id=control_id)
        self.placeholder = placeholder
        self.password = password
        self.read_only = read_only
        self._edit.textChanged.connect(lambda _txt: self._emit("change"))
        self._edit.returnPressed.connect(lambda: self._emit("submit"))

    @property
    def text(self) -> str:
        return self._edit.text()

    @text.setter
    def text(self, value: object) -> None:
        self._edit.setText("" if value is None else str(value))

    @property
    def value(self) -> str:
        return self.text

    @value.setter
    def value(self, val: object) -> None:
        self.text = val

    @property
    def placeholder(self) -> str:
        return self._edit.placeholderText()

    @placeholder.setter
    def placeholder(self, value: str) -> None:
        self._edit.setPlaceholderText(str(value))

    @property
    def password(self) -> bool:
        return self._edit.echoMode() == QLineEdit.EchoMode.Password

    @password.setter
    def password(self, value: bool) -> None:
        self._edit.setEchoMode(QLineEdit.EchoMode.Password if value else QLineEdit.EchoMode.Normal)

    @property
    def read_only(self) -> bool:
        return self._edit.isReadOnly()

    @read_only.setter
    def read_only(self, value: bool) -> None:
        self._edit.setReadOnly(bool(value))

    def clear(self) -> None:
        self._edit.clear()


class TextArea(Control):
    """Multi-line plain text input."""

    def __init__(
        self,
        text: str = "",
        placeholder: str = "",
        read_only: bool = False,
        word_wrap: bool = True,
        control_id: str = "",
    ) -> None:
        self._edit = QPlainTextEdit(text)
        self._edit.setTabChangesFocus(True)
        super().__init__(self._edit, control_id=control_id)
        self.placeholder = placeholder
        self.read_only = read_only
        self.word_wrap = word_wrap
        self._edit.textChanged.connect(lambda: self._emit("change"))

    @property
    def text(self) -> str:
        return self._edit.toPlainText()

    @text.setter
    def text(self, value: object) -> None:
        self._edit.setPlainText("" if value is None else str(value))

    @property
    def value(self) -> str:
        return self.text

    @value.setter
    def value(self, val: object) -> None:
        self.text = val

    @property
    def lines(self) -> list[str]:
        """The text as a list of lines; empty when there is no text."""
        return self.text.split("\n") if self.text else []

    @property
    def placeholder(self) -> str:
        return self._edit.placeholderText()

    @placeholder.setter
    def placeholder(self, value: str) -> None:
        self._edit.setPlaceholderText(str(value))

    @property
    def read_only(self) -> bool:
        return self._edit.isReadOnly()

    @read_only.setter
    def read_only(self, value: bool) -> None:
        self._edit.setReadOnly(bool(value))

    @property
    def word_wrap(self) -> bool:
        return self._edit.lineWrapMode() != QPlainTextEdit.LineWrapMode.NoWrap

    @word_wrap.setter
    def word_wrap(self, value: bool) -> None:
        mode = QPlainTextEdit.LineWrapMode
        self._edit.setLineWrapMode(mode.WidgetWidth if value else mode.NoWrap)

    def append(self, line: object) -> None:
        """Add a line at the end and scroll to it."""
        self._edit.appendPlainText(str(line))

    def clear(self) -> None:
        self._edit.clear()


def parse_date(value: date | str | None) -> date | None:
    """Convert a date or an ISO `YYYY-MM-DD` text; empty values give None."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else date.fromisoformat(str(value).strip())


class DatePicker(Control):
    """Date input with a drop-down calendar; `value` is a standard `datetime.date`."""

    def __init__(
        self,
        value: date | str | None = None,
        min_date: date | str | None = None,
        max_date: date | str | None = None,
        format: str = "",
        control_id: str = "",
    ) -> None:
        self._edit = QDateEdit()
        self._edit.setCalendarPopup(True)
        super().__init__(self._edit, control_id=control_id)
        self.format = format
        self.min_date = min_date
        self.max_date = max_date
        self.value = value
        self._edit.dateChanged.connect(lambda _d: self._emit("change"))

    @property
    def value(self) -> date:
        return self._edit.date().toPython()

    @value.setter
    def value(self, val: date | str | None) -> None:
        """Set the date (`datetime.date` or `YYYY-MM-DD`); None or empty means today."""
        self._edit.setDate(self._to_qdate(parse_date(val) or date.today()))

    @property
    def min_date(self) -> date:
        return self._edit.minimumDate().toPython()

    @min_date.setter
    def min_date(self, val: date | str | None) -> None:
        limit = parse_date(val)
        if limit is None:
            self._edit.clearMinimumDate()
        else:
            self._edit.setMinimumDate(self._to_qdate(limit))

    @property
    def max_date(self) -> date:
        return self._edit.maximumDate().toPython()

    @max_date.setter
    def max_date(self, val: date | str | None) -> None:
        limit = parse_date(val)
        if limit is None:
            self._edit.clearMaximumDate()
        else:
            self._edit.setMaximumDate(self._to_qdate(limit))

    @property
    def format(self) -> str:
        """Display format such as `dd/MM/yyyy`; empty restores the system format."""
        return self._edit.displayFormat()

    @format.setter
    def format(self, value: str) -> None:
        fmt = str(value or "")
        if not fmt:
            fmt = QLocale().dateFormat(QLocale.FormatType.ShortFormat)
            if "yyyy" not in fmt:  # Two digits would make 1930 and 2030 look the same
                fmt = fmt.replace("yy", "yyyy")
        self._edit.setDisplayFormat(fmt)

    @staticmethod
    def _to_qdate(value: date) -> QDate:
        return QDate(value.year, value.month, value.day)


class NumberBox(Control):
    """Numeric spin input supporting integers and decimals, prefix, and suffix."""

    def __init__(
        self,
        value: float = 0.0,
        min_value: float = -1_000_000.0,
        max_value: float = 1_000_000.0,
        step: float = 1.0,
        decimals: int = 2,
        prefix: str = "",
        suffix: str = "",
        control_id: str = "",
    ) -> None:
        self._spin = QDoubleSpinBox()
        super().__init__(self._spin, control_id=control_id)
        self.decimals = decimals
        self.min_value = min_value
        self.max_value = max_value
        self.step = step
        self.prefix = prefix
        self.suffix = suffix
        self.value = value
        self._spin.valueChanged.connect(lambda _v: self._emit("change"))

    @property
    def value(self) -> float:
        val = float(self._spin.value())
        return int(val) if self._spin.decimals() == 0 else val

    @value.setter
    def value(self, val: float) -> None:
        self._spin.setValue(float(val))

    @property
    def min_value(self) -> float:
        return self._spin.minimum()

    @min_value.setter
    def min_value(self, val: float) -> None:
        self._spin.setMinimum(float(val))

    @property
    def max_value(self) -> float:
        return self._spin.maximum()

    @max_value.setter
    def max_value(self, val: float) -> None:
        self._spin.setMaximum(float(val))

    @property
    def step(self) -> float:
        return self._spin.singleStep()

    @step.setter
    def step(self, val: float) -> None:
        self._spin.setSingleStep(float(val))

    @property
    def decimals(self) -> int:
        return self._spin.decimals()

    @decimals.setter
    def decimals(self, val: int) -> None:
        self._spin.setDecimals(max(0, int(val)))

    @property
    def prefix(self) -> str:
        return self._spin.prefix()

    @prefix.setter
    def prefix(self, val: str) -> None:
        self._spin.setPrefix(str(val))

    @property
    def suffix(self) -> str:
        return self._spin.suffix()

    @suffix.setter
    def suffix(self, val: str) -> None:
        self._spin.setSuffix(str(val))


class CheckBox(Control):
    """Boolean toggle check box."""

    def __init__(
        self,
        text: str = "Option",
        checked: bool = False,
        control_id: str = "",
    ) -> None:
        self._chk = QCheckBox(text)
        self._chk.setChecked(bool(checked))
        super().__init__(self._chk, control_id=control_id)
        self._chk.toggled.connect(lambda _state: self._emit("change"))

    @property
    def text(self) -> str:
        return self._chk.text()

    @text.setter
    def text(self, value: str) -> None:
        self._chk.setText(str(value))

    @property
    def checked(self) -> bool:
        return self._chk.isChecked()

    @checked.setter
    def checked(self, value: bool) -> None:
        self._chk.setChecked(bool(value))

    @property
    def value(self) -> bool:
        return self.checked

    @value.setter
    def value(self, val: bool) -> None:
        self.checked = val


class ComboBox(Control):
    """Drop-down selection box."""

    def __init__(
        self,
        items: Sequence[str] = (),
        selected_index: int = 0,
        control_id: str = "",
    ) -> None:
        self._combo = QComboBox()
        super().__init__(self._combo, control_id=control_id)
        if items:
            self.items = list(items)
        if 0 <= selected_index < self._combo.count():
            self._combo.setCurrentIndex(selected_index)
        self._combo.currentIndexChanged.connect(lambda _idx: self._emit("change"))

    @property
    def items(self) -> list[str]:
        return [self._combo.itemText(i) for i in range(self._combo.count())]

    @items.setter
    def items(self, values: Sequence[object]) -> None:
        self._combo.blockSignals(True)
        self._combo.clear()
        self._combo.addItems([str(v) for v in values])
        self._combo.blockSignals(False)

    @property
    def selected_index(self) -> int:
        return self._combo.currentIndex()

    @selected_index.setter
    def selected_index(self, index: int) -> None:
        self._combo.setCurrentIndex(int(index))

    @property
    def selected_text(self) -> str:
        return self._combo.currentText()

    @property
    def value(self) -> str:
        return self.selected_text

    @value.setter
    def value(self, text: str) -> None:
        idx = self._combo.findText(str(text))
        if idx >= 0:
            self._combo.setCurrentIndex(idx)


class Slider(Control):
    """Horizontal numeric slider."""

    def __init__(
        self,
        value: int = 0,
        min_value: int = 0,
        max_value: int = 100,
        step: int = 1,
        control_id: str = "",
    ) -> None:
        self._slider = QSlider(Qt.Orientation.Horizontal)
        super().__init__(self._slider, control_id=control_id)
        self.min_value = min_value
        self.max_value = max_value
        self.step = step
        self.value = value
        self._slider.valueChanged.connect(lambda _v: self._emit("change"))

    @property
    def value(self) -> int:
        return int(self._slider.value())

    @value.setter
    def value(self, val: int) -> None:
        self._slider.setValue(int(val))

    @property
    def min_value(self) -> int:
        return int(self._slider.minimum())

    @min_value.setter
    def min_value(self, val: int) -> None:
        self._slider.setMinimum(int(val))

    @property
    def max_value(self) -> int:
        return int(self._slider.maximum())

    @max_value.setter
    def max_value(self, val: int) -> None:
        self._slider.setMaximum(int(val))

    @property
    def step(self) -> int:
        return int(self._slider.singleStep())

    @step.setter
    def step(self, val: int) -> None:
        self._slider.setSingleStep(max(1, int(val)))


class ProgressBar(Control):
    """Visual progress indicator bar."""

    def __init__(
        self,
        value: int = 0,
        min_value: int = 0,
        max_value: int = 100,
        show_text: bool = True,
        control_id: str = "",
    ) -> None:
        self._bar = QProgressBar()
        super().__init__(self._bar, control_id=control_id)
        self.min_value = min_value
        self.max_value = max_value
        self.value = value
        self.show_text = show_text

    @property
    def value(self) -> int:
        return int(self._bar.value())

    @value.setter
    def value(self, val: int) -> None:
        self._bar.setValue(int(val))

    @property
    def min_value(self) -> int:
        return int(self._bar.minimum())

    @min_value.setter
    def min_value(self, val: int) -> None:
        self._bar.setMinimum(int(val))

    @property
    def max_value(self) -> int:
        return int(self._bar.maximum())

    @max_value.setter
    def max_value(self, val: int) -> None:
        self._bar.setMaximum(int(val))

    @property
    def show_text(self) -> bool:
        return self._bar.isTextVisible()

    @show_text.setter
    def show_text(self, val: bool) -> None:
        self._bar.setTextVisible(bool(val))
