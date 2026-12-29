"""Property & Event Inspector dock for VisualPy Studio."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from visualpy.schema import CONTROL_CATALOG, WidgetNode

from visualpy_studio.i18n import i18n, t
from visualpy_studio.models import FormDocument


class PropertyAndEventInspector(QWidget):
    """Right dock editing properties, smart layout settings, and Python event bindings."""

    edit_event_requested = Signal(str, str)  # (control_id, event_name)

    def __init__(self, document: FormDocument) -> None:
        super().__init__()
        self.setProperty("vpyRole", "sidebarPanel")
        self._doc = document
        self._building = False

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(10, 10, 10, 10)
        root_layout.setSpacing(6)

        self._lbl_header = QLabel()
        self._lbl_header.setProperty("vpyVariant", "subtitle")
        root_layout.addWidget(self._lbl_header)

        self._tabs = QTabWidget()
        self._tabs.setObjectName("vpyInspectorTabs")
        root_layout.addWidget(self._tabs, 1)

        # Tab 1: Properties
        self._props_scroll = QScrollArea()
        self._props_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._props_scroll.setWidgetResizable(True)
        self._props_container = QWidget()
        self._props_layout = QVBoxLayout(self._props_container)
        self._props_layout.setContentsMargins(2, 6, 2, 6)
        self._props_layout.setSpacing(10)
        self._props_scroll.setWidget(self._props_container)

        # Tab 2: Events
        self._events_scroll = QScrollArea()
        self._events_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._events_scroll.setWidgetResizable(True)
        self._events_container = QWidget()
        self._events_layout = QVBoxLayout(self._events_container)
        self._events_layout.setContentsMargins(8, 8, 8, 8)
        self._events_layout.setSpacing(8)
        self._events_scroll.setWidget(self._events_container)

        self._tabs.addTab(self._props_scroll, "")
        self._tabs.addTab(self._events_scroll, "")

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(0)
        self._refresh_timer.timeout.connect(self.refresh)

        self._doc.selection_changed.connect(lambda _id: self.schedule_refresh())
        self._doc.schema_changed.connect(self.schedule_refresh)
        self._doc.events_changed.connect(lambda _id: self.schedule_refresh())
        i18n.language_changed.connect(lambda _lang: self.retranslate_ui())

        self.retranslate_ui()

    def schedule_refresh(self) -> None:
        """Coalesce consecutive schema/selection signals into one non-reentrant UI rebuild."""
        if not self._refresh_timer.isActive():
            self._refresh_timer.start()

    def retranslate_ui(self) -> None:
        self._lbl_header.setText(t("inspector.title"))
        self._tabs.setTabText(0, t("inspector.tab.props"))
        self._tabs.setTabText(1, t("inspector.tab.events"))
        self.refresh()

    def _clear_layout(self, layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def refresh(self) -> None:
        if self._building:
            return
        self._building = True
        try:
            self._clear_layout(self._props_layout)
            self._clear_layout(self._events_layout)
            node = self._doc.selected_node
            if node.id == "root":
                self._build_window_inspector()
            else:
                self._build_control_inspector(node)
            self._props_layout.addStretch(1)
            self._build_events_inspector(node)
            self._events_layout.addStretch(1)
        finally:
            self._building = False

    def _build_window_inspector(self) -> None:
        schema = self._doc.schema
        box = QGroupBox(t("inspector.section.window"))
        box.setProperty("vpyInspectorCard", True)
        form = QFormLayout(box)

        ed_class = QLineEdit(schema.name)
        ed_class.editingFinished.connect(
            lambda: self._doc.update_window_meta(name=ed_class.text().strip())
        )
        form.addRow(t("inspector.win_class"), ed_class)

        ed_title = QLineEdit(schema.title)
        ed_title.editingFinished.connect(
            lambda: self._doc.update_window_meta(title=ed_title.text())
        )
        form.addRow(t("inspector.win_title"), ed_title)

        sp_w = QSpinBox()
        sp_w.setRange(240, 3840)
        sp_w.setSingleStep(20)
        sp_w.setValue(schema.width)
        sp_w.valueChanged.connect(lambda v: self._doc.update_window_meta(width=v))
        form.addRow(t("inspector.win_width"), sp_w)

        sp_h = QSpinBox()
        sp_h.setRange(180, 2160)
        sp_h.setSingleStep(20)
        sp_h.setValue(schema.height)
        sp_h.valueChanged.connect(lambda v: self._doc.update_window_meta(height=v))
        form.addRow(t("inspector.win_height"), sp_h)

        cmb_theme = QComboBox()
        for val in ("system", "light", "dark"):
            cmb_theme.addItem(val.capitalize(), val)
        idx = max(0, cmb_theme.findData(schema.theme))
        cmb_theme.setCurrentIndex(idx)
        cmb_theme.currentIndexChanged.connect(
            lambda _i: self._doc.update_window_meta(theme=str(cmb_theme.currentData()))
        )
        form.addRow(t("inspector.win_theme"), cmb_theme)

        sp_pad = QSpinBox()
        sp_pad.setRange(0, 64)
        sp_pad.setValue(schema.root.layout.padding)
        sp_pad.valueChanged.connect(lambda v: self._doc.update_control_layout("root", "padding", v))
        form.addRow(t("inspector.padding"), sp_pad)

        sp_space = QSpinBox()
        sp_space.setRange(0, 64)
        sp_space.setValue(schema.root.layout.spacing)
        sp_space.valueChanged.connect(
            lambda v: self._doc.update_control_layout("root", "spacing", v)
        )
        form.addRow(t("inspector.spacing"), sp_space)

        self._props_layout.addWidget(box)

    def _build_control_inspector(self, node: WidgetNode) -> None:
        node_id = node.id

        # 1. Identity Section
        id_box = QGroupBox(t("inspector.section.identity"))
        id_box.setProperty("vpyInspectorCard", True)
        id_form = QFormLayout(id_box)
        ed_id = QLineEdit(node_id)

        def _apply_rename() -> None:
            candidate = ed_id.text().strip()
            if candidate != node_id:
                ok = self._doc.rename_control(node_id, candidate)
                if not ok:
                    QMessageBox.warning(
                        self,
                        t("inspector.title"),
                        t("inspector.invalid_id", name=candidate),
                    )
                    ed_id.setText(node_id)

        ed_id.editingFinished.connect(_apply_rename)
        id_form.addRow(t("inspector.ctrl_id"), ed_id)
        lbl_type = QLabel(node.type)
        lbl_type.setProperty("vpyVariant", "muted")
        id_form.addRow(t("inspector.ctrl_type"), lbl_type)
        self._props_layout.addWidget(id_box)

        # 2. Control-specific Properties Section
        prop_box = QGroupBox(t("inspector.section.props"))
        prop_box.setProperty("vpyInspectorCard", True)
        p_form = QFormLayout(prop_box)

        for key, val in node.props.items():
            editor = self._create_prop_editor(node_id, node.type, key, val)
            p_form.addRow(key.replace("_", " ").capitalize(), editor)

        # Base properties (enabled / visible / tooltip)
        chk_enabled = QCheckBox()
        chk_enabled.setChecked(bool(node.props.get("enabled", True)))
        chk_enabled.toggled.connect(
            lambda state: self._doc.update_control_prop(node_id, "enabled", state)
        )
        if "enabled" not in node.props:
            p_form.addRow("Enabled", chk_enabled)

        ed_tip = QLineEdit(str(node.props.get("tooltip", "")))
        ed_tip.editingFinished.connect(
            lambda: self._doc.update_control_prop(node_id, "tooltip", ed_tip.text())
        )
        if "tooltip" not in node.props:
            p_form.addRow("Tooltip", ed_tip)

        if node.type == "Tabs":
            btn_add_tab = QPushButton(t("inspector.add_tab"))
            btn_add_tab.clicked.connect(lambda: self._doc.add_tab_page(node_id))
            p_form.addRow("", btn_add_tab)

        self._props_layout.addWidget(prop_box)

        # 3. Smart Layout Section
        lay_box = QGroupBox(t("inspector.section.layout"))
        lay_box.setProperty("vpyInspectorCard", True)
        l_form = QFormLayout(lay_box)
        lp = node.layout

        cmb_w = QComboBox()
        for mode_key in ("auto", "fill", "fixed"):
            cmb_w.addItem(t(f"layout.mode.{mode_key}"), mode_key)
        cmb_w.setCurrentIndex(max(0, cmb_w.findData(lp.width_mode)))
        cmb_w.currentIndexChanged.connect(
            lambda _i: self._doc.update_control_layout(
                node_id, "width_mode", str(cmb_w.currentData())
            )
        )
        l_form.addRow(t("inspector.width_mode"), cmb_w)

        if lp.width_mode == "fixed":
            sp_fw = QSpinBox()
            sp_fw.setRange(24, 2000)
            sp_fw.setValue(lp.fixed_width)
            sp_fw.valueChanged.connect(
                lambda v: self._doc.update_control_layout(node_id, "fixed_width", v)
            )
            l_form.addRow(t("inspector.fixed_w"), sp_fw)

        cmb_h = QComboBox()
        for mode_key in ("auto", "fill", "fixed"):
            cmb_h.addItem(t(f"layout.mode.{mode_key}"), mode_key)
        cmb_h.setCurrentIndex(max(0, cmb_h.findData(lp.height_mode)))
        cmb_h.currentIndexChanged.connect(
            lambda _i: self._doc.update_control_layout(
                node_id, "height_mode", str(cmb_h.currentData())
            )
        )
        l_form.addRow(t("inspector.height_mode"), cmb_h)

        if lp.height_mode == "fixed":
            sp_fh = QSpinBox()
            sp_fh.setRange(20, 2000)
            sp_fh.setValue(lp.fixed_height)
            sp_fh.valueChanged.connect(
                lambda v: self._doc.update_control_layout(node_id, "fixed_height", v)
            )
            l_form.addRow(t("inspector.fixed_h"), sp_fh)

        cmb_align = QComboBox()
        for al_key in ("stretch", "left", "center", "right"):
            cmb_align.addItem(t(f"layout.align.{al_key}"), al_key)
        cmb_align.setCurrentIndex(max(0, cmb_align.findData(lp.align)))
        cmb_align.currentIndexChanged.connect(
            lambda _i: self._doc.update_control_layout(
                node_id, "align", str(cmb_align.currentData())
            )
        )
        l_form.addRow(t("inspector.align"), cmb_align)

        if node.is_container:
            sp_pad = QSpinBox()
            sp_pad.setRange(0, 64)
            sp_pad.setValue(lp.padding)
            sp_pad.valueChanged.connect(
                lambda v: self._doc.update_control_layout(node_id, "padding", v)
            )
            l_form.addRow(t("inspector.padding"), sp_pad)

            sp_spc = QSpinBox()
            sp_spc.setRange(0, 64)
            sp_spc.setValue(lp.spacing)
            sp_spc.valueChanged.connect(
                lambda v: self._doc.update_control_layout(node_id, "spacing", v)
            )
            l_form.addRow(t("inspector.spacing"), sp_spc)

        self._props_layout.addWidget(lay_box)

    def _create_prop_editor(self, node_id: str, ctrl_type: str, key: str, val: Any) -> QWidget:
        if key == "variant":
            cmb = QComboBox()
            choices = (
                ("default", "primary", "danger")
                if ctrl_type == "Button"
                else ("body", "title", "subtitle", "muted")
            )
            for ch in choices:
                cmb.addItem(ch.capitalize(), ch)
            cmb.setCurrentIndex(max(0, cmb.findData(str(val))))
            cmb.currentIndexChanged.connect(
                lambda _i: self._doc.update_control_prop(node_id, key, str(cmb.currentData()))
            )
            return cmb

        if isinstance(val, bool):
            chk = QCheckBox()
            chk.setChecked(val)
            chk.toggled.connect(lambda state: self._doc.update_control_prop(node_id, key, state))
            return chk

        if isinstance(val, int):
            sp = QSpinBox()
            sp.setRange(-1_000_000, 1_000_000)
            sp.setValue(val)
            sp.valueChanged.connect(lambda v: self._doc.update_control_prop(node_id, key, int(v)))
            return sp

        if isinstance(val, float):
            dsp = QDoubleSpinBox()
            dsp.setRange(-1_000_000_000.0, 1_000_000_000.0)
            dsp.setDecimals(2)
            dsp.setValue(val)
            dsp.valueChanged.connect(
                lambda v: self._doc.update_control_prop(node_id, key, float(v))
            )
            return dsp

        if isinstance(val, list) and key in ("items", "columns"):
            ed_list = QLineEdit(", ".join(str(x) for x in val))
            ed_list.setPlaceholderText("Item 1, Item 2, ...")
            ed_list.editingFinished.connect(
                lambda: self._doc.update_control_prop(
                    node_id,
                    key,
                    [x.strip() for x in ed_list.text().split(",") if x.strip()],
                )
            )
            return ed_list

        ed = QLineEdit(str(val))
        ed.editingFinished.connect(lambda: self._doc.update_control_prop(node_id, key, ed.text()))
        return ed

    def _build_events_inspector(self, node: WidgetNode) -> None:
        spec = CONTROL_CATALOG.get(node.type)
        if node.id == "root" or spec is None or not spec.events:
            lbl = QLabel(t("inspector.no_events"))
            lbl.setWordWrap(True)
            lbl.setProperty("vpyVariant", "muted")
            self._events_layout.addWidget(lbl)
            return

        for evt in spec.events:
            row_widget = QWidget()
            row_lay = QHBoxLayout(row_widget)
            row_lay.setContentsMargins(0, 0, 0, 0)
            row_lay.setSpacing(6)

            lbl_evt = QLabel(f"<b>{evt}</b>")
            lbl_evt.setMinimumWidth(72)
            default_handler = node.events.get(evt, f"on_{node.id}_{evt}")
            ed_handler = QLineEdit(node.events.get(evt, ""))
            ed_handler.setPlaceholderText(default_handler)
            ed_handler.editingFinished.connect(
                lambda e=evt, ed=ed_handler: self._doc.bind_event(node.id, e, ed.text())
            )

            btn_jump = QPushButton(t("inspector.event_edit"))
            btn_jump.setProperty("vpyVariant", "primary")
            btn_jump.clicked.connect(
                lambda _c=False, cid=node.id, e=evt: self.edit_event_requested.emit(cid, e)
            )

            row_lay.addWidget(lbl_evt)
            row_lay.addWidget(ed_handler, 1)
            row_lay.addWidget(btn_jump)
            self._events_layout.addWidget(row_widget)
