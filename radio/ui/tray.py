"""Natywna ikona w zasobniku systemowym (System Tray) z szybkim sterowaniem i przełączaniem stacji."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QAction, QActionGroup
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

from radio import APP_NAME
from radio.config import Station
from radio.player import PlaybackState
from radio.ui.icons import create_app_icon


class RadioTray(QSystemTrayIcon):
    toggle_window_requested = pyqtSignal()
    toggle_play_requested = pyqtSignal()
    toggle_mute_requested = pyqtSignal()
    select_station_requested = pyqtSignal(int)
    search_stations_requested = pyqtSignal()
    toggle_compact_requested = pyqtSignal()
    toggle_theme_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._icon_playing = create_app_icon(playing=True, size=64)
        self._icon_idle = create_app_icon(playing=False, size=64)
        self.setIcon(self._icon_idle)
        self.setToolTip(APP_NAME)

        self._menu = QMenu()
        self._show_action = QAction("Pokaż / Ukryj okno", self._menu)
        self._show_action.triggered.connect(self.toggle_window_requested.emit)
        self._menu.addAction(self._show_action)

        self._menu.addSeparator()

        self._play_action = QAction("Odtwarzaj", self._menu)
        self._play_action.triggered.connect(self.toggle_play_requested.emit)
        self._menu.addAction(self._play_action)

        self._mute_action = QAction("Wycisz", self._menu)
        self._mute_action.triggered.connect(self.toggle_mute_requested.emit)
        self._menu.addAction(self._mute_action)

        self._stations_menu = QMenu("Stacje", self._menu)
        self._station_group = QActionGroup(self._stations_menu)
        self._station_group.setExclusive(True)
        self._menu.addMenu(self._stations_menu)

        search_action = QAction("Szukaj stacji online…", self._menu)
        search_action.triggered.connect(self.search_stations_requested.emit)
        self._menu.addAction(search_action)

        self._menu.addSeparator()

        self._compact_action = QAction("Tryb kompaktowy", self._menu)
        self._compact_action.setCheckable(True)
        self._compact_action.triggered.connect(self.toggle_compact_requested.emit)
        self._menu.addAction(self._compact_action)

        self._theme_action = QAction("Przełącz motyw (Ciemny / Jasny)", self._menu)
        self._theme_action.triggered.connect(self.toggle_theme_requested.emit)
        self._menu.addAction(self._theme_action)

        self._menu.addSeparator()

        quit_action = QAction("Zamknij aplikację", self._menu)
        quit_action.triggered.connect(self.quit_requested.emit)
        self._menu.addAction(quit_action)

        self.setContextMenu(self._menu)
        self.activated.connect(self._on_activated)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_window_requested.emit()

    def update_stations(self, stations: list[Station], active_index: int) -> None:
        self._stations_menu.clear()
        for idx, station in enumerate(stations):
            act = QAction(station.name, self._stations_menu)
            act.setCheckable(True)
            act.setChecked(idx == active_index)
            act.triggered.connect(lambda checked=False, i=idx: self.select_station_requested.emit(i))
            self._station_group.addAction(act)
            self._stations_menu.addAction(act)

    def update_state(
        self,
        state: PlaybackState,
        station_name: str,
        track_title: str,
        muted: bool,
    ) -> None:
        is_active = state in (
            PlaybackState.PLAYING,
            PlaybackState.CONNECTING,
            PlaybackState.BUFFERING,
            PlaybackState.RECONNECTING,
        )
        self.setIcon(self._icon_playing if state == PlaybackState.PLAYING else self._icon_idle)
        self._play_action.setText("Zatrzymaj" if is_active else "Odtwarzaj")
        self._mute_action.setText("Odcisz dźwięk" if muted else "Wycisz dźwięk")

        # Tooltip Windows ma limit 127 znaków
        lines = [station_name or APP_NAME]
        if state == PlaybackState.PLAYING:
            lines.append(track_title if track_title else "Na żywo")
        elif state == PlaybackState.CONNECTING:
            lines.append("Łączenie…")
        elif state == PlaybackState.BUFFERING:
            lines.append("Buforowanie…")
        elif state == PlaybackState.RECONNECTING:
            lines.append("Ponawianie połączenia…")
        elif state == PlaybackState.ERROR:
            lines.append("Błąd połączenia")
        else:
            lines.append("Zatrzymano")

        tip = "\n".join(lines)
        self.setToolTip(tip[:120] + "…" if len(tip) > 120 else tip)

    def set_compact_checked(self, compact: bool) -> None:
        self._compact_action.setChecked(compact)

    def update_window_visible(self, visible: bool) -> None:
        self._show_action.setText("Ukryj do zasobnika" if visible else "Pokaż okno")
