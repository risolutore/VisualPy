"""AST-based non-destructive Python event handler locator and generator."""

from __future__ import annotations

import ast
import re


def _extract_on_event_targets(func_node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    targets: list[str] = []
    for dec in func_node.decorator_list:
        if (
            isinstance(dec, ast.Call)
            and isinstance(dec.func, ast.Name)
            and dec.func.id == "on_event"
            and dec.args
            and isinstance(dec.args[0], ast.Constant)
            and isinstance(dec.args[0].value, str)
        ):
            targets.append(dec.args[0].value.strip())
    return targets


def ensure_event_handler(
    source_code: str,
    class_name: str,
    control_id: str,
    event_name: str,
    preferred_handler_name: str | None = None,
) -> tuple[str, int, str]:
    """Find or insert `@on_event('<control_id>.<event_name>')` in `class_name`.

    Returns:
        (updated_source_code, target_1_based_line_number, handler_method_name)
    """
    target_key = f"{control_id}.{event_name}"
    method_name = (
        preferred_handler_name.strip()
        if preferred_handler_name and preferred_handler_name.strip()
        else f"on_{control_id}_{event_name}"
    )

    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        # Safe fallback if user code currently has an incomplete line
        return _fallback_append_handler(source_code, target_key, method_name)

    target_cls: ast.ClassDef | None = None
    fallback_cls: ast.ClassDef | None = None
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            if fallback_cls is None:
                fallback_cls = node
            if node.name == class_name:
                target_cls = node
                break

    cls_node = target_cls or fallback_cls
    if cls_node is None:
        return _fallback_append_handler(source_code, target_key, method_name)

    # 1. Check if an event handler already exists on the class
    for item in cls_node.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            decorated_targets = _extract_on_event_targets(item)
            if target_key in decorated_targets or item.name == method_name:
                body_line = item.body[0].lineno if item.body else item.lineno
                return (source_code, body_line, item.name)

    # 2. Insert clean handler right at the end of the class body
    lines = source_code.splitlines()
    last_stmt = cls_node.body[-1]
    insert_idx = getattr(last_stmt, "end_lineno", last_stmt.lineno)

    # Ensure `on_event` is imported if `from visualpy import ...` exists
    for stmt in tree.body:
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "visualpy":
            imported_names = {alias.name for alias in stmt.names}
            if "on_event" not in imported_names and stmt.lineno <= len(lines):
                line_idx = stmt.lineno - 1
                lines[line_idx] = lines[line_idx].rstrip() + ", on_event"
            break

    snippet_lines = [
        "",
        f'    @on_event("{target_key}")',
        f"    def {method_name}(self) -> None:",
        "        pass",
    ]
    lines[insert_idx:insert_idx] = snippet_lines
    pass_line_1based = insert_idx + 4
    updated = "\n".join(lines) + ("\n" if source_code.endswith("\n") else "")
    return (updated, pass_line_1based, method_name)


def _fallback_append_handler(
    source_code: str, target_key: str, method_name: str
) -> tuple[str, int, str]:
    pattern = re.compile(rf"^\s*def\s+{re.escape(method_name)}\s*\(", re.MULTILINE)
    match = pattern.search(source_code)
    if match:
        line_no = source_code[: match.start()].count("\n") + 2
        return (source_code, line_no, method_name)

    lines = source_code.splitlines()
    lines.extend(
        [
            "",
            f'    @on_event("{target_key}")',
            f"    def {method_name}(self) -> None:",
            "        pass",
        ]
    )
    return ("\n".join(lines) + "\n", len(lines), method_name)
