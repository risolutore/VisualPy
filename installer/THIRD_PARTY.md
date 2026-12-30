# Third-party software in the VisualPy Studio installer

VisualPy Studio is released under the MIT License (`LICENSE.txt`). The installer also contains these
unmodified programs, each under its own license. The full license texts are in the
`*.dist-info` folders inside `visualpy-runtime/Lib/site-packages`, except where noted.

| Software | License | Source code |
|---|---|---|
| Python ([python-build-standalone](https://github.com/astral-sh/python-build-standalone)) | PSF License (`visualpy-runtime/LICENSE.txt`) | https://github.com/python/cpython |
| Qt for Python (PySide6, Shiboken6) and Qt 6 | LGPL v3 (`licenses/lgpl-3.0.txt`, which extends `licenses/gpl-3.0.txt`) | https://code.qt.io/cgit/pyside/pyside-setup.git and https://download.qt.io/official_releases |
| Qt WebEngine (Chromium) | LGPL v3, with Chromium's BSD and other licenses | https://code.qt.io/cgit/qt/qtwebengine.git |
| Monaco Editor | MIT (`visualpy_studio/editor/monaco/vendor`) | https://github.com/microsoft/monaco-editor |
| Nuitka | AGPL v3, with an exception for the programs it compiles | https://github.com/Nuitka/Nuitka |

Nuitka runs as a separate program. Its Runtime Library Exception lets you distribute the
applications you compile under any license. Qt is used as separate libraries that you can replace.
