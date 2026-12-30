"""Declarative schema and control catalog for VisualPy (.vpy.json) forms."""

from __future__ import annotations

import copy
import json
import keyword
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from visualpy.fileio import atomic_write_text
from visualpy.hig import OSHigProfile, get_hig_profile

IDENTIFIER_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


@dataclass(frozen=True)
class ControlSpec:
    """Metadata definition for a VisualPy control type."""

    type_name: str
    category: str  # "layout" | "input" | "display" | "data"
    id_prefix: str
    is_container: bool
    default_event: str | None
    events: tuple[str, ...]
    default_props: dict[str, Any]
    default_width_mode: str = "fill"  # "auto" | "fill" | "fixed"
    default_height_mode: str = "auto"  # "auto" | "fill" | "fixed"
    python_type: str = "Control"
    default_fixed_size: tuple[int, int] = (140, 36)  # px, used by the "fixed" modes


CONTROL_CATALOG: dict[str, ControlSpec] = {
    # --- Containers ---
    "Panel": ControlSpec(
        type_name="Panel",
        category="layout",
        id_prefix="pnl",
        is_container=True,
        default_event=None,
        events=(),
        default_props={},
        default_width_mode="fixed",
        default_height_mode="fixed",
        default_fixed_size=(240, 160),
        python_type="Panel",
    ),
    "Column": ControlSpec(
        type_name="Column",
        category="layout",
        id_prefix="col",
        is_container=True,
        default_event=None,
        events=(),
        default_props={"title": ""},
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="Column",
    ),
    "Row": ControlSpec(
        type_name="Row",
        category="layout",
        id_prefix="row",
        is_container=True,
        default_event=None,
        events=(),
        default_props={},
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="Row",
    ),
    "Card": ControlSpec(
        type_name="Card",
        category="layout",
        id_prefix="card",
        is_container=True,
        default_event=None,
        events=(),
        default_props={"title": "Section"},
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="Card",
    ),
    "Tabs": ControlSpec(
        type_name="Tabs",
        category="layout",
        id_prefix="tabs",
        is_container=True,
        default_event="change",
        events=("change",),
        default_props={},
        default_width_mode="fill",
        default_height_mode="fill",
        python_type="Tabs",
    ),
    "Tab": ControlSpec(
        type_name="Tab",
        category="layout",
        id_prefix="tab",
        is_container=True,
        default_event=None,
        events=(),
        default_props={"title": "Tab"},
        default_width_mode="fill",
        default_height_mode="fill",
        python_type="Column",
    ),
    "Spacer": ControlSpec(
        type_name="Spacer",
        category="layout",
        id_prefix="spacer",
        is_container=False,
        default_event=None,
        events=(),
        default_props={"size": 16},
        default_width_mode="fill",
        default_height_mode="fill",
        python_type="Spacer",
    ),
    # --- Display ---
    "Label": ControlSpec(
        type_name="Label",
        category="display",
        id_prefix="lbl",
        is_container=False,
        default_event=None,
        events=(),
        default_props={
            "text": "Label",
            "variant": "body",  # "body" | "title" | "subtitle" | "muted"
            "bold": False,
        },
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="Label",
    ),
    "ProgressBar": ControlSpec(
        type_name="ProgressBar",
        category="display",
        id_prefix="prg",
        is_container=False,
        default_event=None,
        events=(),
        default_props={"value": 40, "min_value": 0, "max_value": 100, "show_text": True},
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="ProgressBar",
    ),
    "Image": ControlSpec(
        type_name="Image",
        category="display",
        id_prefix="img",
        is_container=False,
        default_event="click",
        events=("click",),
        default_props={
            "source": "",
            "fit": "contain",  # "contain" | "cover" | "stretch" | "none"
        },
        default_width_mode="fixed",
        default_height_mode="fixed",
        default_fixed_size=(160, 120),
        python_type="Image",
    ),
    # --- Inputs ---
    "Button": ControlSpec(
        type_name="Button",
        category="input",
        id_prefix="btn",
        is_container=False,
        default_event="click",
        events=("click",),
        default_props={
            "text": "Button",
            "variant": "default",  # "default" | "primary" | "danger"
        },
        default_width_mode="auto",
        default_height_mode="auto",
        python_type="Button",
    ),
    "TextBox": ControlSpec(
        type_name="TextBox",
        category="input",
        id_prefix="txt",
        is_container=False,
        default_event="change",
        events=("change", "submit"),
        default_props={
            "text": "",
            "placeholder": "Enter text...",
            "password": False,
            "read_only": False,
        },
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="TextBox",
    ),
    "TextArea": ControlSpec(
        type_name="TextArea",
        category="input",
        id_prefix="txa",
        is_container=False,
        default_event="change",
        events=("change",),
        default_props={
            "text": "",
            "placeholder": "Enter text...",
            "read_only": False,
            "word_wrap": True,
        },
        default_width_mode="fill",
        default_height_mode="fill",
        python_type="TextArea",
    ),
    "NumberBox": ControlSpec(
        type_name="NumberBox",
        category="input",
        id_prefix="num",
        is_container=False,
        default_event="change",
        events=("change",),
        default_props={
            "value": 0.0,
            "min_value": -1_000_000.0,
            "max_value": 1_000_000.0,
            "step": 1.0,
            "decimals": 2,
            "prefix": "",
            "suffix": "",
        },
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="NumberBox",
    ),
    "CheckBox": ControlSpec(
        type_name="CheckBox",
        category="input",
        id_prefix="chk",
        is_container=False,
        default_event="change",
        events=("change",),
        default_props={"text": "Option", "checked": False},
        default_width_mode="auto",
        default_height_mode="auto",
        python_type="CheckBox",
    ),
    "ComboBox": ControlSpec(
        type_name="ComboBox",
        category="input",
        id_prefix="cmb",
        is_container=False,
        default_event="change",
        events=("change",),
        default_props={"items": ["Option 1", "Option 2", "Option 3"], "selected_index": 0},
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="ComboBox",
    ),
    "DatePicker": ControlSpec(
        type_name="DatePicker",
        category="input",
        id_prefix="dat",
        is_container=False,
        default_event="change",
        events=("change",),
        default_props={
            "value": "",  # ISO "YYYY-MM-DD"; empty = today
            "min_date": "",
            "max_date": "",
            "format": "",  # e.g. "dd/MM/yyyy"; empty = system format
        },
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="DatePicker",
    ),
    "Slider": ControlSpec(
        type_name="Slider",
        category="input",
        id_prefix="sld",
        is_container=False,
        default_event="change",
        events=("change",),
        default_props={"value": 20, "min_value": 0, "max_value": 100, "step": 1},
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="Slider",
    ),
    "DialogButtons": ControlSpec(
        type_name="DialogButtons",
        category="input",
        id_prefix="dlg_buttons",
        is_container=False,
        default_event="accept",
        events=("accept", "reject"),
        default_props={"ok_text": "OK", "cancel_text": "Cancel", "show_cancel": True},
        default_width_mode="fill",
        default_height_mode="auto",
        python_type="DialogButtons",
    ),
    # --- Data ---
    "ListBox": ControlSpec(
        type_name="ListBox",
        category="data",
        id_prefix="lst",
        is_container=False,
        default_event="select",
        events=("select", "double_click"),
        default_props={"items": ["Item 1", "Item 2"]},
        default_width_mode="fill",
        default_height_mode="fill",
        python_type="ListBox",
    ),
    "Table": ControlSpec(
        type_name="Table",
        category="data",
        id_prefix="tbl",
        is_container=False,
        default_event="select",
        events=("select",),
        default_props={"columns": ["Column 1", "Column 2"], "rows": []},
        default_width_mode="fill",
        default_height_mode="fill",
        python_type="Table",
    ),
}


