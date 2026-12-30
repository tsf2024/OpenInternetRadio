"""Klient otwartego katalogu Radio Browser API (bez klucza API, z fallbackiem serwerów)."""

from __future__ import annotations

import json
import ssl
import urllib.parse
import urllib.request
from dataclasses import dataclass

from PyQt6.QtCore import QThread, pyqtSignal

from radio.metadata import USER_AGENT


API_MIRRORS = (
    "https://de1.api.radio-browser.info",
    "https://de2.api.radio-browser.info",
    "https://nl1.api.radio-browser.info",
    "https://at1.api.radio-browser.info",
)


@dataclass(frozen=True)
class DirectoryStation:
    name: str
    url: str
    country: str = ""
    countrycode: str = ""
    tags: str = ""
    codec: str = ""
    bitrate: int = 0
    votes: int = 0
    clickcount: int = 0

    @property
    def details_line(self) -> str:
        parts: list[str] = []
        if self.bitrate > 0:
            parts.append(f"{self.bitrate} kbps")
        if self.codec:
            parts.append(self.codec.upper())
        if self.tags:
            clean_tags = [t.strip() for t in self.tags.split(",") if t.strip()][:3]
            if clean_tags:
                parts.append(", ".join(clean_tags))
        if self.country:
            parts.append(self.country)
        return " · ".join(parts) if parts else self.url


def search_radio_browser(
    query: str = "",
    countrycode: str = "PL",
    tag: str = "",
    limit: int = 40,
    timeout: float = 8.0,
) -> list[DirectoryStation]:
    """Wyszukuje działające stacje w bazie Radio Browser z automatycznym fallbackiem serwerów."""
    params: dict[str, str] = {
        "order": "clickcount",
        "reverse": "true",
        "hidebroken": "true",
        "limit": str(max(1, min(100, limit))),
    }
    if query.strip():
        params["name"] = query.strip()
    if countrycode.strip():
        params["countrycode"] = countrycode.strip().upper()
    if tag.strip():
        params["tag"] = tag.strip().lower()

    qs = urllib.parse.urlencode(params)
    ctx = ssl.create_default_context()
    last_error: Exception | None = None

    for base in API_MIRRORS:
        endpoint = f"{base}/json/stations/search?{qs}"
        req = urllib.request.Request(
            endpoint,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                raw_data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if not isinstance(raw_data, list):
                continue

            results: list[DirectoryStation] = []
            seen_urls: set[str] = set()
            for item in raw_data:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or "").strip()
                url = str(item.get("url_resolved") or item.get("url") or "").strip()
                if not name or not url or not url.startswith(("http://", "https://")):
                    continue
                norm_url = url.rstrip("/").lower()
                if norm_url in seen_urls:
                    continue
                seen_urls.add(norm_url)

                try:
                    bitrate = int(item.get("bitrate") or 0)
                except (TypeError, ValueError):
                    bitrate = 0
                try:
                    votes = int(item.get("votes") or 0)
                except (TypeError, ValueError):
                    votes = 0
                try:
                    clicks = int(item.get("clickcount") or 0)
                except (TypeError, ValueError):
                    clicks = 0

                results.append(
                    DirectoryStation(
                        name=" ".join(name.split()),
                        url=url,
                        country=str(item.get("country") or "").strip(),
                        countrycode=str(item.get("countrycode") or "").strip(),
                        tags=str(item.get("tags") or "").strip(),
                        codec=str(item.get("codec") or "").strip(),
                        bitrate=bitrate,
                        votes=votes,
                        clickcount=clicks,
                    )
                )
            return results
        except Exception as exc:
            last_error = exc
            continue

    raise RuntimeError(f"Brak połączenia z katalogiem stacji ({last_error})")


class RadioSearchWorker(QThread):
    """Asynchroniczny worker przeszukujący Radio Browser bez blokowania UI."""

    results_ready = pyqtSignal(list)  # list[DirectoryStation]
    search_failed = pyqtSignal(str)

    def __init__(
        self,
        query: str = "",
        countrycode: str = "PL",
        tag: str = "",
        limit: int = 40,
        parent=None,
    ):
        super().__init__(parent)
        self._query = query
        self._countrycode = countrycode
        self._tag = tag
        self._limit = limit

    def run(self) -> None:
        try:
            stations = search_radio_browser(
                query=self._query,
                countrycode=self._countrycode,
                tag=self._tag,
                limit=self._limit,
            )
            if not self.isInterruptionRequested():
                self.results_ready.emit(stations)
        except Exception as exc:
            if not self.isInterruptionRequested():
                self.search_failed.emit(str(exc))
