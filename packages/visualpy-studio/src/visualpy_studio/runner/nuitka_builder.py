"""Nuitka native C compilation command builder and Studio compilation wizard."""

from __future__ import annotations

import importlib.util
import platform
import shlex
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QProcess
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from visualpy.project import VisualPyProject

from visualpy_studio.i18n import t
from visualpy_studio.runner.process_runner import (
    Utf8StreamDecoder,
    python_process_environment,
)


def is_nuitka_available() -> bool:
    """Return True if the `nuitka` Python module is installed in the active environment."""
    return importlib.util.find_spec("nuitka") is not None


def detect_c_compiler() -> str | None:
    """Return the path to an installed C compiler (gcc, clang, or cl) if found."""
    for compiler in ("gcc", "clang", "cc", "cl"):
        found = shutil.which(compiler)
        if found:
            return found
    return None


def build_nuitka_command(
    project: VisualPyProject,
    output_dir: Path | None = None,
    onefile: bool = False,
    python_exe: str | None = None,
) -> list[str]:
    """Generate a complete, zero-configuration Nuitka native compilation command for a VisualPy project."""
    py = python_exe or sys.executable
    dist_dir = (output_dir or (project.project_dir / "dist")).resolve()

    cmd: list[str] = [
        py,
        "-m",
        "nuitka",
        "--onefile" if onefile else "--standalone",
        "--enable-plugin=pyside6",
        "--assume-yes-for-downloads",
        f"--output-dir={dist_dir}",
    ]

    system = platform.system()
    if system == "Windows":
        if project.windowed:
            cmd.append("--windows-console-mode=disable")
        if project.icon:
            icon_path = (project.project_dir / project.icon).resolve()
            if icon_path.exists():
                cmd.append(f"--windows-icon-from-ico={icon_path}")
    elif system == "Darwin" and project.windowed:
        cmd.append("--macos-create-app-bundle")
    elif system == "Linux" and detect_c_compiler() is None:
        cmd.append("--zig")  # A compiler that Nuitka downloads by itself, as it does on Windows

    # Automatically include all .vpy.json form definitions in the project directory
    included_forms: set[Path] = set()
    if project.main_form_path.exists():
        included_forms.add(project.main_form_path.resolve())
    for extra_form in project.project_dir.glob("*.vpy.json"):
        included_forms.add(extra_form.resolve())

    for form_path in sorted(included_forms):
        rel_name = form_path.relative_to(project.project_dir)
        cmd.append(f"--include-data-files={form_path}={rel_name}")

    # Automatically include assets/ directory if it contains at least one file
    if project.assets_path.exists() and any(p.is_file() for p in project.assets_path.rglob("*")):
        cmd.append(f"--include-data-dir={project.assets_path}={project.assets_dir}")

    for pkg in project.extra_packages:
        clean_pkg = pkg.strip()
        if clean_pkg:
            cmd.append(f"--include-package={clean_pkg}")

    cmd.append(str(project.entry_script_path.resolve()))
    return cmd


