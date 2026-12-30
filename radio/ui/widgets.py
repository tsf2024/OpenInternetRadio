"""Niestandardowe widgety UI: animowany equalizer, przewijany tekst (marquee), suwak głośności, wiersz stacji."""

from __future__ import annotations

import math
from urllib.parse import urlparse

from PyQt6.QtCore import QEvent, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QMouseEvent, QPainter, QWheelEvent
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from radio.config import Station
from radio.player import PlaybackState
from radio.ui.icons import make_icon
from radio.ui.styles import DARK_PALETTE, ThemePalette


class LiveEqualizer(QWidget):
    """Lekki, 4-słupkowy wskaźnik audio; zatrzymuje animację, gdy okno jest ukryte (0% CPU w trayu)."""

    def __init__(self, width: int = 22, height: int = 16, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self._state = PlaybackState.STOPPED
        self._palette: ThemePalette = DARK_PALETTE
        self._phase = 0.0
        self._heights = [0.22, 0.32, 0.26, 0.20]

        self._timer = QTimer(self)
        self._timer.setInterval(85)
        self._timer.timeout.connect(self._tick)

    def set_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_state(self, state: PlaybackState) -> None:
        self._state = state
        self._sync_timer()
        self.update()

    def _sync_timer(self) -> None:
        should_run = self.isVisible() and self._state in (
            PlaybackState.PLAYING,
            PlaybackState.CONNECTING,
            PlaybackState.BUFFERING,
            PlaybackState.RECONNECTING,
        )
        if should_run:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            self._heights = [0.22, 0.30, 0.24, 0.18]

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def _tick(self) -> None:
        self._phase += 0.24
        if self._state == PlaybackState.PLAYING:
            speeds = (1.0, 1.45, 0.85, 1.25)
            offsets = (0.0, 1.3, 2.5, 4.1)
            self._heights = [
                0.22 + 0.76 * (0.5 + 0.5 * math.sin(self._phase * sp + off))
                for sp, off in zip(speeds, offsets)
            ]
        else:
            # Delikatne pulsowanie podczas łączenia/buforowania
            pulse = 0.28 + 0.28 * (0.5 + 0.5 * math.sin(self._phase * 0.7))
            self._heights = [pulse, pulse * 1.1, pulse * 0.9, pulse * 0.8]
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self._state == PlaybackState.PLAYING:
            color = QColor(self._palette.accent)
        elif self._state in (
            PlaybackState.CONNECTING,
            PlaybackState.BUFFERING,
            PlaybackState.RECONNECTING,
        ):
            color = QColor(self._palette.warn_amber)
        elif self._state == PlaybackState.ERROR:
            color = QColor(self._palette.error_red)
        else:
            color = QColor(self._palette.text_muted)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)

        count = len(self._heights)
        gap = 2.5
        bar_w = max(2.5, (self.width() - gap * (count - 1)) / count)
        h = float(self.height())

        for i, level in enumerate(self._heights):
            bar_h = max(3.0, h * min(1.0, level))
            x = i * (bar_w + gap)
            y = h - bar_h
            p.drawRoundedRect(QRectF(x, y, bar_w, bar_h), bar_w / 2.0, bar_w / 2.0)

        p.end()


class MarqueeLabel(QWidget):
    """Płynnie przewijana etykieta utworu z możliwością kliknięcia (kopiowanie do schowka)."""

    clicked = pyqtSignal()

    def __init__(
        self,
        text: str = "",
        font_size: int = 13,
        centered: bool = False,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._text = text
        self._placeholder = False
        self._copyable = False
        self._centered = centered
        self._palette: ThemePalette = DARK_PALETTE
        self._offset = 0.0
        self._pause_ticks = 0
        self._gap = 48

        f = QFont("Segoe UI", font_size)
        f.setWeight(QFont.Weight.Medium)
        self.setFont(f)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(QFontMetrics(f).height() + 6)

        self._timer = QTimer(self)
        self._timer.setInterval(45)
        self._timer.timeout.connect(self._step)

    def set_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_text(self, text: str, placeholder: bool = False, copyable: bool = False) -> None:
        if text == self._text and placeholder == self._placeholder and copyable == self._copyable:
            return
        self._text = text
        self._placeholder = placeholder
        self._copyable = copyable
        self._offset = 0.0
        self._pause_ticks = 40  # ~1.8 s pauzy przed startem przewijania
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if copyable else Qt.CursorShape.ArrowCursor
        )
        self.setToolTip("Kliknij, aby skopiować tytuł utworu" if copyable else "")
        self._sync_timer()
        self.update()

    def text(self) -> str:
        return self._text

    def _needs_scroll(self) -> bool:
        if not self._text:
            return False
        fm = QFontMetrics(self.font())
        return fm.horizontalAdvance(self._text) > max(10, self.width() - 4)

    def _sync_timer(self) -> None:
        if self.isVisible() and self._needs_scroll():
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            self._offset = 0.0

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sync_timer()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def _step(self) -> None:
        if not self._needs_scroll():
            self._timer.stop()
            self._offset = 0.0
            self.update()
            return

        if self._pause_ticks > 0:
            self._pause_ticks -= 1
            return

        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(self._text)
        cycle = text_w + self._gap
        self._offset += 1.45
        if self._offset >= cycle:
            self._offset = 0.0
            self._pause_ticks = 40
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._copyable:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setFont(self.font())

        color_hex = self._palette.text_muted if self._placeholder else self._palette.text_secondary
        p.setPen(QColor(color_hex))

        fm = QFontMetrics(self.font())
        y = int((self.height() + fm.ascent() - fm.descent()) / 2)

        if not self._needs_scroll():
            text_w = fm.horizontalAdvance(self._text)
            x = max(0, int((self.width() - text_w) / 2)) if self._centered else 0
            p.drawText(x, y, self._text)
        else:
            text_w = fm.horizontalAdvance(self._text)
            x1 = -int(self._offset)
            x2 = x1 + text_w + self._gap
            p.drawText(x1, y, self._text)
            if x2 < self.width():
                p.drawText(x2, y, self._text)

        p.end()


