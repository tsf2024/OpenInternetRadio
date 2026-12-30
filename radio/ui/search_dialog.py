"""Okno wyszukiwarki stacji radiowych online (Radio Browser API) z szybkim odsłuchem."""

from __future__ import annotations

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from radio.directory import DirectoryStation, RadioSearchWorker
from radio.ui.icons import make_icon
from radio.ui.styles import ThemePalette
from radio.ui.win32_style import apply_windows_titlebar_theme


COUNTRIES = (
    ("Polska", "PL"),
    ("Wszystkie kraje", ""),
    ("Wielka Brytania", "GB"),
    ("USA", "US"),
    ("Niemcy", "DE"),
    ("Francja", "FR"),
    ("Czechy", "CZ"),
    ("Włochy", "IT"),
)

GENRE_CHIPS = (
    ("Popularne", ""),
    ("Pop", "pop"),
    ("Rock", "rock"),
    ("Jazz", "jazz"),
    ("Chill", "chillout"),
    ("News", "news"),
    ("Elektronika", "electronic"),
    ("Klasyczna", "classical"),
)


class _SearchResultRow(QWidget):
    preview_clicked = pyqtSignal(object)  # DirectoryStation
    add_clicked = pyqtSignal(object)      # DirectoryStation

    def __init__(
        self,
        station: DirectoryStation,
        already_added: bool,
        previewing: bool,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.station = station
        self._palette = palette
        self._previewing = previewing

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(10)

        # Przycisk odsłuchu (Play / Stop)
        self._preview_btn = QPushButton(self)
        self._preview_btn.setObjectName("ResultPreviewBtn")
        self._preview_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._preview_btn.clicked.connect(lambda: self.preview_clicked.emit(self.station))
        self.set_previewing(previewing)
        layout.addWidget(self._preview_btn)

        # Nazwa + metadane (bitrate, kodek, tagi, kraj)
        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

        name_lbl = QLabel(station.name, self)
        name_lbl.setObjectName("StationRowName")
        text_col.addWidget(name_lbl)

        details_lbl = QLabel(station.details_line, self)
        details_lbl.setObjectName("StationRowHost")
        text_col.addWidget(details_lbl)

        layout.addLayout(text_col, 1)

        # Przycisk Dodaj / Dodano
        self._add_btn = QPushButton(self)
        self._add_btn.setObjectName("ResultAddBtn")
        self._add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_btn.clicked.connect(self._on_add_clicked)
        self.set_added(already_added)
        layout.addWidget(self._add_btn)

    def set_previewing(self, active: bool) -> None:
        self._previewing = active
        self._preview_btn.setProperty("previewing", "true" if active else "false")
        self._preview_btn.style().unpolish(self._preview_btn)
        self._preview_btn.style().polish(self._preview_btn)
        if active:
            self._preview_btn.setIcon(make_icon("stop", "#FFFFFF", 13))
            self._preview_btn.setToolTip("Zatrzymaj odsłuch")
        else:
            self._preview_btn.setIcon(make_icon("play", self._palette.icon_color, 13))
            self._preview_btn.setToolTip("Posłuchaj przed dodaniem")
        self._preview_btn.setIconSize(QSize(13, 13))

    def set_added(self, added: bool) -> None:
        if added:
            self._add_btn.setText("✓ Dodano")
            self._add_btn.setEnabled(False)
        else:
            self._add_btn.setText("+ Dodaj")
            self._add_btn.setEnabled(True)

    def _on_add_clicked(self) -> None:
        self.set_added(True)
        self.add_clicked.emit(self.station)


class StationSearchDialog(QDialog):
    """Dialog wyszukiwania stacji w bazie Radio Browser z natychmiastowym odsłuchem."""

    station_added = pyqtSignal(str, str)        # (name, url)
    preview_requested = pyqtSignal(str, str)    # (name, url)
    preview_stopped = pyqtSignal()

    def __init__(
        self,
        palette: ThemePalette,
        existing_urls: set[str],
        auto_load: bool = True,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._palette = palette
        self._existing_urls = {u.rstrip("/").lower() for u in existing_urls}
        self._worker: RadioSearchWorker | None = None
        self._preview_url: str | None = None
        self._rows: list[_SearchResultRow] = []

        self.setWindowTitle("Wyszukiwarka stacji radiowych")
        self.setModal(True)
        self.resize(540, 560)
        self.setMinimumSize(460, 440)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        # Nagłówek
        title = QLabel("Znajdź stację radiową", self)
        title.setStyleSheet("font-size: 16px; font-weight: 700;")
        root.addWidget(title)

        # Pasek wyszukiwania + wybór kraju + przycisk Szukaj
        search_row = QHBoxLayout()
        search_row.setSpacing(8)

        self._query_input = QLineEdit(self)
        self._query_input.setPlaceholderText("Wpisz nazwę stacji (np. Antyradio, RMF, Jazz)…")
        self._query_input.returnPressed.connect(self.start_search)
        search_row.addWidget(self._query_input, 1)

        self._country_combo = QComboBox(self)
        for label, code in COUNTRIES:
            self._country_combo.addItem(label, code)
        self._country_combo.currentIndexChanged.connect(lambda _: self.start_search())
        search_row.addWidget(self._country_combo)

        self._search_btn = QPushButton("Szukaj", self)
        self._search_btn.setObjectName("PrimaryBtn")
        self._search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._search_btn.clicked.connect(self.start_search)
        search_row.addWidget(self._search_btn)

        root.addLayout(search_row)

        # Szybkie filtry gatunków
        chips_row = QHBoxLayout()
        chips_row.setSpacing(6)
        self._genre_group = QButtonGroup(self)
        self._genre_group.setExclusive(True)
        self._active_tag = ""

        for idx, (label, tag) in enumerate(GENRE_CHIPS):
            chip = QPushButton(label, self)
            chip.setObjectName("FilterPill")
            chip.setCheckable(True)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            if idx == 0:
                chip.setChecked(True)
            chip.clicked.connect(lambda checked=False, t=tag: self._select_tag(t))
            self._genre_group.addButton(chip)
            chips_row.addWidget(chip)

        chips_row.addStretch(1)
        root.addLayout(chips_row)

        # Status wyników
        self._status_label = QLabel("Gotowe do wyszukiwania", self)
        self._status_label.setStyleSheet(f"font-size: 12px; color: {palette.text_muted};")
        root.addWidget(self._status_label)

        # Lista wyników
        self._results_list = QListWidget(self)
        self._results_list.setObjectName("StationList")
        self._results_list.setSpacing(2)
        self._results_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self._results_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self._results_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(self._results_list, 1)

        # Stopka
        footer = QHBoxLayout()
        source_lbl = QLabel("Źródło: radio-browser.info · kliknij ▶ aby odsłuchać", self)
        source_lbl.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        footer.addWidget(source_lbl)
        footer.addStretch(1)

        close_btn = QPushButton("Zamknij", self)
        close_btn.setObjectName("SecondaryBtn")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)

        root.addLayout(footer)

        apply_windows_titlebar_theme(self, palette.is_dark)

        if auto_load:
            self.start_search()

    def _select_tag(self, tag: str) -> None:
        self._active_tag = tag
        self.start_search()

    def start_search(self) -> None:
        self._cancel_worker()

        query = self._query_input.text().strip()
        country = str(self._country_combo.currentData() or "")
        tag = self._active_tag

        self._search_btn.setEnabled(False)
        self._search_btn.setText("Szukam…")
        self._status_label.setStyleSheet(f"font-size: 12px; color: {self._palette.warn_amber};")
        self._status_label.setText("Przeszukiwanie katalogu stacji…")

        worker = RadioSearchWorker(query=query, countrycode=country, tag=tag, limit=40, parent=self)
        worker.results_ready.connect(self._on_results)
        worker.search_failed.connect(self._on_error)
        self._worker = worker
        worker.start()

    def populate_results(self, stations: list[DirectoryStation], status_text: str | None = None) -> None:
        """Wypełnia listę wyników (używane przez wyszukiwarkę i testy UI)."""
        self._results_list.clear()
        self._rows.clear()

        if status_text is not None:
            self._status_label.setStyleSheet(f"font-size: 12px; color: {self._palette.text_muted};")
            self._status_label.setText(status_text)

        for st in stations:
            norm = st.url.rstrip("/").lower()
            already_added = norm in self._existing_urls
            is_preview = self._preview_url is not None and norm == self._preview_url

            item = QListWidgetItem(self._results_list)
            item.setSizeHint(QSize(0, 56))
            row = _SearchResultRow(
                station=st,
                already_added=already_added,
                previewing=is_preview,
                palette=self._palette,
                parent=self._results_list,
            )
            row.preview_clicked.connect(self._on_preview_clicked)
            row.add_clicked.connect(self._on_add_clicked)
            self._results_list.addItem(item)
            self._results_list.setItemWidget(item, row)
            self._rows.append(row)

    def _on_results(self, stations: list[DirectoryStation]) -> None:
        self._worker = None
        self._search_btn.setEnabled(True)
        self._search_btn.setText("Szukaj")

        if not stations:
            self.populate_results([], "Nie znaleziono pasujących stacji — spróbuj innej nazwy lub zmień kraj.")
            return

        self.populate_results(stations, f"Znaleziono stacji: {len(stations)}")

    def _on_error(self, message: str) -> None:
        self._worker = None
        self._search_btn.setEnabled(True)
        self._search_btn.setText("Szukaj")
        self._status_label.setStyleSheet(f"font-size: 12px; color: {self._palette.error_red};")
        self._status_label.setText(f"✕ {message}")

    def _on_preview_clicked(self, station: DirectoryStation) -> None:
        norm = station.url.rstrip("/").lower()
        if self._preview_url == norm:
            self._preview_url = None
            for row in self._rows:
                row.set_previewing(False)
            self.preview_stopped.emit()
        else:
            self._preview_url = norm
            for row in self._rows:
                row.set_previewing(row.station.url.rstrip("/").lower() == norm)
            self.preview_requested.emit(station.name, station.url)

    def _on_add_clicked(self, station: DirectoryStation) -> None:
        norm = station.url.rstrip("/").lower()
        self._existing_urls.add(norm)
        self.station_added.emit(station.name, station.url)

    def _cancel_worker(self) -> None:
        if self._worker is not None:
            old = self._worker
            self._worker = None
            old.requestInterruption()
            try:
                old.results_ready.disconnect()
                old.search_failed.disconnect()
            except TypeError:
                pass
            old.finished.connect(old.deleteLater)

    def closeEvent(self, event) -> None:
        self._cancel_worker()
        super().closeEvent(event)
