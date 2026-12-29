"""Bilingual (IT / EN) localization manager for VisualPy Studio."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QLocale, QObject, Signal

_I18N_DIR = Path(__file__).resolve().parent


class I18nManager(QObject):
    """Runtime translation lookup with live language-switch signals."""

    language_changed = Signal(str)

    def __init__(self, initial_lang: str | None = None) -> None:
        super().__init__()
        self._catalogs: dict[str, dict[str, str]] = {}
        for code in ("en", "it"):
            path = _I18N_DIR / f"{code}.json"
            self._catalogs[code] = json.loads(path.read_text(encoding="utf-8"))

        if initial_lang in self._catalogs:
            self._lang = initial_lang
        else:
            sys_locale = QLocale.system().name().lower()
            self._lang = "it" if sys_locale.startswith("it") else "en"

    @property
    def language(self) -> str:
        return self._lang

    @language.setter
    def language(self, lang_code: str) -> None:
        code = lang_code.lower().strip()
        if code in self._catalogs and code != self._lang:
            self._lang = code
            self.language_changed.emit(self._lang)

    def tr_key(self, key: str, **kwargs: object) -> str:
        table = self._catalogs.get(self._lang, self._catalogs["en"])
        template = table.get(key) or self._catalogs["en"].get(key) or key
        return template.format(**kwargs) if kwargs else template


i18n = I18nManager()


def t(key: str, **kwargs: object) -> str:
    """Translate a UI key using the active Studio language."""
    return i18n.tr_key(key, **kwargs)
