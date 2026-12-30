# VisualPy

**VisualPy** is an open-source, Visual Basic / Delphi-inspired **Rapid Application Development (RAD)** environment and zero-boilerplate GUI runtime for Python.

Build modern, native-feeling desktop applications for **Windows 11**, **Linux**, and **macOS** by visually dragging controls onto smart containers, double-clicking to write clean Python event handlers, running instantaneously, and compiling to native C machine code via **Nuitka**.

---

## Key Features

* **Zero-Boilerplate Python API (`visualpy`):** Powered by **PySide6 (Qt 6)** under the hood, exposing simple properties (`self.txt_price.text`, `self.slider_discount.value`) and clean `@on_event("btn_calc.click")` decorators.
* **Smart Visual Containers:** Visual drag-and-drop flow with automatic row side-by-side grouping, human-readable sizing (`auto`, `fill`, `fixed`), and OS Human Interface Guidelines (HIG) button ordering (`DialogButtons`).
* **VisualPy Studio (`visualpy-studio`):**
  * Modern VS Code-inspired dark/light UI with vector SVG icons, splash screen, and collapsible Activity Bar.
  * Live WYSIWYG design canvas with Undo/Redo and Light/Dark/System theme preview.
  * Property & Event Inspector + Widget Hierarchy Tree.
  * Embedded **Monaco** code editor (the VS Code component; `--editor classic` for a lightweight one) with syntax highlighting, `self.<widget>` autocompletion, and safe AST-based double-click event jumping.
  * **Extensible Plugin System:** Add custom controls, commands, and sidebar panels via `plugins/` or Python entry points (`visualpy.plugins`).
  * **Multi-Provider AI Assistant Ready (BYOK):** Connect Google Gemini, OpenAI-compatible APIs, Anthropic Claude, or local free Ollama / LM Studio.
  * Bilingual UI out-of-the-box (**English** & **Italiano**).
  * Instant **Run (`F5`)** with integrated output console + **1-Click Native Compilation** powered by **Nuitka**.

---

## Install

VisualPy has a normal installer for Windows, a disk image for macOS and an AppImage for Linux. None of them needs Python. VisualPy is not digitally signed, so the system shows a warning the first time. The guide explains what to do:

* [Install VisualPy Studio](docs/INSTALL.md) (English)
* [Installare VisualPy Studio](docs/INSTALLAZIONE.md) (Italiano)

## Quick Start (Development)

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12+:

```bash
# 1. Install workspace packages & dependencies
uv sync

# 2. Launch VisualPy Studio IDE
uv run visualpy-studio

# 3. Or open the included example project directly
uv run visualpy-studio examples/smart_discount_calc
```

## Running Tests

```bash
uv run pytest
```

## Building the Installers

Each system builds its own package, in `dist/`:

```bash
uv run --group installer python installer/windows/build.py   # needs Inno Setup 6
uv run python installer/linux/build.py
uv run python installer/macos/build.py                       # needs the Command Line Tools
```

On Windows, `--app-only` skips [Inno Setup](https://jrsoftware.org/isinfo.php) and only prepares `build/windows/app`, which already runs with `VisualPy.exe`. GitHub Actions builds, installs and tests every package for every pull request.

## Roadmap

Completed work, open decisions and planned changes are tracked in [CHECKLIST.md](CHECKLIST.md) (Italian).

## License

Released under the [MIT License](LICENSE). Note that `PySide6` (Qt for Python) is dynamically used under the **LGPLv3** license.
