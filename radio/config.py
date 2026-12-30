"""Zarządzanie konfiguracją aplikacji i listą stacji w formacie JSON."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, QTimer, pyqtSignal


def get_default_config_path(app_root: Path | None = None) -> Path:
    """
    Zwraca właściwą ścieżkę pliku config.json:
    - tryb źródłowy (python main.py): katalog główny projektu,
    - wersja portable (.exe z plikiem portable.flag obok): katalog obok .exe,
    - wersja zainstalowana (Setup.exe): %APPDATA%\\InternetRadio\\config.json.
    """
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        if (exe_dir / "portable.flag").exists():
            return exe_dir / "config.json"
        appdata = os.environ.get("APPDATA")
        cfg_dir = (Path(appdata) / "InternetRadio") if appdata else (Path.home() / ".internet_radio")
        cfg_dir.mkdir(parents=True, exist_ok=True)
        return cfg_dir / "config.json"

    base = app_root if app_root is not None else Path(__file__).resolve().parent.parent
    return base / "config.json"


DEFAULT_STATIONS = [
    {"name": "Radio 357", "url": "https://stream.radio357.pl/"},
    {"name": "Radio RAM", "url": "http://stream4.nadaje.com:9220/ram"},
    {"name": "Radio Wrocław", "url": "http://stream4.nadaje.com:9240/prw"},
]


@dataclass
class Station:
    name: str
    url: str

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name.strip(), "url": self.url.strip()}

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Station | None":
        if not isinstance(raw, dict):
            return None
        name = str(raw.get("name", "")).strip()
        url = str(raw.get("url", "")).strip()
        if not name or not url:
            return None
        return cls(name=name, url=url)


@dataclass
class AppConfig:
    volume: int = 70
    muted: bool = False
    autoplay: bool = True
    stations: list[Station] = field(default_factory=list)
    last_station: int = 0
    theme: str = "dark"
    compact_mode: bool = False
    always_on_top: bool = False
    window_pos: list[int] | None = None

    def normalized(self) -> "AppConfig":
        self.volume = max(0, min(100, int(self.volume)))
        self.muted = bool(self.muted)
        self.autoplay = bool(self.autoplay)
        if not self.stations:
            self.stations = [Station(s["name"], s["url"]) for s in DEFAULT_STATIONS]
        if self.last_station < 0 or self.last_station >= len(self.stations):
            self.last_station = 0
        if self.theme not in ("dark", "light"):
            self.theme = "dark"
        self.compact_mode = bool(self.compact_mode)
        self.always_on_top = bool(self.always_on_top)
        if self.window_pos is not None:
            if (
                not isinstance(self.window_pos, list)
                or len(self.window_pos) != 2
                or not all(isinstance(v, (int, float)) for v in self.window_pos)
            ):
                self.window_pos = None
            else:
                self.window_pos = [int(self.window_pos[0]), int(self.window_pos[1])]
        return self

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "volume": self.volume,
            "muted": self.muted,
            "autoplay": self.autoplay,
            "stations": [s.to_dict() for s in self.stations],
            "last_station": self.last_station,
            "theme": self.theme,
            "compact_mode": self.compact_mode,
            "always_on_top": self.always_on_top,
        }
        if self.window_pos is not None:
            data["window_pos"] = self.window_pos
        return data

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "AppConfig":
        stations: list[Station] = []
        raw_stations = raw.get("stations")
        if isinstance(raw_stations, list):
            for item in raw_stations:
                st = Station.from_dict(item)
                if st is not None:
                    stations.append(st)

        try:
            volume = int(raw.get("volume", 70))
        except (TypeError, ValueError):
            volume = 70

        try:
            last_station = int(raw.get("last_station", 0))
        except (TypeError, ValueError):
            last_station = 0

        cfg = cls(
            volume=volume,
            muted=bool(raw.get("muted", False)),
            autoplay=bool(raw.get("autoplay", True)),
            stations=stations,
            last_station=last_station,
            theme=str(raw.get("theme", "dark")),
            compact_mode=bool(raw.get("compact_mode", False)),
            always_on_top=bool(raw.get("always_on_top", False)),
            window_pos=raw.get("window_pos"),
        )
        return cfg.normalized()


class ConfigManager(QObject):
    """Bezpieczny menedżer konfiguracji z atomowym zapisem i debounce."""

    stations_changed = pyqtSignal()

    def __init__(self, path: str | Path = "config.json", parent: QObject | None = None):
        super().__init__(parent)
        self.path = Path(path)
        self.config = self._load()

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(350)
        self._save_timer.timeout.connect(self.save_now)

    def _load(self) -> AppConfig:
        if self.path.exists():
            try:
                text = self.path.read_text(encoding="utf-8")
                data = json.loads(text)
                if isinstance(data, dict):
                    return AppConfig.from_dict(data)
            except (OSError, json.JSONDecodeError):
                pass
        return AppConfig().normalized()

    def schedule_save(self) -> None:
        """Opóźniony zapis (np. podczas przesuwania suwaka głośności)."""
        self._save_timer.start()

    def save_now(self) -> None:
        """Natychmiastowy, atomowy zapis konfiguracji na dysk."""
        self._save_timer.stop()
        self.config.normalized()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(".json.tmp")
        try:
            payload = json.dumps(self.config.to_dict(), ensure_ascii=False, indent=2)
            tmp_path.write_text(payload + "\n", encoding="utf-8")
            os.replace(tmp_path, self.path)
        except OSError:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass

    @property
    def stations(self) -> list[Station]:
        return self.config.stations

    def current_station(self) -> Station | None:
        if not self.config.stations:
            return None
        idx = max(0, min(self.config.last_station, len(self.config.stations) - 1))
        self.config.last_station = idx
        return self.config.stations[idx]

    def set_current_index(self, index: int) -> None:
        if 0 <= index < len(self.config.stations):
            self.config.last_station = index
            self.save_now()

    def add_station(self, name: str, url: str) -> int:
        station = Station(name=name.strip(), url=url.strip())
        self.config.stations.append(station)
        self.save_now()
        self.stations_changed.emit()
        return len(self.config.stations) - 1

    def update_station(self, index: int, name: str, url: str) -> None:
        if 0 <= index < len(self.config.stations):
            self.config.stations[index] = Station(name=name.strip(), url=url.strip())
            self.save_now()
            self.stations_changed.emit()

    def remove_station(self, index: int) -> None:
        if 0 <= index < len(self.config.stations) and len(self.config.stations) > 1:
            self.config.stations.pop(index)
            if self.config.last_station >= len(self.config.stations):
                self.config.last_station = len(self.config.stations) - 1
            elif index < self.config.last_station:
                self.config.last_station -= 1
            self.save_now()
            self.stations_changed.emit()

    def reorder_stations(self, new_order: list[Station], active_index: int) -> None:
        if not new_order:
            return
        self.config.stations = new_order
        self.config.last_station = max(0, min(active_index, len(new_order) - 1))
        self.save_now()
        self.stations_changed.emit()
