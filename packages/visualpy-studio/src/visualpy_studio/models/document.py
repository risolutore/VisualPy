"""Document model with QUndoStack and Smart Container auto-layout mutations."""

from __future__ import annotations

import filecmp
import re
import shutil
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QUndoCommand, QUndoStack
from visualpy.fileio import atomic_write_text
from visualpy.loader import is_reserved_control_id
from visualpy.project import VisualPyProject
from visualpy.schema import WINDOW_START_POSITIONS, FormSchema, WidgetNode, is_valid_identifier
from visualpy.stubgen import write_stub_for_script

from visualpy_studio.models.guidelines import RelativeGuideResult, apply_guide_result_to_layout


def _slugify_project_name(raw_name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", raw_name.strip()).strip("_")
    return cleaned.lower() or "visualpy_app"


def _pascal_case(raw_name: str) -> str:
    parts = re.findall(r"[a-zA-Z0-9]+", raw_name)
    candidate = "".join(p[:1].upper() + p[1:] for p in parts)
    if not candidate or candidate[0].isdigit():
        return "MainWindow"
    return candidate if candidate.endswith("Window") else f"{candidate}Window"


DEFAULT_CODE_TEMPLATE = '''"""Main application window created with VisualPy Studio."""

from visualpy import Window, on_event


class {class_name}(Window):
    form = "{form_file}"

    def on_load(self) -> None:
        """Called automatically when the window opens."""
        pass


if __name__ == "__main__":
    {class_name}.run()
'''


# Controls that need a real height of their own inside a relative container
_TALL_TYPES = ("Table", "ListBox", "TextArea", "Card", "Column", "Panel", "Tabs")


class _SchemaSnapshotCommand(QUndoCommand):
    """Atomic undoable mutation over FormSchema."""

    def __init__(
        self,
        doc: FormDocument,
        description: str,
        before: FormSchema,
        after: FormSchema,
        select_id_after: str | None = None,
    ) -> None:
        super().__init__(description)
        self._doc = doc
        self._before = before.clone()
        self._after = after.clone()
        self._select_before = doc.selected_id
        self._select_after = select_id_after or doc.selected_id

    def undo(self) -> None:
        self._doc._apply_snapshot(self._before, self._select_before)

    def redo(self) -> None:
        self._doc._apply_snapshot(self._after, self._select_after)


class FormDocument(QObject):
    """Central observable document coordinating Project, FormSchema, Selection, and Undo/Redo."""

    schema_changed = Signal()
    events_changed = Signal(str)
    selection_changed = Signal(str)
    project_changed = Signal()
    dirty_changed = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        self.undo_stack = QUndoStack(self)
        self.project: VisualPyProject | None = None
        self.schema = FormSchema()
        self.selected_id: str = "root"
        self._dirty = False
        self.undo_stack.cleanChanged.connect(self._on_clean_changed)

    @property
    def is_dirty(self) -> bool:
        return self._dirty

    def _set_dirty(self, value: bool) -> None:
        if self._dirty != value:
            self._dirty = value
            self.dirty_changed.emit(self._dirty)

    def _on_clean_changed(self, is_clean: bool) -> None:
        self._set_dirty(not is_clean)

    def _apply_snapshot(self, snapshot: FormSchema, select_id: str | None) -> None:
        self.schema = snapshot.clone()
        target_sel = select_id if (select_id and self.schema.find_node(select_id)) else "root"
        self.selected_id = target_sel
        self._sync_stub_if_saved()
        self.schema_changed.emit()
        self.selection_changed.emit(self.selected_id)

    def _commit(
        self,
        description: str,
        mutated: FormSchema,
        select_id: str | None = None,
    ) -> None:
        cmd = _SchemaSnapshotCommand(
            self,
            description=description,
            before=self.schema,
            after=mutated,
            select_id_after=select_id,
        )
        self.undo_stack.push(cmd)

    def select(self, node_id: str) -> None:
        target = node_id if self.schema.find_node(node_id) else "root"
        if target != self.selected_id:
            self.selected_id = target
            self.selection_changed.emit(self.selected_id)

    @property
    def selected_node(self) -> WidgetNode:
        return self.schema.find_node(self.selected_id) or self.schema.root

    @property
    def project_dir(self) -> Path | None:
        """Folder from which the form resolves relative paths; None until the first save."""
        return self.project.project_dir if self.project else None

    def import_asset(self, file_path: Path) -> str:
        """Return the form path of a file, copying it into `assets/` unless it is already there.

        Only that folder is bundled in the compiled app. Existing files are never overwritten.
        """
        if self.project is None:
            raise ValueError("The project has no folder yet")
        source = file_path.resolve()
        assets = self.project.assets_path.resolve()
        if not assets.is_relative_to(self.project.project_dir.resolve()):
            raise ValueError(f"The assets folder is outside the project: {assets}")
        target = source
        if not source.is_relative_to(assets):
            assets.mkdir(parents=True, exist_ok=True)
            target = assets / source.name
            counter = 2
            while target.exists() and not filecmp.cmp(source, target, shallow=False):
                target = assets / f"{source.stem}_{counter}{source.suffix}"
                counter += 1
            if not target.exists():
                shutil.copyfile(source, target)
        return target.relative_to(self.project.project_dir.resolve()).as_posix()

    # --- Project Lifecycle ---

    def new_scratch_form(self) -> None:
        """Initialize an in-memory starter form with Smart Relative + Anchor root layout."""
        self.project = None
        schema = FormSchema(name="MainWindow", title="My VisualPy App", width=640, height=480)
        schema.root.layout.container_mode = "relative"
        schema.root.layout.padding = 0
        self.schema = schema
        self.selected_id = "root"
        self.undo_stack.clear()
        self._set_dirty(False)
        self.project_changed.emit()
        self.schema_changed.emit()
        self.selection_changed.emit(self.selected_id)

    def create_new_project(self, parent_dir: Path, raw_name: str) -> str:
        """Scaffold a complete VisualPy project folder and return initial Python code."""
        folder_name = _slugify_project_name(raw_name)
        proj_dir = (parent_dir / folder_name).resolve()
        class_name = _pascal_case(raw_name)
        form_file = "main_window.vpy.json"

        proj = VisualPyProject(
            name=raw_name.strip() or "MyVisualPyApp",
            entry_script="main.py",
            main_form=form_file,
            window_class=class_name,
            project_dir=proj_dir,
        )
        if proj.manifest_path.exists() or proj.entry_script_path.exists():
            raise FileExistsError(str(proj_dir))
        proj.save()

        schema = FormSchema(name=class_name, title=proj.name, width=640, height=480)
        schema.root.layout.container_mode = "relative"
        schema.root.layout.padding = 0
        hig = schema.hig_profile()

        title_lbl = schema.create_node("Label", custom_id="lbl_welcome")
        title_lbl.props["text"] = f"Welcome to {proj.name}!"
        title_lbl.props["variant"] = "title"
        title_lbl.layout.anchor_left = True
        title_lbl.layout.anchor_right = True
        title_lbl.layout.anchor_top = True
        title_lbl.layout.margin_left = hig.window_margin
        title_lbl.layout.margin_right = hig.window_margin
        title_lbl.layout.margin_top = hig.window_margin

        btn = schema.create_node("Button", custom_id="btn_hello")
        btn.props["text"] = "Click Me"
        btn.props["variant"] = "primary"
        btn.layout.anchor_left = True
        btn.layout.anchor_top = True
        btn.layout.margin_left = hig.window_margin
        btn.layout.margin_top = hig.window_margin + 36 + hig.control_spacing

        schema.root.children.extend([title_lbl, btn])
        schema.save(proj.main_form_path)

        code = DEFAULT_CODE_TEMPLATE.format(class_name=class_name, form_file=form_file)
        atomic_write_text(proj.entry_script_path, code)
        write_stub_for_script(proj.entry_script_path, schema, class_name=class_name)

        self.project = proj
        self.schema = schema
        self.selected_id = "btn_hello"
        self.undo_stack.clear()
        self._set_dirty(False)
        self.project_changed.emit()
        self.schema_changed.emit()
        self.selection_changed.emit(self.selected_id)
        return code

    def load_project(self, path_or_dir: Path) -> str:
        """Load an existing VisualPy project folder and return its Python entry code."""
        proj = VisualPyProject.load(path_or_dir)
        schema = FormSchema.load(proj.main_form_path)
        code = (
            proj.entry_script_path.read_text(encoding="utf-8")
            if proj.entry_script_path.exists()
            else DEFAULT_CODE_TEMPLATE.format(
                class_name=proj.window_class, form_file=proj.main_form
            )
        )
        write_stub_for_script(proj.entry_script_path, schema, class_name=proj.window_class)
        self.project = proj
        self.schema = schema
        self.selected_id = "root"
        self.undo_stack.clear()
        self._set_dirty(False)
        self.project_changed.emit()
        self.schema_changed.emit()
        self.selection_changed.emit(self.selected_id)
        return code

    def save_project(self, code_text: str) -> Path | None:
        if self.project is None:
            return None
        self.project.window_class = self.schema.name
        self.project.save()
        self.schema.save(self.project.main_form_path)
        atomic_write_text(self.project.entry_script_path, code_text)
        write_stub_for_script(
            self.project.entry_script_path,
            self.schema,
            class_name=self.schema.name,
        )
        self.undo_stack.setClean()
        self._set_dirty(False)
        return self.project.project_dir

    def _sync_stub_if_saved(self) -> None:
        if self.project and self.project.entry_script_path.exists():
            write_stub_for_script(
                self.project.entry_script_path,
                self.schema,
                class_name=self.schema.name,
            )

    # --- Smart Visual Container Mutations ---

    def _place_node_at_zone(
        self,
        draft: FormSchema,
        new_node: WidgetNode,
        target_id: str | None,
        zone: str,
    ) -> None:
        """Core Smart Container placement algorithm supporting side-by-side Auto-Row."""
        target = draft.find_node(target_id) if target_id else draft.root
        if target is None:
            target = draft.root

        # Tabs only accept Tab pages directly; redirect ordinary controls into the first Tab
        if target.type == "Tabs" and zone == "into" and new_node.type != "Tab":
            if not target.children:
                target.children.append(draft.create_node("Tab"))
            target = target.children[0]

        if zone == "into" and target.is_container:
            target.children.append(new_node)
            return

        parent_info = draft.find_parent(target.id)
        if parent_info is None:
            # Target is root
            draft.root.children.append(new_node)
            return

        parent, idx = parent_info

        # Only pages can sit next to a page: anything else would be dropped by the runtime
        if parent.type == "Tabs" and new_node.type != "Tab":
            target.children.append(new_node)
            return

        if zone == "before":
            parent.children.insert(idx, new_node)
        elif zone == "after":
            parent.children.insert(idx + 1, new_node)
        elif zone in ("left", "right"):
            # If already inside a horizontal Row, insert directly beside target!
            if parent.type == "Row":
                insert_at = idx if zone == "left" else idx + 1
                parent.children.insert(insert_at, new_node)
            else:
                # Auto-wrap target + new_node inside a smart horizontal Row!
                auto_row = draft.create_node("Row")
                auto_row.children = [new_node, target] if zone == "left" else [target, new_node]
                parent.children[idx] = auto_row
        else:
            # Fallback: if target is not a container, place right after target
            parent.children.insert(idx + 1, new_node)

    def _auto_place_in_relative_container(
        self, draft: FormSchema, container: WidgetNode, new_node: WidgetNode
    ) -> None:
        """Place a double-clicked control cleanly without overlapping existing relative children."""
        hig = draft.hig_profile()
        margin = hig.window_margin if container.id == "root" else hig.container_margin
        gap = hig.control_spacing

        next_top = margin
        for child in container.children:
            if child.layout.anchor_top and not child.layout.anchor_bottom:
                est_h = (
                    child.layout.fixed_height
                    if child.layout.height_mode == "fixed"
                    else (140 if child.type in _TALL_TYPES else 36)
                )
                next_top = max(next_top, child.layout.margin_top + est_h + gap)

        max_h = max(120, draft.height - margin - 40)
        if next_top > max_h:
            next_top = margin + ((len(container.children) * 24) % max(48, max_h - margin))

        lp = new_node.layout
        lp.anchor_left = True
        lp.anchor_top = True
        lp.anchor_bottom = False
        lp.anchor_h_center = False
        lp.anchor_v_center = False
        lp.margin_left = margin
        lp.margin_right = margin
        lp.margin_top = next_top
        lp.margin_bottom = margin
        lp.anchor_right = lp.width_mode == "fill"

        if new_node.type == "Row" or new_node.type in _TALL_TYPES:
            if lp.height_mode == "auto":
                lp.height_mode = "fixed"
                lp.fixed_height = 56 if new_node.type == "Row" else 140
            elif lp.height_mode == "fill":
                lp.height_mode = "fixed"
                lp.fixed_height = 160

    def add_control(
        self,
        control_type: str,
        target_id: str | None = None,
        zone: str = "into",
    ) -> str:
        """Create and insert a new control using smart container placement."""
        draft = self.schema.clone()
        new_node = draft.create_node(control_type)
        effective_target = target_id or self.selected_id
        target_node = draft.find_node(effective_target) or draft.root

        if target_node.is_relative_container and zone == "into":
            self._auto_place_in_relative_container(draft, target_node, new_node)
            target_node.children.append(new_node)
            self._commit(f"Add {control_type}", draft, select_id=new_node.id)
            return new_node.id

        # If a non-container child inside a relative container is selected and user double-clicks
        # in the toolbox (zone="into"), add as a sibling inside that same relative container
        if zone == "into" and not target_node.is_container:
            parent_info = draft.find_parent(target_node.id)
            if parent_info is not None and parent_info[0].is_relative_container:
                parent_rel = parent_info[0]
                self._auto_place_in_relative_container(draft, parent_rel, new_node)
                parent_rel.children.append(new_node)
                self._commit(f"Add {control_type}", draft, select_id=new_node.id)
                return new_node.id

        effective_zone = zone
        if effective_zone == "into" and not target_node.is_container:
            effective_zone = "after"

        self._place_node_at_zone(draft, new_node, target_node.id, effective_zone)
        self._commit(f"Add {control_type}", draft, select_id=new_node.id)
        return new_node.id

    def add_control_relative(
        self,
        control_type: str,
        container_id: str,
        guide: RelativeGuideResult,
    ) -> str:
        """Drop a new control at an exact snapped relative position inside a relative container."""
        draft = self.schema.clone()
        container = draft.find_node(container_id)
        if container is None or not container.is_relative_container:
            container = draft.root
        new_node = draft.create_node(control_type)
        # Set initial dimensions from snapped drop preview for containers/resizable controls
        if new_node.layout.width_mode == "fixed":
            new_node.layout.fixed_width = max(24, guide.snapped_rect.width())
        if new_node.layout.height_mode == "fixed":
            new_node.layout.fixed_height = max(24, guide.snapped_rect.height())
        if (
            (new_node.type == "Row" or new_node.type in _TALL_TYPES)
            and new_node.layout.height_mode != "fixed"
        ):
            new_node.layout.height_mode = "fixed"
            new_node.layout.fixed_height = max(36, guide.snapped_rect.height())
        apply_guide_result_to_layout(
            new_node.layout, guide, preserve_stretch=False, is_new_drop=True, resized=False
        )
        container.children.append(new_node)
        self._commit(f"Add {control_type}", draft, select_id=new_node.id)
        return new_node.id

    def move_control_relative(
        self,
        dragged_id: str,
        container_id: str,
        guide: RelativeGuideResult,
        *,
        resized: bool = False,
    ) -> bool:
        """Move or resize a control inside (or into) a relative container with smart anchoring."""
        if dragged_id == "root" or dragged_id == container_id:
            return False
        draft = self.schema.clone()
        dragged = draft.find_node(dragged_id)
        container = draft.find_node(container_id)
        if dragged is None or container is None or not container.is_relative_container:
            return False
        if any(desc.id == container_id for desc in draft.iter_nodes(dragged)):
            return False

        old_parent_info = draft.find_parent(dragged_id)
        if old_parent_info is None:
            return False
        old_parent, old_idx = old_parent_info
        same_parent = old_parent.id == container.id

        if not same_parent:
            old_parent.children.pop(old_idx)
            container.children.append(dragged)

        apply_guide_result_to_layout(
            dragged.layout,
            guide,
            preserve_stretch=same_parent and not resized,
            is_new_drop=False,
            resized=resized,
        )
        self._cleanup_singleton_rows(draft.root)
        action_label = f"Resize {dragged_id}" if resized else f"Move {dragged_id}"
        self._commit(action_label, draft, select_id=dragged_id)
        return True

    def update_control_layout_batch(
        self,
        node_id: str,
        updates: dict[str, Any],
        description: str | None = None,
    ) -> None:
        """Atomically update multiple LayoutProps fields in a single undo step."""
        draft = self.schema.clone()
        node = draft.find_node(node_id)
        if node is None:
            return
        changed = False
        for key, value in updates.items():
            if hasattr(node.layout, key) and getattr(node.layout, key) != value:
                setattr(node.layout, key, value)
                changed = True
        if changed:
            self._commit(description or f"Layout {node_id}", draft, select_id=node_id)

    def move_control(self, dragged_id: str, target_id: str, zone: str) -> bool:
        """Move an existing control to a new smart drop zone on the canvas."""
        if dragged_id == "root" or dragged_id == target_id:
            return False
        draft = self.schema.clone()
        dragged = draft.find_node(dragged_id)
        target = draft.find_node(target_id)
        if dragged is None or target is None:
            return False
        # Prevent dropping a container inside its own descendant
        if any(desc.id == target_id for desc in draft.iter_nodes(dragged)):
            return False

        old_parent_info = draft.find_parent(dragged_id)
        if old_parent_info is None:
            return False
        old_parent, old_idx = old_parent_info
        old_parent.children.pop(old_idx)

        self._place_node_at_zone(draft, dragged, target_id, zone)
        self._cleanup_singleton_rows(draft.root)
        self._commit(f"Move {dragged_id}", draft, select_id=dragged_id)
        return True

    def _cleanup_singleton_rows(self, container: WidgetNode) -> None:
        """Remove empty auto-rows left behind in flow containers (preserve explicit relative rows)."""
        cleaned: list[WidgetNode] = []
        for child in container.children:
            self._cleanup_singleton_rows(child)
            if (
                not container.is_relative_container
                and child.type == "Row"
                and len(child.children) == 0
            ):
                continue
            cleaned.append(child)
        container.children = cleaned

    def add_tab_page(self, tabs_id: str) -> str | None:
        draft = self.schema.clone()
        tabs_node = draft.find_node(tabs_id)
        if tabs_node is None or tabs_node.type != "Tabs":
            return None
        tab_num = len(tabs_node.children) + 1
        tab_node = draft.create_node("Tab")
        tab_node.props["title"] = f"Tab {tab_num}"
        tabs_node.children.append(tab_node)
        self._commit("Add Tab", draft, select_id=tab_node.id)
        return tab_node.id

    def delete_control(self, node_id: str | None = None) -> bool:
        target_id = node_id or self.selected_id
        if target_id == "root":
            return False
        draft = self.schema.clone()
        parent_info = draft.find_parent(target_id)
        if parent_info is None:
            return False
        parent, idx = parent_info
        parent.children.pop(idx)
        self._cleanup_singleton_rows(draft.root)
        next_sel = parent.id if draft.find_node(parent.id) else "root"
        self._commit(f"Delete {target_id}", draft, select_id=next_sel)
        return True

    def rename_control(self, old_id: str, new_id: str) -> bool:
        candidate = new_id.strip()
        if old_id == "root" or candidate == old_id:
            return False
        if not is_valid_identifier(candidate) or candidate in self.schema.all_ids():
            return False
        if is_reserved_control_id(candidate):
            return False
        draft = self.schema.clone()
        node = draft.find_node(old_id)
        if node is None:
            return False
        node.id = candidate
        self._commit(f"Rename {old_id} -> {candidate}", draft, select_id=candidate)
        return True

    def update_control_prop(self, node_id: str, key: str, value: Any) -> None:
        draft = self.schema.clone()
        node = draft.find_node(node_id)
        if node is None or node.props.get(key) == value:
            return
        node.props[key] = value
        self._commit(f"Change {node_id}.{key}", draft, select_id=node_id)

    def update_control_layout(self, node_id: str, key: str, value: Any) -> None:
        draft = self.schema.clone()
        node = draft.find_node(node_id)
        if node is None or getattr(node.layout, key) == value:
            return
        setattr(node.layout, key, value)
        self._commit(f"Layout {node_id}.{key}", draft, select_id=node_id)

    def bind_event(self, node_id: str, event_name: str, handler_name: str) -> None:
        """Bind (or unbind, with an empty name) a handler as a regular undoable change."""
        clean = handler_name.strip()
        draft = self.schema.clone()
        node = draft.find_node(node_id)
        if node is None or node.events.get(event_name, "") == clean:
            return
        if clean:
            node.events[event_name] = clean
        else:
            node.events.pop(event_name)
        self._commit(f"Event {node_id}.{event_name}", draft, select_id=node_id)
        self.events_changed.emit(node_id)

    def update_window_meta(
        self,
        *,
        name: str | None = None,
        title: str | None = None,
        width: int | None = None,
        height: int | None = None,
        theme: str | None = None,
        target_os: str | None = None,
        icon: str | None = None,
        min_width: int | None = None,
        min_height: int | None = None,
        resizable: bool | None = None,
        start_position: str | None = None,
        start_x: int | None = None,
        start_y: int | None = None,
    ) -> None:
        draft = self.schema.clone()
        changed = False
        if name is not None and is_valid_identifier(name) and draft.name != name:
            draft.name = name
            changed = True
        if title is not None and draft.title != title:
            draft.title = title
            changed = True
        if width is not None and draft.width != width:
            draft.width = max(240, int(width))
            changed = True
        if height is not None and draft.height != height:
            draft.height = max(180, int(height))
            changed = True
        if theme is not None and draft.theme != theme:
            draft.theme = theme
            changed = True
        if target_os is not None and draft.target_os != target_os:
            draft.target_os = target_os
            changed = True
        extra = {
            "icon": icon,
            "min_width": min_width,
            "min_height": min_height,
            "resizable": resizable,
            "start_position": start_position if start_position in WINDOW_START_POSITIONS else None,
            "start_x": start_x,
            "start_y": start_y,
        }
        for key, value in extra.items():
            if value is not None and getattr(draft, key) != value:
                setattr(draft, key, value)
                changed = True
        # A minimum above the design size would open a window larger than the one drawn
        draft.min_width = max(0, min(draft.min_width, draft.width))
        draft.min_height = max(0, min(draft.min_height, draft.height))
        if changed:
            self._commit("Update Window Settings", draft, select_id=self.selected_id)
