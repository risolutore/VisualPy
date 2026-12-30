"""Window settings (icon, limits, position) and the TextArea, Image and DatePicker controls."""

from __future__ import annotations

import json
import warnings
from datetime import date
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPixmap
from PySide6.QtWidgets import QCheckBox, QComboBox, QLineEdit, QMessageBox, QSpinBox
from visualpy import (
    Column,
    DatePicker,
    FormSchema,
    Image,
    TextArea,
    VisualPyProject,
    Window,
    generate_stub_source,
)
from visualpy.schema import CONTROL_CATALOG
from visualpy_studio.canvas import SmartDesignCanvas
from visualpy_studio.i18n import i18n
from visualpy_studio.inspector import PropertyAndEventInspector
from visualpy_studio.inspector.property_inspector import _MultilineEdit
from visualpy_studio.models import FormDocument
from visualpy_studio.ui import apply_studio_ide_theme


def _picture(path: Path, width: int = 40, height: int = 20, color: str = "#FF0000") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    pixmap = QPixmap(width, height)
    pixmap.fill(QColor(color))
    assert pixmap.save(str(path))
    return path


def _window(qtbot, schema: FormSchema, base_dir: Path | None = None) -> Window:
    class TestWindow(Window):
        def _resolve_subclass_dir(self) -> Path:
            return base_dir or Path.cwd()

    win = TestWindow(form_schema=schema)
    qtbot.addWidget(win.qt_window)
    return win


# --- Window settings ---------------------------------------------------------------------------


def test_window_settings_round_trip_and_leave_old_forms_unchanged() -> None:
    assert not {"icon", "min_width", "resizable", "start_position"} & set(FormSchema().to_dict())
    settings = {
        "icon": "assets/app.png",
        "min_width": 300,
        "min_height": 200,
        "resizable": False,
        "start_position": "custom",
        "start_x": -50,
        "start_y": 40,
    }
    saved = json.loads(json.dumps(FormSchema(**settings).to_dict()))
    loaded = FormSchema.from_dict(saved)
    assert {key: getattr(loaded, key) for key in settings} == settings


def test_window_minimum_size_and_icon(qtbot, tmp_path: Path) -> None:
    _picture(tmp_path / "assets/app.png")
    win = _window(
        qtbot, FormSchema(min_width=320, min_height=210, icon="assets/app.png"), tmp_path
    )
    win.qt_window.resize(10, 10)
    assert (win.qt_window.width(), win.qt_window.height()) == (320, 210)
    assert not win.qt_window.windowIcon().isNull()
    with pytest.warns(UserWarning, match=r"missing\.png"):
        win.icon = "assets/missing.png"


def test_fixed_window_keeps_its_size_until_unlocked(qtbot) -> None:
    schema = FormSchema(width=400, height=300, min_width=200, resizable=False)
    win = _window(qtbot, schema)
    win.show()
    win.qt_window.resize(700, 700)
    assert (win.qt_window.width(), win.qt_window.height()) == (400, 300)
    win.resizable = True
    win.qt_window.resize(100, 500)
    assert (win.qt_window.width(), win.qt_window.height()) == (200, 500)


def test_window_start_position(qtbot) -> None:
    area = QGuiApplication.primaryScreen().availableGeometry()
    centered = _window(qtbot, FormSchema(width=300, height=200, start_position="center"))
    centered.show()
    offset = centered.qt_window.frameGeometry().center() - area.center()
    assert abs(offset.x()) <= 20 and abs(offset.y()) <= 40

    # A position saved on a screen that is no longer connected must stay reachable
    lost = _window(
        qtbot,
        FormSchema(width=300, height=200, start_position="custom", start_x=15000, start_y=9000),
    )
    lost.show()
    assert area.contains(lost.qt_window.pos())


def test_position_chosen_in_code_wins_over_the_form(qtbot) -> None:
    win = _window(qtbot, FormSchema(width=300, height=200, start_position="center"))
    win.qt_window.move(11, 12)
    win.show()
    assert (win.qt_window.x(), win.qt_window.y()) == (11, 12)


# --- Controls ----------------------------------------------------------------------------------


