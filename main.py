"""Punkt startowy aplikacji Internet Radio (PyQt6) z ochroną pojedynczej instancji."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.ffmpeg=false")

from PyQt6.QtCore import Qt
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication

from radio import APP_NAME
from radio.config import ConfigManager, get_default_config_path
from radio.player import RadioPlayer
from radio.ui.icons import create_app_icon
from radio.ui.main_window import MainWindow
from radio.ui.tray import RadioTray
from radio.ui.win32_style import set_windows_app_id


SINGLE_INSTANCE_KEY = "InternetRadio_PyQt6_SingleInstance_v2"


def _notify_running_instance() -> bool:
    """Sprawdza, czy radio już działa — jeśli tak, wysyła sygnał pokazania okna."""
    socket = QLocalSocket()
    socket.connectToServer(SINGLE_INSTANCE_KEY)
    if socket.waitForConnected(250):
        socket.write(b"SHOW\n")
        socket.flush()
        socket.waitForBytesWritten(250)
        socket.disconnectFromServer()
        return True
    return False


def _create_instance_server(on_show_callback) -> QLocalServer:
    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    server = QLocalServer()

    def _on_new_connection() -> None:
        client = server.nextPendingConnection()
        if client is not None:
            client.waitForReadyRead(200)
            client.close()
            client.deleteLater()
        on_show_callback()

    server.newConnection.connect(_on_new_connection)
    server.listen(SINGLE_INSTANCE_KEY)
    return server


def main() -> int:
    set_windows_app_id()
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(create_app_icon(playing=False, size=64))

    # Jeśli druga instancja zostanie uruchomiona, przywróć istniejące okno z zasobnika
    if _notify_running_instance():
        return 0

    base_dir = Path(__file__).resolve().parent
    config_mgr = ConfigManager(get_default_config_path(base_dir))
    player = RadioPlayer()
    tray = RadioTray()
    window = MainWindow(config_mgr, player, tray)

    server = _create_instance_server(window.show_and_activate)
    tray.show()
    window.show_and_activate()

    app.aboutToQuit.connect(server.close)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
