"""Checks a built or installed VisualPy the way a user without Python would use it.

    <app folder>\\visualpy-runtime\\python.exe installer\\windows\\smoke_test.py studio
    <app folder>\\visualpy-runtime\\python.exe installer\\windows\\smoke_test.py run
    <app folder>\\visualpy-runtime\\python.exe installer\\windows\\smoke_test.py compile [Nuitka options]

`studio` opens VisualPy.exe and closes it. `run` uses the Studio's Run command on the example.
`compile` uses its Compile command, then starts the resulting program. Uses only the shipped Python.
"""

from __future__ import annotations

import atexit
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "smart_discount_calc"
APP = Path(sys.executable).resolve().parents[1]
WM_CLOSE = 0x0010
POWERSHELL = f"{os.environ['SystemRoot']}\\System32\\WindowsPowerShell\\v1.0\\powershell.exe"
user32 = ctypes.WinDLL("user32")


def clean_environment() -> dict[str, str]:
    """Hide uv, compilers and every other Python installed on this computer."""
    windows = os.environ["SystemRoot"]
    env = {
        k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "UV", "VIRTUAL"))
    }
    path_key = next(k for k in env if k.upper() == "PATH")
    env[path_key] = f"{windows}\\System32;{windows}"
    return env


def descendants(root_pid: int) -> set[int]:
    query = 'Get-CimInstance Win32_Process | % { "$($_.ProcessId) $($_.ParentProcessId)" }'
    listing = subprocess.run(
        [POWERSHELL, "-NoProfile", "-Command", query], capture_output=True, text=True, check=True
    ).stdout
    parents = {int(pid): int(parent) for pid, parent in map(str.split, listing.splitlines())}
    found = {root_pid}
    while new := {pid for pid, parent in parents.items() if parent in found} - found:
        found |= new
    return found


def visible_windows(pids: set[int]) -> dict[int, str]:
    windows: dict[int, str] = {}

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd: int, _param: int) -> bool:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(wintypes.HWND(hwnd)):
            title = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(wintypes.HWND(hwnd), title, 512)
            if title.value:
                windows[hwnd] = title.value
        return True

    user32.EnumWindows(visit, 0)
    return windows


def open_and_close(command: list[str], expected_title: str, timeout: float = 90) -> None:
    """Start a program, wait for its window, close it, and require a clean exit."""
    started = time.monotonic()
    process = subprocess.Popen(command, env=clean_environment(), cwd=tempfile.gettempdir())
    try:
        while time.monotonic() - started < timeout:
            if process.poll() is not None:
                raise SystemExit(f"{command[0]} ended with code {process.returncode}")
            windows = visible_windows(descendants(process.pid))
            matching = [hwnd for hwnd, title in windows.items() if expected_title in title]
            if matching:
                print(f"window '{windows[matching[0]]}' after {time.monotonic() - started:.1f} s")
                time.sleep(3)  # Let it settle: a late crash must be noticed too
                user32.PostMessageW(wintypes.HWND(matching[0]), WM_CLOSE, 0, 0)
                code = process.wait(timeout=30)
                if code != 0:
                    raise SystemExit(f"{command[0]} closed with code {code}")
                return
            time.sleep(0.5)
        raise SystemExit(f"No window titled '{expected_title}' within {timeout:.0f} s")
    finally:
        if process.poll() is None:
            for pid in descendants(process.pid):
                subprocess.run(
                    ["taskkill", "/F", "/PID", str(pid)], check=False, capture_output=True
                )


def wait_until(app, condition: Callable[[], bool], timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.02)
    return condition()


def copy_example() -> Path:
    # The space and the accent are there on purpose: user folders have them
    parent = Path(tempfile.mkdtemp(prefix="visualpy à "))
    atexit.register(shutil.rmtree, parent, ignore_errors=True)
    folder = parent / "smart_discount_calc"
    return Path(
        shutil.copytree(EXAMPLE, folder, ignore=shutil.ignore_patterns("dist", "__pycache__"))
    )


def check_run(app) -> None:
    from visualpy_studio.runner import ProjectRunner

    project = copy_example()
    probe = "import sys, visualpy; print('PROBE', sys.executable, visualpy.__file__, flush=True)\n"
    script = project / "main.py"
    script.write_text(probe + script.read_text(encoding="utf-8").replace(
        "from __future__ import annotations\n", ""), encoding="utf-8")  # fmt: skip

    runner = ProjectRunner()
    output: list[str] = []
    runner.output_received.connect(output.append)
    runner.start(script)
    pid = runner._proc.processId()
    shown = wait_until(app, lambda: bool(visible_windows({pid})) or not runner.is_running, 60)
    windows = visible_windows({pid})
    runner.stop()
    text = "".join(output)
    print(text, windows)
    if not shown or not windows:
        raise SystemExit("The example did not open its window")
    if str(APP).lower() not in text.lower():
        raise SystemExit("The example ran on a Python that is not the one shipped with VisualPy")


def check_compile(app, extra_options: list[str]) -> None:
    from visualpy.project import VisualPyProject
    from visualpy_studio.runner import build_nuitka_command, is_nuitka_available

    if not is_nuitka_available():
        raise SystemExit("Nuitka is not part of the app")
    project = VisualPyProject.load(copy_example())
    command = build_nuitka_command(project)
    command[3:3] = extra_options
    started = time.monotonic()
    subprocess.run(command, cwd=project.project_dir, check=True, stdin=subprocess.DEVNULL)
    program = project.project_dir / "dist" / "main.dist" / "main.exe"
    size = sum(f.stat().st_size for f in program.parent.rglob("*") if f.is_file())
    print(f"compiled in {time.monotonic() - started:.0f} s, {size / 1e6:.0f} MB")
    open_and_close([str(program)], "")


def main() -> None:
    check, *options = sys.argv[1:]
    if check == "studio":
        project = copy_example()
        open_and_close([str(APP / "VisualPy.exe"), str(project)], "VisualPy Studio")
        return

    cleaned = clean_environment()
    os.environ.clear()
    os.environ.update(cleaned)
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    if check == "run":
        check_run(app)
    else:
        check_compile(app, options)


if __name__ == "__main__":
    main()