def test_new_controls_load_from_a_form_and_fire_events(qtbot, tmp_path: Path) -> None:
    _picture(tmp_path / "assets/logo.png")
    schema = FormSchema()
    for kind, name, props in (
        ("TextArea", "txa_notes", {"text": "a\nb", "word_wrap": False}),
        ("DatePicker", "dat_due", {"value": "2026-02-03", "min_date": "2026-01-01"}),
        ("Image", "img_logo", {"source": "assets/logo.png"}),
    ):
        node = schema.create_node(kind, custom_id=name)
        node.props.update(props)
        schema.root.children.append(node)
    fired: list[str] = []

    class NotesWindow(Window):
        def _resolve_subclass_dir(self) -> Path:
            return tmp_path

        def on_txa_notes_change(self) -> None:
            fired.append("text")

        def on_dat_due_change(self) -> None:
            fired.append("date")

        def on_img_logo_click(self) -> None:
            fired.append("click")

    win = NotesWindow(form_schema=FormSchema.from_dict(schema.to_dict()))
    qtbot.addWidget(win.qt_window)
    win.show()
    assert win.txa_notes.lines == ["a", "b"] and not win.txa_notes.word_wrap
    assert win.dat_due.value == date(2026, 2, 3)
    assert win.img_logo.is_loaded
    win.txa_notes.append("c")
    win.dat_due.value = date(2026, 5, 6)
    qtbot.mouseClick(win.img_logo.qt_widget, Qt.MouseButton.LeftButton)
    assert win.txa_notes.text == "a\nb\nc"
    assert fired == ["text", "date", "click"]
    win.dat_due.value = "2020-01-01"  # Before min_date
    assert win.dat_due.value == date(2026, 1, 1)

    stub = generate_stub_source(schema)
    for line in ("txa_notes: TextArea", "dat_due: DatePicker", "img_logo: Image"):
        assert line in stub


def test_date_picker_defaults_to_today_and_shows_the_full_year(qtbot) -> None:
    picker = DatePicker()
    qtbot.addWidget(picker.qt_widget)
    assert picker.value == date.today()
    assert "yyyy" in picker.format
    picker.format = "dd/MM/yyyy"
    picker.value = "2031-12-24"
    assert picker.qt_widget.text() == "24/12/2031"
    with pytest.raises(ValueError):
        picker.value = "24/12/2031"


def test_wrong_date_in_a_form_warns_but_opens(qtbot) -> None:
    schema = FormSchema()
    node = schema.create_node("DatePicker", custom_id="dat")
    node.props["value"] = "tomorrow"
    schema.root.children.append(node)
    with pytest.warns(UserWarning, match="tomorrow"):
        win = _window(qtbot, schema)
    assert win.dat.value == date.today()


