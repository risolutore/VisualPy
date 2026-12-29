"""Data controls: ListBox and Table."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QListWidget,
    QTableWidget,
    QTableWidgetItem,
)

from visualpy.controls.base import Control


class ListBox(Control):
    """Scrollable single-selection item list."""

    def __init__(
        self,
        items: Sequence[str] = (),
        control_id: str = "",
    ) -> None:
        self._list = QListWidget()
        super().__init__(self._list, control_id=control_id)
        if items:
            self.items = list(items)
        self._list.currentRowChanged.connect(lambda _row: self._emit("select"))
        self._list.itemDoubleClicked.connect(lambda _item: self._emit("double_click"))

    @property
    def items(self) -> list[str]:
        return [self._list.item(i).text() for i in range(self._list.count())]

    @items.setter
    def items(self, values: Sequence[object]) -> None:
        self._list.clear()
        self._list.addItems([str(v) for v in values])

    @property
    def selected_index(self) -> int:
        return self._list.currentRow()

    @selected_index.setter
    def selected_index(self, index: int) -> None:
        self._list.setCurrentRow(int(index))

    @property
    def selected_item(self) -> str | None:
        item = self._list.currentItem()
        return item.text() if item is not None else None

    def add_item(self, text: object) -> None:
        self._list.addItem(str(text))

    def remove_selected(self) -> None:
        row = self._list.currentRow()
        if row >= 0:
            self._list.takeItem(row)

    def clear(self) -> None:
        self._list.clear()


class Table(Control):
    """2D tabular grid with clean row-based Python helpers."""

    def __init__(
        self,
        columns: Sequence[str] = ("Column 1", "Column 2"),
        rows: Sequence[Sequence[object]] = (),
        control_id: str = "",
    ) -> None:
        self._table = QTableWidget()
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        super().__init__(self._table, control_id=control_id)
        self.columns = list(columns)
        if rows:
            self.rows = [list(r) for r in rows]
        self._table.itemSelectionChanged.connect(lambda: self._emit("select"))

    @property
    def columns(self) -> list[str]:
        return [
            self._table.horizontalHeaderItem(i).text()
            if self._table.horizontalHeaderItem(i)
            else f"Col {i + 1}"
            for i in range(self._table.columnCount())
        ]

    @columns.setter
    def columns(self, names: Sequence[str]) -> None:
        col_list = [str(c) for c in names]
        self._table.setColumnCount(len(col_list))
        self._table.setHorizontalHeaderLabels(col_list)

    @property
    def rows(self) -> list[list[str]]:
        result: list[list[str]] = []
        for r in range(self._table.rowCount()):
            row_vals: list[str] = []
            for c in range(self._table.columnCount()):
                item = self._table.item(r, c)
                row_vals.append(item.text() if item else "")
            result.append(row_vals)
        return result

    @rows.setter
    def rows(self, data: Sequence[Sequence[object]]) -> None:
        self._table.setRowCount(0)
        for row in data:
            self.add_row(row)

    def add_row(self, values: Sequence[object]) -> None:
        row_idx = self._table.rowCount()
        self._table.insertRow(row_idx)
        for col_idx, val in enumerate(values):
            if col_idx >= self._table.columnCount():
                break
            self._table.setItem(row_idx, col_idx, QTableWidgetItem(str(val)))

    def remove_selected(self) -> None:
        row = self.selected_row_index
        if row >= 0:
            self._table.removeRow(row)

    def clear(self) -> None:
        self._table.setRowCount(0)

    @property
    def selected_row_index(self) -> int:
        return self._table.currentRow()

    @property
    def selected_row(self) -> list[str] | None:
        r = self.selected_row_index
        if r < 0:
            return None
        return [
            self._table.item(r, c).text() if self._table.item(r, c) else ""
            for c in range(self._table.columnCount())
        ]
