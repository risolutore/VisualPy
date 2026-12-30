"""Form loader, @on_event decorator, Window base class, and App runner."""

from __future__ import annotations

import inspect
import sys
import warnings
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any, TypeVar

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication, QMainWindow, QStyle

from visualpy.controls import (
    Button,
    Card,
    CheckBox,
    Column,
    ComboBox,
    Container,
    Control,
    DatePicker,
    DialogButtons,
    Image,
    Label,
    ListBox,
    NumberBox,
    Panel,
    ProgressBar,
    Row,
    Slider,
    Spacer,
    Table,
    Tabs,
    TextArea,
    TextBox,
    alert,
    ask_text,
    confirm,
    pick_folder,
    pick_open_file,
    pick_save_file,
)
from visualpy.controls.inputs import parse_date
from visualpy.controls.media import is_readable_image, resolve_resource
from visualpy.fileio import resolve_project_file
from visualpy.project import get_runtime_base_dir
from visualpy.schema import CONTROL_CATALOG, FormSchema, WidgetNode, is_valid_identifier
from visualpy.theme import apply_app_theme

F = TypeVar("F", bound=Callable[..., Any])

ControlBuilder = Callable[[WidgetNode], Control]
_CUSTOM_BUILDERS: dict[str, ControlBuilder] = {}


def register_control_builder(type_name: str, builder: ControlBuilder) -> None:
    """Register the factory of a custom control type (used by plugins and by applications)."""
    _CUSTOM_BUILDERS[type_name] = builder


def unregister_control_builder(type_name: str) -> None:
    _CUSTOM_BUILDERS.pop(type_name, None)


def is_reserved_control_id(name: str) -> bool:
    """Return True if a control with this id would hide a Window member (title, show, close...)."""
    return name == "root" or hasattr(Window, name)


def on_event(target: str) -> Callable[[F], F]:
    """Bind a Window method to `<control_id>.<event_name>` (e.g. `@on_event('btn_ok.click')`)."""
    if "." not in target:
        raise ValueError(
            f"Invalid event target '{target}'. Expected '<control_id>.<event>' (e.g. 'btn_save.click')."
        )
    control_id, event_name = target.split(".", 1)

    def decorator(func: F) -> F:
        bindings: list[tuple[str, str]] = getattr(func, "_vpy_events", [])
        bindings.append((control_id.strip(), event_name.strip()))
        func._vpy_events = bindings
        return func

    return decorator


def _date_prop(node: WidgetNode, key: str) -> date | None:
    """Read a date property; a typo in the form file must not prevent the window from opening."""
    try:
        return parse_date(node.props.get(key))
    except ValueError:
        warnings.warn(
            f"'{node.id}.{key}': '{node.props.get(key)}' is not a YYYY-MM-DD date.", stacklevel=2
        )
        return None


