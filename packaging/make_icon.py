"""Generuje wielorozdzielczy plik Windows .ico z wektorowej ikony aplikacji (PyQt6)."""

from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PyQt6.QtCore import QBuffer, QIODevice
from PyQt6.QtWidgets import QApplication

from radio.ui.icons import create_app_icon


SIZES = (16, 24, 32, 48, 64, 128, 256)


def write_png_ico(png_blobs: list[tuple[int, bytes]], out_path: Path) -> None:
    """Zapisuje poprawny plik ICO (PNG-in-ICO) obsługiwany przez Windows, PyInstaller i Inno Setup."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    count = len(png_blobs)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries = bytearray()
    payload = bytearray()

    for size, blob in png_blobs:
        dim = 0 if size >= 256 else size
        entries.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset))
        payload.extend(blob)
        offset += len(blob)

    out_path.write_bytes(header + bytes(entries) + bytes(payload))


def main() -> None:
    _app = QApplication(sys.argv)
    blobs: list[tuple[int, bytes]] = []
    for sz in SIZES:
        icon = create_app_icon(playing=True, size=sz)
        pm = icon.pixmap(sz, sz)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        pm.save(buf, "PNG")
        blobs.append((sz, bytes(buf.data())))

    out = ROOT / "assets" / "app.ico"
    write_png_ico(blobs, out)
    print(f"Generated {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
