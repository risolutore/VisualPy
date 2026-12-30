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
    get_hig_profile,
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


def test_schema_relative_anchors_and_target_os_roundtrip(tmp_path: Path) -> None:
    schema = FormSchema(name="RelWindow", title="Relative Demo", width=640, height=480, target_os="macos")
    schema.root.layout.container_mode = "relative"
    schema.root.layout.padding = 0

    pnl = schema.create_node("Panel", custom_id="pnl_box")
    btn = schema.create_node("Button", custom_id="btn_ok")
    btn.layout.anchor_left = False
    btn.layout.anchor_right = True
    btn.layout.anchor_top = False
    btn.layout.anchor_bottom = True
    btn.layout.margin_right = 20
    btn.layout.margin_bottom = 20
    pnl.children.append(btn)
    schema.root.children.append(pnl)

    saved = tmp_path / "rel.vpy.json"
    schema.save(saved)
    reloaded = FormSchema.load(saved)

    assert reloaded.target_os == "macos"
    assert reloaded.hig_profile().window_margin == 20
    assert reloaded.root.is_relative_container is True
    r_pnl = reloaded.find_node("pnl_box")
    assert r_pnl is not None and r_pnl.is_relative_container is True
    r_btn = reloaded.find_node("btn_ok")
    assert r_btn is not None
    assert r_btn.layout.anchor_right is True
    assert r_btn.layout.anchor_bottom is True
    assert r_btn.layout.margin_right == 20
    assert r_btn.layout.margin_bottom == 20


def test_relative_anchor_layout_responsive_resize(qtbot) -> None:
    schema = FormSchema(name="AnchorWin", title="Anchor Test", width=600, height=400, target_os="windows")
    schema.root.layout.container_mode = "relative"
    schema.root.layout.padding = 0

    btn_br = schema.create_node("Button", custom_id="btn_br")
    btn_br.layout.width_mode = "fixed"
    btn_br.layout.height_mode = "fixed"
    btn_br.layout.fixed_width = 100
    btn_br.layout.fixed_height = 36
    btn_br.layout.anchor_left = False
    btn_br.layout.anchor_right = True
    btn_br.layout.anchor_top = False
    btn_br.layout.anchor_bottom = True
    btn_br.layout.margin_right = 16
    btn_br.layout.margin_bottom = 16

    row_bottom = schema.create_node("Row", custom_id="row_bottom")
    row_bottom.layout.height_mode = "fixed"
    row_bottom.layout.fixed_height = 48
    row_bottom.layout.anchor_left = True
    row_bottom.layout.anchor_right = True
    row_bottom.layout.anchor_top = False
    row_bottom.layout.anchor_bottom = True
    row_bottom.layout.margin_left = 16
    row_bottom.layout.margin_right = 16
    row_bottom.layout.margin_bottom = 64
    row_bottom.layout.content_align = "end"
    row_bottom.layout.spacing = 8
    row_bottom.children.append(schema.create_node("Button", custom_id="btn_a"))
    row_bottom.children.append(schema.create_node("Button", custom_id="btn_b"))

    schema.root.children.extend([row_bottom, btn_br])

    win = Window(form_schema=schema)
    qtbot.addWidget(win.qt_window)
    win.qt_window.resize(600, 400)
    win.show()
    qtbot.wait(30)

    root_rect = win.root.qt_widget.rect()
    br_geo = win.btn_br.qt_widget.geometry()
    assert root_rect.right() - br_geo.right() == 16
    assert root_rect.bottom() - br_geo.bottom() == 16

    # Resize window larger: bottom-right button stays 16px from edges, bottom row stretches!
    win.qt_window.resize(840, 560)
    qtbot.wait(30)

    root_rect2 = win.root.qt_widget.rect()
    br_geo2 = win.btn_br.qt_widget.geometry()
    row_geo2 = win.row_bottom.qt_widget.geometry()
    assert root_rect2.right() - br_geo2.right() == 16
    assert root_rect2.bottom() - br_geo2.bottom() == 16
    assert row_geo2.left() == 16
    assert root_rect2.right() - row_geo2.right() == 16
    assert root_rect2.bottom() - row_geo2.bottom() == 64

    # Buttons inside Row (content_align='end') must be tightly grouped by spacing=8 (not spread across 800px!)
    ga = win.btn_a.qt_widget.geometry()
    gb = win.btn_b.qt_widget.geometry()
    assert abs((gb.left() - (ga.right() + 1)) - 8) <= 2
    assert get_hig_profile("windows").window_margin == 16