def build_control_tree(
    node: WidgetNode,
    registry: dict[str, Control] | None = None,
    *,
    placeholder_unknown: bool = False,
    base_dir: Path | None = None,
) -> Control:
    """Instantiate a live Control hierarchy from a declarative WidgetNode tree.

    With `placeholder_unknown` (design time) unsupported types become a visible label
    instead of raising, so one missing plugin cannot blank the whole canvas.
    `base_dir` is the project folder, from which relative image paths are resolved.
    """
    p = node.props
    t = node.type

    if t in _CUSTOM_BUILDERS:
        ctrl: Control = _CUSTOM_BUILDERS[t](node)
    elif t in ("Column", "Row", "Tab", "Panel"):
        mode = node.effective_container_mode()
        if mode == "relative":
            ctrl = Panel(control_id=node.id)
        elif mode == "row":
            ctrl = Row(control_id=node.id)
        else:
            ctrl = Column(control_id=node.id)
    elif t == "Card":
        ctrl = Card(
            title=str(p.get("title", "Section")),
            layout_mode=node.effective_container_mode(),
            control_id=node.id,
        )
    elif t == "Tabs":
        ctrl = Tabs(control_id=node.id)
    elif t == "Spacer":
        ctrl = Spacer(size=int(p.get("size", 16)), control_id=node.id)
    elif t == "Label":
        ctrl = Label(
            text=str(p.get("text", "Label")),
            variant=str(p.get("variant", "body")),
            bold=bool(p.get("bold", False)),
            control_id=node.id,
        )
    elif t == "Button":
        ctrl = Button(
            text=str(p.get("text", "Button")),
            variant=str(p.get("variant", "default")),
            control_id=node.id,
        )
    elif t == "TextBox":
        ctrl = TextBox(
            text=str(p.get("text", "")),
            placeholder=str(p.get("placeholder", "")),
            password=bool(p.get("password", False)),
            read_only=bool(p.get("read_only", False)),
            control_id=node.id,
        )
    elif t == "TextArea":
        ctrl = TextArea(
            text=str(p.get("text", "")),
            placeholder=str(p.get("placeholder", "")),
            read_only=bool(p.get("read_only", False)),
            word_wrap=bool(p.get("word_wrap", True)),
            control_id=node.id,
        )
    elif t == "DatePicker":
        ctrl = DatePicker(
            value=_date_prop(node, "value"),
            min_date=_date_prop(node, "min_date"),
            max_date=_date_prop(node, "max_date"),
            format=str(p.get("format", "")),
            control_id=node.id,
        )
    elif t == "Image":
        ctrl = Image(
            source=str(p.get("source", "")),
            fit=str(p.get("fit", "contain")),
            control_id=node.id,
            base_dir=base_dir,
            warn_if_missing=not placeholder_unknown,
            project_only=True,
        )
    elif t == "NumberBox":
        ctrl = NumberBox(
            value=float(p.get("value", 0.0)),
            min_value=float(p.get("min_value", -1_000_000.0)),
            max_value=float(p.get("max_value", 1_000_000.0)),
            step=float(p.get("step", 1.0)),
            decimals=int(p.get("decimals", 2)),
            prefix=str(p.get("prefix", "")),
            suffix=str(p.get("suffix", "")),
            control_id=node.id,
        )
    elif t == "CheckBox":
        ctrl = CheckBox(
            text=str(p.get("text", "Option")),
            checked=bool(p.get("checked", False)),
            control_id=node.id,
        )
    elif t == "ComboBox":
        ctrl = ComboBox(
            items=[str(x) for x in p.get("items", [])],
            selected_index=int(p.get("selected_index", 0)),
            control_id=node.id,
        )
    elif t == "Slider":
        ctrl = Slider(
            value=int(p.get("value", 0)),
            min_value=int(p.get("min_value", 0)),
            max_value=int(p.get("max_value", 100)),
            step=int(p.get("step", 1)),
            control_id=node.id,
        )
    elif t == "ProgressBar":
        ctrl = ProgressBar(
            value=int(p.get("value", 0)),
            min_value=int(p.get("min_value", 0)),
            max_value=int(p.get("max_value", 100)),
            show_text=bool(p.get("show_text", True)),
            control_id=node.id,
        )
    elif t == "ListBox":
        ctrl = ListBox(
            items=[str(x) for x in p.get("items", [])],
            control_id=node.id,
        )
    elif t == "Table":
        ctrl = Table(
            columns=[str(x) for x in p.get("columns", ["Column 1", "Column 2"])],
            rows=[[str(cell) for cell in r] for r in p.get("rows", [])],
            control_id=node.id,
        )
    elif t == "DialogButtons":
        ctrl = DialogButtons(
            ok_text=str(p.get("ok_text", "OK")),
            cancel_text=str(p.get("cancel_text", "Cancel")),
            show_cancel=bool(p.get("show_cancel", True)),
            control_id=node.id,
        )
    elif placeholder_unknown:
        ctrl = Label(text=f"⚠ {t}", control_id=node.id)
    else:
        raise ValueError(f"Unsupported control type '{t}' for node '{node.id}'")

    ctrl.apply_base_props(p)
    ctrl.apply_layout_props(node.layout)

    if registry is not None and node.id:
        registry[node.id] = ctrl

    if isinstance(ctrl, Tabs):
        for child_node in node.children:
            child_ctrl = build_control_tree(
                child_node,
                registry=registry,
                placeholder_unknown=placeholder_unknown,
                base_dir=base_dir,
            )
            if isinstance(child_ctrl, Container):
                tab_title = str(child_node.props.get("title", "Tab"))
                ctrl.add_tab(tab_title, page=child_ctrl)
    elif isinstance(ctrl, Container):
        for child_node in node.children:
            child_ctrl = build_control_tree(
                child_node,
                registry=registry,
                placeholder_unknown=placeholder_unknown,
                base_dir=base_dir,
            )
            ctrl.add(child_ctrl)

    return ctrl


