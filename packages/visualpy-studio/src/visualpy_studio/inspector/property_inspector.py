"""Property & Event Inspector dock for VisualPy Studio."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFocusEvent
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from visualpy.controls.inputs import parse_date
from visualpy.controls.media import IMAGE_FITS
from visualpy.hig import OS_HIG_PROFILES, detect_host_os
from visualpy.schema import CONTROL_CATALOG, WINDOW_START_POSITIONS, LayoutProps, WidgetNode

from visualpy_studio.i18n import i18n, t
from visualpy_studio.models import FormDocument

_MIN_FIELD_WIDTH = 64  # px: below this a field moves under its label
_IMAGE_FILTER = "(*.png *.jpg *.jpeg *.svg *.ico *.bmp *.gif *.webp)"


def _prop_label(key: str) -> str:
    """Translated name of a control property; plugin properties fall back to their own name."""
    text = t(f"prop.{key}")
    return key.replace("_", " ").capitalize() if text == f"prop.{key}" else text


class _MultilineEdit(QPlainTextEdit):
    """Small text area that, like a line edit, reports its value when the focus leaves it."""

    editing_finished = Signal()

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setTabChangesFocus(True)
        self.setFixedHeight(84)

    def sizeHint(self) -> QSize:
        return QSize(_MIN_FIELD_WIDTH, 84)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        if event.reason() == Qt.FocusReason.PopupFocusReason:  # Its own context menu
            return
        # Unedited text is never reported: after an undo it would bring the old value back
        if self.document().isModified():
            self.document().setModified(False)
            self.editing_finished.emit()


class _AnchorCrossWidget(QWidget):
    """Visual Studio-style interactive 4-edge anchor picker (Top/Bottom/Left/Right)."""

    anchor_toggled = Signal(str, bool)

    def __init__(self, lp: LayoutProps) -> None:
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setSpacing(4)

        self._btn_top = self._make_bar("▲", lp.anchor_top, "anchor_top", 38, 18)
        self._btn_bottom = self._make_bar("▼", lp.anchor_bottom, "anchor_bottom", 38, 18)
        self._btn_left = self._make_bar("◀", lp.anchor_left, "anchor_left", 22, 32)
        self._btn_right = self._make_bar("▶", lp.anchor_right, "anchor_right", 22, 32)

        center = QFrame()
        center.setFixedSize(46, 32)
        center.setStyleSheet(
            "background-color: rgba(59, 130, 246, 0.16);"
            "border: 1.5px solid #3B82F6; border-radius: 4px;"
        )

        grid.addWidget(self._btn_top, 0, 1, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(self._btn_left, 1, 0, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(center, 1, 1, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(self._btn_right, 1, 2, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(self._btn_bottom, 2, 1, Qt.AlignmentFlag.AlignCenter)

    def _make_bar(
        self, symbol: str, checked: bool, key: str, width: int, height: int
    ) -> QToolButton:
        btn = QToolButton()
        btn.setText(symbol)
        btn.setCheckable(True)
        btn.setChecked(checked)
        btn.setFixedSize(width, height)
        btn.setStyleSheet(
            "QToolButton { border: 1px solid #52525B; border-radius: 3px; font-size: 9px;"
            " background: rgba(113, 113, 122, 0.15); color: #A1A1AA; }"
            "QToolButton:checked { background: #2563EB; border-color: #60A5FA; color: #FFFFFF; }"
        )
        btn.toggled.connect(lambda state, k=key: self.anchor_toggled.emit(k, state))
        return btn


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
        i18n.language_changed.connect(self.retranslate_ui)

        self.retranslate_ui()

    def schedule_refresh(self) -> None:
        """Coalesce consecutive schema/selection signals into one non-reentrant UI rebuild."""
        if not self._refresh_timer.isActive():
            self._refresh_timer.start()

    def commit_pending_edit(self) -> None:
        """Apply the field being typed in: shortcuts such as F5 do not take the focus away."""
        focused = self.focusWidget()
        if focused is not None and focused.hasFocus():
            focused.clearFocus()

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
            # Every commit rebuilds this panel: committing on each keystroke would destroy the
            # field while the user is still typing the number.
            for spin in self._props_container.findChildren(QAbstractSpinBox):
                spin.setKeyboardTracking(False)
            self._let_fields_shrink()
        finally:
            self._building = False

    def _let_fields_shrink(self) -> None:
        """Make every field follow the panel width instead of being cut off by it.

        By default a combo box is at least as wide as its longest entry, and line edits, spin
        boxes and buttons have a sizeable minimum too.
        """
        for container in (self._props_container, self._events_container):
            for combo in container.findChildren(QComboBox):
                combo.setSizeAdjustPolicy(
                    QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
                )
                combo.setToolTip(combo.currentText())  # The visible text may be elided
            for kind in (QComboBox, QLineEdit, QAbstractSpinBox, QPushButton):
                for field in container.findChildren(kind):
                    if not isinstance(field.parent(), QAbstractSpinBox | QComboBox):
                        field.setMinimumWidth(_MIN_FIELD_WIDTH)
            for form in container.findChildren(QFormLayout):
                form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
                form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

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

        self._add_window_size_rows(form)
        self._add_window_start_rows(form)

        ed_icon = self._create_image_picker(
            schema.icon, lambda path: self._doc.update_window_meta(icon=path)
        )
        form.addRow(t("inspector.win_icon"), ed_icon)

        cmb_theme = QComboBox()
        for val in ("system", "light", "dark"):
            cmb_theme.addItem(val.capitalize(), val)
        idx = max(0, cmb_theme.findData(schema.theme))
        cmb_theme.setCurrentIndex(idx)
        cmb_theme.currentIndexChanged.connect(
            lambda _i: self._doc.update_window_meta(theme=str(cmb_theme.currentData()))
        )
        form.addRow(t("inspector.win_theme"), cmb_theme)

        # Window Root Layout Mode (Relative with Anchors vs Column/Row Flow)
        cmb_mode = QComboBox()
        for mode_key in ("relative", "column", "row"):
            cmb_mode.addItem(t(f"layout.container.{mode_key}"), mode_key)
        cur_mode = schema.root.effective_container_mode()
        cmb_mode.setCurrentIndex(max(0, cmb_mode.findData(cur_mode)))

        def _on_root_mode_changed(_i: int) -> None:
            new_mode = str(cmb_mode.currentData())
            hig = self._doc.schema.hig_profile()
            updates: dict[str, Any] = {"container_mode": new_mode}
            if new_mode == "relative":
                updates["padding"] = 0
            elif self._doc.schema.root.layout.padding == 0:
                updates["padding"] = hig.window_margin
            self._doc.update_control_layout_batch("root", updates, "Switch Window Layout Mode")

        cmb_mode.currentIndexChanged.connect(_on_root_mode_changed)
        form.addRow(t("inspector.win_layout_mode"), cmb_mode)

        # Target OS HIG Profile (controls which edge margin turns guidelines GREEN!)
        cmb_os = QComboBox()
        detected = OS_HIG_PROFILES[detect_host_os()].label
        cmb_os.addItem(f"{t('menu.hig_auto')} ({detected})", "auto")
        for os_id, prof in OS_HIG_PROFILES.items():
            cmb_os.addItem(
                f"{prof.label} ({prof.window_margin}px / {prof.control_spacing}px)", os_id
            )
        cmb_os.setCurrentIndex(max(0, cmb_os.findData(schema.target_os)))
        cmb_os.currentIndexChanged.connect(
            lambda _i: self._doc.update_window_meta(target_os=str(cmb_os.currentData()))
        )
        form.addRow(t("inspector.win_target_os"), cmb_os)

        if cur_mode != "relative":
            cmb_calign = QComboBox()
            for ca_key in ("start", "center", "end"):
                cmb_calign.addItem(t(f"layout.content_align.{ca_key}"), ca_key)
            cmb_calign.setCurrentIndex(max(0, cmb_calign.findData(schema.root.layout.content_align)))
            cmb_calign.currentIndexChanged.connect(
                lambda _i: self._doc.update_control_layout(
                    "root", "content_align", str(cmb_calign.currentData())
                )
            )
            form.addRow(t("inspector.content_align"), cmb_calign)

        sp_pad = QSpinBox()
        sp_pad.setRange(0, 64)
        sp_pad.setValue(schema.root.layout.padding)
        sp_pad.valueChanged.connect(lambda v: self._doc.update_control_layout("root", "padding", v))
        form.addRow(t("inspector.padding"), sp_pad)

        if cur_mode != "relative":
            sp_space = QSpinBox()
            sp_space.setRange(0, 64)
            sp_space.setValue(schema.root.layout.spacing)
            sp_space.valueChanged.connect(
                lambda v: self._doc.update_control_layout("root", "spacing", v)
            )
            form.addRow(t("inspector.spacing"), sp_space)

        self._props_layout.addWidget(box)

    def _add_window_size_rows(self, form: QFormLayout) -> None:
        schema = self._doc.schema
        chk_resizable = QCheckBox()
        chk_resizable.setObjectName("win_resizable")
        chk_resizable.setChecked(schema.resizable)
        chk_resizable.toggled.connect(lambda on: self._doc.update_window_meta(resizable=on))
        form.addRow(t("inspector.win_resizable"), chk_resizable)
        if not schema.resizable:
            return  # A fixed window has no minimum size

        for key, limit in (("min_width", schema.width), ("min_height", schema.height)):
            spin = QSpinBox()
            spin.setObjectName(f"win_{key}")
            spin.setRange(0, limit)
            spin.setSingleStep(20)
            spin.setSpecialValueText(t("inspector.win_min_auto"))
            spin.setValue(getattr(schema, key))
            spin.valueChanged.connect(lambda v, k=key: self._doc.update_window_meta(**{k: v}))
            form.addRow(t(f"inspector.win_{key}"), spin)

    def _add_window_start_rows(self, form: QFormLayout) -> None:
        schema = self._doc.schema
        cmb_start = QComboBox()
        cmb_start.setObjectName("win_start_position")
        for key in WINDOW_START_POSITIONS:
            cmb_start.addItem(t(f"inspector.win_start.{key}"), key)
        cmb_start.setCurrentIndex(max(0, cmb_start.findData(schema.start_position)))
        cmb_start.currentIndexChanged.connect(
            lambda _i: self._doc.update_window_meta(start_position=str(cmb_start.currentData()))
        )
        form.addRow(t("inspector.win_start_position"), cmb_start)
        if schema.start_position != "custom":
            return

        for key in ("start_x", "start_y"):
            spin = QSpinBox()
            spin.setObjectName(f"win_{key}")
            spin.setRange(-20_000, 20_000)  # Screens on the left or above have negative values
            spin.setSingleStep(10)
            spin.setValue(getattr(schema, key))
            spin.valueChanged.connect(lambda v, k=key: self._doc.update_window_meta(**{k: v}))
            form.addRow(t(f"inspector.win_{key}"), spin)

    def _create_image_picker(self, value: str, commit: Callable[[str], None]) -> QWidget:
        """Path field with a browse button that brings the chosen file into the project."""
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        edit = QLineEdit(value)
        edit.setObjectName("image_path")
        edit.setPlaceholderText("assets/...")
        edit.setToolTip(value)
        edit.editingFinished.connect(lambda: commit(edit.text().strip()))
        browse = QToolButton()
        browse.setText("…")
        browse.setToolTip(t("inspector.browse_image"))

        def _browse() -> None:
            if self._doc.project is None:
                QMessageBox.information(
                    self, t("inspector.title"), t("inspector.image_needs_project")
                )
                return
            chosen, _filter = QFileDialog.getOpenFileName(
                self,
                t("inspector.browse_image"),
                str(self._doc.project.assets_path),
                f"{t('inspector.image_files')} {_IMAGE_FILTER}",
            )
            if not chosen:
                return
            try:
                commit(self._doc.import_asset(Path(chosen)))
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, t("inspector.title"), str(exc))

        browse.clicked.connect(_browse)
        layout.addWidget(edit, 1)
        layout.addWidget(browse)
        return row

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
                    # Reset first: the dialog steals focus and re-emits editingFinished
                    ed_id.setText(node_id)
                    QMessageBox.warning(
                        self,
                        t("inspector.title"),
                        t("inspector.invalid_id", name=candidate),
                    )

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
            p_form.addRow(_prop_label(key), editor)

        # Base properties (enabled / visible / tooltip)
        chk_enabled = QCheckBox()
        chk_enabled.setChecked(bool(node.props.get("enabled", True)))
        chk_enabled.toggled.connect(
            lambda state: self._doc.update_control_prop(node_id, "enabled", state)
        )
        if "enabled" not in node.props:
            p_form.addRow(_prop_label("enabled"), chk_enabled)

        ed_tip = QLineEdit(str(node.props.get("tooltip", "")))
        ed_tip.editingFinished.connect(
            lambda: self._doc.update_control_prop(node_id, "tooltip", ed_tip.text())
        )
        if "tooltip" not in node.props:
            p_form.addRow(_prop_label("tooltip"), ed_tip)

        if node.type == "Tabs":
            btn_add_tab = QPushButton(t("inspector.add_tab"))
            btn_add_tab.clicked.connect(lambda: self._doc.add_tab_page(node_id))
            p_form.addRow("", btn_add_tab)

        self._props_layout.addWidget(prop_box)

        # 3. Relative Positioning & Anchors Section (shown when parent is a Relative container)
        parent_info = self._doc.schema.find_parent(node_id)
        parent_node = parent_info[0] if parent_info else None
        if parent_node is not None and parent_node.is_relative_container:
            self._build_relative_anchor_section(node, parent_node)

        # 4. Smart Layout Section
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

        if parent_node is None or not parent_node.is_relative_container:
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

        if node.is_container and node.type != "Tabs":
            cmb_cmode = QComboBox()
            for cm_key in ("relative", "column", "row"):
                cmb_cmode.addItem(t(f"layout.container.{cm_key}"), cm_key)
            eff_mode = node.effective_container_mode()
            cmb_cmode.setCurrentIndex(max(0, cmb_cmode.findData(eff_mode)))
            cmb_cmode.currentIndexChanged.connect(
                lambda _i: self._doc.update_control_layout(
                    node_id, "container_mode", str(cmb_cmode.currentData())
                )
            )
            l_form.addRow(t("inspector.container_mode"), cmb_cmode)

            if eff_mode != "relative":
                cmb_calign = QComboBox()
                for ca_key in ("start", "center", "end"):
                    cmb_calign.addItem(t(f"layout.content_align.{ca_key}"), ca_key)
                cmb_calign.setCurrentIndex(max(0, cmb_calign.findData(lp.content_align)))
                cmb_calign.currentIndexChanged.connect(
                    lambda _i: self._doc.update_control_layout(
                        node_id, "content_align", str(cmb_calign.currentData())
                    )
                )
                l_form.addRow(t("inspector.content_align"), cmb_calign)

            sp_pad = QSpinBox()
            sp_pad.setRange(0, 64)
            sp_pad.setValue(lp.padding)
            sp_pad.valueChanged.connect(
                lambda v: self._doc.update_control_layout(node_id, "padding", v)
            )
            l_form.addRow(t("inspector.padding"), sp_pad)

            if eff_mode != "relative":
                sp_spc = QSpinBox()
                sp_spc.setRange(0, 64)
                sp_spc.setValue(lp.spacing)
                sp_spc.valueChanged.connect(
                    lambda v: self._doc.update_control_layout(node_id, "spacing", v)
                )
                l_form.addRow(t("inspector.spacing"), sp_spc)

        self._props_layout.addWidget(lay_box)

    def _build_relative_anchor_section(
        self, node: WidgetNode, parent_node: WidgetNode
    ) -> None:
        node_id = node.id
        lp = node.layout
        hig = self._doc.schema.hig_profile()
        hig_m = hig.window_margin if parent_node.id == "root" else hig.container_margin

        rel_box = QGroupBox(t("inspector.section.relative"))
        rel_box.setProperty("vpyInspectorCard", True)
        r_lay = QVBoxLayout(rel_box)
        r_lay.setSpacing(8)

        # Top: centered Visual Anchor Cross
        cross_row = QHBoxLayout()
        cross = _AnchorCrossWidget(lp)

        def _on_anchor_toggle(key: str, state: bool) -> None:
            updates: dict[str, Any] = {key: state}
            if key in ("anchor_left", "anchor_right") and state:
                updates["anchor_h_center"] = False
            if key in ("anchor_top", "anchor_bottom") and state:
                updates["anchor_v_center"] = False
            self._doc.update_control_layout_batch(node_id, updates, f"Toggle {key}")

        cross.anchor_toggled.connect(_on_anchor_toggle)
        cross_row.addStretch(1)
        cross_row.addWidget(cross)
        cross_row.addStretch(1)
        r_lay.addLayout(cross_row)

        # Full-width Quick Position Presets grid (2 columns × 3 rows — never clips!)
        presets_grid = QGridLayout()
        presets_grid.setSpacing(4)
        presets: list[tuple[str, dict[str, Any], int, int]] = [
            (
                t("layout.preset.tl"),
                {
                    "anchor_left": True,
                    "anchor_right": False,
                    "anchor_top": True,
                    "anchor_bottom": False,
                    "anchor_h_center": False,
                    "anchor_v_center": False,
                    "margin_left": hig_m,
                    "margin_top": hig_m,
                },
                0,
                0,
            ),
            (
                t("layout.preset.tr"),
                {
                    "anchor_left": False,
                    "anchor_right": True,
                    "anchor_top": True,
                    "anchor_bottom": False,
                    "anchor_h_center": False,
                    "anchor_v_center": False,
                    "margin_right": hig_m,
                    "margin_top": hig_m,
                },
                0,
                1,
            ),
            (
                t("layout.preset.bl"),
                {
                    "anchor_left": True,
                    "anchor_right": False,
                    "anchor_top": False,
                    "anchor_bottom": True,
                    "anchor_h_center": False,
                    "anchor_v_center": False,
                    "margin_left": hig_m,
                    "margin_bottom": hig_m,
                },
                1,
                0,
            ),
            (
                t("layout.preset.br"),
                {
                    "anchor_left": False,
                    "anchor_right": True,
                    "anchor_top": False,
                    "anchor_bottom": True,
                    "anchor_h_center": False,
                    "anchor_v_center": False,
                    "margin_right": hig_m,
                    "margin_bottom": hig_m,
                },
                1,
                1,
            ),
            (
                t("layout.preset.bottom_bar"),
                {
                    "anchor_left": True,
                    "anchor_right": True,
                    "anchor_top": False,
                    "anchor_bottom": True,
                    "anchor_h_center": False,
                    "anchor_v_center": False,
                    "margin_left": hig_m,
                    "margin_right": hig_m,
                    "margin_bottom": hig_m,
                },
                2,
                0,
            ),
            (
                t("layout.preset.center"),
                {
                    "anchor_left": False,
                    "anchor_right": False,
                    "anchor_top": False,
                    "anchor_bottom": False,
                    "anchor_h_center": True,
                    "anchor_v_center": True,
                    "offset_x": 0,
                    "offset_y": 0,
                },
                2,
                1,
            ),
        ]
        for label, upd, r_idx, c_idx in presets:
            btn = QPushButton(label)
            btn.setStyleSheet("padding: 3px 6px; font-size: 11px;")
            btn.clicked.connect(
                lambda _c=False, u=upd, lbl=label: self._doc.update_control_layout_batch(
                    node_id, u, f"Preset {lbl}"
                )
            )
            presets_grid.addWidget(btn, r_idx, c_idx)
        r_lay.addLayout(presets_grid)

        # 4 Edge Distance SpinBoxes with green OS HIG indicator and smart anchor activation
        m_form = QFormLayout()
        m_form.setSpacing(6)
        edge_specs = (
            ("margin_left", "inspector.margin_left", "anchor_left", "anchor_right", "anchor_h_center"),
            ("margin_right", "inspector.margin_right", "anchor_right", "anchor_left", "anchor_h_center"),
            ("margin_top", "inspector.margin_top", "anchor_top", "anchor_bottom", "anchor_v_center"),
            ("margin_bottom", "inspector.margin_bottom", "anchor_bottom", "anchor_top", "anchor_v_center"),
        )
        for key, lbl_key, own_anc, opp_anc, ctr_anc in edge_specs:
            cur_val = int(getattr(lp, key))
            sp = QSpinBox()
            sp.setRange(0, 3000)
            sp.setValue(cur_val)
            sp.setSuffix(" px")
            if cur_val == hig_m:
                sp.setStyleSheet("border: 1px solid #10B981; color: #10B981; font-weight: 600;")
                sp.setToolTip(f"HIG {hig.label}: {hig_m}px")

            def _on_margin_changed(
                v: int,
                k: str = key,
                oa: str = own_anc,
                op: str = opp_anc,
                ca: str = ctr_anc,
            ) -> None:
                cur_node = self._doc.schema.find_node(node_id)
                if cur_node is None:
                    return
                updates: dict[str, Any] = {k: int(v)}
                # If the edited edge isn't anchored yet, anchor it automatically so the move is immediate
                if not getattr(cur_node.layout, oa):
                    updates[oa] = True
                    updates[ca] = False
                    if getattr(cur_node.layout, op) and not (
                        getattr(cur_node.layout, oa) and getattr(cur_node.layout, op)
                    ):
                        updates[op] = False
                self._doc.update_control_layout_batch(node_id, updates, f"Set {k}")

            sp.valueChanged.connect(_on_margin_changed)
            lbl_text = f"{t(lbl_key)} ✓" if cur_val == hig_m else t(lbl_key)
            m_form.addRow(lbl_text, sp)
        r_lay.addLayout(m_form)

        self._props_layout.addWidget(rel_box)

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

        if ctrl_type == "Image" and key == "source":
            return self._create_image_picker(
                str(val), lambda path: self._doc.update_control_prop(node_id, key, path)
            )

        if ctrl_type == "Image" and key == "fit":
            cmb_fit = QComboBox()
            for fit in IMAGE_FITS:
                cmb_fit.addItem(t(f"prop.fit.{fit}"), fit)
            cmb_fit.setCurrentIndex(max(0, cmb_fit.findData(str(val))))
            cmb_fit.currentIndexChanged.connect(
                lambda _i: self._doc.update_control_prop(node_id, key, str(cmb_fit.currentData()))
            )
            return cmb_fit

        if ctrl_type == "TextArea" and key == "text":
            area = _MultilineEdit(str(val))
            area.editing_finished.connect(
                lambda: self._doc.update_control_prop(node_id, key, area.toPlainText())
            )
            return area

        if ctrl_type == "DatePicker" and key in ("value", "min_date", "max_date"):
            return self._create_date_editor(node_id, key, str(val))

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

        if isinstance(val, list) and key == "rows":
            ed_rows = QLineEdit("; ".join(", ".join(str(c) for c in row) for row in val))
            ed_rows.setObjectName("prop_rows")
            ed_rows.setPlaceholderText("A1, B1; A2, B2")
            ed_rows.editingFinished.connect(
                lambda: self._doc.update_control_prop(
                    node_id,
                    key,
                    [
                        [cell.strip() for cell in row.split(",")]
                        for row in ed_rows.text().split(";")
                        if row.strip()
                    ],
                )
            )
            return ed_rows

        ed = QLineEdit(str(val))
        ed.editingFinished.connect(lambda: self._doc.update_control_prop(node_id, key, ed.text()))
        return ed

    def _create_date_editor(self, node_id: str, key: str, val: str) -> QLineEdit:
        edit = QLineEdit(val)
        edit.setObjectName(f"prop_{key}")
        edit.setPlaceholderText(t("prop.value.today" if key == "value" else "prop.date.no_limit"))
        edit.setToolTip(t("prop.date.hint"))

        def _commit() -> None:
            text = edit.text().strip()
            try:
                parsed = parse_date(text)
            except ValueError:
                edit.setText(val)  # Before the dialog, which takes the focus and commits again
                QMessageBox.warning(
                    self, t("inspector.title"), t("inspector.invalid_date", value=text)
                )
                return
            self._doc.update_control_prop(node_id, key, parsed.isoformat() if parsed else "")

        edit.editingFinished.connect(_commit)
        return edit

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
