"""AI Assistant sidebar panel with user-configurable API provider settings."""

from __future__ import annotations

import contextlib
import threading
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from visualpy_studio.ai.providers import PROVIDER_PRESETS, AISettings, query_ai_provider
from visualpy_studio.i18n import i18n, t
from visualpy_studio.models import FormDocument
from visualpy_studio.ui import studio_icon


class _AIQuery(QObject):
    """One request on a daemon thread, so a slow provider can never block or crash the exit."""

    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, settings: AISettings, prompt: str, context: str) -> None:
        super().__init__()
        self._args = (settings, prompt, context)
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def is_running(self) -> bool:
        return self._thread.is_alive()

    def _run(self) -> None:
        try:
            signal, text = self.completed, query_ai_provider(*self._args)
        except Exception as exc:  # noqa: BLE001
            signal, text = self.failed, str(exc)
        with contextlib.suppress(RuntimeError):  # Studio was closed in the meantime
            signal.emit(text)


class AIAssistantSidebarPanel(QWidget):
    """Activity Bar panel allowing users to connect any AI API (Gemini, OpenAI, Claude, Ollama)."""

    def __init__(
        self,
        document: FormDocument,
        get_code_fn: Callable[[], str],
    ) -> None:
        super().__init__()
        self.setProperty("vpyRole", "sidebarPanel")
        self._doc = document
        self._get_code = get_code_fn
        self._settings = AISettings.load()
        self._worker: _AIQuery | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        header = QHBoxLayout()
        self._lbl_title = QLabel()
        self._lbl_title.setProperty("vpyVariant", "subtitle")
        self._btn_toggle_cfg = QToolButton()
        self._btn_toggle_cfg.setProperty("vpyRole", "iconBtn")
        self._btn_toggle_cfg.setIcon(studio_icon("settings"))
        self._btn_toggle_cfg.setCheckable(True)
        self._btn_toggle_cfg.setChecked(not self._settings.is_ready)
        self._btn_toggle_cfg.toggled.connect(self._on_toggle_cfg)
        header.addWidget(self._lbl_title, 1)
        header.addWidget(self._btn_toggle_cfg)
        root.addLayout(header)

        self._lbl_hint = QLabel()
        self._lbl_hint.setProperty("vpyVariant", "muted")
        self._lbl_hint.setWordWrap(True)
        root.addWidget(self._lbl_hint)

        # Collapsible API Settings Card
        self._cfg_box = QGroupBox()
        self._cfg_box.setProperty("vpyInspectorCard", True)
        cfg_form = QFormLayout(self._cfg_box)

        self._cmb_provider = QComboBox()
        for pid, preset in PROVIDER_PRESETS.items():
            self._cmb_provider.addItem(preset.label, pid)
        p_idx = max(0, self._cmb_provider.findData(self._settings.provider))
        self._cmb_provider.setCurrentIndex(p_idx)
        self._cmb_provider.currentIndexChanged.connect(self._on_provider_changed)

        self._ed_model = QLineEdit(self._settings.model)
        self._ed_url = QLineEdit(self._settings.base_url)
        self._ed_key = QLineEdit(self._settings.api_key)
        self._ed_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._ed_key.setPlaceholderText("sk-... / AIza...")

        self._btn_save_cfg = QPushButton()
        self._btn_save_cfg.setProperty("vpyVariant", "primary")
        self._btn_save_cfg.clicked.connect(self._save_settings)

        self._lbl_prov = QLabel()
        self._lbl_mod = QLabel()
        self._lbl_url = QLabel()
        self._lbl_key = QLabel()
        cfg_form.addRow(self._lbl_prov, self._cmb_provider)
        cfg_form.addRow(self._lbl_mod, self._ed_model)
        cfg_form.addRow(self._lbl_url, self._ed_url)
        cfg_form.addRow(self._lbl_key, self._ed_key)
        cfg_form.addRow("", self._btn_save_cfg)
        self._cfg_box.setVisible(not self._settings.is_ready)
        root.addWidget(self._cfg_box)

        # Chat transcript
        self._chat_view = QPlainTextEdit()
        self._chat_view.setReadOnly(True)
        root.addWidget(self._chat_view, 1)

        self._chk_ctx = QCheckBox()
        self._chk_ctx.setChecked(True)
        root.addWidget(self._chk_ctx)

        input_row = QHBoxLayout()
        self._ed_prompt = QLineEdit()
        self._ed_prompt.returnPressed.connect(self._send_prompt)
        self._btn_send = QPushButton()
        self._btn_send.setProperty("vpyVariant", "primary")
        self._btn_send.setIcon(studio_icon("send", "#FFFFFF", 15))
        self._btn_send.clicked.connect(self._send_prompt)
        input_row.addWidget(self._ed_prompt, 1)
        input_row.addWidget(self._btn_send)
        root.addLayout(input_row)

        i18n.language_changed.connect(self.retranslate_ui)
        self.retranslate_ui()

    def _on_toggle_cfg(self, checked: bool) -> None:
        self._cfg_box.setVisible(checked)

    def _on_provider_changed(self, _idx: int) -> None:
        pid = str(self._cmb_provider.currentData())
        preset = PROVIDER_PRESETS.get(pid)
        if preset is not None:
            self._ed_model.setText(preset.default_model)
            self._ed_url.setText(preset.default_base_url)

    def _save_settings(self) -> None:
        self._settings = AISettings(
            provider=str(self._cmb_provider.currentData()),
            model=self._ed_model.text().strip(),
            base_url=self._ed_url.text().strip(),
            api_key=self._ed_key.text().strip(),
        )
        self._settings.save()
        self._btn_toggle_cfg.setChecked(False)

    def retranslate_ui(self) -> None:
        self._lbl_title.setText(t("ai.title"))
        self._lbl_hint.setText(t("ai.hint"))
        self._btn_toggle_cfg.setToolTip(t("ai.configure"))
        self._cfg_box.setTitle(t("ai.configure").upper())
        self._lbl_prov.setText(t("ai.provider"))
        self._lbl_mod.setText(t("ai.model"))
        self._lbl_url.setText(t("ai.base_url"))
        self._lbl_key.setText(t("ai.api_key"))
        self._btn_save_cfg.setText(t("ai.save_cfg"))
        self._chk_ctx.setText(t("ai.include_ctx"))
        self._ed_prompt.setPlaceholderText(t("ai.placeholder"))
        self._btn_send.setText(t("ai.send"))

    def _build_project_context(self) -> str:
        if not self._chk_ctx.isChecked():
            return ""
        controls_summary = ", ".join(
            f"{n.id} ({n.type})" for n in self._doc.schema.iter_nodes() if n.id != "root"
        )
        return (
            f"Form class: {self._doc.schema.name}\n"
            f"Controls on form: {controls_summary or 'none'}\n"
            f"Current Python code:\n```python\n{self._get_code()}\n```"
        )

    def _send_prompt(self) -> None:
        prompt = self._ed_prompt.text().strip()
        if not prompt or (self._worker and self._worker.is_running()):
            return
        if not self._settings.is_ready:
            self._chat_view.appendPlainText(f"⚠️ {t('ai.not_configured')}\n")
            self._btn_toggle_cfg.setChecked(True)
            return

        self._ed_prompt.clear()
        self._btn_send.setEnabled(False)
        self._chat_view.appendPlainText(f"🧑 {prompt}\n⏳ {t('ai.thinking')}\n")

        ctx = self._build_project_context()
        self._worker = _AIQuery(self._settings, prompt, ctx)
        self._worker.completed.connect(self._on_ai_reply)
        self._worker.failed.connect(self._on_ai_error)
        self._worker.start()

    def _on_ai_reply(self, answer: str) -> None:
        self._btn_send.setEnabled(True)
        self._chat_view.appendPlainText(f"✨ AI:\n{answer}\n{'─' * 32}\n")

    def _on_ai_error(self, err: str) -> None:
        self._btn_send.setEnabled(True)
        self._chat_view.appendPlainText(f"❌ Error: {err}\n{'─' * 32}\n")