def is_valid_identifier(name: str) -> bool:
    """Return True if name is a safe Python attribute identifier for a control."""
    return bool(IDENTIFIER_RE.match(name)) and not keyword.iskeyword(name)


@dataclass
class LayoutProps:
    """Human-friendly responsive layout & container-relative anchor settings."""

    width_mode: str = "fill"  # "auto" | "fill" | "fixed"
    height_mode: str = "auto"  # "auto" | "fill" | "fixed"
    fixed_width: int = 140
    fixed_height: int = 36
    align: str = "stretch"  # "stretch" | "left" | "center" | "right"
    padding: int = 0
    spacing: int = 10
    # Container layout behavior ("auto" infers from type: Panel->relative, Row->row, Column->column)
    container_mode: str = "auto"  # "auto" | "relative" | "column" | "row"
    content_align: str = "start"  # "start" | "center" | "end" (main-axis packing for Column/Row)
    # Relative / Anchor positioning (used when parent container's effective mode is "relative")
    anchor_left: bool = True
    anchor_top: bool = True
    anchor_right: bool = False
    anchor_bottom: bool = False
    anchor_h_center: bool = False
    anchor_v_center: bool = False
    margin_left: int = 16
    margin_top: int = 16
    margin_right: int = 16
    margin_bottom: int = 16
    offset_x: int = 0
    offset_y: int = 0

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "width_mode": self.width_mode,
            "height_mode": self.height_mode,
            "fixed_width": self.fixed_width,
            "fixed_height": self.fixed_height,
            "align": self.align,
            "padding": self.padding,
            "spacing": self.spacing,
        }
        if self.container_mode != "auto":
            data["container_mode"] = self.container_mode
        if self.content_align != "start":
            data["content_align"] = self.content_align
        data["anchors"] = {
            "left": self.anchor_left,
            "top": self.anchor_top,
            "right": self.anchor_right,
            "bottom": self.anchor_bottom,
            "h_center": self.anchor_h_center,
            "v_center": self.anchor_v_center,
            "margin_left": self.margin_left,
            "margin_top": self.margin_top,
            "margin_right": self.margin_right,
            "margin_bottom": self.margin_bottom,
            "offset_x": self.offset_x,
            "offset_y": self.offset_y,
        }
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> LayoutProps:
        if not data:
            return cls()
        anc = data.get("anchors") or {}
        return cls(
            width_mode=str(data.get("width_mode", "fill")),
            height_mode=str(data.get("height_mode", "auto")),
            fixed_width=int(data.get("fixed_width", 140)),
            fixed_height=int(data.get("fixed_height", 36)),
            align=str(data.get("align", "stretch")),
            padding=int(data.get("padding", 0)),
            spacing=int(data.get("spacing", 10)),
            container_mode=str(data.get("container_mode", "auto")),
            content_align=str(data.get("content_align", "start")),
            anchor_left=bool(anc.get("left", True)),
            anchor_top=bool(anc.get("top", True)),
            anchor_right=bool(anc.get("right", False)),
            anchor_bottom=bool(anc.get("bottom", False)),
            anchor_h_center=bool(anc.get("h_center", False)),
            anchor_v_center=bool(anc.get("v_center", False)),
            margin_left=int(anc.get("margin_left", 16)),
            margin_top=int(anc.get("margin_top", 16)),
            margin_right=int(anc.get("margin_right", 16)),
            margin_bottom=int(anc.get("margin_bottom", 16)),
            offset_x=int(anc.get("offset_x", 0)),
            offset_y=int(anc.get("offset_y", 0)),
        )