def _resolve_class_base_dir(window_cls: type) -> Path:
    """Resolve the directory of a Window subclass safely across Python, dynamic imports, and Nuitka."""
    try:
        return get_runtime_base_dir(inspect.getfile(window_cls))
    except (TypeError, OSError):
        pass

    # Fallback: inspect any method defined directly on window_cls (works with dynamic module_from_spec)
    for val in window_cls.__dict__.values():
        fn = getattr(val, "__func__", val)
        code = getattr(fn, "__code__", None)
        filename = getattr(code, "co_filename", None)
        if filename and Path(filename).exists():
            return get_runtime_base_dir(filename)

    return get_runtime_base_dir(None)


class Window:
    """Beginner-friendly application window powered by a .vpy.json form or pure Python."""

    form: str | Path | None = None

    def __init__(
        self,
        title: str = "VisualPy Application",
        width: int = 560,
        height: int = 440,
        form_schema: FormSchema | None = None,
    ) -> None:
        self._qt_window = QMainWindow()
        self._controls: dict[str, Control] = {}
        self._icon = ""
        self._free_size_limits: tuple[QSize, QSize] | None = None
        self._start_position: tuple[str, int, int] = ("default", 0, 0)
        self._base_dir = self._resolve_subclass_dir()
        self.root: Container = Column(control_id="root", padding=16, spacing=12)

        schema = form_schema or self._load_declared_form()
        if schema is not None:
            self._apply_schema(schema)
        else:
            self._qt_window.setWindowTitle(title)
            self._qt_window.resize(width, height)
            self._qt_window.setCentralWidget(self.root.qt_widget)

        self._bind_events(schema)
        self.on_load()

    def _resolve_subclass_dir(self) -> Path:
        return _resolve_class_base_dir(self.__class__)

    def _load_declared_form(self) -> FormSchema | None:
        if not self.form:
            return None
        form_path = Path(self.form)
        if not form_path.is_absolute():
            form_path = self._base_dir / form_path
        return FormSchema.load(form_path)

    def _apply_schema(self, schema: FormSchema) -> None:
        self._qt_window.setWindowTitle(schema.title)
        root_ctrl = build_control_tree(
            schema.root, registry=self._controls, base_dir=self._base_dir
        )
        if isinstance(root_ctrl, Container):
            self.root = root_ctrl
        self._qt_window.setCentralWidget(root_ctrl.qt_widget)
        if schema.min_width > 0:
            self._qt_window.setMinimumWidth(schema.min_width)
        if schema.min_height > 0:
            self._qt_window.setMinimumHeight(schema.min_height)
        self._qt_window.resize(schema.width, schema.height)
        self.resizable = schema.resizable
        if schema.icon:
            icon_path = resolve_project_file(schema.icon, self._base_dir)
            if icon_path is None:
                warnings.warn(
                    f"Window icon: '{schema.icon}' is outside the project folder.", stacklevel=3
                )
            else:
                self.icon = icon_path
                self._icon = schema.icon
        self._start_position = (schema.start_position, schema.start_x, schema.start_y)

        for ctrl_id, ctrl in self._controls.items():
            self._expose_control(ctrl_id, ctrl)

    def _decorated_handlers(self) -> list[tuple[str, str, str]]:
        """Collect (control_id, event, method_name) without triggering user-defined properties."""
        found: list[tuple[str, str, str]] = []
        for attr_name in dir(type(self)):
            static = inspect.getattr_static(type(self), attr_name, None)
            func = getattr(static, "__func__", static)  # unwrap staticmethod / classmethod
            for ctrl_id, evt_name in getattr(func, "_vpy_events", ()):
                found.append((ctrl_id, evt_name, attr_name))
        return found

    def _bind_events(self, schema: FormSchema | None) -> None:
        for ctrl_id, ctrl in self._controls.items():
            node = schema.find_node(ctrl_id) if schema is not None else None
            self._bind_control_events(ctrl_id, ctrl, node.events if node else {})

        if schema is not None:
            for ctrl_id, evt_name, attr_name in self._decorated_handlers():
                if ctrl_id not in self._controls:
                    warnings.warn(
                        f"{type(self).__name__}.{attr_name}: @on_event('{ctrl_id}.{evt_name}') "
                        f"refers to a control that does not exist in the form.",
                        stacklevel=3,
                    )

    def _bind_control_events(
        self, ctrl_id: str, ctrl: Control, form_events: dict[str, str]
    ) -> None:
        spec = CONTROL_CATALOG.get(type(ctrl).__name__)
        known_events = spec.events if spec else ()
        bound: set[tuple[str, str]] = set()

        def bind(evt_name: str, method_name: str) -> None:
            handler = getattr(self, method_name, None)
            if (evt_name, method_name) not in bound and callable(handler):
                ctrl.on(evt_name, handler)
                bound.add((evt_name, method_name))

        # 1. Explicit @on_event("ctrl.event") decorators
        for target_id, evt_name, method_name in self._decorated_handlers():
            if target_id != ctrl_id:
                continue
            if spec is not None and evt_name not in known_events:
                warnings.warn(
                    f"{type(self).__name__}.{method_name}: '{ctrl_id}' has no event '{evt_name}'. "
                    f"Available: {', '.join(known_events) or 'none'}.",
                    stacklevel=4,
                )
            bind(evt_name, method_name)
        # 2. Events mapped in FormSchema (.vpy.json)
        for evt_name, method_name in form_events.items():
            bind(evt_name, method_name)
        # 3. Visual Basic-style naming convention fallback: `def on_<id>_<event>(self):`
        for evt_name in known_events:
            bind(evt_name, f"on_{ctrl_id}_{evt_name}")

    def _expose_control(self, ctrl_id: str, ctrl: Control) -> None:
        """Publish a control as `self.<id>` unless that would break the Window API."""
        if ctrl_id == "root" or not is_valid_identifier(ctrl_id):
            return
        if is_reserved_control_id(ctrl_id):
            warnings.warn(
                f"Control id '{ctrl_id}' is reserved by Window and is not available as "
                f"self.{ctrl_id}. Rename the control.",
                stacklevel=4,
            )
            return
        setattr(self, ctrl_id, ctrl)

    def on_load(self) -> None:
        """Lifecycle hook called automatically once all controls and events are ready."""

    # --- Window Properties & Convenience Methods ---

    @property
    def qt_window(self) -> QMainWindow:
        return self._qt_window

    @property
    def title(self) -> str:
        return self._qt_window.windowTitle()

    @title.setter
    def title(self, value: str) -> None:
        self._qt_window.setWindowTitle(str(value))

    @property
    def icon(self) -> str:
        """Icon file of the window; a relative path starts from the project folder."""
        return self._icon

    @icon.setter
    def icon(self, value: str | Path) -> None:
        self._icon = str(value or "")
        if not self._icon:
            self._qt_window.setWindowIcon(QIcon())
            return
        path = resolve_resource(self._icon, self._base_dir)
        if is_readable_image(path):
            self._qt_window.setWindowIcon(QIcon(str(path)))
        else:
            warnings.warn(f"Window icon: cannot load '{path}'.", stacklevel=2)

    @property
    def resizable(self) -> bool:
        return self._free_size_limits is None

    @resizable.setter
    def resizable(self, value: bool) -> None:
        win = self._qt_window
        if bool(value) == self.resizable:
            return
        if value:
            assert self._free_size_limits is not None
            minimum, maximum = self._free_size_limits
            self._free_size_limits = None
            win.setMinimumSize(minimum)
            win.setMaximumSize(maximum)
        else:
            self._free_size_limits = (win.minimumSize(), win.maximumSize())
            win.setFixedSize(win.size())

    def _apply_start_position(self) -> None:
        """Place the window before it is first shown, always inside a connected screen."""
        mode, x, y = self._start_position
        self._start_position = ("default", 0, 0)
        win = self._qt_window
        # WA_Moved: the application already chose a position, for example in on_load
        if mode not in ("center", "custom") or win.testAttribute(Qt.WidgetAttribute.WA_Moved):
            return
        screen = QGuiApplication.primaryScreen()
        if mode == "custom":
            screen = QGuiApplication.screenAt(QPoint(x, y)) or screen
        area = screen.availableGeometry()
        title_bar = win.style().pixelMetric(QStyle.PixelMetric.PM_TitleBarHeight)
        frame = QRect(x, y, win.width(), win.height() + title_bar)
        if mode == "center":
            frame.moveCenter(area.center())
        frame.moveLeft(max(area.left(), min(frame.left(), area.right() + 1 - frame.width())))
        frame.moveTop(max(area.top(), min(frame.top(), area.bottom() + 1 - frame.height())))
        win.move(frame.topLeft())

    def add(self, control: Control) -> Control:
        """Add a control in pure-Python mode, exposing and binding it and all its children."""
        self.root.add(control)
        pending = [control]
        while pending:
            current = pending.pop()
            if isinstance(current, Container):
                pending.extend(current.children_controls)
            elif isinstance(current, Tabs):
                pending.extend(current.pages)
            elif isinstance(current, Image):
                current.adopt_base_dir(self._base_dir)
            if current.id:
                self._controls[current.id] = current
                self._expose_control(current.id, current)
                self._bind_control_events(current.id, current, {})
        return control

    def asset(self, relative_path: str) -> Path:
        """Return the absolute path to a file inside the project's `assets/` folder."""
        return (self._base_dir / "assets" / relative_path).resolve()

    def show(self) -> None:
        self._apply_start_position()
        self._qt_window.show()

    def close(self) -> None:
        self._qt_window.close()

    def alert(self, message: str, title: str = "Information") -> None:
        alert(message, title=title, parent=self._qt_window)

    def confirm(self, question: str, title: str = "Confirm") -> bool:
        return confirm(question, title=title, parent=self._qt_window)

    def ask_text(self, prompt: str, title: str = "Input", default: str = "") -> str | None:
        return ask_text(prompt, title=title, default=default, parent=self._qt_window)

    def pick_open_file(
        self, title: str = "Open File", file_filter: str = "All Files (*)"
    ) -> Path | None:
        return pick_open_file(title=title, file_filter=file_filter, parent=self._qt_window)

    def pick_save_file(
        self, title: str = "Save File", file_filter: str = "All Files (*)"
    ) -> Path | None:
        return pick_save_file(title=title, file_filter=file_filter, parent=self._qt_window)

    def pick_folder(self, title: str = "Select Folder") -> Path | None:
        return pick_folder(title=title, parent=self._qt_window)

    @classmethod
    def run(cls, theme: str | None = None) -> int:
        """Launch this Window as the main desktop application in a single call."""
        return App.run(cls, theme=theme)


