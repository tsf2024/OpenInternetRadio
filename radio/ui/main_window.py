"""Główne okno aplikacji z trybem pełnym, kompaktowym (mini-odtwarzacz) i przełącznikiem motywu."""

from __future__ import annotations

from PyQt6.QtCore import QEvent, QPoint, QSize, Qt, QTimer
from PyQt6.QtGui import QAction, QCloseEvent, QGuiApplication, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from radio import APP_NAME
from radio.config import ConfigManager, Station
from radio.player import PlaybackState, RadioPlayer
from radio.ui.icons import create_app_icon, make_icon
from radio.ui.search_dialog import StationSearchDialog
from radio.ui.station_dialog import StationDialog
from radio.ui.styles import ThemePalette, build_stylesheet, get_palette
from radio.ui.tray import RadioTray
from radio.ui.widgets import LiveEqualizer, MarqueeLabel, StationRowWidget, VolumeSlider
from radio.ui.win32_style import apply_windows_titlebar_theme


FULL_DEFAULT_SIZE = QSize(410, 580)
FULL_MIN_SIZE = QSize(360, 480)
FULL_MAX_SIZE = QSize(560, 900)
COMPACT_SIZE = QSize(386, 144)


class MainWindow(QMainWindow):
    def __init__(
        self,
        config_mgr: ConfigManager,
        player: RadioPlayer,
        tray: RadioTray,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._cfg = config_mgr
        self._player = player
        self._tray = tray

        self._force_quit = False
        self._tray_hint_shown = False
        self._syncing_volume = False
        self._rebuilding_list = False
        self._current_track = ""
        self._current_error = ""
        self._last_full_size = FULL_DEFAULT_SIZE

        self._palette: ThemePalette = get_palette(self._cfg.config.theme)
        self._icon_playing = create_app_icon(playing=True, size=64)
        self._icon_idle = create_app_icon(playing=False, size=64)
        self._last_icon_playing: bool | None = None

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(self._icon_idle)

        self._copy_feedback_timer = QTimer(self)
        self._copy_feedback_timer.setSingleShot(True)
        self._copy_feedback_timer.setInterval(1800)
        self._copy_feedback_timer.timeout.connect(self._hide_copy_feedback)

        self._build_ui()
        self._setup_shortcuts()
        self._connect_signals()

        # Zastosuj początkowy motyw, dane i tryb okna
        self._apply_theme(self._cfg.config.theme, save=False)
        self._sync_volume_controls(self._cfg.config.volume, self._cfg.config.muted)
        self._player.set_volume(self._cfg.config.volume)
        self._player.set_muted(self._cfg.config.muted)

        self._rebuild_station_list()
        self._update_station_header()
        self._update_state_ui(PlaybackState.STOPPED)

        self._apply_window_mode(
            compact=self._cfg.config.compact_mode,
            always_on_top=self._cfg.config.always_on_top,
            save=False,
            initial=True,
        )
        self._restore_window_position()

        # Autoodtwarzanie z konfiguracji
        if self._cfg.config.autoplay and self._cfg.current_station() is not None:
            QTimer.singleShot(150, self.play_current_station)

    # ================= UI CONSTRUCTION =================

    def _build_ui(self) -> None:
        self._stack = QStackedWidget(self)
        self.setCentralWidget(self._stack)

        self._full_page = self._build_full_page()
        self._compact_page = self._build_compact_page()

        self._stack.addWidget(self._full_page)
        self._stack.addWidget(self._compact_page)

    def _build_full_page(self) -> QWidget:
        page = QWidget(self)
        root = QVBoxLayout(page)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(14)

        # ---- Header ----
        header = QHBoxLayout()
        header.setSpacing(8)

        self._logo_label = QLabel(page)
        self._logo_label.setFixedSize(26, 26)
        header.addWidget(self._logo_label)

        title = QLabel(APP_NAME, page)
        title.setObjectName("AppTitle")
        header.addWidget(title)

        header.addStretch(1)

        self._theme_btn = QPushButton(page)
        self._theme_btn.setObjectName("HeaderIconBtn")
        self._theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme_btn.clicked.connect(self.toggle_theme)
        header.addWidget(self._theme_btn)

        self._compact_btn = QPushButton(page)
        self._compact_btn.setObjectName("HeaderIconBtn")
        self._compact_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._compact_btn.setToolTip("Tryb kompaktowy / mini-odtwarzacz (Ctrl+M)")
        self._compact_btn.clicked.connect(self.toggle_compact_mode)
        header.addWidget(self._compact_btn)

        self._tray_btn = QPushButton(page)
        self._tray_btn.setObjectName("HeaderIconBtn")
        self._tray_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._tray_btn.setToolTip("Minimalizuj do zasobnika systemowego")
        self._tray_btn.clicked.connect(self.hide_to_tray)
        header.addWidget(self._tray_btn)

        root.addLayout(header)

        # ---- Hero Card (Now Playing) ----
        hero = QFrame(page)
        hero.setObjectName("HeroCard")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(18, 16, 18, 16)
        hero_layout.setSpacing(10)

        # Status + Bitrate row
        status_row = QHBoxLayout()
        status_row.setSpacing(8)

        self._full_eq = LiveEqualizer(width=20, height=15, parent=hero)
        status_row.addWidget(self._full_eq)

        self._status_pill = QLabel("ZATRZYMANO", hero)
        self._status_pill.setObjectName("StatusPill")
        self._status_pill.setProperty("state", "stopped")
        status_row.addWidget(self._status_pill)

        status_row.addStretch(1)

        self._copy_hint = QLabel("✓ Skopiowano", hero)
        self._copy_hint.setObjectName("CopyHint")
        self._copy_hint.setVisible(False)
        status_row.addWidget(self._copy_hint)

        self._bitrate_pill = QLabel("", hero)
        self._bitrate_pill.setObjectName("BitratePill")
        self._bitrate_pill.setVisible(False)
        status_row.addWidget(self._bitrate_pill)

        hero_layout.addLayout(status_row)

        # Station title & scrolling track metadata
        self._station_title = QLabel("—", hero)
        self._station_title.setObjectName("StationTitle")
        self._station_title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hero_layout.addWidget(self._station_title)

        self._full_track = MarqueeLabel("Gotowe do odtwarzania", font_size=12, centered=False, parent=hero)
        self._full_track.clicked.connect(self._copy_current_track)
        hero_layout.addWidget(self._full_track)

        # Transport buttons
        transport = QHBoxLayout()
        transport.setContentsMargins(0, 6, 0, 4)
        transport.setSpacing(16)
        transport.addStretch(1)

        self._prev_btn = QPushButton(hero)
        self._prev_btn.setObjectName("TransportBtn")
        self._prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.setToolTip("Poprzednia stacja (Ctrl+←)")
        self._prev_btn.clicked.connect(self.prev_station)
        transport.addWidget(self._prev_btn)

        self._play_btn = QPushButton(hero)
        self._play_btn.setObjectName("PlayBtn")
        self._play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._play_btn.setToolTip("Odtwarzaj / Zatrzymaj (Spacja)")
        self._play_btn.clicked.connect(self.toggle_playback)
        transport.addWidget(self._play_btn)

        self._next_btn = QPushButton(hero)
        self._next_btn.setObjectName("TransportBtn")
        self._next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._next_btn.setToolTip("Następna stacja (Ctrl+→)")
        self._next_btn.clicked.connect(self.next_station)
        transport.addWidget(self._next_btn)

        transport.addStretch(1)
        hero_layout.addLayout(transport)

        # Volume row
        vol_row = QHBoxLayout()
        vol_row.setSpacing(8)

        self._mute_btn = QPushButton(hero)
        self._mute_btn.setObjectName("MuteBtn")
        self._mute_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mute_btn.setToolTip("Wycisz / Odcisz (M)")
        self._mute_btn.clicked.connect(self.toggle_mute)
        vol_row.addWidget(self._mute_btn)

        self._volume_slider = VolumeSlider(hero)
        self._volume_slider.valueChanged.connect(self._on_volume_slider_changed)
        vol_row.addWidget(self._volume_slider, 1)

        self._volume_label = QLabel("70%", hero)
        self._volume_label.setObjectName("VolumeLabel")
        self._volume_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        vol_row.addWidget(self._volume_label)

        hero_layout.addLayout(vol_row)
        root.addWidget(hero)

        # ---- Stations Header ----
        st_header = QHBoxLayout()
        st_header.setContentsMargins(2, 2, 2, 0)
        st_header.setSpacing(8)

        st_label = QLabel("STACJE RADIOWE", page)
        st_label.setObjectName("SectionLabel")
        st_header.addWidget(st_label)

        self._count_badge = QLabel("0", page)
        self._count_badge.setObjectName("CountBadge")
        st_header.addWidget(self._count_badge)

        st_header.addStretch(1)

        self._search_btn = QPushButton(" Szukaj", page)
        self._search_btn.setObjectName("SearchStationBtn")
        self._search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._search_btn.setToolTip("Wyszukaj stacje radiowe online (Ctrl+F)")
        self._search_btn.clicked.connect(self.open_search_stations_dialog)
        st_header.addWidget(self._search_btn)

        self._add_btn = QPushButton("+ Własna", page)
        self._add_btn.setObjectName("AddStationBtn")
        self._add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_btn.setToolTip("Dodaj własny adres URL stacji (Ctrl+N)")
        self._add_btn.clicked.connect(self.open_add_station_dialog)
        st_header.addWidget(self._add_btn)

        root.addLayout(st_header)

        # ---- Station List ----
        self._station_list = QListWidget(page)
        self._station_list.setObjectName("StationList")
        self._station_list.setSpacing(2)
        self._station_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self._station_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self._station_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._station_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._station_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._station_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._station_list.itemClicked.connect(self._on_station_item_clicked)
        self._station_list.customContextMenuRequested.connect(self._open_station_context_menu)
        self._station_list.model().rowsMoved.connect(self._on_stations_reordered)
        root.addWidget(self._station_list, 1)

        return page

    def _build_compact_page(self) -> QWidget:
        page = QWidget(self)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(0)

        card = QFrame(page)
        card.setObjectName("CompactCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 10, 10, 10)
        layout.setSpacing(6)

        # Top row: Equalizer + Station + Pin + Theme + Expand
        top = QHBoxLayout()
        top.setSpacing(8)

        self._compact_eq = LiveEqualizer(width=18, height=14, parent=card)
        top.addWidget(self._compact_eq)

        self._compact_station_title = QLabel("—", card)
        self._compact_station_title.setObjectName("CompactStationTitle")
        top.addWidget(self._compact_station_title, 1)

        self._pin_btn = QPushButton(card)
        self._pin_btn.setObjectName("HeaderIconBtn")
        self._pin_btn.setCheckable(True)
        self._pin_btn.setChecked(self._cfg.config.always_on_top)
        self._pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pin_btn.setToolTip("Przypnij zawsze na wierzchu")
        self._pin_btn.clicked.connect(self.toggle_always_on_top)
        top.addWidget(self._pin_btn)

        self._compact_theme_btn = QPushButton(card)
        self._compact_theme_btn.setObjectName("HeaderIconBtn")
        self._compact_theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._compact_theme_btn.clicked.connect(self.toggle_theme)
        top.addWidget(self._compact_theme_btn)

        self._expand_btn = QPushButton(card)
        self._expand_btn.setObjectName("HeaderIconBtn")
        self._expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._expand_btn.setToolTip("Rozwiń pełny widok (Ctrl+M)")
        self._expand_btn.clicked.connect(self.toggle_compact_mode)
        top.addWidget(self._expand_btn)

        layout.addLayout(top)

        # Track marquee
        self._compact_track = MarqueeLabel("Gotowe do odtwarzania", font_size=11, centered=False, parent=card)
        self._compact_track.clicked.connect(self._copy_current_track)
        layout.addWidget(self._compact_track)

        # Controls + Volume inline
        controls = QHBoxLayout()
        controls.setSpacing(6)

        self._compact_prev_btn = QPushButton(card)
        self._compact_prev_btn.setObjectName("CompactTransportBtn")
        self._compact_prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._compact_prev_btn.setToolTip("Poprzednia stacja")
        self._compact_prev_btn.clicked.connect(self.prev_station)
        controls.addWidget(self._compact_prev_btn)

        self._compact_play_btn = QPushButton(card)
        self._compact_play_btn.setObjectName("CompactPlayBtn")
        self._compact_play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._compact_play_btn.setToolTip("Odtwarzaj / Zatrzymaj")
        self._compact_play_btn.clicked.connect(self.toggle_playback)
        controls.addWidget(self._compact_play_btn)

        self._compact_next_btn = QPushButton(card)
        self._compact_next_btn.setObjectName("CompactTransportBtn")
        self._compact_next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._compact_next_btn.setToolTip("Następna stacja")
        self._compact_next_btn.clicked.connect(self.next_station)
        controls.addWidget(self._compact_next_btn)

        controls.addSpacing(8)

        self._compact_mute_btn = QPushButton(card)
        self._compact_mute_btn.setObjectName("MuteBtn")
        self._compact_mute_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._compact_mute_btn.setToolTip("Wycisz / Odcisz")
        self._compact_mute_btn.clicked.connect(self.toggle_mute)
        controls.addWidget(self._compact_mute_btn)

        self._compact_volume_slider = VolumeSlider(card)
        self._compact_volume_slider.valueChanged.connect(self._on_volume_slider_changed)
        controls.addWidget(self._compact_volume_slider, 1)

        self._compact_volume_label = QLabel("70%", card)
        self._compact_volume_label.setObjectName("VolumeLabel")
        self._compact_volume_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        controls.addWidget(self._compact_volume_label)

        layout.addLayout(controls)
        outer.addWidget(card)
        return page

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.toggle_playback)
        QShortcut(QKeySequence("M"), self, self.toggle_mute)
        QShortcut(QKeySequence("Ctrl+Up"), self, lambda: self.adjust_volume(5))
        QShortcut(QKeySequence("Ctrl+Down"), self, lambda: self.adjust_volume(-5))
        QShortcut(QKeySequence("Ctrl+Left"), self, self.prev_station)
        QShortcut(QKeySequence("Ctrl+Right"), self, self.next_station)
        QShortcut(QKeySequence("Ctrl+N"), self, self.open_add_station_dialog)
        QShortcut(QKeySequence("Ctrl+F"), self, self.open_search_stations_dialog)
        QShortcut(QKeySequence("Ctrl+M"), self, self.toggle_compact_mode)
        QShortcut(QKeySequence("Ctrl+T"), self, self.toggle_theme)
        QShortcut(QKeySequence("Ctrl+Q"), self, self.quit_completely)

    def _connect_signals(self) -> None:
        self._player.state_changed.connect(self._update_state_ui)
        self._player.metadata_changed.connect(self._on_metadata_changed)
        self._player.stream_info_changed.connect(self._on_stream_info_changed)
        self._player.error_occurred.connect(self._on_player_error)
        self._player.reconnect_status.connect(self._on_reconnect_status)

        self._cfg.stations_changed.connect(self._rebuild_station_list)

        self._tray.toggle_window_requested.connect(self.toggle_window_visibility)
        self._tray.toggle_play_requested.connect(self.toggle_playback)
        self._tray.toggle_mute_requested.connect(self.toggle_mute)
        self._tray.select_station_requested.connect(self.select_and_play_station)
        self._tray.search_stations_requested.connect(self._open_search_from_tray)
        self._tray.toggle_compact_requested.connect(self.toggle_compact_mode)
        self._tray.toggle_theme_requested.connect(self.toggle_theme)
        self._tray.quit_requested.connect(self.quit_completely)

    # ================= THEME & MODE =================

    def toggle_theme(self) -> None:
        next_theme = "light" if self._palette.is_dark else "dark"
        self._apply_theme(next_theme, save=True)

    def _apply_theme(self, theme_name: str, save: bool = True) -> None:
        self._palette = get_palette(theme_name)
        if save:
            self._cfg.config.theme = self._palette.name
            self._cfg.save_now()

        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(self._palette))

        apply_windows_titlebar_theme(self, self._palette.is_dark)

        # Aktualizacja custom widgetów
        self._full_eq.set_theme(self._palette)
        self._compact_eq.set_theme(self._palette)
        self._full_track.set_theme(self._palette)
        self._compact_track.set_theme(self._palette)

        self._refresh_icons()
        self._rebuild_station_list()

    def _refresh_icons(self) -> None:
        p = self._palette
        is_playing = self._player.state == PlaybackState.PLAYING
        app_icon = self._icon_playing if is_playing else self._icon_idle
        self._last_icon_playing = is_playing
        self.setWindowIcon(app_icon)
        self._logo_label.setPixmap(app_icon.pixmap(26, 26))

        theme_icon_name = "sun" if p.is_dark else "moon"
        theme_tip = (
            "Przełącz na motyw jasny (Ctrl+T)" if p.is_dark else "Przełącz na motyw ciemny (Ctrl+T)"
        )
        for btn in (self._theme_btn, self._compact_theme_btn):
            btn.setIcon(make_icon(theme_icon_name, p.icon_color, 18))
            btn.setIconSize(QSize(18, 18))
            btn.setToolTip(theme_tip)

        self._compact_btn.setIcon(make_icon("compact", p.icon_color, 18))
        self._compact_btn.setIconSize(QSize(18, 18))

        self._expand_btn.setIcon(make_icon("expand", p.icon_color, 17))
        self._expand_btn.setIconSize(QSize(17, 17))

        pin_color = p.accent if self._pin_btn.isChecked() else p.icon_color
        self._pin_btn.setIcon(make_icon("pin", pin_color, 17))
        self._pin_btn.setIconSize(QSize(17, 17))

        self._tray_btn.setIcon(make_icon("tray", p.icon_color, 18))
        self._tray_btn.setIconSize(QSize(18, 18))

        self._search_btn.setIcon(make_icon("search", p.icon_color, 14))
        self._search_btn.setIconSize(QSize(14, 14))

        self._prev_btn.setIcon(make_icon("prev", p.icon_color, 18))
        self._prev_btn.setIconSize(QSize(18, 18))
        self._next_btn.setIcon(make_icon("next", p.icon_color, 18))
        self._next_btn.setIconSize(QSize(18, 18))

        self._compact_prev_btn.setIcon(make_icon("prev", p.icon_color, 15))
        self._compact_prev_btn.setIconSize(QSize(15, 15))
        self._compact_next_btn.setIcon(make_icon("next", p.icon_color, 15))
        self._compact_next_btn.setIconSize(QSize(15, 15))

        self._refresh_play_icon()
        self._refresh_volume_icon()

    def _refresh_play_icon(self) -> None:
        icon_name = "stop" if self._player.is_active else "play"
        self._play_btn.setIcon(make_icon(icon_name, "#FFFFFF", 22))
        self._play_btn.setIconSize(QSize(22, 22))
        self._compact_play_btn.setIcon(make_icon(icon_name, "#FFFFFF", 16))
        self._compact_play_btn.setIconSize(QSize(16, 16))

    def _refresh_volume_icon(self) -> None:
        vol = self._cfg.config.volume
        muted = self._cfg.config.muted
        if muted or vol == 0:
            name = "volume_mute"
            color = self._palette.error_red if muted else self._palette.icon_muted
        elif vol < 50:
            name = "volume_low"
            color = self._palette.icon_color
        else:
            name = "volume_high"
            color = self._palette.icon_color

        for btn in (self._mute_btn, self._compact_mute_btn):
            btn.setIcon(make_icon(name, color, 18))
            btn.setIconSize(QSize(18, 18))

    def toggle_compact_mode(self) -> None:
        self._apply_window_mode(
            compact=not self._cfg.config.compact_mode,
            always_on_top=self._cfg.config.always_on_top,
            save=True,
        )

    def toggle_always_on_top(self) -> None:
        pinned = self._pin_btn.isChecked()
        self._apply_window_mode(
            compact=self._cfg.config.compact_mode,
            always_on_top=pinned,
            save=True,
        )

    def _apply_window_mode(
        self,
        compact: bool,
        always_on_top: bool,
        save: bool = True,
        initial: bool = False,
    ) -> None:
        if not initial and not self._cfg.config.compact_mode and compact:
            self._last_full_size = self.size()

        self._cfg.config.compact_mode = compact
        self._cfg.config.always_on_top = always_on_top
        if save:
            self._cfg.save_now()

        self._tray.set_compact_checked(compact)
        self._pin_btn.setChecked(always_on_top)

        # Ustaw flagę "Zawsze na wierzchu" w trybie kompaktowym
        want_top = compact and always_on_top
        has_top = bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        if want_top != has_top:
            was_visible = self.isVisible()
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, want_top)
            apply_windows_titlebar_theme(self, self._palette.is_dark)
            if was_visible:
                self.show()

        if compact:
            self._stack.setCurrentWidget(self._compact_page)
            self.setMinimumSize(COMPACT_SIZE)
            self.setMaximumSize(QSize(520, COMPACT_SIZE.height()))
            self.resize(COMPACT_SIZE)
        else:
            self._stack.setCurrentWidget(self._full_page)
            self.setMinimumSize(FULL_MIN_SIZE)
            self.setMaximumSize(FULL_MAX_SIZE)
            self.resize(self._last_full_size)

        self._refresh_icons()

    # ================= PLAYBACK & STATIONS =================

    def play_current_station(self) -> None:
        station = self._cfg.current_station()
        if station is None:
            return
        self._current_error = ""
        self._update_station_header()
        self._player.play(station.url, station.name)

    def toggle_playback(self) -> None:
        if self._player.is_active:
            self._player.stop()
        else:
            self.play_current_station()

    def select_and_play_station(self, index: int) -> None:
        if not (0 <= index < len(self._cfg.stations)):
            return
        self._cfg.set_current_index(index)
        self._rebuild_station_list()
        self.play_current_station()

    def prev_station(self) -> None:
        count = len(self._cfg.stations)
        if count <= 1:
            return
        new_idx = (self._cfg.config.last_station - 1) % count
        self.select_and_play_station(new_idx)

    def next_station(self) -> None:
        count = len(self._cfg.stations)
        if count <= 1:
            return
        new_idx = (self._cfg.config.last_station + 1) % count
        self.select_and_play_station(new_idx)

    def toggle_mute(self) -> None:
        new_muted = not self._cfg.config.muted
        self._cfg.config.muted = new_muted
        self._player.set_muted(new_muted)
        self._cfg.save_now()
        self._refresh_volume_icon()
        self._sync_tray()

    def adjust_volume(self, delta: int) -> None:
        new_vol = max(0, min(100, self._cfg.config.volume + delta))
        self._on_volume_slider_changed(new_vol)

    def _on_volume_slider_changed(self, value: int) -> None:
        if self._syncing_volume:
            return
        value = max(0, min(100, int(value)))
        self._cfg.config.volume = value
        if value > 0 and self._cfg.config.muted:
            self._cfg.config.muted = False
            self._player.set_muted(False)
        self._player.set_volume(value)
        self._sync_volume_controls(value, self._cfg.config.muted)
        self._cfg.schedule_save()
        self._sync_tray()

    def _sync_volume_controls(self, volume: int, muted: bool) -> None:
        self._syncing_volume = True
        try:
            self._volume_slider.setValue(volume)
            self._compact_volume_slider.setValue(volume)
            text = f"{volume}%"
            self._volume_label.setText(text)
            self._compact_volume_label.setText(text)
        finally:
            self._syncing_volume = False
        self._refresh_volume_icon()

    # ================= STATION LIST MANAGEMENT =================

    def _rebuild_station_list(self) -> None:
        self._rebuilding_list = True
        try:
            self._station_list.clear()
            stations = self._cfg.stations
            active_idx = self._cfg.config.last_station
            can_delete = len(stations) > 1

            for idx, station in enumerate(stations):
                item = QListWidgetItem(self._station_list)
                item.setData(Qt.ItemDataRole.UserRole, (station.name, station.url))
                item.setSizeHint(QSize(0, 54))

                row = StationRowWidget(
                    index=idx,
                    station=station,
                    active=(idx == active_idx),
                    can_delete=can_delete,
                    palette=self._palette,
                    parent=self._station_list,
                )
                row.edit_requested.connect(self.open_edit_station_dialog)
                row.delete_requested.connect(self.confirm_delete_station)
                self._station_list.addItem(item)
                self._station_list.setItemWidget(item, row)

                if idx == active_idx:
                    self._station_list.setCurrentItem(item)

            self._count_badge.setText(str(len(stations)))
            self._tray.update_stations(stations, active_idx)
        finally:
            self._rebuilding_list = False

    def _on_station_item_clicked(self, item: QListWidgetItem) -> None:
        row = self._station_list.row(item)
        if row < 0:
            return
        if row == self._cfg.config.last_station and self._player.is_active:
            return
        self.select_and_play_station(row)

    def _on_stations_reordered(self, *_args) -> None:
        if self._rebuilding_list:
            return
        active_station = self._cfg.current_station()
        active_key = (active_station.name, active_station.url) if active_station else None

        new_order: list[Station] = []
        new_active_idx = 0
        for row in range(self._station_list.count()):
            data = self._station_list.item(row).data(Qt.ItemDataRole.UserRole)
            if isinstance(data, tuple) and len(data) == 2:
                st = Station(name=data[0], url=data[1])
                if active_key is not None and data == active_key:
                    new_active_idx = len(new_order)
                new_order.append(st)

        if new_order:
            QTimer.singleShot(
                0, lambda: self._cfg.reorder_stations(new_order, new_active_idx)
            )

    def _open_station_context_menu(self, pos: QPoint) -> None:
        item = self._station_list.itemAt(pos)
        if item is None:
            return
        idx = self._station_list.row(item)
        if idx < 0:
            return

        menu = QMenu(self)
        play_act = QAction("Odtwórz tę stację", menu)
        play_act.triggered.connect(lambda: self.select_and_play_station(idx))
        menu.addAction(play_act)

        edit_act = QAction("Edytuj stację…", menu)
        edit_act.triggered.connect(lambda: self.open_edit_station_dialog(idx))
        menu.addAction(edit_act)

        if len(self._cfg.stations) > 1:
            menu.addSeparator()
            del_act = QAction("Usuń stację", menu)
            del_act.triggered.connect(lambda: self.confirm_delete_station(idx))
            menu.addAction(del_act)

        menu.exec(self._station_list.mapToGlobal(pos))

    def open_add_station_dialog(self) -> None:
        dlg = StationDialog(self._palette, editing=False, parent=self)
        if dlg.exec():
            name, url = dlg.station_data()
            new_idx = self._cfg.add_station(name, url)
            self.select_and_play_station(new_idx)

    def _open_search_from_tray(self) -> None:
        self.show_and_activate()
        self.open_search_stations_dialog()

    def open_search_stations_dialog(self) -> None:
        was_playing = self._player.is_active
        preview_used = False
        last_added_index: int | None = None

        existing_urls = {s.url for s in self._cfg.stations}
        dlg = StationSearchDialog(self._palette, existing_urls=existing_urls, parent=self)

        def on_preview(name: str, url: str) -> None:
            nonlocal preview_used
            preview_used = True
            self._station_title.setText(f"{name} (odsłuch)")
            self._compact_station_title.setText(name)
            self._player.play(url, name)

        def on_preview_stop() -> None:
            self._player.stop()
            self._update_station_header()

        def on_add(name: str, url: str) -> None:
            nonlocal last_added_index
            last_added_index = self._cfg.add_station(name, url)

        dlg.preview_requested.connect(on_preview)
        dlg.preview_stopped.connect(on_preview_stop)
        dlg.station_added.connect(on_add)

        dlg.exec()

        # Po zamknięciu wyszukiwarki przywróć normalny stan odtwarzacza
        if preview_used:
            if last_added_index is not None:
                self.select_and_play_station(last_added_index)
            elif was_playing:
                self.play_current_station()
            else:
                self._player.stop()
                self._update_station_header()
        else:
            self._update_station_header()

    def open_edit_station_dialog(self, index: int) -> None:
        if not (0 <= index < len(self._cfg.stations)):
            return
        st = self._cfg.stations[index]
        dlg = StationDialog(self._palette, name=st.name, url=st.url, editing=True, parent=self)
        if dlg.exec():
            name, url = dlg.station_data()
            was_current = index == self._cfg.config.last_station
            was_playing = self._player.is_active
            url_changed = url != st.url
            self._cfg.update_station(index, name, url)
            if was_current:
                self._update_station_header()
                if was_playing and url_changed:
                    self.play_current_station()
                else:
                    self._sync_tray()

    def confirm_delete_station(self, index: int) -> None:
        if len(self._cfg.stations) <= 1 or not (0 <= index < len(self._cfg.stations)):
            return
        st = self._cfg.stations[index]
        answer = QMessageBox.question(
            self,
            "Usuń stację",
            f"Czy na pewno usunąć stację „{st.name}”?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        was_current = index == self._cfg.config.last_station
        was_playing = self._player.is_active
        self._cfg.remove_station(index)
        self._update_station_header()
        if was_current and was_playing:
            self.play_current_station()
        else:
            self._sync_tray()

    # ================= PLAYER STATE & METADATA UI =================

    def _update_station_header(self) -> None:
        station = self._cfg.current_station()
        name = station.name if station else APP_NAME
        self._station_title.setText(name)
        self._compact_station_title.setText(name)

    def _update_state_ui(self, state: PlaybackState) -> None:
        status_map = {
            PlaybackState.PLAYING: ("● NA ŻYWO", "playing"),
            PlaybackState.CONNECTING: ("ŁĄCZENIE…", "connecting"),
            PlaybackState.BUFFERING: ("BUFOROWANIE…", "buffering"),
            PlaybackState.RECONNECTING: ("PONAWIANIE…", "reconnecting"),
            PlaybackState.ERROR: ("BŁĄD POŁĄCZENIA", "error"),
            PlaybackState.STOPPED: ("ZATRZYMANO", "stopped"),
        }
        label_text, state_prop = status_map[state]
        self._status_pill.setText(label_text)
        if self._status_pill.property("state") != state_prop:
            self._status_pill.setProperty("state", state_prop)
            self._status_pill.style().unpolish(self._status_pill)
            self._status_pill.style().polish(self._status_pill)

        self._full_eq.set_state(state)
        self._compact_eq.set_state(state)
        self._refresh_play_icon()

        # Aktualizuj ikonę okna tylko przy realnej zmianie stanu PLAYING
        is_playing = state == PlaybackState.PLAYING
        if self._last_icon_playing != is_playing:
            self._last_icon_playing = is_playing
            app_icon = self._icon_playing if is_playing else self._icon_idle
            self.setWindowIcon(app_icon)
            self._logo_label.setPixmap(app_icon.pixmap(26, 26))

        self._refresh_track_labels()
        self._sync_tray()

    def _on_metadata_changed(self, title: str) -> None:
        self._current_track = title
        self._refresh_track_labels()
        self._sync_tray()

    def _on_stream_info_changed(self, badge: str) -> None:
        self._bitrate_pill.setText(badge)
        self._bitrate_pill.setVisible(bool(badge))

    def _on_reconnect_status(self, attempt: int, max_attempts: int) -> None:
        self._status_pill.setText(f"PONAWIANIE ({attempt}/{max_attempts})…")

    def _on_player_error(self, message: str) -> None:
        self._current_error = message
        self._refresh_track_labels()

    def _refresh_track_labels(self) -> None:
        state = self._player.state
        if state == PlaybackState.ERROR:
            text = self._current_error or "Nie udało się połączyć ze stacją"
            self._full_track.set_text(text, placeholder=True, copyable=False)
            self._compact_track.set_text(text, placeholder=True, copyable=False)
            return

        if self._current_track and state in (PlaybackState.PLAYING, PlaybackState.BUFFERING):
            self._full_track.set_text(self._current_track, placeholder=False, copyable=True)
            self._compact_track.set_text(self._current_track, placeholder=False, copyable=True)
            return

        fallback_map = {
            PlaybackState.STOPPED: "Kliknij Play, aby uruchomić strumień",
            PlaybackState.CONNECTING: "Łączenie ze stacją…",
            PlaybackState.BUFFERING: "Buforowanie dźwięku…",
            PlaybackState.RECONNECTING: "Próba wznowienia połączenia…",
            PlaybackState.PLAYING: "Transmisja na żywo (brak metadanych utworu)",
        }
        placeholder = fallback_map.get(state, "")
        self._full_track.set_text(placeholder, placeholder=True, copyable=False)
        self._compact_track.set_text(placeholder, placeholder=True, copyable=False)

    def _copy_current_track(self) -> None:
        if not self._current_track:
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self._current_track)
            self._copy_hint.setVisible(True)
            self._copy_feedback_timer.start()

    def _hide_copy_feedback(self) -> None:
        self._copy_hint.setVisible(False)

    def _sync_tray(self) -> None:
        station = self._cfg.current_station()
        station_name = station.name if station else APP_NAME
        self._tray.update_state(
            state=self._player.state,
            station_name=station_name,
            track_title=self._current_track,
            muted=self._cfg.config.muted,
        )

    # ================= WINDOW & TRAY LIFECYCLE =================

    def show_and_activate(self) -> None:
        self.setWindowState(
            (self.windowState() & ~Qt.WindowState.WindowMinimized) | Qt.WindowState.WindowActive
        )
        self.show()
        self.raise_()
        self.activateWindow()
        apply_windows_titlebar_theme(self, self._palette.is_dark)
        self._tray.update_window_visible(True)

    def hide_to_tray(self, show_hint: bool = False) -> None:
        self._save_window_position()
        self.hide()
        self._tray.update_window_visible(False)
        if show_hint and not self._tray_hint_shown and self._tray.supportsMessages():
            self._tray_hint_shown = True
            self._tray.showMessage(
                APP_NAME,
                "Aplikacja działa w zasobniku systemowym. Kliknij ikonę, aby przywrócić okno.",
                self._icon_playing if self._player.state == PlaybackState.PLAYING else self._icon_idle,
                2500,
            )

    def toggle_window_visibility(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide_to_tray(show_hint=False)
        else:
            self.show_and_activate()

    def quit_completely(self) -> None:
        self._force_quit = True
        self._save_window_position()
        self._cfg.save_now()
        self._player.shutdown()
        self._tray.hide()
        QApplication.quit()

    def _save_window_position(self) -> None:
        if self.isVisible() and not self.isMinimized():
            pos = self.pos()
            self._cfg.config.window_pos = [pos.x(), pos.y()]

    def _restore_window_position(self) -> None:
        saved = self._cfg.config.window_pos
        if not saved:
            return
        x, y = saved
        # Upewnij się, że okno mieści się na jednym z dostępnych ekranów
        for screen in QGuiApplication.screens():
            avail = screen.availableGeometry()
            if avail.contains(QPoint(x + 40, y + 40)):
                self.move(x, y)
                return

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._force_quit:
            event.accept()
            return
        event.ignore()
        self.hide_to_tray(show_hint=True)

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.WindowStateChange and self.isMinimized():
            QTimer.singleShot(0, lambda: self.hide_to_tray(show_hint=False))
        super().changeEvent(event)
