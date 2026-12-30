"""Natywne usprawnienia wyglądu okna na Windows 10/11 (ciemny pasek tytułu, AppID)."""

from __future__ import annotations

import ctypes
import sys

from PyQt6.QtWidgets import QWidget


def set_windows_app_id(app_id: str = "InternetRadio.PyQt6.App.2") -> None:
    """Ustawia AppUserModelID, aby Windows poprawnie przypisywał ikonę aplikacji."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def apply_windows_titlebar_theme(window: QWidget, dark: bool) -> None:
    """Synchronizuje kolor paska tytułu Windows 10/11 z motywem aplikacji."""
    if sys.platform != "win32":
        return
    try:
        hwnd = int(window.winId())
        value = ctypes.c_int(1 if dark else 0)
        dwmapi = ctypes.windll.dwmapi
        # Windows 11 / nowszy Windows 10 (build 19041+)
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        res = dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(value), ctypes.sizeof(value)
        )
        if res != 0:
            # Starszy Windows 10 (build 18985)
            DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19
            dwmapi.DwmSetWindowAttribute(
                hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE_OLD, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        pass