@dataclass
class WidgetNode:
    """A node in the declarative VisualPy widget hierarchy."""

    id: str
    type: str
    props: dict[str, Any] = field(default_factory=dict)
    layout: LayoutProps = field(default_factory=LayoutProps)
    events: dict[str, str] = field(default_factory=dict)
    children: list[WidgetNode] = field(default_factory=list)

    @property
    def is_container(self) -> bool:
        spec = CONTROL_CATALOG.get(self.type)
        return bool(spec and spec.is_container)

    def effective_container_mode(self) -> str:
        """Resolve effective layout mode for a container: 'relative' | 'column' | 'row'."""
        mode = self.layout.container_mode
        if mode in ("relative", "column", "row"):
            return mode
        if self.type == "Panel":
            return "relative"
        if self.type == "Row":
            return "row"
        return "column"

    @property
    def is_relative_container(self) -> bool:
        return self.is_container and self.effective_container_mode() == "relative"

    def clone(self) -> WidgetNode:
        return WidgetNode.from_dict(self.to_dict())

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "type": self.type,
            "props": copy.deepcopy(self.props),
            "layout": self.layout.to_dict(),
        }
        if self.events:
            data["events"] = dict(self.events)
        if self.children or self.is_container:
            data["children"] = [child.to_dict() for child in self.children]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WidgetNode:
        ctrl_type = str(data["type"])
        spec = CONTROL_CATALOG.get(ctrl_type)
        merged_props = copy.deepcopy(spec.default_props) if spec else {}
        merged_props.update(copy.deepcopy(data.get("props", {})))
        default_layout = (
            LayoutProps(
                width_mode=spec.default_width_mode,
                height_mode=spec.default_height_mode,
                fixed_width=spec.default_fixed_size[0],
                fixed_height=spec.default_fixed_size[1],
                padding=12 if ctrl_type in ("Card", "Tab") else 0,
                spacing=10,
            )
            if spec
            else LayoutProps()
        )
        layout = LayoutProps.from_dict(data["layout"]) if "layout" in data else default_layout
        return cls(
            id=str(data["id"]),
            type=ctrl_type,
            props=merged_props,
            layout=layout,
            events={str(k): str(v) for k, v in data.get("events", {}).items()},
            children=[cls.from_dict(c) for c in data.get("children", [])],
        )


WINDOW_START_POSITIONS = ("default", "center", "custom")

_OPTIONAL_WINDOW_FIELDS: dict[str, Any] = {
    "icon": "",
    "min_width": 0,
    "min_height": 0,
    "resizable": True,
    "start_position": "default",
    "start_x": 0,
    "start_y": 0,
}