class VolumeSlider(QSlider):
    """Suwak głośności z natychmiastowym skokiem po kliknięciu i obsługą rolki myszy."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setRange(0, 100)
        self.setSingleStep(2)
        self.setPageStep(5)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            val = QStyle.sliderValueFromPosition(
                self.minimum(),
                self.maximum(),
                int(event.position().x()),
                self.width(),
            )
            self.setValue(val)
            event.accept()
        super().mousePressEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        step = 5 if delta > 0 else -5
        self.setValue(max(0, min(100, self.value() + step)))
        event.accept()


class StationRowWidget(QWidget):
    """Nowoczesny wiersz na liście stacji z podglądem hosta i dyskretnymi akcjami Edytuj/Usuń."""

    edit_requested = pyqtSignal(int)
    delete_requested = pyqtSignal(int)

    def __init__(
        self,
        index: int,
        station: Station,
        active: bool,
        can_delete: bool,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._index = index
        self._active = active
        self._palette = palette

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 8, 8)
        layout.setSpacing(10)

        # Pasek akcentu po lewej dla aktywnej stacji
        self._indicator = QWidget(self)
        self._indicator.setFixedSize(4, 24)
        self._apply_indicator_style()
        layout.addWidget(self._indicator)

        # Tekst: nazwa + domena
        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)

        self._name_label = QLabel(station.name, self)
        self._name_label.setObjectName("StationRowName")
        self._name_label.setProperty("active", "true" if active else "false")
        text_col.addWidget(self._name_label)

        host = self._extract_host(station.url)
        self._host_label = QLabel(host, self)
        self._host_label.setObjectName("StationRowHost")
        text_col.addWidget(self._host_label)

        layout.addLayout(text_col, 1)

        # Akcje Edytuj / Usuń
        self._edit_btn = QPushButton(self)
        self._edit_btn.setObjectName("RowActionBtn")
        self._edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._edit_btn.setToolTip("Edytuj stację")
        self._edit_btn.setIcon(make_icon("edit", palette.icon_muted, 15))
        self._edit_btn.setIconSize(QSize(15, 15))
        self._edit_btn.clicked.connect(lambda: self.edit_requested.emit(self._index))
        layout.addWidget(self._edit_btn)

        self._delete_btn = QPushButton(self)
        self._delete_btn.setObjectName("RowActionBtn")
        self._delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._delete_btn.setToolTip(
            "Usuń stację" if can_delete else "Musisz zachować przynajmniej jedną stację"
        )
        self._delete_btn.setEnabled(can_delete)
        self._delete_btn.setIcon(make_icon("trash", palette.icon_muted, 15))
        self._delete_btn.setIconSize(QSize(15, 15))
        self._delete_btn.clicked.connect(lambda: self.delete_requested.emit(self._index))
        layout.addWidget(self._delete_btn)

    def _apply_indicator_style(self) -> None:
        bg = self._palette.accent if self._active else "transparent"
        self._indicator.setStyleSheet(f"background-color: {bg}; border-radius: 2px;")

    @staticmethod
    def _extract_host(url: str) -> str:
        try:
            parsed = urlparse(url)
            host = parsed.netloc or url
            path = parsed.path if parsed.path and parsed.path != "/" else ""
            summary = f"{host}{path}"
            return summary if len(summary) <= 38 else summary[:35] + "…"
        except Exception:
            return url

    def enterEvent(self, event: QEvent) -> None:
        self._edit_btn.setIcon(make_icon("edit", self._palette.icon_color, 15))
        if self._delete_btn.isEnabled():
            self._delete_btn.setIcon(make_icon("trash", self._palette.error_red, 15))
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._edit_btn.setIcon(make_icon("edit", self._palette.icon_muted, 15))
        self._delete_btn.setIcon(make_icon("trash", self._palette.icon_muted, 15))
        super().leaveEvent(event)
