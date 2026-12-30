"""Main IDE window for VisualPy Studio (Modern UI + Activity Bar + Plugin Host + AI Dock)."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from visualpy.hig import OS_HIG_PROFILES
from visualpy.schema import CONTROL_CATALOG

from visualpy_studio.ai import AIAssistantSidebarPanel
from visualpy_studio.canvas import SmartDesignCanvas
from visualpy_studio.editor import (
    CodeEditor,
    EditorKind,
    HandlerInsertionError,
    MonacoCodeEditor,
    PythonCodeEditor,
    ensure_event_handler,
    prepare_web_engine,
)
from visualpy_studio.i18n import i18n, t
from visualpy_studio.inspector import PropertyAndEventInspector
from visualpy_studio.models import FormDocument
from visualpy_studio.models.document import DEFAULT_CODE_TEMPLATE
from visualpy_studio.palette import ToolboxAndHierarchyPanel
from visualpy_studio.plugins import (
    CommandContribution,
    PluginManager,
    PluginsSidebarPanel,
    SidebarContribution,
    StudioExtensionContext,
)
from visualpy_studio.runner import NuitkaCompileDialog, OutputConsolePanel, ProjectRunner
from visualpy_studio.ui import apply_studio_ide_theme, studio_icon


class StudioMainWindow(QMainWindow):
    """VisualPy Studio — Modern Visual RAD IDE for Python desktop applications."""

    def __init__(
        self,
        initial_project: Path | None = None,
        plugin_manager: PluginManager | None = None,
        editor: EditorKind = "classic",
    ) -> None:
        super().__init__()
        self.resize(1400, 880)

        self.document = FormDocument()
        self.runner = ProjectRunner()
        self.plugin_manager = plugin_manager or PluginManager()
        self._scratch_temp_dir: Path | None = None
        self._view_mode: str = "design"  # "design" | "code" | "split"

        # Core panels
        self.toolbox_panel = ToolboxAndHierarchyPanel(self.document)
        self.plugins_panel = PluginsSidebarPanel(self.plugin_manager)
        use_monaco = editor == "monaco" and prepare_web_engine()
        self.code_editor: CodeEditor = MonacoCodeEditor() if use_monaco else PythonCodeEditor()
        self.ai_panel = AIAssistantSidebarPanel(
            self.document, get_code_fn=lambda: self.code_editor.toPlainText()
        )
        self.canvas = SmartDesignCanvas(self.document)
        self.inspector = PropertyAndEventInspector(self.document)
        self.console = OutputConsolePanel()

        self._activity_buttons: dict[str, QToolButton] = {}
        self._sidebar_widgets: dict[str, QWidget] = {}

        self._build_menus()
        self._build_layout()
        self._connect_signals()
        self._init_plugins()

        self.retranslate_ui()

        startup_error = self._load_project(initial_project) if initial_project else None
        if startup_error is not None:
            # No modal here: it would open behind the always-on-top splash screen
            self.console.append_text(startup_error + "\n")
        if self.document.project is None:
            self.document.new_scratch_form()
            self.code_editor.setPlainText(
                DEFAULT_CODE_TEMPLATE.format(
                    class_name=self.document.schema.name,
                    form_file="main_window.vpy.json",
                )
            )
            self._sync_editor_completions()

        self._apply_view_mode("design")

    # --- Menus (File actions live ONLY in the File menu, never cluttering the top bar) ---

    def _build_menus(self) -> None:
        menubar = self.menuBar()

        self._menu_file = menubar.addMenu("")
        self._menu_edit = menubar.addMenu("")
        self._menu_view = menubar.addMenu("")
        self._menu_plugins = menubar.addMenu("")
        self._menu_run = menubar.addMenu("")

        # File Menu
        self._act_new = QAction(self)
        self._act_new.setShortcut(QKeySequence.StandardKey.New)
        self._act_new.triggered.connect(self.action_new_project)

        self._act_open = QAction(self)
        self._act_open.setShortcut(QKeySequence.StandardKey.Open)
        self._act_open.triggered.connect(self.action_open_project)

        self._act_save = QAction(self)
        self._act_save.setShortcut(QKeySequence.StandardKey.Save)
        self._act_save.triggered.connect(self.action_save_project)

        self._act_quit = QAction(self)
        self._act_quit.setShortcut(QKeySequence.StandardKey.Quit)
        self._act_quit.triggered.connect(self.close)

        self._menu_file.addActions([self._act_new, self._act_open, self._act_save])
        self._menu_file.addSeparator()
        self._menu_file.addAction(self._act_quit)

        # Edit Menu
        self._act_undo = self.document.undo_stack.createUndoAction(self, "")
        self._act_undo.setShortcut(QKeySequence.StandardKey.Undo)
        self._act_redo = self.document.undo_stack.createRedoAction(self, "")
        self._act_redo.setShortcut(QKeySequence.StandardKey.Redo)
        self._act_delete = QAction(self)
        self._act_delete.triggered.connect(lambda: self.document.delete_control())

        self._menu_edit.addActions([self._act_undo, self._act_redo])
        self._menu_edit.addSeparator()
        self._menu_edit.addAction(self._act_delete)

        # View Menu
        self._view_group = QActionGroup(self)
        self._act_view_design = QAction(self, checkable=True)
        self._act_view_split = QAction(self, checkable=True)
        self._act_view_code = QAction(self, checkable=True)
        for act, mode in (
            (self._act_view_design, "design"),
            (self._act_view_split, "split"),
            (self._act_view_code, "code"),
        ):
            self._view_group.addAction(act)
            act.triggered.connect(lambda _c=False, m=mode: self._apply_view_mode(m))

        self._menu_view.addActions(
            [self._act_view_design, self._act_view_split, self._act_view_code]
        )
        self._menu_view.addSeparator()

        self._menu_ide_theme = self._menu_view.addMenu("")
        ide_theme_group = QActionGroup(self)
        self._act_ide_dark = QAction("Dark Studio", self, checkable=True)
        self._act_ide_light = QAction("Light Studio", self, checkable=True)
        ide_theme_group.addAction(self._act_ide_dark)
        ide_theme_group.addAction(self._act_ide_light)
        self._act_ide_dark.setChecked(True)
        self._act_ide_dark.triggered.connect(lambda: self._switch_studio_theme(dark=True))
        self._act_ide_light.triggered.connect(lambda: self._switch_studio_theme(dark=False))
        self._menu_ide_theme.addActions([self._act_ide_dark, self._act_ide_light])

        self._menu_canvas_theme = self._menu_view.addMenu("")
        canvas_theme_group = QActionGroup(self)
        self._act_canvas_light = QAction("Light", self, checkable=True)
        self._act_canvas_dark = QAction("Dark", self, checkable=True)
        self._act_canvas_system = QAction("System", self, checkable=True)
        for act, mode in (
            (self._act_canvas_light, "light"),
            (self._act_canvas_dark, "dark"),
            (self._act_canvas_system, "system"),
        ):
            canvas_theme_group.addAction(act)
            act.triggered.connect(lambda _c=False, m=mode: self.canvas.set_preview_theme(m))
        self._act_canvas_light.setChecked(True)
        self._menu_canvas_theme.addActions(
            [self._act_canvas_light, self._act_canvas_dark, self._act_canvas_system]
        )

        # OS HIG Target Margins submenu
        self._menu_hig_os = self._menu_view.addMenu("")
        hig_group = QActionGroup(self)
        self._hig_actions: dict[str, QAction] = {}
        act_hig_auto = QAction("", self, checkable=True)
        hig_group.addAction(act_hig_auto)
        act_hig_auto.triggered.connect(lambda: self.document.update_window_meta(target_os="auto"))
        self._menu_hig_os.addAction(act_hig_auto)
        self._hig_actions["auto"] = act_hig_auto
        for os_id, prof in OS_HIG_PROFILES.items():
            act = QAction(
                f"{prof.label} ({prof.window_margin}px / {prof.control_spacing}px)",
                self,
                checkable=True,
            )
            hig_group.addAction(act)
            act.triggered.connect(
                lambda _c=False, oid=os_id: self.document.update_window_meta(target_os=oid)
            )
            self._menu_hig_os.addAction(act)
            self._hig_actions[os_id] = act
        act_hig_auto.setChecked(True)

        self._menu_lang = self._menu_view.addMenu("")
        lang_group = QActionGroup(self)
        self._act_lang_it = QAction("Italiano", self, checkable=True)
        self._act_lang_en = QAction("English", self, checkable=True)
        lang_group.addAction(self._act_lang_it)
        lang_group.addAction(self._act_lang_en)
        self._act_lang_it.setChecked(i18n.language == "it")
        self._act_lang_en.setChecked(i18n.language == "en")
        self._act_lang_it.triggered.connect(lambda: self._set_language("it"))
        self._act_lang_en.triggered.connect(lambda: self._set_language("en"))
        self._menu_lang.addActions([self._act_lang_it, self._act_lang_en])

        # Build & Run Menu
        self._act_run = QAction(self)
        self._act_run.setShortcut(QKeySequence("F5"))
        self._act_run.triggered.connect(self.action_run_app)

        self._act_stop = QAction(self)
        self._act_stop.setEnabled(False)
        self._act_stop.triggered.connect(self.runner.stop)

        self._act_compile = QAction(self)
        self._act_compile.triggered.connect(self.action_compile_nuitka)

        self._menu_run.addActions([self._act_run, self._act_stop])
        self._menu_run.addSeparator()
        self._menu_run.addAction(self._act_compile)

    # --- Modern Header Bar + VS Code Activity Bar + Workspace ---

    def _build_header_bar(self) -> QWidget:
        header = QWidget()
        header.setObjectName("vpyHeaderBar")
        header.setFixedHeight(46)
        lay = QHBoxLayout(header)
        lay.setContentsMargins(12, 6, 12, 6)
        lay.setSpacing(8)

        # Left: Compact icon-only Undo / Redo / Delete (never expands width!)
        self._btn_undo = QToolButton()
        self._btn_undo.setProperty("vpyRole", "iconBtn")
        self._btn_undo.setIcon(studio_icon("undo", "#D1D5DB", 17))
        self._btn_undo.setIconSize(QSize(17, 17))
        self._btn_undo.setEnabled(False)
        self._btn_undo.clicked.connect(self.document.undo_stack.undo)
        self.document.undo_stack.canUndoChanged.connect(self._btn_undo.setEnabled)

        self._btn_redo = QToolButton()
        self._btn_redo.setProperty("vpyRole", "iconBtn")
        self._btn_redo.setIcon(studio_icon("redo", "#D1D5DB", 17))
        self._btn_redo.setIconSize(QSize(17, 17))
        self._btn_redo.setEnabled(False)
        self._btn_redo.clicked.connect(self.document.undo_stack.redo)
        self.document.undo_stack.canRedoChanged.connect(self._btn_redo.setEnabled)

        self._btn_delete = QToolButton()
        self._btn_delete.setProperty("vpyRole", "iconBtn")
        self._btn_delete.setIcon(studio_icon("trash", "#F87171", 17))
        self._btn_delete.setIconSize(QSize(17, 17))
        self._btn_delete.clicked.connect(lambda: self.document.delete_control())

        lay.addWidget(self._btn_undo)
        lay.addWidget(self._btn_redo)
        lay.addWidget(self._btn_delete)
        lay.addStretch(1)

        # Center: Segmented Pill View Switcher (Design | Split | Python Code)
        pill = QWidget()
        pill.setObjectName("vpySegmentedPill")
        pill_lay = QHBoxLayout(pill)
        pill_lay.setContentsMargins(3, 2, 3, 2)
        pill_lay.setSpacing(2)

        self._seg_group = QButtonGroup(self)
        self._seg_group.setExclusive(True)
        self._btn_seg_design = self._make_segment_btn("design", "design")
        self._btn_seg_split = self._make_segment_btn("split", "split")
        self._btn_seg_code = self._make_segment_btn("code", "code")
        for btn in (self._btn_seg_design, self._btn_seg_split, self._btn_seg_code):
            pill_lay.addWidget(btn)
        lay.addWidget(pill)
        lay.addStretch(1)

        # Right: Run / Stop / Compile Native
        self._btn_run = QPushButton()
        self._btn_run.setProperty("vpyRole", "runBtn")
        self._btn_run.setIcon(studio_icon("play", "#FFFFFF", 14))
        self._btn_run.clicked.connect(self.action_run_app)

        self._btn_stop = QPushButton()
        self._btn_stop.setProperty("vpyRole", "toolbarBtn")
        self._btn_stop.setIcon(studio_icon("stop", "#F87171", 14))
        self._btn_stop.setEnabled(False)
        self._btn_stop.clicked.connect(self.runner.stop)

        self._btn_compile = QPushButton()
        self._btn_compile.setProperty("vpyRole", "toolbarBtn")
        self._btn_compile.setIcon(studio_icon("compile", "#60A5FA", 15))
        self._btn_compile.clicked.connect(self.action_compile_nuitka)

        lay.addWidget(self._btn_run)
        lay.addWidget(self._btn_stop)
        lay.addWidget(self._btn_compile)
        return header

    def _make_segment_btn(self, mode: str, icon_name: str) -> QToolButton:
        btn = QToolButton()
        btn.setCheckable(True)
        btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        btn.setProperty("vpyRole", "segment")
        btn.setIcon(studio_icon(icon_name, "#9CA3AF", 15))
        btn.setIconSize(QSize(15, 15))
        btn.clicked.connect(lambda: self._apply_view_mode(mode))
        self._seg_group.addButton(btn)
        return btn

    def _build_layout(self) -> None:
        outer = QWidget()
        outer_lay = QVBoxLayout(outer)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        outer_lay.addWidget(self._build_header_bar())

        body = QWidget()
        body_lay = QHBoxLayout(body)
        body_lay.setContentsMargins(0, 0, 0, 0)
        body_lay.setSpacing(0)

        # 1. VS Code-style Left Activity Bar
        self._activity_bar = QWidget()
        self._activity_bar.setObjectName("vpyActivityBar")
        self._activity_bar.setFixedWidth(48)
        self._activity_layout = QVBoxLayout(self._activity_bar)
        self._activity_layout.setContentsMargins(0, 8, 0, 8)
        self._activity_layout.setSpacing(4)
        self._activity_stretch_inserted = False

        # 2. Stacked Left Sidebar
        self._left_stack = QStackedWidget()
        self._left_stack.setMinimumWidth(240)

        self._add_activity_panel("components", "components", self.toolbox_panel)
        self._add_activity_panel("plugins", "plugins", self.plugins_panel)
        self._add_activity_panel("ai", "ai", self.ai_panel)
        self._activity_layout.addStretch(1)
        self._activity_stretch_inserted = True

        # 3. Center Design / Code + Bottom Console
        self._center_splitter = QSplitter(Qt.Orientation.Horizontal)
        self._center_splitter.addWidget(self.canvas)
        self._center_splitter.addWidget(self.code_editor)
        self._center_splitter.setStretchFactor(0, 1)
        self._center_splitter.setStretchFactor(1, 1)

        center_vertical = QSplitter(Qt.Orientation.Vertical)
        center_vertical.addWidget(self._center_splitter)
        center_vertical.addWidget(self.console)
        center_vertical.setStretchFactor(0, 4)
        center_vertical.setStretchFactor(1, 1)
        center_vertical.setSizes([650, 150])

        # 4. Main Horizontal Splitter: Left Sidebar | Center | Right Inspector
        self._main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.inspector.setMinimumWidth(290)
        self._main_splitter.addWidget(self._left_stack)
        self._main_splitter.addWidget(center_vertical)
        self._main_splitter.addWidget(self.inspector)
        self._main_splitter.setStretchFactor(0, 0)
        self._main_splitter.setStretchFactor(1, 1)
        self._main_splitter.setStretchFactor(2, 0)
        self._main_splitter.setSizes([255, 800, 305])

        body_lay.addWidget(self._activity_bar)
        body_lay.addWidget(self._main_splitter, 1)
        outer_lay.addWidget(body, 1)

        self.setCentralWidget(outer)
        self.switch_sidebar("components")

    def _add_activity_panel(
        self, panel_id: str, icon_name: str, widget: QWidget, tooltip: str = ""
    ) -> None:
        self._left_stack.addWidget(widget)
        self._sidebar_widgets[panel_id] = widget

        btn = QToolButton()
        btn.setCheckable(True)
        btn.setFixedSize(48, 44)
        btn.setProperty("vpyRole", "activityBtn")
        btn.setIcon(studio_icon(icon_name, "#9CA3AF", 21))
        btn.setIconSize(QSize(21, 21))
        if tooltip:
            btn.setToolTip(tooltip)
        btn.clicked.connect(lambda _c=False, pid=panel_id: self._on_activity_clicked(pid))

        if self._activity_stretch_inserted:
            self._activity_layout.insertWidget(self._activity_layout.count() - 1, btn)
        else:
            self._activity_layout.addWidget(btn)
        self._activity_buttons[panel_id] = btn

    def _on_activity_clicked(self, panel_id: str) -> None:
        widget = self._sidebar_widgets.get(panel_id)
        if self._left_stack.isVisible() and self._left_stack.currentWidget() is widget:
            # Clicking active icon collapses sidebar (exact VS Code behavior)
            self._left_stack.setVisible(False)
            self._activity_buttons[panel_id].setChecked(False)
        else:
            self.switch_sidebar(panel_id)

    def switch_sidebar(self, panel_id: str) -> None:
        widget = self._sidebar_widgets.get(panel_id)
        if widget is None:
            return
        self._left_stack.setVisible(True)
        self._left_stack.setCurrentWidget(widget)
        for pid, btn in self._activity_buttons.items():
            active = pid == panel_id
            btn.setChecked(active)

    # --- Plugin System Integration ---

    def _init_plugins(self) -> None:
        def make_ctx(plugin_id: str) -> StudioExtensionContext:
            return StudioExtensionContext(
                plugin_id=plugin_id,
                document=self.document,
                _get_code=lambda: self.code_editor.toPlainText(),
                _set_code=lambda code: self.code_editor.replace_code(code),
                _log_console=self.console.append_text,
                _on_register_command=self._register_plugin_command,
                _on_register_sidebar=self._register_plugin_sidebar,
            )

        self.plugin_manager.bind_host(make_ctx)
        self.plugin_manager.plugins_changed.connect(self._rebuild_plugins_menu)
        self.plugin_manager.plugins_changed.connect(self._remove_stale_sidebars)
        self.plugin_manager.discover()
        self.plugin_manager.activate_enabled_plugins()

    def _register_plugin_command(self, contrib: CommandContribution) -> None:
        self.plugin_manager.commands[contrib.command_id] = contrib
        self._rebuild_plugins_menu()

    def _register_plugin_sidebar(self, contrib: SidebarContribution) -> None:
        self.plugin_manager.sidebars[contrib.panel_id] = contrib
        if contrib.panel_id not in self._sidebar_widgets:
            panel_widget = contrib.widget_factory()
            self._add_activity_panel(
                contrib.panel_id, contrib.icon_name, panel_widget, tooltip=contrib.title
            )

    def _remove_stale_sidebars(self) -> None:
        """Drop panels whose plugin was disabled or failed, and redraw the form without it."""
        active = {"components", "plugins", "ai", *self.plugin_manager.sidebars}
        for panel_id in [pid for pid in self._sidebar_widgets if pid not in active]:
            widget = self._sidebar_widgets.pop(panel_id)
            if self._left_stack.currentWidget() is widget:
                self.switch_sidebar("components")
            self._left_stack.removeWidget(widget)
            widget.deleteLater()
            button = self._activity_buttons.pop(panel_id)
            self._activity_layout.removeWidget(button)
            button.deleteLater()
        self.canvas.schedule_rebuild()

    def _rebuild_plugins_menu(self) -> None:
        self._menu_plugins.clear()
        act_manage = QAction(t("menu.manage_plugins"), self)
        act_manage.triggered.connect(lambda: self.switch_sidebar("plugins"))
        self._menu_plugins.addAction(act_manage)
        self._menu_plugins.addSeparator()

        if not self.plugin_manager.commands:
            empty_act = QAction(t("menu.no_plugin_cmds"), self)
            empty_act.setEnabled(False)
            self._menu_plugins.addAction(empty_act)
        else:
            for cmd in self.plugin_manager.commands.values():
                act = QAction(cmd.title, self)
                if cmd.shortcut:
                    act.setShortcut(QKeySequence(cmd.shortcut))
                act.triggered.connect(lambda _c=False, cb=cmd.callback: cb())
                self._menu_plugins.addAction(act)

        self.toolbox_panel.refresh_catalog()

    def _switch_studio_theme(self, dark: bool) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_studio_ide_theme(app, dark=dark)
            self.canvas.schedule_rebuild()  # The new stylesheet repainted the form too

    def _connect_signals(self) -> None:
        self.canvas.control_double_clicked.connect(self._on_canvas_double_click)
        self.inspector.edit_event_requested.connect(self.jump_to_or_create_event)
        self.document.schema_changed.connect(self._sync_editor_completions)
        self.document.schema_changed.connect(self._sync_hig_menu_selection)
        self.document.project_changed.connect(self._update_window_title)
        self.document.dirty_changed.connect(lambda _d: self._update_window_title())
        self.code_editor.modification_changed.connect(lambda _m: self._update_window_title())
        if isinstance(self.code_editor, MonacoCodeEditor):
            self.code_editor.failed.connect(self._fall_back_to_classic_editor)

        self.runner.output_received.connect(self.console.append_text)
        self.runner.started.connect(self._on_runner_started)
        self.runner.finished.connect(self._on_runner_finished)

        i18n.language_changed.connect(self.retranslate_ui)

    def _fall_back_to_classic_editor(self, reason: str) -> None:
        """Replace a Monaco page that crashed or never loaded, keeping text and unsaved state."""
        broken = self.code_editor
        editor = PythonCodeEditor()
        editor.setPlainText(broken.toPlainText())
        editor.document().setModified(broken.is_modified())
        editor.modification_changed.connect(lambda _m: self._update_window_title())
        self.code_editor = editor
        self._center_splitter.replaceWidget(self._center_splitter.indexOf(broken), editor)
        broken.hide()
        broken.deleteLater()
        self._sync_editor_completions()
        self._apply_view_mode(self._view_mode)
        self.console.append_text(f"⚠ {t('editor.fallback', reason=reason)}\n")

    def _set_language(self, lang: str) -> None:
        i18n.language = lang
        self._act_lang_it.setChecked(lang == "it")
        self._act_lang_en.setChecked(lang == "en")

    def retranslate_ui(self) -> None:
        self._update_window_title()
        self._menu_file.setTitle(t("menu.file"))
        self._menu_edit.setTitle(t("menu.edit"))
        self._menu_view.setTitle(t("menu.view"))
        self._menu_plugins.setTitle(t("menu.plugins"))
        self._menu_run.setTitle(t("menu.run"))
        self._menu_ide_theme.setTitle(t("menu.ide_theme"))
        self._menu_canvas_theme.setTitle(t("menu.theme_preview"))
        self._menu_hig_os.setTitle(t("menu.hig_os"))
        self._hig_actions["auto"].setText(t("menu.hig_auto"))
        self._menu_lang.setTitle(t("menu.language"))

        self._act_new.setText(t("menu.new_project"))
        self._act_open.setText(t("menu.open_project"))
        self._act_save.setText(t("menu.save"))
        self._act_quit.setText(t("menu.quit"))

        self._act_undo.setText(t("menu.undo"))
        self._act_redo.setText(t("menu.redo"))
        self._act_delete.setText(t("menu.delete_control"))

        self._btn_undo.setToolTip(t("toolbar.undo"))
        self._btn_redo.setToolTip(t("toolbar.redo"))
        self._btn_delete.setToolTip(t("toolbar.delete"))

        self._act_view_design.setText(t("view.design"))
        self._act_view_split.setText(t("view.split"))
        self._act_view_code.setText(t("view.code"))

        self._btn_seg_design.setText(f" {t('view.design')}")
        self._btn_seg_split.setText(f" {t('view.split')}")
        self._btn_seg_code.setText(f" {t('view.code')}")

        self._act_run.setText(t("menu.run_app"))
        self._act_stop.setText(t("menu.stop_app"))
        self._act_compile.setText(t("menu.compile_nuitka"))

        self._btn_run.setText(f" {t('toolbar.run')}")
        self._btn_stop.setText(f" {t('toolbar.stop')}")
        self._btn_compile.setText(f" {t('toolbar.compile')}")

        if "components" in self._activity_buttons:
            self._activity_buttons["components"].setToolTip(t("activity.components"))
        if "plugins" in self._activity_buttons:
            self._activity_buttons["plugins"].setToolTip(t("activity.plugins"))
        if "ai" in self._activity_buttons:
            self._activity_buttons["ai"].setToolTip(t("activity.ai"))

        self._rebuild_plugins_menu()
        self.statusBar().showMessage(t("status.ready"))

    def _update_window_title(self) -> None:
        proj_name = (
            self.document.project.name if self.document.project else self.document.schema.title
        )
        star = " *" if self.has_unsaved_changes() else ""
        self.setWindowTitle(f"{t('app.title')} — {proj_name}{star}")

    def _apply_view_mode(self, mode: str) -> None:
        self._view_mode = mode
        if mode == "design":
            self.canvas.setVisible(True)
            self.code_editor.setVisible(False)
            self._act_view_design.setChecked(True)
            self._btn_seg_design.setChecked(True)
        elif mode == "code":
            self.canvas.setVisible(False)
            self.code_editor.setVisible(True)
            self._act_view_code.setChecked(True)
            self._btn_seg_code.setChecked(True)
        else:
            self.canvas.setVisible(True)
            self.code_editor.setVisible(True)
            self._center_splitter.setSizes([500, 500])
            self._act_view_split.setChecked(True)
            self._btn_seg_split.setChecked(True)

    def _sync_editor_completions(self) -> None:
        self.code_editor.set_control_completions(sorted(self.document.schema.all_ids()))

    def _sync_hig_menu_selection(self) -> None:
        target_os = self.document.schema.target_os
        act = self._hig_actions.get(target_os) or self._hig_actions.get("auto")
        if act is not None:
            act.setChecked(True)

    # --- Round-trip Double Click -> Python Event Handler ---

    def _on_canvas_double_click(self, control_id: str) -> None:
        node = self.document.schema.find_node(control_id)
        if node is None:
            return
        spec = CONTROL_CATALOG.get(node.type)
        if spec is None:
            return
        evt = spec.default_event or (spec.events[0] if spec.events else None)
        if evt:
            self.jump_to_or_create_event(control_id, evt)

    def jump_to_or_create_event(self, control_id: str, event_name: str) -> None:
        node = self.document.schema.find_node(control_id)
        if node is None:
            return
        preferred = node.events.get(event_name)
        self.code_editor.sync()
        current_code = self.code_editor.toPlainText()
        try:
            updated_code, target_line, handler_name = ensure_event_handler(
                source_code=current_code,
                class_name=self.document.schema.name,
                control_id=control_id,
                event_name=event_name,
                preferred_handler_name=preferred,
            )
        except HandlerInsertionError as exc:
            message = t("status.invalid_code", line=exc.line, error=str(exc))
            self.console.append_text(f"⚠ {message}\n")
            self.statusBar().showMessage(message, 8000)
            if self._view_mode == "design":
                self._apply_view_mode("split")
            self.code_editor.goto_line(exc.line)
            return
        self.document.bind_event(control_id, event_name, handler_name)
        if updated_code != current_code:
            self.code_editor.replace_code(updated_code)

        if self._view_mode == "design":
            self._apply_view_mode("split")
        self.code_editor.goto_line(target_line)

    # --- Project Actions ---

    def has_unsaved_changes(self) -> bool:
        return self.document.is_dirty or self.code_editor.is_modified()

    def _ask_unsaved_changes(self) -> str:
        """Return the user's choice: "save", "discard" or "cancel"."""
        button = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self,
            t("dialog.unsaved.title"),
            t("dialog.unsaved.text"),
            button.Save | button.Discard | button.Cancel,
            button.Save,
        )
        return {button.Save: "save", button.Discard: "discard"}.get(answer, "cancel")

    def _confirm_leaving_project(self) -> bool:
        self.inspector.commit_pending_edit()
        self.code_editor.sync()
        if not self.has_unsaved_changes():
            return True
        choice = self._ask_unsaved_changes()
        return self.action_save_project() if choice == "save" else choice == "discard"

    def _show_error(self, message: str) -> None:
        QMessageBox.warning(self, t("dialog.error.title"), message)

    def action_new_project(self) -> None:
        if not self._confirm_leaving_project():
            return
        name, ok = QInputDialog.getText(
            self,
            t("dialog.new_project.title"),
            t("dialog.new_project.prompt"),
            text="MyVisualApp",
        )
        if not ok or not name.strip():
            return
        folder = QFileDialog.getExistingDirectory(
            self, t("dialog.new_project.folder"), str(Path.cwd())
        )
        if not folder:
            return
        try:
            code = self.document.create_new_project(Path(folder), name.strip())
        except FileExistsError as exc:
            self._show_error(t("dialog.error.exists", path=str(exc)))
            return
        except OSError as exc:
            self._show_error(t("dialog.error.save", error=str(exc)))
            return
        self.code_editor.setPlainText(code)
        self._sync_editor_completions()
        self._update_window_title()

    def action_open_project(self) -> None:
        if not self._confirm_leaving_project():
            return
        folder = QFileDialog.getExistingDirectory(
            self, t("dialog.open_project.folder"), str(Path.cwd())
        )
        if not folder:
            return
        self.open_project_path(Path(folder))

    def open_project_path(self, folder_or_manifest: Path) -> bool:
        error = self._load_project(folder_or_manifest)
        if error is not None:
            self._show_error(error)
        return error is None

    def _load_project(self, folder_or_manifest: Path) -> str | None:
        """Load a project, returning a readable error and keeping the current one on failure."""
        try:
            code = self.document.load_project(folder_or_manifest)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            detail = f"{type(exc).__name__}: {exc}"
            return t("dialog.error.open", path=str(folder_or_manifest), error=detail)
        self.code_editor.setPlainText(code)
        self._sync_editor_completions()
        self._update_window_title()
        return None

    def action_save_project(self) -> bool:
        self.inspector.commit_pending_edit()
        self.code_editor.sync()
        is_first_save = self.document.project is None
        if self.document.project is None:
            folder = QFileDialog.getExistingDirectory(
                self, t("dialog.new_project.folder"), str(Path.cwd())
            )
            if not folder:
                return False
            from visualpy.project import VisualPyProject

            proj_dir = Path(folder).resolve() / self.document.schema.name.lower()
            project = VisualPyProject(
                name=self.document.schema.title,
                window_class=self.document.schema.name,
                project_dir=proj_dir,
            )
            if project.manifest_path.exists() or project.entry_script_path.exists():
                self._show_error(t("dialog.error.exists", path=str(proj_dir)))
                return False
            self.document.project = project

        try:
            saved_dir = self.document.save_project(self.code_editor.toPlainText())
        except OSError as exc:
            if is_first_save:
                self.document.project = None
            self._show_error(t("dialog.error.save", error=str(exc)))
            return False
        if saved_dir is not None:
            self.code_editor.mark_saved()
            self.statusBar().showMessage(t("status.saved", path=str(saved_dir)), 5000)
            self._update_window_title()
            return True
        return False

    # --- Instant Run & Native Nuitka Compilation ---

    def action_run_app(self) -> None:
        self.console.clear()
        self.inspector.commit_pending_edit()
        self.code_editor.sync()
        if self.document.project is not None:
            if not self.action_save_project():
                return
            script_path = self.document.project.entry_script_path
        else:
            if self._scratch_temp_dir is None or not self._scratch_temp_dir.exists():
                self._scratch_temp_dir = Path(tempfile.mkdtemp(prefix="visualpy_scratch_"))
            form_path = self._scratch_temp_dir / "main_window.vpy.json"
            script_path = self._scratch_temp_dir / "main.py"
            self.document.schema.save(form_path)
            script_path.write_text(self.code_editor.toPlainText(), encoding="utf-8")

        self.console.append_text(f"▶ Running {script_path} ...\n")
        self.runner.start(script_path)

    def _on_runner_started(self) -> None:
        self._act_run.setEnabled(False)
        self._btn_run.setEnabled(False)
        self._act_stop.setEnabled(True)
        self._btn_stop.setEnabled(True)
        self.statusBar().showMessage(t("status.running"))

    def _on_runner_finished(self, exit_code: int) -> None:
        self._act_run.setEnabled(True)
        self._btn_run.setEnabled(True)
        self._act_stop.setEnabled(False)
        self._btn_stop.setEnabled(False)
        msg = t("status.stopped", code=exit_code)
        self.console.append_text(f"\n[{msg}]\n")
        self.statusBar().showMessage(msg, 5000)

    def action_compile_nuitka(self) -> None:
        if not self.action_save_project() or self.document.project is None:
            return
        dlg = NuitkaCompileDialog(self.document.project, parent=self)
        dlg.exec()

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._confirm_leaving_project():
            event.ignore()
            return
        self.runner.stop()
        if self._scratch_temp_dir and self._scratch_temp_dir.exists():
            shutil.rmtree(self._scratch_temp_dir, ignore_errors=True)
        super().closeEvent(event)
