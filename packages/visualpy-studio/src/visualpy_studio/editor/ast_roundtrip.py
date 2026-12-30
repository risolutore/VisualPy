"""AST-based non-destructive Python event handler locator and generator."""

from __future__ import annotations

import ast


class HandlerInsertionError(ValueError):
    """The handler cannot be added safely; the source code was left untouched."""

    def __init__(self, message: str, line: int = 1) -> None:
        super().__init__(message)
        self.line = line


def _extract_on_event_targets(func_node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    targets: list[str] = []
    for dec in func_node.decorator_list:
        if not isinstance(dec, ast.Call) or not dec.args:
            continue
        name = dec.func.attr if isinstance(dec.func, ast.Attribute) else getattr(dec.func, "id", "")
        arg = dec.args[0]
        if name == "on_event" and isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            targets.append(arg.value.strip())
    return targets


def _parse(source_code: str) -> ast.Module:
    try:
        return ast.parse(source_code)
    except SyntaxError as exc:
        raise HandlerInsertionError(exc.msg, exc.lineno or 1) from exc


def _add_on_event_import(lines: list[str], tree: ast.Module) -> int:
    """Make sure `on_event` is imported, editing `lines` in place. Returns the lines inserted."""
    visualpy_imports = [
        s for s in tree.body if isinstance(s, ast.ImportFrom) and s.module == "visualpy"
    ]
    for stmt in visualpy_imports:
        if any(a.name == "*" or (a.name == "on_event" and not a.asname) for a in stmt.names):
            return 0

    if visualpy_imports:
        stmt = visualpy_imports[0]
        text = lines[stmt.lineno - 1]
        # Extend the statement only when it is a plain one-liner; anything else (parentheses,
        # comments, continuations) gets a separate import line, which is always valid.
        if stmt.lineno == stmt.end_lineno and not any(c in text for c in "(#;\\"):
            lines[stmt.lineno - 1] = text.rstrip() + ", on_event"
            return 0
        insert_at = stmt.end_lineno or stmt.lineno
    else:
        insert_at = 0
        for idx, node in enumerate(tree.body):
            is_docstring = (
                idx == 0 and isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
            )
            if is_docstring or isinstance(node, (ast.Import, ast.ImportFrom)):
                insert_at = node.end_lineno or node.lineno
    lines.insert(insert_at, "from visualpy import on_event")
    return 1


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

    Raises:
        HandlerInsertionError: the code has a syntax error or no suitable class.
    """
    target_key = f"{control_id}.{event_name}"
    preferred = (preferred_handler_name or "").strip()
    method_name = preferred or f"on_{control_id}_{event_name}"
    if not method_name.isidentifier():
        raise HandlerInsertionError(f"'{method_name}' is not a valid method name")

    tree = _parse(source_code)
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    cls_node = next((c for c in classes if c.name == class_name), classes[0] if classes else None)
    if cls_node is None:
        raise HandlerInsertionError(f"class {class_name} not found")

    # 1. Check if an event handler already exists on the class
    for item in cls_node.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
            target_key in _extract_on_event_targets(item) or item.name == method_name
        ):
            return (source_code, item.body[0].lineno, item.name)

    # 2. Insert a clean handler right at the end of the class body, using its own indentation
    lines = source_code.split("\n")
    first_stmt, last_stmt = cls_node.body[0], cls_node.body[-1]
    if first_stmt.lineno == cls_node.lineno:
        raise HandlerInsertionError(f"class {cls_node.name} is on a single line", cls_node.lineno)
    first_line = lines[first_stmt.lineno - 1]
    indent = first_line[: len(first_line) - len(first_line.lstrip())]
    insert_idx = last_stmt.end_lineno or last_stmt.lineno
    lines[insert_idx:insert_idx] = [
        "",
        f'{indent}@on_event("{target_key}")',
        f"{indent}def {method_name}(self) -> None:",
        f"{indent * 2}pass",
    ]
    pass_line = insert_idx + 4 + _add_on_event_import(lines, tree)

    updated = "\n".join(lines)
    _parse(updated)  # Never hand back code that does not compile
    return (updated, pass_line, method_name)
