"""Dialog dodawania i edycji stacji radiowej z wbudowanym testem połączenia."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from radio.metadata import StreamMetadata, probe_icy_once, resolve_playlist_url
from radio.ui.styles import ThemePalette
from radio.ui.win32_style import apply_windows_titlebar_theme


class _StreamTestThread(QThread):
    finished_test = pyqtSignal(bool, str, str)  # (ok, status_text, detected_station_name)

    def __init__(self, url: str, parent=None):
        super().__init__(parent)
        self._url = url

    def run(self) -> None:
        try:
            resolved = resolve_playlist_url(self._url, timeout=5.0)
            meta: StreamMetadata = probe_icy_once(resolved, timeout=6.0)
            details: list[str] = ["Połączono"]
            if meta.format_badge:
                details.append(meta.format_badge)
            if meta.title:
                short = meta.title if len(meta.title) <= 38 else meta.title[:35] + "…"
                details.append(f"Teraz: {short}")
            self.finished_test.emit(True, " · ".join(details), meta.station_name)
        except Exception as exc:
            self.finished_test.emit(False, f"Nie udało się połączyć: {exc}", "")


class StationDialog(QDialog):
    """Nowoczesny dialog dodawania lub edycji stacji radiowej."""

    def __init__(
        self,
        palette: ThemePalette,
        name: str = "",
        url: str = "",
        editing: bool = False,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._palette = palette
        self._test_thread: _StreamTestThread | None = None

        self.setWindowTitle("Edytuj stację" if editing else "Dodaj nową stację")
        self.setModal(True)
        self.setFixedWidth(436)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        heading = QLabel("Edytuj stację radiową" if editing else "Nowa stacja radiowa", self)
        heading.setStyleSheet("font-size: 16px; font-weight: 700;")
        root.addWidget(heading)

        # URL
        url_label = QLabel("Adres strumienia (URL)", self)
        url_label.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.text_secondary};")
        root.addWidget(url_label)

        self._url_input = QLineEdit(url, self)
        self._url_input.setPlaceholderText("https://stream.radio357.pl/ lub plik .m3u / .pls")
        self._url_input.textChanged.connect(self._validate)
        root.addWidget(self._url_input)

        # Nazwa
        name_label = QLabel("Nazwa stacji", self)
        name_label.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.text_secondary};")
        root.addWidget(name_label)

        self._name_input = QLineEdit(name, self)
        self._name_input.setPlaceholderText("np. Radio 357")
        self._name_input.textChanged.connect(self._validate)
        root.addWidget(self._name_input)

        # Status testu
        self._status_label = QLabel("", self)
        self._status_label.setWordWrap(True)
        self._status_label.setStyleSheet(f"font-size: 12px; color: {palette.text_muted};")
        self._status_label.setVisible(False)
        root.addWidget(self._status_label)

        # Przyciski
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._test_btn = QPushButton("Testuj strumień", self)
        self._test_btn.setObjectName("SecondaryBtn")
        self._test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._test_btn.clicked.connect(self._run_test)
        btn_row.addWidget(self._test_btn)

        btn_row.addStretch(1)

        cancel_btn = QPushButton("Anuluj", self)
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        self._save_btn = QPushButton("Zapisz", self)
        self._save_btn.setObjectName("PrimaryBtn")
        self._save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._save_btn.setDefault(True)
        self._save_btn.clicked.connect(self.accept)
        btn_row.addWidget(self._save_btn)

        root.addSpacing(4)
        root.addLayout(btn_row)

        self._validate()
        apply_windows_titlebar_theme(self, palette.is_dark)

    def station_data(self) -> tuple[str, str]:
        return self._name_input.text().strip(), self._url_input.text().strip()

    def _is_valid_url(self, url: str) -> bool:
        lower = url.lower()
        return (lower.startswith("http://") or lower.startswith("https://")) and len(url) > 10

    def _validate(self) -> None:
        name = self._name_input.text().strip()
        url = self._url_input.text().strip()
        url_ok = self._is_valid_url(url)
        self._test_btn.setEnabled(url_ok and self._test_thread is None)
        self._save_btn.setEnabled(bool(name) and url_ok)

    def _run_test(self) -> None:
        url = self._url_input.text().strip()
        if not self._is_valid_url(url):
            return

        self._test_btn.setEnabled(False)
        self._test_btn.setText("Testowanie…")
        self._status_label.setVisible(True)
        self._status_label.setStyleSheet(f"font-size: 12px; color: {self._palette.warn_amber};")
        self._status_label.setText("Sprawdzanie połączenia ze strumieniem…")

        self._test_thread = _StreamTestThread(url, self)
        self._test_thread.finished_test.connect(self._on_test_done)
        self._test_thread.start()

    def _on_test_done(self, ok: bool, message: str, detected_name: str) -> None:
        self._test_thread = None
        self._test_btn.setText("Testuj strumień")
        self._status_label.setVisible(True)
        color = self._palette.live_green if ok else self._palette.error_red
        self._status_label.setStyleSheet(f"font-size: 12px; color: {color};")
        self._status_label.setText(f"✓ {message}" if ok else f"✕ {message}")

        # Jeśli użytkownik nie wpisał nazwy, podpowiedz nazwę ze strumienia ICY
        if ok and detected_name and not self._name_input.text().strip():
            self._name_input.setText(detected_name)

        self._validate()

    def closeEvent(self, event) -> None:
        if self._test_thread is not None and self._test_thread.isRunning():
            self._test_thread.requestInterruption()
            self._test_thread.wait(500)
        super().closeEvent(event)
