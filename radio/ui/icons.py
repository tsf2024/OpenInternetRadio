"""Wektorowe ikony rysowane przez QPainter (ostre w każdym skalowaniu HiDPI)."""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)


def create_app_icon(playing: bool = False, size: int = 64) -> QIcon:
    """Nowoczesna ikona aplikacji i zasobnika z subtelnym statusem odtwarzania."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Zaokrąglone tło gradientowe
    grad = QLinearGradient(0, 0, size, size)
    if playing:
        grad.setColorAt(0.0, QColor("#FF6A45"))
        grad.setColorAt(1.0, QColor("#D9381E"))
    else:
        grad.setColorAt(0.0, QColor("#2B3142"))
        grad.setColorAt(1.0, QColor("#181C26"))

    margin = size * 0.06
    rect = QRectF(margin, margin, size - 2 * margin, size - 2 * margin)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(rect, size * 0.24, size * 0.24)

    # Fale radiowe (3 stylizowane łuki + centralny punkt)
    cx = size * 0.5
    cy = size * 0.54
    pen = QPen(QColor("#FFFFFF"), size * 0.075, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    for r in (size * 0.17, size * 0.30):
        arc_rect = QRectF(cx - r, cy - r, 2 * r, 2 * r)
        # Lewy i prawy łuk fal
        p.drawArc(arc_rect, 135 * 16, 90 * 16)
        p.drawArc(arc_rect, -45 * 16, 90 * 16)

    # Centralny nadajnik
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#FFFFFF"))
    dot_r = size * 0.075
    p.drawEllipse(QPointF(cx, cy), dot_r, dot_r)

    # Kropka statusu LIVE (prawy dolny róg)
    if playing:
        badge_r = size * 0.15
        bx = size * 0.80
        by = size * 0.80
        p.setBrush(QColor("#101218"))
        p.drawEllipse(QPointF(bx, by), badge_r + size * 0.04, badge_r + size * 0.04)
        p.setBrush(QColor("#22C55E"))
        p.drawEllipse(QPointF(bx, by), badge_r, badge_r)

    p.end()
    return QIcon(pm)


def make_icon(name: str, color: str, size: int = 20) -> QIcon:
    """Generuje ostrą ikonę wektorową 2x dla HiDPI."""
    scale = 2
    px = size * scale
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(scale)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(color)
    stroke = QPen(c, 1.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)

    s = float(size)

    if name == "play":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        poly = QPolygonF([
            QPointF(s * 0.30, s * 0.18),
            QPointF(s * 0.82, s * 0.50),
            QPointF(s * 0.30, s * 0.82),
        ])
        p.drawPolygon(poly)

    elif name == "stop":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(s * 0.25, s * 0.25, s * 0.50, s * 0.50), 2.5, 2.5)

    elif name == "prev":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(s * 0.20, s * 0.24, s * 0.12, s * 0.52), 1.0, 1.0)
        poly = QPolygonF([
            QPointF(s * 0.78, s * 0.24),
            QPointF(s * 0.36, s * 0.50),
            QPointF(s * 0.78, s * 0.76),
        ])
        p.drawPolygon(poly)

    elif name == "next":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(s * 0.68, s * 0.24, s * 0.12, s * 0.52), 1.0, 1.0)
        poly = QPolygonF([
            QPointF(s * 0.22, s * 0.24),
            QPointF(s * 0.64, s * 0.50),
            QPointF(s * 0.22, s * 0.76),
        ])
        p.drawPolygon(poly)

    elif name in ("volume_high", "volume_low", "volume_mute"):
        # Głośnik
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        speaker = QPolygonF([
            QPointF(s * 0.14, s * 0.38),
            QPointF(s * 0.32, s * 0.38),
            QPointF(s * 0.52, s * 0.20),
            QPointF(s * 0.52, s * 0.80),
            QPointF(s * 0.32, s * 0.62),
            QPointF(s * 0.14, s * 0.62),
        ])
        p.drawPolygon(speaker)

        p.setPen(stroke)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if name == "volume_mute":
            p.drawLine(QPointF(s * 0.64, s * 0.36), QPointF(s * 0.88, s * 0.64))
            p.drawLine(QPointF(s * 0.88, s * 0.36), QPointF(s * 0.64, s * 0.64))
        elif name == "volume_low":
            p.drawArc(QRectF(s * 0.45, s * 0.32, s * 0.28, s * 0.36), -50 * 16, 100 * 16)
        else:
            p.drawArc(QRectF(s * 0.46, s * 0.33, s * 0.24, s * 0.34), -50 * 16, 100 * 16)
            p.drawArc(QRectF(s * 0.48, s * 0.20, s * 0.40, s * 0.60), -50 * 16, 100 * 16)

    elif name == "sun":
        p.setPen(stroke)
        p.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.18, s * 0.18)
        rays = [
            (0.50, 0.12, 0.50, 0.21),
            (0.50, 0.79, 0.50, 0.88),
            (0.12, 0.50, 0.21, 0.50),
            (0.79, 0.50, 0.88, 0.50),
            (0.23, 0.23, 0.29, 0.29),
            (0.71, 0.71, 0.77, 0.77),
            (0.77, 0.23, 0.71, 0.29),
            (0.29, 0.71, 0.23, 0.77),
        ]
        for x1, y1, x2, y2 in rays:
            p.drawLine(QPointF(s * x1, s * y1), QPointF(s * x2, s * y2))

    elif name == "moon":
        p.setPen(stroke)
        path = QPainterPath()
        path.moveTo(s * 0.62, s * 0.18)
        path.cubicTo(s * 0.34, s * 0.20, s * 0.18, s * 0.46, s * 0.26, s * 0.70)
        path.cubicTo(s * 0.34, s * 0.88, s * 0.64, s * 0.90, s * 0.80, s * 0.70)
        path.cubicTo(s * 0.58, s * 0.72, s * 0.46, s * 0.44, s * 0.62, s * 0.18)
        p.drawPath(path)

    elif name == "compact":
        p.setPen(stroke)
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.20, s * 0.68, s * 0.60), 2.5, 2.5)
        p.setBrush(c)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(s * 0.44, s * 0.46, s * 0.32, s * 0.24), 1.5, 1.5)

    elif name == "expand":
        p.setPen(stroke)
        # Górny prawy narożnik strzałki
        p.drawLine(QPointF(s * 0.56, s * 0.20), QPointF(s * 0.80, s * 0.20))
        p.drawLine(QPointF(s * 0.80, s * 0.20), QPointF(s * 0.80, s * 0.44))
        p.drawLine(QPointF(s * 0.80, s * 0.20), QPointF(s * 0.54, s * 0.46))
        # Dolny lewy narożnik strzałki
        p.drawLine(QPointF(s * 0.44, s * 0.80), QPointF(s * 0.20, s * 0.80))
        p.drawLine(QPointF(s * 0.20, s * 0.80), QPointF(s * 0.20, s * 0.56))
        p.drawLine(QPointF(s * 0.20, s * 0.80), QPointF(s * 0.46, s * 0.54))

    elif name == "pin":
        p.setPen(stroke)
        p.drawLine(QPointF(s * 0.35, s * 0.22), QPointF(s * 0.65, s * 0.22))
        p.drawLine(QPointF(s * 0.42, s * 0.22), QPointF(s * 0.36, s * 0.52))
        p.drawLine(QPointF(s * 0.58, s * 0.22), QPointF(s * 0.64, s * 0.52))
        p.drawLine(QPointF(s * 0.26, s * 0.52), QPointF(s * 0.74, s * 0.52))
        p.drawLine(QPointF(s * 0.50, s * 0.52), QPointF(s * 0.50, s * 0.84))

    elif name == "edit":
        p.setPen(stroke)
        p.drawLine(QPointF(s * 0.62, s * 0.20), QPointF(s * 0.80, s * 0.38))
        p.drawLine(QPointF(s * 0.80, s * 0.38), QPointF(s * 0.38, s * 0.80))
        p.drawLine(QPointF(s * 0.38, s * 0.80), QPointF(s * 0.18, s * 0.82))
        p.drawLine(QPointF(s * 0.18, s * 0.82), QPointF(s * 0.20, s * 0.62))
        p.drawLine(QPointF(s * 0.20, s * 0.62), QPointF(s * 0.62, s * 0.20))

    elif name == "trash":
        p.setPen(stroke)
        p.drawLine(QPointF(s * 0.20, s * 0.30), QPointF(s * 0.80, s * 0.30))
        p.drawLine(QPointF(s * 0.38, s * 0.20), QPointF(s * 0.62, s * 0.20))
        p.drawLine(QPointF(s * 0.28, s * 0.30), QPointF(s * 0.32, s * 0.80))
        p.drawLine(QPointF(s * 0.72, s * 0.30), QPointF(s * 0.68, s * 0.80))
        p.drawLine(QPointF(s * 0.32, s * 0.80), QPointF(s * 0.68, s * 0.80))

    elif name == "tray":
        p.setPen(stroke)
        p.drawLine(QPointF(s * 0.22, s * 0.76), QPointF(s * 0.78, s * 0.76))
        p.drawLine(QPointF(s * 0.50, s * 0.20), QPointF(s * 0.50, s * 0.60))
        p.drawLine(QPointF(s * 0.34, s * 0.44), QPointF(s * 0.50, s * 0.60))
        p.drawLine(QPointF(s * 0.66, s * 0.44), QPointF(s * 0.50, s * 0.60))

    elif name == "search":
        p.setPen(stroke)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(s * 0.44, s * 0.44), s * 0.24, s * 0.24)
        p.drawLine(QPointF(s * 0.62, s * 0.62), QPointF(s * 0.82, s * 0.82))

    elif name == "check":
        p.setPen(stroke)
        p.drawLine(QPointF(s * 0.22, s * 0.52), QPointF(s * 0.42, s * 0.72))
        p.drawLine(QPointF(s * 0.42, s * 0.72), QPointF(s * 0.80, s * 0.30))

    p.end()
    return QIcon(pm)
