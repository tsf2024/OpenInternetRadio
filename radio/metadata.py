"""Lekki, odporny czytnik metadanych ICY (Icecast/Shoutcast) i resolver playlist."""

from __future__ import annotations

import configparser
import re
import ssl
import urllib.request
from dataclasses import dataclass


USER_AGENT = "InternetRadio/2.0 (PyQt6)"
STREAM_TITLE_RE = re.compile(r"StreamTitle='(.*?)';", re.DOTALL)


@dataclass
class StreamMetadata:
    title: str = ""
    bitrate: str = ""
    content_type: str = ""
    station_name: str = ""

    @property
    def format_badge(self) -> str:
        parts: list[str] = []
        if self.bitrate:
            parts.append(f"{self.bitrate} kbps")
        ct = self.content_type.lower()
        if "mpeg" in ct or "mp3" in ct:
            parts.append("MP3")
        elif "aacp" in ct or "aac" in ct:
            parts.append("AAC")
        elif "ogg" in ct or "opus" in ct:
            parts.append("OGG")
        elif "flac" in ct:
            parts.append("FLAC")
        return " · ".join(parts)


def decode_icy_bytes(raw: bytes) -> str:
    """Dekoduje bajty metadanych ICY z obsługą polskich znaków (UTF-8 / CP1250 / ISO-8859-2)."""
    for enc in ("utf-8", "cp1250", "iso-8859-2", "latin1"):
        try:
            text = raw.decode(enc)
            if enc == "utf-8":
                return text
            return text
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def clean_track_title(raw_title: str) -> str:
    """Czyści surowe metadane utworu z nadmiarowych spacji i pustych znaczników."""
    title = raw_title.strip().strip("\x00").strip()
    # Niektóre stacje zwracają same myślniki lub spacje między piosenkami
    if not title or title in ("-", " - ", "---", "Unknown", "unknown"):
        return ""
    # Normalizacja wielokrotnych spacji
    title = re.sub(r"\s+", " ", title)
    return title


def resolve_playlist_url(url: str, timeout: float = 5.0) -> str:
    """Rozwiązuje adresy .pls oraz .m3u (bez ingerencji w HLS .m3u8) na docelowy strumień."""
    lower = url.lower().split("?", 1)[0]
    if not (lower.endswith(".pls") or lower.endswith(".m3u")):
        return url

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            content = resp.read(32768).decode("utf-8", errors="replace")
    except Exception:
        return url

    if lower.endswith(".pls"):
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read_string(content)
            for section in parser.sections():
                for key, value in parser.items(section):
                    if key.lower().startswith("file") and value.strip().startswith("http"):
                        return value.strip()
        except Exception:
            pass

    for line in content.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and stripped.startswith(("http://", "https://")):
            return stripped

    return url


def probe_icy_once(url: str, timeout: float = 6.0) -> StreamMetadata:
    """Odczytuje nagłówki ICY oraz pierwszy blok StreamTitle i natychmiast zamyka połączenie."""
    meta = StreamMetadata()
    req = urllib.request.Request(
        url,
        headers={
            "Icy-MetaData": "1",
            "User-Agent": USER_AGENT,
            "Connection": "close",
        },
    )
    ctx = ssl.create_default_context()

    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        headers = resp.headers
        meta.bitrate = (headers.get("icy-br") or "").strip()
        meta.content_type = (headers.get("Content-Type") or "").split(";")[0].strip()
        raw_name = headers.get("icy-name") or ""
        if raw_name:
            meta.station_name = clean_track_title(raw_name)

        metaint_str = headers.get("icy-metaint")
        if not metaint_str:
            return meta

        try:
            metaint = int(metaint_str)
        except ValueError:
            return meta

        if metaint <= 0 or metaint > 262144:
            return meta

        # Przeczytaj dokładnie metaint bajtów audio, potem 1 bajt długości metadanych
        remaining = metaint
        while remaining > 0:
            chunk = resp.read(min(remaining, 8192))
            if not chunk:
                return meta
            remaining -= len(chunk)

        length_byte = resp.read(1)
        if not length_byte:
            return meta

        meta_len = length_byte[0] * 16
        if meta_len > 0:
            raw_meta = bytearray()
            while len(raw_meta) < meta_len:
                chunk = resp.read(meta_len - len(raw_meta))
                if not chunk:
                    break
                raw_meta.extend(chunk)
            decoded = decode_icy_bytes(bytes(raw_meta).rstrip(b"\x00"))
            match = STREAM_TITLE_RE.search(decoded)
            if match:
                meta.title = clean_track_title(match.group(1))

    return meta
