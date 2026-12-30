"""Jednopołączeniowy, buforowany lokalny przekaźnik strumienia z wycinaniem metadanych ICY.

Rozwiązuje dwa kluczowe problemy radia internetowego w Qt6/FFmpeg:
1. Otwiera tylko JEDNO połączenie HTTP(S) do stacji i odczytuje metadane ICY (StreamTitle)
   w locie (zero odpytywania co kilka sekund, zero podwójnego ruchu sieciowego).
2. Buforuje w pamięci RAM ~2-3 s czystego audio (bez ramek ICY), eliminując błędy
   '[mp3float] Header missing' oraz cykliczne 'gra -> buforowanie -> gra'.
"""

from __future__ import annotations

import collections
import secrets
import socket
import ssl
import threading
import time
import urllib.request

from PyQt6.QtCore import QObject, pyqtSignal

from radio.metadata import (
    STREAM_TITLE_RE,
    USER_AGENT,
    clean_track_title,
    decode_icy_bytes,
)


HLS_CONTENT_TYPES = (
    "application/vnd.apple.mpegurl",
    "application/x-mpegurl",
    "audio/mpegurl",
    "audio/x-mpegurl",
)


def is_hls_url(url: str) -> bool:
    path = url.lower().split("?", 1)[0]
    return path.endswith((".m3u8", ".mpd"))


