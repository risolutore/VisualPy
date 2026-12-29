"""VisualPy — Zero-boilerplate cross-platform GUI runtime for Python."""

from visualpy.controls import (
    Button,
    Card,
    CheckBox,
    Column,
    ComboBox,
    Control,
    DialogButtons,
    Label,
    ListBox,
    NumberBox,
    ProgressBar,
    Row,
    Slider,
    Spacer,
    Table,
    Tabs,
    TextBox,
    alert,
    ask_text,
    confirm,
    pick_folder,
    pick_open_file,
    pick_save_file,
)
from visualpy.loader import App, Window, build_control_tree, on_event
from visualpy.project import VisualPyProject
from visualpy.schema import CONTROL_CATALOG, ControlSpec, FormSchema, LayoutProps, WidgetNode
from visualpy.stubgen import generate_stub_source, write_stub_for_script
from visualpy.theme import apply_app_theme

__version__ = "0.1.0"

__all__ = [
    "CONTROL_CATALOG",
    "App",
    "Button",
    "Card",
    "CheckBox",
    "Column",
    "ComboBox",
    "Control",
    "ControlSpec",
    "DialogButtons",
    "FormSchema",
    "Label",
    "LayoutProps",
    "ListBox",
    "NumberBox",
    "ProgressBar",
    "Row",
    "Slider",
    "Spacer",
    "Table",
    "Tabs",
    "TextBox",
    "VisualPyProject",
    "WidgetNode",
    "Window",
    "alert",
    "apply_app_theme",
    "ask_text",
    "build_control_tree",
    "confirm",
    "generate_stub_source",
    "on_event",
    "pick_folder",
    "pick_open_file",
    "pick_save_file",
    "write_stub_for_script",
]
