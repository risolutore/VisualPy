"""Checks a built or installed VisualPy the way a user without Python would use it.

    python installer/smoke_test.py studio  <program> [screenshot.png]
    python installer/smoke_test.py compile <Python shipped with VisualPy> [Nuitka options]

`studio` opens the program, shows the example in the code editor, runs it and closes everything.
`compile` uses the Studio's Compile command on the example, then starts the resulting program.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "smart_discount_calc"
WINDOWS = sys.platform == "win32"

PLUGIN_MANIFEST = """
[plugin]
id = "smoke_test"
name = "Smoke test"
entry_point = "extension:activate"
"""

# Runs inside the Studio, which loads it like any plugin of the user
PLUGIN = """
import json, os, sys, time, traceback
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

RESULT = os.environ["VISUALPY_SMOKE_RESULT"]


def wait_until(condition, seconds):
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.02)
    return bool(condition())


def check():
    from visualpy_studio.studio_window import StudioMainWindow

    found = {"python": sys.executable}
    try:
        window = next(w for w in QApplication.topLevelWidgets() if isinstance(w, StudioMainWindow))
        found["title"] = window.windowTitle()
        window._apply_view_mode("split")
        editor = window.code_editor
        found["editor"] = type(editor).__name__
        found["editor_ready"] = wait_until(lambda: getattr(window.code_editor, "is_ready", bool)(), 60)
        wait_until(lambda: False, 2)
        window.grab().save(os.environ["VISUALPY_SMOKE_SCREENSHOT"])

        output = []
        window.runner.output_received.connect(output.append)
        window.action_run_app()
        started = wait_until(lambda: "PROBE" in "".join(output), 60)
        wait_until(lambda: not window.runner.is_running, 5)
        found["project_running"] = started and window.runner.is_running
        window.runner.stop()
        found["output"] = "".join(output)
    except Exception:
        found["error"] = traceback.format_exc()
    with open(RESULT, "w", encoding="utf-8") as file:
        json.dump(found, file)
    window._confirm_leaving_project = lambda: True
    window.close()


def activate(_context):
    QTimer.singleShot(1500, check)
"""


def clean_environment() -> dict[str, str]:
    """Hide uv, compilers and every other Python installed on this computer."""
    env = {
        k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "UV", "VIRTUAL"))
    }
    if WINDOWS:
        path_key = next(k for k in env if k.upper() == "PATH")
        env[path_key] = "{0}\\System32;{0}".format(os.environ["SystemRoot"])
    else:
        env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
    return env


def copy_example(parent: Path) -> Path:
    project = parent / "smart_discount_calc"
    shutil.copytree(EXAMPLE, project, ignore=shutil.ignore_patterns("dist", "__pycache__"))
    return project


def check_studio(folder: Path, program: Path, screenshot: Path) -> None:
    project = copy_example(folder)
    script = project / "main.py"
    probe = "\nimport sys\nprint('PROBE', sys.executable, flush=True)\n"
    code = script.read_text(encoding="utf-8")
    script.write_text(code.replace("\nclass ", f"{probe}\n\nclass ", 1), encoding="utf-8")

    home = folder / "home"
    plugin = home / ".config" / "visualpy" / "plugins" / "smoke_test"
    plugin.mkdir(parents=True)
    (plugin / "plugin.toml").write_text(PLUGIN_MANIFEST, encoding="utf-8")
    (plugin / "extension.py").write_text(PLUGIN, encoding="utf-8")

    result = folder / "result.json"
    env = clean_environment() | {
        "HOME": str(home),
        "USERPROFILE": str(home),
        "VISUALPY_SMOKE_RESULT": str(result),
        "VISUALPY_SMOKE_SCREENSHOT": str(screenshot.resolve()),
    }
    started = time.monotonic()
    code = subprocess.run([program, project], env=env, timeout=240, check=False).returncode
    if not result.exists():
        raise SystemExit(f"The Studio ended with code {code} before the check could run")
    found = json.loads(result.read_text(encoding="utf-8"))
    print(json.dumps(found, indent=2), f"\n{time.monotonic() - started:.0f} s, exit code {code}")

    problems = []
    if code != 0:
        problems.append("the Studio did not close cleanly")
    if found.get("error"):
        problems.append("the check failed inside the Studio")
    if found.get("editor") != "MonacoCodeEditor" or not found.get("editor_ready"):
        problems.append("the Monaco editor did not load")
    if not found.get("project_running"):
        problems.append("the example did not keep running")
    if "visualpy-runtime" not in found.get("output", ""):
        problems.append("the example ran on a Python that is not the one shipped with VisualPy")
    if problems:
        raise SystemExit("; ".join(problems))


def check_compile(folder: Path, python: Path, options: list[str]) -> None:
    project = copy_example(folder)
    ask = (
        "import json, sys; from visualpy.project import VisualPyProject;"
        "from visualpy_studio.runner import build_nuitka_command;"
        "print(json.dumps(build_nuitka_command(VisualPyProject.load(sys.argv[1]))))"
    )
    env = clean_environment()
    command = json.loads(subprocess.check_output([python, "-c", ask, project], env=env, text=True))
    command[3:3] = options
    started = time.monotonic()
    subprocess.run(command, cwd=project, env=env, check=True, stdin=subprocess.DEVNULL)

    dist = project / "dist"
    if sys.platform == "darwin":
        output, program = dist / "main.app", dist / "main.app" / "Contents" / "MacOS" / "main"
    else:
        output = dist / "main.dist"
        program = output / ("main.exe" if WINDOWS else "main.bin")
    size = sum(f.stat().st_size for f in output.rglob("*") if f.is_file())
    print(f"Compiled in {time.monotonic() - started:.0f} s, {size / 1e6:.0f} MB")

    process = subprocess.Popen([program], env=env, cwd=folder)
    try:
        code = process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        print("The compiled program starts and keeps running")
        process.kill()
        process.wait()
    else:
        raise SystemExit(f"The compiled program ended with code {code}")


def main() -> None:
    check, target, *rest = sys.argv[1:]
    # The space and the accent are there on purpose: user folders have them
    with tempfile.TemporaryDirectory(prefix="visualpy à ", ignore_cleanup_errors=True) as name:
        if check == "studio":
            screenshot = Path(rest[0] if rest else Path(name) / "studio.png")
            check_studio(Path(name), Path(target).absolute(), screenshot)
        else:
            check_compile(Path(name), Path(target).absolute(), rest)


if __name__ == "__main__":
    main()
