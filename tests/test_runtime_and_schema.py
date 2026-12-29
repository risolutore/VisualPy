"""Automated tests for the `visualpy` runtime, schema, stubs, and example project."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from visualpy import (
    Button,
    FormSchema,
    Label,
    TextBox,
    VisualPyProject,
    Window,
    generate_stub_source,
    on_event,
)


def test_schema_roundtrip_and_unique_ids(tmp_path: Path) -> None:
    schema = FormSchema(name="DemoWindow", title="Demo")
    b1 = schema.create_node("Button")
    schema.root.children.append(b1)
    b2 = schema.create_node("Button")
    schema.root.children.append(b2)
    assert b1.id == "btn_1"
    assert b2.id == "btn_2"

    saved = tmp_path / "demo.vpy.json"
    schema.save(saved)

    reloaded = FormSchema.load(saved)
    assert reloaded.name == "DemoWindow"
    assert reloaded.find_node("btn_1") is not None
    assert reloaded.find_node("btn_2") is not None

    stub = generate_stub_source(reloaded)
    assert "class DemoWindow(Window):" in stub
    assert "btn_1: Button" in stub


def test_project_manifest_roundtrip(tmp_path: Path) -> None:
    proj = VisualPyProject(
        name="Invoice Tool",
        version="1.2.0",
        author="Vincenzo",
        extra_packages=["requests"],
        project_dir=tmp_path / "invoice_app",
    )
    proj.save()
    loaded = VisualPyProject.load(proj.project_dir)
    assert loaded.name == "Invoice Tool"
    assert loaded.version == "1.2.0"
    assert loaded.extra_packages == ["requests"]
    assert loaded.asset("logo.png") == (proj.project_dir / "assets" / "logo.png").resolve()


def test_pure_python_window_and_events(qtbot) -> None:
    class CounterWindow(Window):
        def on_load(self) -> None:
            self.count = 0
            self.add(Label("0", control_id="lbl_count"))
            self.add(TextBox("Alice", control_id="txt_user"))
            self.add(Button("Increment", variant="primary", control_id="btn_inc"))

        @on_event("btn_inc.click")
        def increment(self) -> None:
            self.count += 1
            self.lbl_count.text = f"{self.txt_user.text}: {self.count}"

    # Re-bind after dynamic add in on_load or test schema-based window:
    schema = FormSchema(name="GreetWindow", title="Greeter")
    txt = schema.create_node("TextBox", custom_id="txt_name")
    txt.props["text"] = "Vincenzo"
    lbl = schema.create_node("Label", custom_id="lbl_out")
    btn = schema.create_node("Button", custom_id="btn_greet")
    schema.root.children.extend([txt, lbl, btn])

    class GreetWindow(Window):
        @on_event("btn_greet.click")
        def greet(self) -> None:
            self.lbl_out.text = f"Hello, {self.txt_name.text}!"

    win = GreetWindow(form_schema=schema)
    qtbot.addWidget(win.qt_window)

    win.btn_greet.click()
    assert win.lbl_out.text == "Hello, Vincenzo!"


def test_example_discount_calculator_end_to_end(qtbot) -> None:
    example_script = (
        Path(__file__).resolve().parent.parent / "examples" / "smart_discount_calc" / "main.py"
    )
    spec = importlib.util.spec_from_file_location("discount_demo", example_script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    win = mod.DiscountCalcWindow()
    qtbot.addWidget(win.qt_window)

    # Initial price 120.0, 20% discount -> 96.0 * 1.22 VAT = 117.12
    assert "117.12" in win.lbl_result.text

    win.sld_discount.value = 50
    # 120.0 * 0.5 * 1.22 = 73.20
    assert "73.20" in win.lbl_result.text

    win.btn_add.click()
    assert len(win.tbl_history.rows) == 1
    assert win.tbl_history.rows[0][0] == "Mechanical Keyboard"

    win.btn_clear.click()
    assert len(win.tbl_history.rows) == 0
