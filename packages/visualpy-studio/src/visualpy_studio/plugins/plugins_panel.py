"""VS Code-style Extensions / Plugins sidebar panel for VisualPy Studio."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from visualpy_studio.i18n import i18n, t
from visualpy_studio.plugins.manager import LoadedPluginRecord, PluginManager


class PluginsSidebarPanel(QWidget):
    """Left sidebar panel listing installed plugins with live Enable/Disable toggles."""

    def __init__(self, manager: PluginManager) -> None:
        super().__init__()
        self.setProperty("vpyRole", "sidebarPanel")
        self._manager = manager

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        self._lbl_title = QLabel()
        self._lbl_title.setProperty("vpyVariant", "subtitle")
        self._lbl_hint = QLabel()
        self._lbl_hint.setProperty("vpyVariant", "muted")
        self._lbl_hint.setWordWrap(True)

        root.addWidget(self._lbl_title)
        root.addWidget(self._lbl_hint)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._list_host = QWidget()
        self._list_layout = QVBoxLayout(self._list_host)
        self._list_layout.setContentsMargins(0, 4, 0, 4)
        self._list_layout.setSpacing(8)
        self._scroll.setWidget(self._list_host)
        root.addWidget(self._scroll, 1)

        self._manager.plugins_changed.connect(self.refresh)
        i18n.language_changed.connect(lambda _lang: self.retranslate_ui())
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self._lbl_title.setText(t("plugins.title"))
        self._lbl_hint.setText(t("plugins.hint"))
        self.refresh()

    def refresh(self) -> None:
        while self._list_layout.count():
            item = self._list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        records = self._manager.list_plugins()
        if not records:
            empty = QLabel(t("plugins.empty"))
            empty.setWordWrap(True)
            empty.setProperty("vpyVariant", "muted")
            self._list_layout.addWidget(empty)
        else:
            for rec in records:
                self._list_layout.addWidget(self._build_plugin_card(rec))

        self._list_layout.addStretch(1)

    def _build_plugin_card(self, rec: LoadedPluginRecord) -> QWidget:
        card = QFrame()
        card.setStyleSheet(
            "QFrame { border: 1px solid rgba(128,128,128,0.25); border-radius: 8px; padding: 4px; }"
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(4)

        top = QHBoxLayout()
        lbl_name = QLabel(
            f"<b>{rec.manifest.name}</b> <span style='color:#6B7280;'>v{rec.manifest.version}</span>"
        )
        chk = QCheckBox(t("plugins.enabled") if rec.enabled else t("plugins.disabled"))
        chk.setChecked(rec.enabled)
        chk.toggled.connect(
            lambda state, pid=rec.manifest.id: self._manager.set_plugin_enabled(pid, state)
        )
        top.addWidget(lbl_name, 1)
        top.addWidget(chk, 0, Qt.AlignmentFlag.AlignRight)
        lay.addLayout(top)

        if rec.manifest.description:
            desc = QLabel(rec.manifest.description)
            desc.setWordWrap(True)
            desc.setProperty("vpyVariant", "muted")
            lay.addWidget(desc)

        if rec.manifest.author:
            author = QLabel(f"by {rec.manifest.author}")
            author.setProperty("vpyVariant", "muted")
            lay.addWidget(author)

        if rec.error:
            err = QLabel(f"⚠️ {rec.error}")
            err.setWordWrap(True)
            err.setStyleSheet("color: #EF4444; font-size: 11px;")
            lay.addWidget(err)

        return card