class App:
    """Application lifecycle manager for VisualPy desktop apps."""

    @staticmethod
    def ensure_qapp(theme: str = "system") -> QApplication:
        existing = QApplication.instance()
        app = existing if isinstance(existing, QApplication) else QApplication(sys.argv)
        apply_app_theme(app, mode=theme)
        return app

    @classmethod
    def run(
        cls,
        window_cls_or_instance: type[Window] | Window,
        theme: str | None = None,
    ) -> int:
        effective_theme = theme or "system"
        if isinstance(window_cls_or_instance, type) and issubclass(window_cls_or_instance, Window):
            # Peek form theme if declared and no explicit theme override was passed
            if theme is None and window_cls_or_instance.form:
                try:
                    cls_dir = _resolve_class_base_dir(window_cls_or_instance)
                    fp = Path(window_cls_or_instance.form)
                    schema = FormSchema.load(fp if fp.is_absolute() else cls_dir / fp)
                    effective_theme = schema.theme
                except (OSError, ValueError, KeyError):
                    effective_theme = "system"
            app = cls.ensure_qapp(theme=effective_theme)
            win = window_cls_or_instance()
        else:
            app = cls.ensure_qapp(theme=effective_theme)
            win = window_cls_or_instance

        win.show()
        return int(app.exec())
