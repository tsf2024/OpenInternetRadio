# -*- mode: python ; coding: utf-8 -*-
"""Konfiguracja PyInstaller dla Internet Radio (PyQt6 + Qt6 Multimedia/FFmpeg)."""

from pathlib import Path

PROJECT_ROOT = Path(SPECPATH).resolve().parent

# Zbierz wymagane biblioteki Qt6 Multimedia (w tym plugin FFmpeg)
binaries = []
try:
    import PyQt6

    qt6_dir = Path(PyQt6.__file__).resolve().parent / "Qt6"
    mm_plugins = qt6_dir / "plugins" / "multimedia"
    if mm_plugins.exists():
        for dll in mm_plugins.glob("*.dll"):
            binaries.append((str(dll), "PyQt6/Qt6/plugins/multimedia"))

    qt6_bin = qt6_dir / "bin"
    if qt6_bin.exists():
        for pattern in ("avcodec-*.dll", "avformat-*.dll", "avutil-*.dll", "swresample-*.dll", "swscale-*.dll"):
            for dll in qt6_bin.glob(pattern):
                binaries.append((str(dll), "PyQt6/Qt6/bin"))
except Exception:
    pass

# Wyklucz ciężkie, nieużywane moduły dla mniejszego rozmiaru instalatora
EXCLUDES = [
    "tkinter",
    "unittest",
    "test",
    "pydoc",
    "doctest",
    "PyQt6.QtBluetooth",
    "PyQt6.QtDBus",
    "PyQt6.QtDesigner",
    "PyQt6.QtHelp",
    "PyQt6.QtNfc",
    "PyQt6.QtOpenGL",
    "PyQt6.QtOpenGLWidgets",
    "PyQt6.QtPdf",
    "PyQt6.QtPdfWidgets",
    "PyQt6.QtPositioning",
    "PyQt6.QtPrintSupport",
    "PyQt6.QtQml",
    "PyQt6.QtQuick",
    "PyQt6.QtQuick3D",
    "PyQt6.QtQuickWidgets",
    "PyQt6.QtRemoteObjects",
    "PyQt6.QtSensors",
    "PyQt6.QtSerialPort",
    "PyQt6.QtSpatialAudio",
    "PyQt6.QtSql",
    "PyQt6.QtStateMachine",
    "PyQt6.QtSvg",
    "PyQt6.QtSvgWidgets",
    "PyQt6.QtTest",
    "PyQt6.QtTextToSpeech",
    "PyQt6.QtWebChannel",
    "PyQt6.QtWebSockets",
    "PyQt6.QtXml",
]

a = Analysis(
    [str(PROJECT_ROOT / "main.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=binaries,
    datas=[],
    hiddenimports=[
        "PyQt6.QtMultimedia",
        "PyQt6.QtNetwork",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=1,
)

# Odfiltruj opengl32sw.dll (~20 MB nieużywanego software OpenGL) i moduły QML/Quick
UNWANTED_BIN_SUBSTRINGS = (
    "opengl32sw.dll",
    "qt6qml",
    "qt6quick",
    "qt6pdf",
    "qt6sql",
    "qt6shadertools",
    "qt6virtualkeyboard",
)
a.binaries = [
    b for b in a.binaries
    if not any(u in b[0].lower() for u in UNWANTED_BIN_SUBSTRINGS)
]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="InternetRadio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(PROJECT_ROOT / "assets" / "app.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="InternetRadio",
)
