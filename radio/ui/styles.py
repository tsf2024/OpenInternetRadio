"""Nowoczesne motywy QSS (Ciemny i Jasny) oraz palety kolorów dla custom widgetów."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    name: str
    is_dark: bool
    bg: str
    surface: str
    surface_alt: str
    surface_hover: str
    surface_active: str
    border: str
    border_subtle: str
    text: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    live_green: str
    live_bg: str
    warn_amber: str
    warn_bg: str
    error_red: str
    error_bg: str
    slider_track: str
    icon_color: str
    icon_muted: str


DARK_PALETTE = ThemePalette(
    name="dark",
    is_dark=True,
    bg="#101218",
    surface="#181B24",
    surface_alt="#1F2330",
    surface_hover="#252A39",
    surface_active="#2B2428",
    border="#2A2F3F",
    border_subtle="#212532",
    text="#F3F4F8",
    text_secondary="#B2B8C8",
    text_muted="#737B90",
    accent="#FF5A36",
    accent_hover="#FF7152",
    accent_pressed="#E24624",
    accent_soft="rgba(255, 90, 54, 0.14)",
    live_green="#22C55E",
    live_bg="rgba(34, 197, 94, 0.14)",
    warn_amber="#F59E0B",
    warn_bg="rgba(245, 158, 11, 0.15)",
    error_red="#EF4444",
    error_bg="rgba(239, 68, 68, 0.15)",
    slider_track="#2A2F3F",
    icon_color="#E5E7EF",
    icon_muted="#8C93A6",
)

LIGHT_PALETTE = ThemePalette(
    name="light",
    is_dark=False,
    bg="#F2F4F8",
    surface="#FFFFFF",
    surface_alt="#F7F8FB",
    surface_hover="#ECEFF5",
    surface_active="#FFF1ED",
    border="#DCE1EB",
    border_subtle="#E8ECF3",
    text="#141824",
    text_secondary="#4B5568",
    text_muted="#8690A2",
    accent="#E84A27",
    accent_hover="#F45D3B",
    accent_pressed="#CC3C1C",
    accent_soft="rgba(232, 74, 39, 0.11)",
    live_green="#16A34A",
    live_bg="rgba(22, 163, 74, 0.12)",
    warn_amber="#D97706",
    warn_bg="rgba(217, 119, 6, 0.12)",
    error_red="#DC2626",
    error_bg="rgba(220, 38, 38, 0.12)",
    slider_track="#D8DEE9",
    icon_color="#262D3D",
    icon_muted="#717B8E",
)


def get_palette(theme: str) -> ThemePalette:
    return LIGHT_PALETTE if theme == "light" else DARK_PALETTE


def build_stylesheet(p: ThemePalette) -> str:
    return f"""
    QMainWindow, QDialog {{
        background-color: {p.bg};
        color: {p.text};
        font-family: "Segoe UI", sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {p.text};
        font-family: "Segoe UI", sans-serif;
    }}

    QLabel {{
        background: transparent;
    }}

    /* ===== HEADER ===== */
    #AppTitle {{
        font-size: 14px;
        font-weight: 700;
        color: {p.text};
        letter-spacing: 0.2px;
    }}

    QPushButton#HeaderIconBtn {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 9px;
        min-width: 32px;
        max-width: 32px;
        min-height: 32px;
        max-height: 32px;
        padding: 0px;
    }}
    QPushButton#HeaderIconBtn:hover {{
        background-color: {p.surface_hover};
        border-color: {p.border};
    }}
    QPushButton#HeaderIconBtn:checked {{
        background-color: {p.accent_soft};
        border-color: {p.accent};
    }}

    /* ===== HERO CARD (NOW PLAYING) ===== */
    #HeroCard, #CompactCard {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 18px;
    }}

    #StatusPill {{
        font-size: 11px;
        font-weight: 700;
        padding: 3px 10px;
        border-radius: 10px;
        letter-spacing: 0.4px;
    }}
    #StatusPill[state="playing"] {{
        background-color: {p.live_bg};
        color: {p.live_green};
    }}
    #StatusPill[state="connecting"], #StatusPill[state="buffering"], #StatusPill[state="reconnecting"] {{
        background-color: {p.warn_bg};
        color: {p.warn_amber};
    }}
    #StatusPill[state="error"] {{
        background-color: {p.error_bg};
        color: {p.error_red};
    }}
    #StatusPill[state="stopped"] {{
        background-color: {p.surface_alt};
        color: {p.text_muted};
    }}

    #BitratePill {{
        font-size: 11px;
        font-weight: 600;
        color: {p.text_muted};
        background-color: {p.surface_alt};
        border: 1px solid {p.border_subtle};
        border-radius: 9px;
        padding: 2px 8px;
    }}

    #StationTitle {{
        font-size: 20px;
        font-weight: 700;
        color: {p.text};
    }}

    #CompactStationTitle {{
        font-size: 14px;
        font-weight: 700;
        color: {p.text};
    }}

    #CopyHint {{
        font-size: 11px;
        font-weight: 600;
        color: {p.live_green};
    }}

    /* ===== TRANSPORT CONTROLS ===== */
    QPushButton#PlayBtn {{
        background-color: {p.accent};
        border: none;
        border-radius: 26px;
        min-width: 52px;
        max-width: 52px;
        min-height: 52px;
        max-height: 52px;
    }}
    QPushButton#PlayBtn:hover {{
        background-color: {p.accent_hover};
    }}
    QPushButton#PlayBtn:pressed {{
        background-color: {p.accent_pressed};
    }}

    QPushButton#CompactPlayBtn {{
        background-color: {p.accent};
        border: none;
        border-radius: 19px;
        min-width: 38px;
        max-width: 38px;
        min-height: 38px;
        max-height: 38px;
    }}
    QPushButton#CompactPlayBtn:hover {{
        background-color: {p.accent_hover};
    }}
    QPushButton#CompactPlayBtn:pressed {{
        background-color: {p.accent_pressed};
    }}

    QPushButton#TransportBtn {{
        background-color: {p.surface_alt};
        border: 1px solid {p.border_subtle};
        border-radius: 19px;
        min-width: 38px;
        max-width: 38px;
        min-height: 38px;
        max-height: 38px;
    }}
    QPushButton#TransportBtn:hover {{
        background-color: {p.surface_hover};
        border-color: {p.border};
    }}

    QPushButton#CompactTransportBtn {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 14px;
        min-width: 28px;
        max-width: 28px;
        min-height: 28px;
        max-height: 28px;
    }}
    QPushButton#CompactTransportBtn:hover {{
        background-color: {p.surface_hover};
        border-color: {p.border};
    }}

    QPushButton#MuteBtn {{
        background-color: transparent;
        border: none;
        border-radius: 8px;
        min-width: 30px;
        max-width: 30px;
        min-height: 30px;
        max-height: 30px;
    }}
    QPushButton#MuteBtn:hover {{
        background-color: {p.surface_hover};
    }}

    #VolumeLabel {{
        font-size: 12px;
        font-weight: 600;
        color: {p.text_secondary};
        min-width: 34px;
    }}

    /* ===== VOLUME SLIDER ===== */
    QSlider::groove:horizontal {{
        border: none;
        height: 5px;
        background: {p.slider_track};
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {p.accent};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: {p.text};
        border: 2px solid {p.accent};
        width: 12px;
        height: 12px;
        margin: -5px 0;
        border-radius: 7px;
    }}
    QSlider::handle:horizontal:hover {{
        background: {p.accent};
        border: 2px solid {p.text};
        border-radius: 7px;
    }}

    /* ===== STATIONS SECTION ===== */
    #SectionLabel {{
        font-size: 11px;
        font-weight: 700;
        color: {p.text_muted};
        letter-spacing: 0.9px;
    }}

    #CountBadge {{
        font-size: 11px;
        font-weight: 700;
        color: {p.text_secondary};
        background-color: {p.surface_alt};
        border: 1px solid {p.border_subtle};
        border-radius: 8px;
        padding: 1px 7px;
    }}

    QPushButton#AddStationBtn {{
        background-color: {p.accent_soft};
        color: {p.accent};
        border: 1px solid transparent;
        border-radius: 10px;
        padding: 5px 12px;
        font-size: 12px;
        font-weight: 700;
    }}
    QPushButton#AddStationBtn:hover {{
        background-color: {p.accent};
        color: #FFFFFF;
    }}

    QPushButton#SearchStationBtn {{
        background-color: {p.surface_alt};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 5px 11px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#SearchStationBtn:hover {{
        background-color: {p.surface_hover};
        border-color: {p.accent};
        color: {p.accent};
    }}

    /* ===== SEARCH DIALOG ===== */
    QComboBox {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 7px 26px 7px 12px;
        color: {p.text};
        font-size: 12px;
        font-weight: 600;
    }}
    QComboBox:hover, QComboBox:focus {{
        border-color: {p.accent};
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 24px;
        border: none;
    }}
    QComboBox::down-arrow {{
        width: 0px;
        height: 0px;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 5px solid {p.icon_muted};
    }}
    QComboBox QAbstractItemView {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 8px;
        selection-background-color: {p.surface_hover};
        selection-color: {p.text};
        color: {p.text};
        padding: 4px;
        outline: none;
    }}

    QPushButton#FilterPill {{
        background-color: {p.surface_alt};
        color: {p.text_secondary};
        border: 1px solid {p.border_subtle};
        border-radius: 10px;
        padding: 4px 10px;
        font-size: 11px;
        font-weight: 600;
    }}
    QPushButton#FilterPill:hover {{
        background-color: {p.surface_hover};
        color: {p.text};
    }}
    QPushButton#FilterPill:checked {{
        background-color: {p.accent_soft};
        color: {p.accent};
        border-color: {p.accent};
    }}

    QPushButton#ResultAddBtn {{
        background-color: {p.accent_soft};
        color: {p.accent};
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 4px 10px;
        font-size: 11px;
        font-weight: 700;
    }}
    QPushButton#ResultAddBtn:hover {{
        background-color: {p.accent};
        color: #FFFFFF;
    }}
    QPushButton#ResultAddBtn:disabled {{
        background-color: {p.live_bg};
        color: {p.live_green};
    }}

    QPushButton#ResultPreviewBtn {{
        background-color: {p.surface_alt};
        border: 1px solid {p.border_subtle};
        border-radius: 14px;
        min-width: 28px;
        max-width: 28px;
        min-height: 28px;
        max-height: 28px;
    }}
    QPushButton#ResultPreviewBtn:hover {{
        background-color: {p.surface_hover};
        border-color: {p.accent};
    }}
    QPushButton#ResultPreviewBtn[previewing="true"] {{
        background-color: {p.accent};
        border-color: {p.accent};
    }}

    QListWidget#StationList {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 16px;
        padding: 6px;
        outline: none;
    }}
    QListWidget#StationList::item {{
        border: none;
        border-radius: 11px;
        padding: 0px;
        margin: 2px 0px;
        background-color: transparent;
    }}
    QListWidget#StationList::item:hover {{
        background-color: {p.surface_hover};
    }}
    QListWidget#StationList::item:selected {{
        background-color: {p.surface_active};
    }}

    #StationRowName {{
        font-size: 13px;
        font-weight: 600;
        color: {p.text};
    }}
    #StationRowName[active="true"] {{
        font-weight: 700;
        color: {p.accent};
    }}
    #StationRowHost {{
        font-size: 11px;
        color: {p.text_muted};
    }}

    QPushButton#RowActionBtn {{
        background-color: transparent;
        border: none;
        border-radius: 7px;
        min-width: 26px;
        max-width: 26px;
        min-height: 26px;
        max-height: 26px;
    }}
    QPushButton#RowActionBtn:hover {{
        background-color: {p.surface_alt};
    }}
    QPushButton#RowActionBtn:disabled {{
        opacity: 0.3;
    }}

    /* ===== SCROLLBAR ===== */
    QScrollBar:vertical {{
        background: transparent;
        width: 6px;
        margin: 4px 1px;
    }}
    QScrollBar::handle:vertical {{
        background: {p.border};
        border-radius: 3px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p.text_muted};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none;
        height: 0px;
    }}

    /* ===== DIALOGS & INPUTS ===== */
    QLineEdit {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 9px 12px;
        color: {p.text};
        font-size: 13px;
        selection-background-color: {p.accent};
    }}
    QLineEdit:focus {{
        border: 1px solid {p.accent};
    }}

    QPushButton#PrimaryBtn {{
        background-color: {p.accent};
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        padding: 8px 16px;
        font-size: 13px;
        font-weight: 700;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: {p.accent_hover};
    }}
    QPushButton#PrimaryBtn:disabled {{
        background-color: {p.border};
        color: {p.text_muted};
    }}

    QPushButton#SecondaryBtn {{
        background-color: {p.surface_alt};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 8px 14px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton#SecondaryBtn:hover {{
        background-color: {p.surface_hover};
    }}

    /* ===== CONTEXT MENU & TOOLTIPS ===== */
    QMenu {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 6px;
        color: {p.text};
    }}
    QMenu::item {{
        padding: 7px 24px 7px 14px;
        border-radius: 7px;
    }}
    QMenu::item:selected {{
        background-color: {p.surface_hover};
    }}
    QMenu::separator {{
        height: 1px;
        background: {p.border_subtle};
        margin: 5px 8px;
    }}

    QToolTip {{
        background-color: {p.surface_alt};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 4px 8px;
        font-size: 12px;
    }}
    """