def test_image_fit_modes(qtbot, tmp_path: Path) -> None:
    image = Image(_picture(tmp_path / "wide.png", 40, 20))
    qtbot.addWidget(image.qt_widget)
    image.qt_widget.resize(100, 100)
    sizes = {}
    for fit in ("contain", "cover", "stretch", "none"):
        image.fit = fit
        rect = image.qt_widget.target_rect()
        sizes[fit] = (rect.width(), rect.height())
    assert sizes == {
        "contain": (100, 50),
        "cover": (200, 100),
        "stretch": (100, 100),
        "none": (40, 20),
    }
    image.fit = "contain"
    shot = image.qt_widget.grab().toImage()
    center = shot.pixelColor(shot.width() // 2, shot.height() // 2)
    assert center.name() == "#ff0000"
    assert shot.pixelColor(shot.width() // 2, 2).name() != "#ff0000"


def test_images_added_in_code_use_the_project_folder(qtbot, tmp_path: Path) -> None:
    _picture(tmp_path / "assets/logo.png")
    win = _window(qtbot, FormSchema(), tmp_path)
    box = Column()
    image = Image("assets/logo.png", control_id="img")
    box.add(image)
    assert not image.is_loaded
    win.add(box)
    assert image.is_loaded
    with pytest.warns(UserWarning, match=r"gone\.png"):
        image.source = "assets/gone.png"


def test_text_area_starts_empty(qtbot) -> None:
    area = TextArea()
    qtbot.addWidget(area.qt_widget)
    assert area.text == "" and area.lines == []


# --- Studio ------------------------------------------------------------------------------------


def test_inspector_edits_window_settings(qtbot) -> None:
    doc = FormDocument()
    inspector = PropertyAndEventInspector(doc)
    qtbot.addWidget(inspector)
    inspector.findChild(QSpinBox, "win_min_width").setValue(320)
    assert doc.schema.min_width == 320
    doc.update_window_meta(width=300)
    assert doc.schema.min_width == 300  # Never larger than the window itself

    combo = inspector.findChild(QComboBox, "win_start_position")
    combo.setCurrentIndex(combo.findData("custom"))
    inspector.refresh()
    inspector.findChild(QSpinBox, "win_start_x").setValue(-120)
    assert (doc.schema.start_position, doc.schema.start_x) == ("custom", -120)

    inspector.findChild(QCheckBox, "win_resizable").setChecked(False)
    assert doc.schema.resizable is False
    doc.undo_stack.undo()
    assert doc.schema.resizable is True


@pytest.mark.parametrize("language", ["it", "en"])
def test_window_settings_fit_the_narrowest_panel(qtbot, qapp, language: str) -> None:
    before = qapp.palette(), qapp.styleSheet(), i18n.language
    apply_studio_ide_theme(qapp)
    i18n.language = language
    try:
        doc = FormDocument()
        doc.update_window_meta(start_position="custom")
        inspector = PropertyAndEventInspector(doc)
        qtbot.addWidget(inspector)
        inspector.resize(290, 700)
        inspector.show()
        area = inspector._props_scroll
        qtbot.waitUntil(lambda: area.widget().minimumSizeHint().width() > 20)
        assert area.widget().minimumSizeHint().width() <= area.viewport().width()
    finally:
        i18n.language = before[2]
        qapp.setPalette(before[0])
        qapp.setStyleSheet(before[1])


def test_import_asset_copies_without_overwriting(qtbot, tmp_path: Path) -> None:
    doc = FormDocument()
    doc.project = VisualPyProject(project_dir=tmp_path / "app")
    first = _picture(tmp_path / "a/logo.png", color="#FF0000")
    other = _picture(tmp_path / "b/logo.png", color="#00FF00")
    assert doc.import_asset(first) == "assets/logo.png"
    assert doc.import_asset(first) == "assets/logo.png"  # Same content: no second copy
    assert doc.import_asset(other) == "assets/logo_2.png"
    assert (tmp_path / "app/assets/logo.png").read_bytes() == first.read_bytes()
    assert doc.import_asset(tmp_path / "app/assets/logo_2.png") == "assets/logo_2.png"


def test_canvas_shows_project_images_and_explains_missing_ones(qtbot, tmp_path: Path) -> None:
    _picture(tmp_path / "assets/logo.png")
    doc = FormDocument()
    doc.project = VisualPyProject(project_dir=tmp_path)
    canvas = SmartDesignCanvas(doc)
    qtbot.addWidget(canvas)
    node_id = doc.add_control("Image")
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # The canvas is rebuilt often: it must not spam stderr
        canvas.rebuild_canvas()
        assert canvas._live_controls[node_id].placeholder
        doc.update_control_prop(node_id, "source", "assets/nope.png")
        canvas.rebuild_canvas()
        assert "assets/nope.png" in canvas._live_controls[node_id].placeholder
    doc.update_control_prop(node_id, "source", "assets/logo.png")
    canvas.rebuild_canvas()
    assert canvas._live_controls[node_id].is_loaded


def test_inspector_rejects_a_wrong_date(qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    shown: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _p, _t, text: shown.append(text))
    doc = FormDocument()
    inspector = PropertyAndEventInspector(doc)
    qtbot.addWidget(inspector)
    node_id = doc.add_control("DatePicker")
    inspector.refresh()
    edit = inspector.findChild(QLineEdit, "prop_value")
    edit.setText("31/12/2026")
    edit.editingFinished.emit()
    assert shown and edit.text() == ""
    edit.setText("2026-12-31")
    edit.editingFinished.emit()
    assert doc.schema.find_node(node_id).props["value"] == "2026-12-31"


def test_text_being_typed_is_applied_before_running(qtbot) -> None:
    doc = FormDocument()
    inspector = PropertyAndEventInspector(doc)
    qtbot.addWidget(inspector)
    node_id = doc.add_control("TextArea")
    inspector.show()
    inspector.activateWindow()
    qtbot.waitUntil(lambda: not inspector._refresh_timer.isActive())
    edit = inspector.findChild(_MultilineEdit)
    edit.setFocus()
    qtbot.waitUntil(edit.hasFocus)
    qtbot.keyClicks(edit, "one")
    qtbot.keyClick(edit, Qt.Key.Key_Return)
    qtbot.keyClicks(edit, "two")
    inspector.commit_pending_edit()
    assert doc.schema.find_node(node_id).props["text"] == "one\ntwo"


def test_every_catalog_property_is_translated() -> None:
    keys = {key for spec in CONTROL_CATALOG.values() for key in spec.default_props}
    for language in ("en", "it"):
        missing = {key for key in keys if f"prop.{key}" not in i18n._catalogs[language]}
        assert not missing, language
    assert set(i18n._catalogs["en"]) == set(i18n._catalogs["it"])


# --- Projects received from someone else -------------------------------------------------------

OUTSIDE = [r"\\server\share\a.png", "//server/share/a.png", "../secret.png", "C:/a.png", "/a.png"]


@pytest.mark.parametrize("source", OUTSIDE)
def test_forms_cannot_reach_files_outside_the_project(
    qtbot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    _picture(tmp_path / "secret.png")
    base = tmp_path / "app"
    base.mkdir()
    touched: list[str] = []
    real_is_file = Path.is_file
    monkeypatch.setattr(
        Path, "is_file", lambda self: touched.append(str(self)) or real_is_file(self)
    )
    doc = FormDocument()
    doc.project = VisualPyProject(project_dir=base)
    canvas = SmartDesignCanvas(doc)
    qtbot.addWidget(canvas)
    node_id = doc.add_control("Image")
    doc.update_control_prop(node_id, "source", source)
    doc.update_window_meta(icon=source)
    canvas.rebuild_canvas()
    assert not canvas._live_controls[node_id].is_loaded
    assert canvas._lbl_window_icon.pixmap().isNull()
    with pytest.warns(UserWarning):
        win = _window(qtbot, doc.schema, base)
    assert not win.img_1.is_loaded and win.icon == ""
    assert not touched  # Refused before any access to the path
    win.img_1.source = tmp_path / "secret.png"  # The application itself may use any file
    assert win.img_1.is_loaded


@pytest.mark.parametrize("folder", ["../out", "//server/share", "C:/out"])
def test_assets_folder_must_stay_inside_the_project(tmp_path: Path, folder: str) -> None:
    (tmp_path / "visualpy.toml").write_text(f'[project]\nassets_dir = "{folder}"\n', "utf-8")
    with pytest.raises(ValueError, match="assets_dir"):
        VisualPyProject.load(tmp_path)
    doc = FormDocument()
    doc.project = VisualPyProject(project_dir=tmp_path / "app", assets_dir="../out")
    with pytest.raises(ValueError, match="outside"):
        doc.import_asset(_picture(tmp_path / "a.png"))
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("dark", [True, False])
def test_number_fields_show_their_arrows(qtbot, qapp, dark: bool) -> None:
    before = qapp.palette(), qapp.styleSheet()
    apply_studio_ide_theme(qapp, dark=dark)
    try:
        doc = FormDocument()
        inspector = PropertyAndEventInspector(doc)
        qtbot.addWidget(inspector)
        inspector.resize(320, 900)
        inspector.show()
        qtbot.waitUntil(lambda: not inspector._refresh_timer.isActive())
        spin = inspector.findChild(QSpinBox, "win_min_width")
        shot = spin.grab().toImage()
        ratio = shot.devicePixelRatio()
        height = spin.height()
        for top, bottom in ((4, height // 2 - 1), (height // 2 + 1, height - 4)):
            shades = [
                shot.pixelColor(int(x * ratio), int(y * ratio)).lightness()
                for x in range(spin.width() - 16, spin.width() - 5)
                for y in range(top, bottom)
            ]
            assert max(shades) - min(shades) > 120
        # The arrows must also work: one click on the upper one is one step
        qtbot.mouseClick(spin, Qt.MouseButton.LeftButton, pos=QPoint(spin.width() - 10, 8))
        assert doc.schema.min_width == 20
    finally:
        qapp.setPalette(before[0])
        qapp.setStyleSheet(before[1])
