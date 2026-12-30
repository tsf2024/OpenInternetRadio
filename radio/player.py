"""Silnik odtwarzania radia internetowego oparty na PyQt6 QtMultimedia (FFmpeg) + lokalny bufor ICY."""

from __future__ import annotations

from enum import Enum

from PyQt6.QtCore import QObject, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QAudio, QAudioOutput, QMediaMetaData, QMediaPlayer

from radio.metadata import clean_track_title, resolve_playlist_url
from radio.stream_relay import BufferedStreamRelay


class PlaybackState(Enum):
    STOPPED = "stopped"
    CONNECTING = "connecting"
    BUFFERING = "buffering"
    PLAYING = "playing"
    RECONNECTING = "reconnecting"
    ERROR = "error"


class _PlaylistResolverThread(QThread):
    resolved = pyqtSignal(str, str)  # (original_url, resolved_url)

    def __init__(self, url: str, parent: QObject | None = None):
        super().__init__(parent)
        self._url = url

    def run(self) -> None:
        final_url = resolve_playlist_url(self._url)
        if not self.isInterruptionRequested():
            self.resolved.emit(self._url, final_url)


class RadioPlayer(QObject):
    """Lekki, asynchroniczny odtwarzacz strumieni radiowych z buforem ICY i auto-reconnect."""

    state_changed = pyqtSignal(PlaybackState)
    metadata_changed = pyqtSignal(str)       # aktualny utwór (pusty = brak danych)
    stream_info_changed = pyqtSignal(str)    # np. "128 kbps · MP3"
    error_occurred = pyqtSignal(str)
    reconnect_status = pyqtSignal(int, int)  # (próba, maksimum)

    RECONNECT_DELAYS_MS = (2000, 4000, 8000, 12000, 15000)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)

        self._audio_output = QAudioOutput(self)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio_output)

        self._state = PlaybackState.STOPPED
        self._current_url = ""
        self._resolved_url = ""
        self._station_name = ""
        self._volume = 70
        self._muted = False
        self._user_stopped = True
        self._switching = False
        self._reconnect_attempt = 0

        self._icy_title = ""
        self._qt_title = ""
        self._last_emitted_title = ""
        self._stream_badge = ""

        self._relay: BufferedStreamRelay | None = None
        self._resolver_thread: _PlaylistResolverThread | None = None

        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.setSingleShot(True)
        self._reconnect_timer.timeout.connect(self._perform_reconnect)

        self._stable_timer = QTimer(self)
        self._stable_timer.setSingleShot(True)
        self._stable_timer.setInterval(6000)
        self._stable_timer.timeout.connect(self._reset_reconnect_counter)

        # Podpięcie sygnałów QMediaPlayer
        self._player.playbackStateChanged.connect(self._on_qt_playback_state)
        self._player.mediaStatusChanged.connect(self._on_qt_media_status)
        self._player.metaDataChanged.connect(self._on_qt_metadata)
        self._player.errorOccurred.connect(self._on_qt_error)

        self.set_volume(self._volume)
        self.set_muted(self._muted)

    # ================= PUBLIC API =================

    @property
    def state(self) -> PlaybackState:
        return self._state

    @property
    def is_active(self) -> bool:
        return self._state in (
            PlaybackState.CONNECTING,
            PlaybackState.BUFFERING,
            PlaybackState.PLAYING,
            PlaybackState.RECONNECTING,
        )

    @property
    def volume(self) -> int:
        return self._volume

    @property
    def muted(self) -> bool:
        return self._muted

    def play(self, url: str, station_name: str = "") -> None:
        url = url.strip()
        if not url:
            return

        self._switching = True
        try:
            self._user_stopped = True
            self._reconnect_timer.stop()
            self._stable_timer.stop()
            self._reconnect_attempt = 0
            self._stop_transport()

            self._current_url = url
            self._resolved_url = url
            self._station_name = station_name.strip()
            self._user_stopped = False

            self._reset_metadata()
            self._set_state(PlaybackState.CONNECTING)
        finally:
            self._switching = False

        lower = url.lower().split("?", 1)[0]
        if lower.endswith((".pls", ".m3u")):
            self._resolver_thread = _PlaylistResolverThread(url, self)
            self._resolver_thread.resolved.connect(self._on_playlist_resolved)
            self._resolver_thread.start()
        else:
            self._start_stream(url)

    def stop(self) -> None:
        self._user_stopped = True
        self._reconnect_timer.stop()
        self._stable_timer.stop()
        self._reconnect_attempt = 0
        self._stop_transport()
        self._reset_metadata()
        self._set_state(PlaybackState.STOPPED)

    def set_volume(self, volume: int) -> None:
        self._volume = max(0, min(100, int(volume)))
        linear = QAudio.convertVolume(
            self._volume / 100.0,
            QAudio.VolumeScale.LogarithmicVolumeScale,
            QAudio.VolumeScale.LinearVolumeScale,
        )
        self._audio_output.setVolume(float(linear))

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)
        self._audio_output.setMuted(self._muted)

    def shutdown(self) -> None:
        """Bezpieczne zamknięcie odtwarzacza i wątków tła przy wyjściu z aplikacji."""
        self.stop()
        if self._resolver_thread is not None:
            self._resolver_thread.wait(800)

    # ================= INTERNAL =================

    def _set_state(self, new_state: PlaybackState) -> None:
        if self._state != new_state:
            self._state = new_state
            self.state_changed.emit(new_state)

    def _reset_metadata(self) -> None:
        self._icy_title = ""
        self._qt_title = ""
        self._last_emitted_title = ""
        self._stream_badge = ""
        self.metadata_changed.emit("")
        self.stream_info_changed.emit("")

    def _stop_relay(self) -> None:
        if self._relay is not None:
            relay = self._relay
            self._relay = None
            for sig in (
                relay.ready,
                relay.fallback_direct,
                relay.metadata_changed,
                relay.stream_info,
                relay.failed,
            ):
                try:
                    sig.disconnect()
                except TypeError:
                    pass
            relay.stop()
            relay.deleteLater()

    def _stop_transport(self) -> None:
        self._player.stop()
        self._player.setSource(QUrl())
        self._stop_relay()

        if self._resolver_thread is not None:
            resolver = self._resolver_thread
            self._resolver_thread = None
            resolver.requestInterruption()
            try:
                resolver.resolved.disconnect()
            except TypeError:
                pass
            resolver.finished.connect(resolver.deleteLater)

    def _on_playlist_resolved(self, original_url: str, resolved_url: str) -> None:
        if self._user_stopped or original_url != self._current_url:
            return
        self._resolved_url = resolved_url
        self._start_stream(resolved_url)

    def _start_stream(self, url: str) -> None:
        self._switching = True
        try:
            self._stop_relay()
            self._player.stop()
            self._player.setSource(QUrl())
        finally:
            self._switching = False

        relay = BufferedStreamRelay(url, parent=self)
        relay.ready.connect(self._on_relay_ready)
        relay.fallback_direct.connect(self._on_relay_fallback)
        relay.metadata_changed.connect(self._on_icy_metadata)
        relay.stream_info.connect(self._on_stream_badge)
        relay.failed.connect(self._on_relay_failed)
        self._relay = relay
        relay.start()

    def _on_relay_ready(self, local_url: str) -> None:
        if self._user_stopped:
            return
        self._start_qt_player(local_url)

    def _on_relay_fallback(self, direct_url: str) -> None:
        """Dla strumieni HLS (.m3u8) oddajemy pełną obsługę bezpośrednio FFmpeg."""
        if self._user_stopped:
            return
        self._stop_relay()
        self._start_qt_player(direct_url)

    def _on_relay_failed(self, reason: str) -> None:
        if self._user_stopped:
            return
        self._schedule_reconnect(reason)

    def _start_qt_player(self, url: str) -> None:
        self._player.setSource(QUrl(url))
        self.set_volume(self._volume)
        self.set_muted(self._muted)
        self._player.play()

    # ================= QT MULTIMEDIA HANDLERS =================

    def _on_qt_playback_state(self, qt_state: QMediaPlayer.PlaybackState) -> None:
        if self._user_stopped or self._switching:
            if self._user_stopped:
                self._set_state(PlaybackState.STOPPED)
            return

        if qt_state == QMediaPlayer.PlaybackState.PlayingState:
            status = self._player.mediaStatus()
            if status in (
                QMediaPlayer.MediaStatus.BufferedMedia,
                QMediaPlayer.MediaStatus.LoadedMedia,
            ):
                self._set_state(PlaybackState.PLAYING)
                self._stable_timer.start()
            elif self._state not in (PlaybackState.PLAYING, PlaybackState.RECONNECTING):
                self._set_state(PlaybackState.BUFFERING)
        elif qt_state == QMediaPlayer.PlaybackState.StoppedState:
            if not self._user_stopped and not self._reconnect_timer.isActive():
                if self._state not in (PlaybackState.ERROR, PlaybackState.CONNECTING):
                    self._schedule_reconnect("Strumień został przerwany")

    def _on_qt_media_status(self, status: QMediaPlayer.MediaStatus) -> None:
        if self._user_stopped or self._switching:
            return

        if status == QMediaPlayer.MediaStatus.LoadingMedia:
            if self._state != PlaybackState.RECONNECTING:
                self._set_state(PlaybackState.CONNECTING)
        elif status in (
            QMediaPlayer.MediaStatus.BufferingMedia,
            QMediaPlayer.MediaStatus.StalledMedia,
        ):
            self._set_state(PlaybackState.BUFFERING)
        elif status == QMediaPlayer.MediaStatus.BufferedMedia:
            if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                self._set_state(PlaybackState.PLAYING)
                self._stable_timer.start()
        elif status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._schedule_reconnect("Zakończono strumień — ponawianie")
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self._schedule_reconnect("Nieobsługiwany lub niedostępny strumień")

    def _on_qt_error(self, error: QMediaPlayer.Error, error_string: str) -> None:
        if self._user_stopped or self._switching or error == QMediaPlayer.Error.NoError:
            return
        msg = error_string.strip() or "Błąd odtwarzania strumienia"
        self._schedule_reconnect(msg)

    def _schedule_reconnect(self, reason: str) -> None:
        if self._user_stopped or not self._resolved_url:
            return
        if self._reconnect_timer.isActive():
            return

        self._stable_timer.stop()
        self._stop_relay()

        if self._reconnect_attempt >= len(self.RECONNECT_DELAYS_MS):
            self._player.stop()
            self._set_state(PlaybackState.ERROR)
            self.error_occurred.emit(reason)
            return

        delay = self.RECONNECT_DELAYS_MS[self._reconnect_attempt]
        self._reconnect_attempt += 1
        self._set_state(PlaybackState.RECONNECTING)
        self.reconnect_status.emit(self._reconnect_attempt, len(self.RECONNECT_DELAYS_MS))
        self._reconnect_timer.start(delay)

    def _perform_reconnect(self) -> None:
        if self._user_stopped or not self._resolved_url:
            return
        self._start_stream(self._resolved_url)

    def _reset_reconnect_counter(self) -> None:
        self._reconnect_attempt = 0

    # ================= METADATA MERGING =================

    def _on_stream_badge(self, badge: str) -> None:
        if self._user_stopped:
            return
        if badge and badge != self._stream_badge:
            self._stream_badge = badge
            self.stream_info_changed.emit(badge)

    def _on_qt_metadata(self) -> None:
        if self._user_stopped:
            return

        md = self._player.metaData()
        title = clean_track_title(md.stringValue(QMediaMetaData.Key.Title))
        artist = clean_track_title(
            md.stringValue(QMediaMetaData.Key.ContributingArtist)
            or md.stringValue(QMediaMetaData.Key.AlbumArtist)
            or md.stringValue(QMediaMetaData.Key.Author)
        )

        combined = ""
        if artist and title and artist.lower() not in title.lower():
            combined = f"{artist} — {title}"
        elif title:
            combined = title

        if combined and self._station_name and combined.lower() == self._station_name.lower():
            combined = ""

        if combined:
            self._qt_title = combined
            self._emit_best_metadata()

        # Jeśli ICY nie podało bitrate (np. tylko "MP3"), uzupełnij z FFmpeg
        if "kbps" not in self._stream_badge:
            bitrate_val = md.value(QMediaMetaData.Key.AudioBitRate)
            codec_str = md.stringValue(QMediaMetaData.Key.AudioCodec).strip()
            parts: list[str] = []
            if isinstance(bitrate_val, (int, float)) and bitrate_val > 0:
                kbps = int(round(bitrate_val / 1000)) if bitrate_val > 1000 else int(bitrate_val)
                parts.append(f"{kbps} kbps")
            if self._stream_badge and "kbps" not in self._stream_badge:
                parts.append(self._stream_badge)
            elif codec_str:
                short_codec = codec_str.split()[0].upper()
                if len(short_codec) <= 8:
                    parts.append(short_codec)
            if parts:
                new_badge = " · ".join(parts)
                if new_badge != self._stream_badge:
                    self._stream_badge = new_badge
                    self.stream_info_changed.emit(self._stream_badge)

    def _on_icy_metadata(self, title: str) -> None:
        if self._user_stopped:
            return

        cleaned = clean_track_title(title)
        if cleaned and self._station_name and cleaned.lower() == self._station_name.lower():
            cleaned = ""

        if cleaned != self._icy_title:
            self._icy_title = cleaned
            self._emit_best_metadata()

    def _emit_best_metadata(self) -> None:
        best = self._icy_title or self._qt_title
        if best != self._last_emitted_title:
            self._last_emitted_title = best
            self.metadata_changed.emit(best)