class BufferedStreamRelay(QObject):
    """Lekki, wątkowo bezpieczny bufor strumienia (127.0.0.1) z parserem ICY in-band."""

    ready = pyqtSignal(str)            # lokalny URL np. http://127.0.0.1:54321/s/abc
    fallback_direct = pyqtSignal(str)  # gdy serwer zwraca playlistę HLS zamiast ciągłego audio
    metadata_changed = pyqtSignal(str) # aktualny tytuł utworu z ICY StreamTitle
    stream_info = pyqtSignal(str)      # np. "128 kbps · MP3"
    failed = pyqtSignal(str)           # błąd połączenia ze źródłem

    def __init__(
        self,
        url: str,
        prebuffer_bytes: int = 40 * 1024,
        max_buffer_bytes: int = 256 * 1024,
        parent: QObject | None = None,
    ):
        super().__init__(parent)
        self._url = url
        self._prebuffer_bytes = prebuffer_bytes
        self._max_buffer_bytes = max_buffer_bytes

        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._data_cond = threading.Condition(self._lock)

        self._chunks: collections.deque[bytes] = collections.deque()
        self._buffered_bytes = 0
        self._eof = False

        self._content_type = "audio/mpeg"
        self._token = secrets.token_hex(8)
        self._server_sock: socket.socket | None = None
        self._upstream_resp = None
        self._upstream_thread: threading.Thread | None = None
        self._server_thread: threading.Thread | None = None
        self._client_socks: list[socket.socket] = []

    def start(self) -> None:
        if is_hls_url(self._url):
            self.fallback_direct.emit(self._url)
            return

        # Utwórz lokalny serwer TCP wyłącznie na loopback 127.0.0.1
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        srv.listen(4)
        srv.settimeout(0.5)
        self._server_sock = srv

        self._server_thread = threading.Thread(
            target=self._serve_loop, name="RadioRelayServer", daemon=True
        )
        self._upstream_thread = threading.Thread(
            target=self._upstream_loop, name="RadioRelayUpstream", daemon=True
        )
        self._server_thread.start()
        self._upstream_thread.start()

    def stop(self) -> None:
        if self._stop_event.is_set():
            return
        self._stop_event.set()

        # Odblokuj wątki oczekujące na dane
        with self._data_cond:
            self._eof = True
            self._data_cond.notify_all()

        # Zamknij połączenie źródłowe i gniazda klienckie
        resp = self._upstream_resp
        self._upstream_resp = None
        if resp is not None:
            try:
                resp.close()
            except Exception:
                pass

        srv = self._server_sock
        self._server_sock = None
        if srv is not None:
            try:
                srv.close()
            except Exception:
                pass

        with self._lock:
            socks = list(self._client_socks)
            self._client_socks.clear()
        for cs in socks:
            try:
                cs.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            try:
                cs.close()
            except Exception:
                pass

    # ================= UPSTREAM READER + ICY PARSER =================

    def _build_badge(self, bitrate: str, content_type: str) -> str:
        parts: list[str] = []
        if bitrate:
            parts.append(f"{bitrate} kbps")
        ct = content_type.lower()
        if "mpeg" in ct or "mp3" in ct:
            parts.append("MP3")
        elif "aacp" in ct or "aac" in ct:
            parts.append("AAC")
        elif "ogg" in ct or "opus" in ct:
            parts.append("OGG")
        elif "flac" in ct:
            parts.append("FLAC")
        return " · ".join(parts)

    def _read_exact(self, resp, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n and not self._stop_event.is_set():
            chunk = resp.read(n - len(buf))
            if not chunk:
                break
            buf.extend(chunk)
        return bytes(buf)

    def _push_audio(self, data: bytes) -> None:
        if not data:
            return
        with self._data_cond:
            self._chunks.append(data)
            self._buffered_bytes += len(data)
            # Ogranicz pamięć RAM do max_buffer_bytes (zrzucaj najstarsze bajty tylko przy przepełnieniu)
            while self._buffered_bytes > self._max_buffer_bytes and self._chunks:
                dropped = self._chunks.popleft()
                self._buffered_bytes -= len(dropped)
            self._data_cond.notify()

    def _upstream_loop(self) -> None:
        req = urllib.request.Request(
            self._url,
            headers={
                "Icy-MetaData": "1",
                "User-Agent": USER_AGENT,
            },
        )
        ctx = ssl.create_default_context()

        try:
            resp = urllib.request.urlopen(req, timeout=10.0, context=ctx)
        except Exception as exc:
            if not self._stop_event.is_set():
                self.failed.emit(f"Błąd połączenia ze stacją: {exc}")
            self._mark_eof()
            return

        self._upstream_resp = resp
        try:
            headers = resp.headers
            ct = (headers.get("Content-Type") or "audio/mpeg").split(";")[0].strip()
            if ct.lower() in HLS_CONTENT_TYPES:
                final_url = resp.geturl() or self._url
                resp.close()
                if not self._stop_event.is_set():
                    self.fallback_direct.emit(final_url)
                self._mark_eof()
                return

            self._content_type = ct or "audio/mpeg"
            bitrate = (headers.get("icy-br") or "").strip()
            badge = self._build_badge(bitrate, self._content_type)
            if badge and not self._stop_event.is_set():
                self.stream_info.emit(badge)

            metaint = 0
            raw_metaint = headers.get("icy-metaint")
            if raw_metaint:
                try:
                    val = int(raw_metaint.strip())
                    if 0 < val <= 262144:
                        metaint = val
                except ValueError:
                    metaint = 0

            # Dopasuj wstępny bufor do bitrate (~2.2 s dźwięku, min 24 KB, max 64 KB)
            try:
                kbps = int(bitrate)
                if 32 <= kbps <= 512:
                    self._prebuffer_bytes = max(24 * 1024, min(64 * 1024, int(kbps * 125 * 2.2)))
            except ValueError:
                pass

            ready_emitted = False
            start_time = time.monotonic()
            last_title = ""
            until_meta = metaint

            def maybe_emit_ready() -> None:
                nonlocal ready_emitted
                if ready_emitted or self._stop_event.is_set():
                    return
                elapsed = time.monotonic() - start_time
                if self._buffered_bytes >= self._prebuffer_bytes or (
                    self._buffered_bytes >= 8192 and elapsed >= 1.2
                ):
                    ready_emitted = True
                    if self._server_sock is not None:
                        port = self._server_sock.getsockname()[1]
                        self.ready.emit(f"http://127.0.0.1:{port}/s/{self._token}")

            while not self._stop_event.is_set():
                if metaint > 0:
                    to_read = min(8192, until_meta)
                    chunk = resp.read(to_read)
                    if not chunk:
                        break
                    self._push_audio(chunk)
                    maybe_emit_ready()
                    until_meta -= len(chunk)

                    if until_meta == 0:
                        len_b = self._read_exact(resp, 1)
                        if not len_b:
                            break
                        meta_len = len_b[0] * 16
                        if meta_len > 0:
                            raw_meta = self._read_exact(resp, meta_len)
                            if len(raw_meta) < meta_len:
                                break
                            decoded = decode_icy_bytes(raw_meta.rstrip(b"\x00"))
                            match = STREAM_TITLE_RE.search(decoded)
                            if match:
                                title = clean_track_title(match.group(1))
                                if title != last_title:
                                    last_title = title
                                    if not self._stop_event.is_set():
                                        self.metadata_changed.emit(title)
                        until_meta = metaint
                else:
                    chunk = resp.read(8192)
                    if not chunk:
                        break
                    self._push_audio(chunk)
                    maybe_emit_ready()

            if not ready_emitted and not self._stop_event.is_set():
                self.failed.emit("Strumień został niespodziewanie zamknięty przez serwer")

        except Exception as exc:
            if not self._stop_event.is_set():
                self.failed.emit(f"Przerwano odbiór strumienia: {exc}")
        finally:
            try:
                resp.close()
            except Exception:
                pass
            self._mark_eof()

    def _mark_eof(self) -> None:
        with self._data_cond:
            self._eof = True
            self._data_cond.notify_all()

    # ================= LOCAL LOOPBACK HTTP SERVER =================

    def _serve_loop(self) -> None:
        while not self._stop_event.is_set():
            srv = self._server_sock
            if srv is None:
                break
            try:
                client, _addr = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            with self._lock:
                self._client_socks.append(client)

            threading.Thread(
                target=self._handle_client,
                args=(client,),
                name="RadioRelayClient",
                daemon=True,
            ).start()

    def _handle_client(self, client: socket.socket) -> None:
        try:
            client.settimeout(5.0)
            req_bytes = b""
            while b"\r\n\r\n" not in req_bytes and len(req_bytes) < 4096:
                part = client.recv(1024)
                if not part:
                    return
                req_bytes += part

            first_line = req_bytes.split(b"\r\n", 1)[0].decode("ascii", errors="ignore")
            if f"/s/{self._token}" not in first_line:
                client.sendall(b"HTTP/1.0 404 Not Found\r\nConnection: close\r\n\r\n")
                return

            header = (
                "HTTP/1.0 200 OK\r\n"
                f"Content-Type: {self._content_type}\r\n"
                "Cache-Control: no-cache, no-store\r\n"
                "Connection: close\r\n"
                "\r\n"
            ).encode("ascii")
            client.sendall(header)
            client.settimeout(15.0)

            while not self._stop_event.is_set():
                with self._data_cond:
                    while not self._chunks and not self._eof and not self._stop_event.is_set():
                        self._data_cond.wait(timeout=0.5)
                    if self._stop_event.is_set():
                        break
                    if not self._chunks and self._eof:
                        break
                    # Pobierz do 16 KB naraz, żeby ograniczyć liczbę wywołań systemowych
                    out = bytearray()
                    while self._chunks and len(out) < 16384:
                        c = self._chunks.popleft()
                        self._buffered_bytes -= len(c)
                        out.extend(c)

                if out:
                    client.sendall(out)
        except OSError:
            pass
        finally:
            with self._lock:
                if client in self._client_socks:
                    self._client_socks.remove(client)
            try:
                client.close()
            except Exception:
                pass
