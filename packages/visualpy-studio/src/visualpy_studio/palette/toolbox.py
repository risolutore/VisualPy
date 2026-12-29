"""Component Toolbox (drag & double-click) and live Window Hierarchy tree."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QMimeData, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import (
    QAbstractItemView,
    QLabel,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)
from visualpy.schema import CONTROL_CATALOG, WidgetNode

from visualpy_studio.i18n import i18n, t
from visualpy_studio.models import FormDocument
from visualpy_studio.ui import studio_icon

MIME_CONTROL_TYPE = "application/x-visualpy-control"


class _DraggableToolboxTree(QTreeWidget):
    """Tree widget emitting application/x-visualpy-control MIME data on drag."""

    control_activated = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setHeaderHidden(True)
        self.setDragEnabled(True)
        self.setIconSize(QSize(16, 16))
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setIndentation(12)
        self.itemDoubleClicked.connect(self._on_double_clicked)

    def _on_double_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        ctrl_type = item.data(0, Qt.ItemDataRole.UserRole)
        if ctrl_type:
            QTimer.singleShot(0, lambda ct=str(ctrl_type): self.control_activated.emit(ct))

    def startDrag(self, _supported_actions: Qt.DropAction) -> None:
        item = self.currentItem()
        if item is None:
            return
        ctrl_type = item.data(0, Qt.ItemDataRole.UserRole)
        if not ctrl_type:
            return
        mime = QMimeData()
        mime.setData(MIME_CONTROL_TYPE, QByteArray(str(ctrl_type).encode("utf-8")))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.DropAction.CopyAction)


class ToolboxAndHierarchyPanel(QWidget):
    """Left sidebar combining the Component Toolbox and the live Object Hierarchy."""

    def __init__(self, document: FormDocument) -> None:
        super().__init__()
        self.setProperty("vpyRole", "sidebarPanel")
        self._doc = document
        self._updating_tree = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        splitter = QSplitter(Qt.Orientation.Vertical)

        # Top: Toolbox
        toolbox_box = QWidget()
        tb_layout = QVBoxLayout(toolbox_box)
        tb_layout.setContentsMargins(0, 0, 0, 4)
        tb_layout.setSpacing(4)
        self._lbl_toolbox = QLabel()
        self._lbl_toolbox.setProperty("vpyVariant", "subtitle")
        self._lbl_hint = QLabel()
        self._lbl_hint.setProperty("vpyVariant", "muted")
        self._lbl_hint.setWordWrap(True)
        self._toolbox = _DraggableToolboxTree()
        self._toolbox.control_activated.connect(self._on_add_control)
        tb_layout.addWidget(self._lbl_toolbox)
        tb_layout.addWidget(self._lbl_hint)
        tb_layout.addWidget(self._toolbox, 1)

        # Bottom: Hierarchy
        hier_box = QWidget()
        hr_layout = QVBoxLayout(hier_box)
        hr_layout.setContentsMargins(0, 6, 0, 0)
        hr_layout.setSpacing(4)
        self._lbl_hierarchy = QLabel()
        self._lbl_hierarchy.setProperty("vpyVariant", "subtitle")
        self._hierarchy = QTreeWidget()
        self._hierarchy.setHeaderHidden(True)
        self._hierarchy.setIconSize(QSize(15, 15))
        self._hierarchy.setIndentation(12)
        self._hierarchy.currentItemChanged.connect(self._on_hierarchy_selected)
        hr_layout.addWidget(self._lbl_hierarchy)
        hr_layout.addWidget(self._hierarchy, 1)

        splitter.addWidget(toolbox_box)
        splitter.addWidget(hier_box)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter)

        self._doc.schema_changed.connect(self._rebuild_hierarchy)
        self._doc.selection_changed.connect(self._sync_hierarchy_selection)
        i18n.language_changed.connect(lambda _lang: self.retranslate_ui())

        self.retranslate_ui()
        self._rebuild_hierarchy()

    def retranslate_ui(self) -> None:
        self._lbl_toolbox.setText(t("palette.title"))
        self._lbl_hint.setText(t("palette.hint"))
        self._lbl_hierarchy.setText(t("hierarchy.title"))
        self.refresh_catalog()

    def refresh_catalog(self) -> None:
        self._toolbox.clear()
        categories = [
            ("layout", t("palette.cat.layout")),
            ("input", t("palette.cat.input")),
            ("display", t("palette.cat.display")),
            ("data", t("palette.cat.data")),
        ]
        cat_items: dict[str, QTreeWidgetItem] = {}
        for key, label in categories:
            cat_item = QTreeWidgetItem([label])
            font = cat_item.font(0)
            font.setBold(True)
            cat_item.setFont(0, font)
            self._toolbox.addTopLevelItem(cat_item)
            cat_item.setExpanded(True)
            cat_items[key] = cat_item

        for type_name, spec in CONTROL_CATALOG.items():
            if type_name == "Tab":
                continue
            parent_cat = cat_items.get(spec.category)
            if parent_cat is None:
                continue
            child = QTreeWidgetItem([type_name])
            child.setIcon(0, studio_icon(f"ctrl_{type_name}", "#60A5FA", 16))
            child.setData(0, Qt.ItemDataRole.UserRole, type_name)
            parent_cat.addChild(child)

    def _on_add_control(self, control_type: str) -> None:
        self._doc.add_control(control_type, target_id=self._doc.selected_id, zone="into")

    def _rebuild_hierarchy(self) -> None:
        self._updating_tree = True
        self._hierarchy.clear()
        root_item = self._build_tree_item(self._doc.schema.root, is_root=True)
        self._hierarchy.addTopLevelItem(root_item)
        self._hierarchy.expandAll()
        self._updating_tree = False
        self._sync_hierarchy_selection(self._doc.selected_id)

    def _build_tree_item(self, node: WidgetNode, is_root: bool = False) -> QTreeWidgetItem:
        label = f"{self._doc.schema.name} (Window)" if is_root else f"{node.id}  ·  {node.type}"
        item = QTreeWidgetItem([label])
        icon_name = "window" if is_root else f"ctrl_{node.type}"
        icon_color = "#38BDF8" if is_root else "#9CA3AF"
        item.setIcon(0, studio_icon(icon_name, icon_color, 15))
        item.setData(0, Qt.ItemDataRole.UserRole, node.id)
        for child in node.children:
            item.addChild(self._build_tree_item(child))
        return item

    def _sync_hierarchy_selection(self, node_id: str) -> None:
        if self._updating_tree:
            return
        self._updating_tree = True
        stack = [
            self._hierarchy.topLevelItem(i) for i in range(self._hierarchy.topLevelItemCount())
        ]
        while stack:
            item = stack.pop()
            if item is None:
                continue
            if item.data(0, Qt.ItemDataRole.UserRole) == node_id:
                self._hierarchy.setCurrentItem(item)
                break
            for i in range(item.childCount()):
                stack.append(item.child(i))
        self._updating_tree = False

    def _on_hierarchy_selected(
        self, current: QTreeWidgetItem | None, _previous: QTreeWidgetItem | None
    ) -> None:
        if self._updating_tree or current is None:
            return
        node_id = current.data(0, Qt.ItemDataRole.UserRole)
        if node_id:
            self._doc.select(str(node_id))