class NuitkaCompileDialog(QDialog):
    """Interactive VisualPy Studio dialog for 1-click native C compilation via Nuitka."""

    def __init__(self, project: VisualPyProject, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project = project
        self._proc = QProcess(self)
        self._proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._proc.readyReadStandardOutput.connect(self._on_proc_output)
        self._proc.finished.connect(self._on_proc_finished)
        self._proc.errorOccurred.connect(self._on_proc_error)
        self._proc.setProcessEnvironment(python_process_environment())
        self._decoder = Utf8StreamDecoder()

        self.setWindowTitle(t("nuitka.title"))
        self.resize(740, 520)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        lbl_sub = QLabel(t("nuitka.subtitle"))
        lbl_sub.setWordWrap(True)
        layout.addWidget(lbl_sub)

        self._lbl_status = QLabel()
        self._lbl_status.setWordWrap(True)
        layout.addWidget(self._lbl_status)

        form = QFormLayout()
        self._cmb_mode = QComboBox()
        self._cmb_mode.addItem(t("nuitka.mode.standalone"), False)
        self._cmb_mode.addItem(t("nuitka.mode.onefile"), True)
        self._cmb_mode.currentIndexChanged.connect(lambda _i: self._refresh_command_preview())
        form.addRow(t("nuitka.mode"), self._cmb_mode)

        self._ed_out = QLineEdit(str((project.project_dir / "dist").resolve()))
        self._ed_out.textChanged.connect(lambda _txt: self._refresh_command_preview())
        form.addRow(t("nuitka.output_dir"), self._ed_out)
        layout.addLayout(form)

        layout.addWidget(QLabel(t("nuitka.cmd_preview")))
        self._cmd_box = QPlainTextEdit()
        self._cmd_box.setReadOnly(True)
        self._cmd_box.setMaximumHeight(76)
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        mono.setPointSize(9)
        self._cmd_box.setFont(mono)
        layout.addWidget(self._cmd_box)

        self._log_box = QPlainTextEdit()
        self._log_box.setReadOnly(True)
        self._log_box.setFont(mono)
        layout.addWidget(self._log_box, 1)

        btn_row = QHBoxLayout()
        self._btn_install = QPushButton(t("nuitka.btn.install"))
        self._btn_install.clicked.connect(self._install_nuitka)

        self._btn_compile = QPushButton(t("nuitka.btn.compile"))
        self._btn_compile.setProperty("vpyVariant", "primary")
        self._btn_compile.clicked.connect(self._start_compilation)

        self._btn_close = QPushButton(t("nuitka.btn.close"))
        self._btn_close.clicked.connect(self.close)

        btn_row.addWidget(self._btn_install)
        btn_row.addStretch(1)
        btn_row.addWidget(self._btn_compile)
        btn_row.addWidget(self._btn_close)
        layout.addLayout(btn_row)

        self._installing_nuitka = False
        self._refresh_status()
        self._refresh_command_preview()

    def _current_command(self) -> list[str]:
        onefile = bool(self._cmb_mode.currentData())
        out_dir = Path(self._ed_out.text().strip() or (self._project.project_dir / "dist"))
        return build_nuitka_command(self._project, output_dir=out_dir, onefile=onefile)

    def _refresh_status(self) -> None:
        has_nuitka = is_nuitka_available()
        cc = detect_c_compiler()
        if has_nuitka:
            if cc is None and platform.system() in ("Windows", "Linux"):
                self._lbl_status.setText(f"✅ {t('nuitka.status.first_download')}")
            else:
                cc_note = f" ({cc})" if cc else ""
                self._lbl_status.setText(f"✅ {t('nuitka.status.ok')}{cc_note}")
            self._btn_install.setVisible(False)
            self._btn_compile.setEnabled(True)
        else:
            self._lbl_status.setText(f"⚠️ {t('nuitka.status.missing')}")
            self._btn_install.setVisible(True)
            self._btn_compile.setEnabled(False)

    def _refresh_command_preview(self) -> None:
        cmd = self._current_command()
        self._cmd_box.setPlainText(" ".join(shlex.quote(part) for part in cmd))

    def _install_nuitka(self) -> None:
        self._installing_nuitka = True
        self._btn_install.setEnabled(False)
        self._log_box.clear()
        uv_bin = shutil.which("uv")
        if uv_bin:
            self._log_box.appendPlainText(
                f"$ {uv_bin} pip install --python {sys.executable} nuitka\n"
            )
            self._proc.start(uv_bin, ["pip", "install", "--python", sys.executable, "nuitka"])
        else:
            self._log_box.appendPlainText(f"$ {sys.executable} -m pip install nuitka\n")
            self._proc.start(sys.executable, ["-m", "pip", "install", "nuitka"])

    def _start_compilation(self) -> None:
        self._installing_nuitka = False
        cmd = self._current_command()
        self._btn_compile.setEnabled(False)
        self._log_box.clear()
        self._log_box.appendPlainText("$ " + " ".join(shlex.quote(c) for c in cmd) + "\n\n")
        self._proc.setWorkingDirectory(str(self._project.project_dir))
        self._proc.start(cmd[0], cmd[1:])

    def _on_proc_output(self) -> None:
        chunk = self._decoder.feed(bytes(self._proc.readAllStandardOutput()))
        if chunk:
            self._log_box.moveCursor(self._log_box.textCursor().MoveOperation.End)
            self._log_box.insertPlainText(chunk)
            self._log_box.ensureCursorVisible()

    def _on_proc_error(self, error: QProcess.ProcessError) -> None:
        # Qt never emits `finished` when the program could not be started at all
        if error == QProcess.ProcessError.FailedToStart:
            self._log_box.appendPlainText(self._proc.errorString())
            self._on_proc_finished(-1, None)

    def done(self, result: int) -> None:
        """Closing the dialog (button, Esc or X) must not leave a build running unattended."""
        if self._proc.state() != QProcess.ProcessState.NotRunning:
            answer = QMessageBox.question(self, t("nuitka.title"), t("nuitka.confirm_abort"))
            if answer != QMessageBox.StandardButton.Yes:
                return
            self._proc.kill()
            self._proc.waitForFinished(3000)
        super().done(result)

    def _on_proc_finished(self, exit_code: int, _status: object) -> None:
        if self._installing_nuitka:
            self._installing_nuitka = False
            self._btn_install.setEnabled(True)
            self._refresh_status()
            return

        self._btn_compile.setEnabled(True)
        if exit_code == 0:
            self._log_box.appendPlainText(
                "\n" + t("nuitka.done.ok", path=self._ed_out.text().strip()) + "\n"
            )
        else:
            self._log_box.appendPlainText("\n" + t("nuitka.done.err", code=exit_code) + "\n")
