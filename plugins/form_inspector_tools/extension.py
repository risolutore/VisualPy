"""Sample first-party VisualPy Studio plugin demonstrating StudioExtensionContext."""

from __future__ import annotations

from collections import Counter

from visualpy_studio.plugins.api import StudioExtensionContext


def activate(ctx: StudioExtensionContext) -> None:
    """Called by VisualPy Studio when the plugin is enabled."""

    def show_form_metrics() -> None:
        schema = ctx.document.schema
        nodes = [n for n in schema.iter_nodes() if n.id != "root"]
        counts = Counter(n.type for n in nodes)
        bound_events = sum(len(n.events) for n in nodes)
        breakdown = ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "none"
        ctx.log(
            f"Form '{schema.name}' ({schema.width}x{schema.height}) — "
            f"{len(nodes)} controls ({breakdown}), {bound_events} bound event(s)."
        )

    ctx.register_command(
        command_id="form_metrics.audit",
        title="📊 Audit Form Controls & Events",
        callback=show_form_metrics,
        shortcut="Ctrl+Shift+M",
    )