@dataclass
class FormSchema:
    """Top-level window definition serialized as a .vpy.json file."""

    schema_version: str = "1.0"
    name: str = "MainWindow"
    title: str = "VisualPy Application"
    width: int = 560
    height: int = 440
    theme: str = "system"  # "system" | "light" | "dark"
    target_os: str = "auto"  # "auto" | "windows" | "macos" | "linux"
    icon: str = ""  # Image file, relative to the project folder
    min_width: int = 0  # 0 = decided by the content
    min_height: int = 0
    resizable: bool = True
    start_position: str = "default"  # "default" (chosen by the OS) | "center" | "custom"
    start_x: int = 0  # Used by "custom"
    start_y: int = 0
    root: WidgetNode = field(
        default_factory=lambda: WidgetNode(
            id="root",
            type="Column",
            props={"title": ""},
            layout=LayoutProps(
                width_mode="fill",
                height_mode="fill",
                padding=16,
                spacing=12,
            ),
        )
    )

    def hig_profile(self) -> OSHigProfile:
        return get_hig_profile(self.target_os)

    def clone(self) -> FormSchema:
        return FormSchema.from_dict(self.to_dict())

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "schema_version": self.schema_version,
            "name": self.name,
            "title": self.title,
            "width": self.width,
            "height": self.height,
            "theme": self.theme,
            "target_os": self.target_os,
        }
        # Written only when set, so existing forms do not change when they are saved again
        for key, default in _OPTIONAL_WINDOW_FIELDS.items():
            if getattr(self, key) != default:
                data[key] = getattr(self, key)
        data["root"] = self.root.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FormSchema:
        root_data = data.get("root")
        root = WidgetNode.from_dict(root_data) if root_data else cls().root
        return cls(
            schema_version=str(data.get("schema_version", "1.0")),
            name=str(data.get("name", "MainWindow")),
            title=str(data.get("title", "VisualPy Application")),
            width=int(data.get("width", 560)),
            height=int(data.get("height", 440)),
            theme=str(data.get("theme", "system")),
            target_os=str(data.get("target_os", "auto")),
            **{
                key: type(default)(data.get(key, default))
                for key, default in _OPTIONAL_WINDOW_FIELDS.items()
            },
            root=root,
        )

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(target, json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n")

    @classmethod
    def load(cls, path: str | Path) -> FormSchema:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(raw)

    # --- Tree query & mutation helpers ---

    def iter_nodes(self, start: WidgetNode | None = None) -> list[WidgetNode]:
        node = start or self.root
        result = [node]
        for child in node.children:
            result.extend(self.iter_nodes(child))
        return result

    def all_ids(self) -> set[str]:
        return {node.id for node in self.iter_nodes()}

    def find_node(self, node_id: str, current: WidgetNode | None = None) -> WidgetNode | None:
        node = current or self.root
        if node.id == node_id:
            return node
        for child in node.children:
            found = self.find_node(node_id, child)
            if found is not None:
                return found
        return None

    def find_parent(
        self, node_id: str, current: WidgetNode | None = None
    ) -> tuple[WidgetNode, int] | None:
        node = current or self.root
        for idx, child in enumerate(node.children):
            if child.id == node_id:
                return (node, idx)
            found = self.find_parent(node_id, child)
            if found is not None:
                return found
        return None

    def generate_unique_id(self, control_type: str) -> str:
        spec = CONTROL_CATALOG.get(control_type)
        prefix = spec.id_prefix if spec else control_type.lower()
        existing = self.all_ids()
        counter = 1
        while f"{prefix}_{counter}" in existing:
            counter += 1
        return f"{prefix}_{counter}"

    def create_node(self, control_type: str, custom_id: str | None = None) -> WidgetNode:
        if control_type not in CONTROL_CATALOG:
            raise ValueError(f"Unknown control type: {control_type}")
        spec = CONTROL_CATALOG[control_type]
        node_id = custom_id or self.generate_unique_id(control_type)
        node = WidgetNode(
            id=node_id,
            type=control_type,
            props=copy.deepcopy(spec.default_props),
            layout=LayoutProps(
                width_mode=spec.default_width_mode,
                height_mode=spec.default_height_mode,
                fixed_width=spec.default_fixed_size[0],
                fixed_height=spec.default_fixed_size[1],
                padding=12 if control_type in ("Card", "Tab") else 0,
                spacing=self.hig_profile().control_spacing,
                container_mode="relative" if control_type == "Panel" else "auto",
            ),
        )
        if control_type == "Tabs":
            for i in (1, 2):
                tab_id = f"{node_id}_tab_{i}"
                node.children.append(
                    WidgetNode(
                        id=tab_id,
                        type="Tab",
                        props={"title": f"Tab {i}"},
                        layout=LayoutProps(
                            width_mode="fill",
                            height_mode="fill",
                            padding=12,
                            spacing=10,
                        ),
                    )
                )
        return node
