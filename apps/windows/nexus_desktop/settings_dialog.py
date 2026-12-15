"""Settings: provider choice, local-only mode and secure credential entry."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from nexus.config import Preferences
from nexus.providers.ollama_provider import is_loopback_url
from nexus.vault import ANTHROPIC_API_KEY, SecretVault, VaultError


class SettingsDialog(QDialog):
    def __init__(self, prefs: Preferences, vault: SecretVault, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Nexus settings")
        self.setMinimumWidth(480)
        self._prefs = prefs
        self._vault = vault

        self.provider = QComboBox()
        self.provider.addItem("Ollama (runs on this PC)", "ollama")
        self.provider.addItem("Anthropic Claude (cloud)", "anthropic")
        self.provider.setCurrentIndex(max(0, self.provider.findData(prefs.provider)))

        self.local_only = QCheckBox("Local-only mode: never send anything to a cloud service")
        self.local_only.setChecked(prefs.local_only)

        self.ollama_url = QLineEdit(prefs.ollama_base_url)
        self.ollama_model = QLineEdit(prefs.ollama_model)
        self.anthropic_model = QLineEdit(prefs.anthropic_model)

        self.key_status = QLabel()
        self.key_input = QLineEdit()
        self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_input.setPlaceholderText("Paste a new API key to replace the stored one")
        self.remove_key = QPushButton("Remove stored key")
        self.remove_key.clicked.connect(self._remove_key)
        key_row = QHBoxLayout()
        key_row.addWidget(self.key_input, 1)
        key_row.addWidget(self.remove_key)

        form = QFormLayout()
        form.addRow("Provider", self.provider)
        form.addRow("", self.local_only)
        form.addRow("Ollama address", self.ollama_url)
        form.addRow("Ollama model", self.ollama_model)
        form.addRow("Claude model", self.anthropic_model)
        form.addRow("Anthropic API key", self.key_status)
        form.addRow("", key_row)

        note = QLabel(
            "The API key is stored in Windows Credential Manager, not in a file. "
            "Cloud API usage is billed by the provider separately from any chat subscription."
        )
        note.setWordWrap(True)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(buttons)
        self._refresh_key_status()

    def preferences(self) -> Preferences:
        return self._prefs

    def _refresh_key_status(self) -> None:
        try:
            stored = self._vault.get(ANTHROPIC_API_KEY) is not None
        except VaultError as exc:
            self.key_status.setText(str(exc))
            self.remove_key.setEnabled(False)
            return
        self.key_status.setText("A key is stored." if stored else "No key stored.")
        self.remove_key.setEnabled(stored)

    def _remove_key(self) -> None:
        try:
            self._vault.delete(ANTHROPIC_API_KEY)
        except VaultError as exc:
            QMessageBox.warning(self, "Nexus", str(exc))
        self._refresh_key_status()

    def _save(self) -> None:
        provider = self.provider.currentData()
        local_only = self.local_only.isChecked()
        ollama_url = self.ollama_url.text().strip() or self._prefs.ollama_base_url

        if local_only and provider == "anthropic":
            QMessageBox.warning(
                self,
                "Nexus",
                "Anthropic Claude is a cloud service. Turn off local-only mode to use it, "
                "or choose Ollama.",
            )
            return
        if local_only and provider == "ollama" and not is_loopback_url(ollama_url):
            QMessageBox.warning(
                self,
                "Nexus",
                "That Ollama address is on another machine. Turn off local-only mode to use "
                "it, or use an address on this PC.",
            )
            return

        new_key = self.key_input.text().strip()
        if new_key:
            try:
                self._vault.set(ANTHROPIC_API_KEY, new_key)
            except VaultError as exc:
                QMessageBox.warning(self, "Nexus", str(exc))
                return
            self.key_input.clear()

        self._prefs = self._prefs.model_copy(
            update={
                "provider": provider,
                "local_only": local_only,
                "ollama_base_url": ollama_url,
                "ollama_model": self.ollama_model.text().strip() or self._prefs.ollama_model,
                "anthropic_model": self.anthropic_model.text().strip()
                or self._prefs.anthropic_model,
            }
        )
        self.accept()
