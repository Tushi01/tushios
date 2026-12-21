# SPDX-License-Identifier: GPL-3.0-or-later
"""Modulo UI condiviso delle app TushiOS (ISO13 I1/I7).

Unico punto in cui vivono header, card, pulsanti, dialoghi e foglio di
stile chiaro/scuro delle finestre tushios-*: le app lo importano da
/usr/share/tushios/ui (installato da tushios-branding) invece di
ricopiare costanti e stylesheet. I colori arrivano da tushios_tokens,
generato da branding/palette.json (sorgente unica).

Qt e' importato solo dentro le funzioni che costruiscono widget:
importare questo modulo (e leggere i token) funziona senza PyQt6.
"""
from __future__ import annotations

import os
from pathlib import Path

try:  # token generati, accanto a questo file in repo e nell'installato
    from tushios_tokens import COLORS, FONT_FAMILY, RADIUS_CARD, RADIUS_CONTROL
except ImportError:  # fallback minimo: branding non installato
    COLORS = {
        "navy": "#0B1533", "navyDeep": "#070B1E", "blue": "#2563EB",
        "blueDeep": "#1E40AF", "cyan": "#22D3EE", "teal": "#0E7490",
        "violet": "#7C3AED", "violetDarkText": "#6D28D9",
        "violetPressed": "#5B21B6", "light": "#F4F7FF",
        "textDark": "#111827", "textLight": "#F8FAFC",
        "textMutedOnDark": "#A8B3C7", "textMutedOnLight": "#52607A",
        "borderLight": "#DCE4F5", "white": "#FFFFFF",
        "surfaceDark": "#131E42", "borderDark": "#2B3A6E",
        "error": "#B91C1C", "warningBg": "#FEF3C7",
        "warningText": "#92400E",
    }
    FONT_FAMILY = "Inter"
    RADIUS_CARD = 24
    RADIUS_CONTROL = 12

C = COLORS
UI_DIR = "/usr/share/tushios/ui"


def bootstrap_path() -> None:
    """Rende importabile tushios_ui dalle app installate e dal repo.

    Le app chiamano una copia di queste tre righe (non possono importare
    il modulo per trovarlo): path installato + percorso relativo repo.
    """
    import sys
    for cand in (UI_DIR, str(Path(__file__).resolve().parent)):
        if cand not in sys.path:
            sys.path.insert(0, cand)


def is_dark(app=None, env=None, config_home=None) -> bool:
    """Tema scuro? Env esplicita > kdeglobals > palette Qt > chiaro."""
    env = os.environ if env is None else env
    forced = (env.get("TUSHIOS_UI_THEME") or "").strip().lower()
    if forced in ("dark", "scuro"):
        return True
    if forced in ("light", "chiaro"):
        return False
    home = Path(config_home or env.get("XDG_CONFIG_HOME")
                or Path.home() / ".config")
    try:
        for line in (home / "kdeglobals").read_text(
                encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("ColorScheme="):
                return "dark" in line.lower()
    except OSError:
        pass
    if app is not None:
        try:
            from PyQt6.QtGui import QPalette
            return app.palette().color(
                QPalette.ColorRole.Window).lightness() < 128
        except Exception:
            pass
    return False


def stylesheet(dark: bool = False) -> str:
    """Foglio di stile famiglia TushiOS (chiaro o scuro, stessi token)."""
    if dark:
        bg, surface, text = C["navy"], C["surfaceDark"], C["textLight"]
        muted, border = C["textMutedOnDark"], C["borderDark"]
        hover, input_bg = C["navy"], C["navyDeep"]
    else:
        bg, surface, text = C["light"], C["white"], C["textDark"]
        muted, border = C["textMutedOnLight"], C["borderLight"]
        hover, input_bg = "#EFF4FF", C["white"]
    return f"""
    QWidget {{ color: {text}; font-family: "{FONT_FAMILY}", "Noto Sans",
        sans-serif; font-size: 14px; }}
    QWidget#tushiosBody, QDialog, QMessageBox {{ background: {bg}; }}
    QFrame#tushiosHeader {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 {C['teal']}, stop:0.45 {C['blueDeep']},
            stop:1 {C['violetDarkText']});
        border: none; border-radius: {RADIUS_CARD}px;
    }}
    QLabel#tushiosTitle {{ color: {C['textLight']}; font-size: 26px;
        font-weight: 700; background: transparent; }}
    QLabel#tushiosSubtitle {{ color: {C['textLight']}; font-size: 14px;
        background: transparent; }}
    QLabel#tushiosBadge {{ color: {C['white']}; font-size: 11px;
        font-weight: 700; background: rgba(11, 21, 51, 0.45);
        border: 1px solid rgba(255, 255, 255, 0.55);
        border-radius: 10px; padding: 4px 10px; }}
    QFrame#tushiosCard {{ background: {surface};
        border: 1px solid {border}; border-radius: {RADIUS_CARD}px; }}
    QLabel#tushiosCardTitle {{ font-size: 16px; font-weight: 700;
        background: transparent; }}
    QLabel#tushiosMuted {{ color: {muted}; background: transparent; }}
    QLabel#tushiosChip {{ color: {muted}; font-size: 12px;
        font-weight: 600; background: {hover};
        border: 1px solid {border}; border-radius: 10px;
        padding: 3px 9px; }}
    QPushButton {{ background: {surface}; color: {text};
        border: 1px solid {border}; border-radius: {RADIUS_CONTROL}px;
        padding: 8px 18px; font-weight: 600; }}
    QPushButton:hover {{ background: {hover}; border-color: {C['blue']}; }}
    QPushButton:focus {{ border: 2px solid {C['violet']}; }}
    QPushButton:disabled {{ color: {muted}; }}
    QPushButton#tushiosPrimary {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {C['blue']}, stop:1 {C['violet']});
        color: {C['white']}; border: none; }}
    QPushButton#tushiosPrimary:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {C['blueDeep']}, stop:1 {C['violetDarkText']}); }}
    QPushButton#tushiosPrimary:pressed {{ background: {C['violetPressed']}; }}
    QPushButton#tushiosPrimary:focus {{ border: 2px solid {C['cyan']}; }}
    QPushButton#tushiosPrimary:disabled {{ background: {border};
        color: {muted}; }}
    QPushButton#tushiosDanger {{ background: {C['error']};
        color: {C['white']}; border: none; }}
    QCheckBox {{ spacing: 8px; background: transparent; }}
    QCheckBox::indicator {{ width: 18px; height: 18px;
        border: 2px solid {border}; border-radius: 5px;
        background: {surface}; }}
    QCheckBox::indicator:checked {{ background: {C['blue']};
        border-color: {C['blue']}; }}
    QCheckBox:focus::indicator {{ border-color: {C['violet']}; }}
    QLineEdit, QListWidget, QPlainTextEdit#tushiosLog {{
        background: {input_bg}; color: {text};
        border: 1px solid {border}; border-radius: {RADIUS_CONTROL}px;
        padding: 6px; }}
    QLineEdit:focus {{ border: 2px solid {C['cyan']}; }}
    QProgressBar {{ background: {hover}; border: 1px solid {border};
        border-radius: 8px; text-align: center; }}
    QProgressBar::chunk {{ border-radius: 8px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {C['cyan']}, stop:0.45 {C['blue']},
            stop:1 {C['violet']}); }}
    QScrollArea {{ border: none; background: transparent; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 12px; }}
    QScrollBar::handle:vertical {{ background: {border};
        border-radius: 5px; min-height: 32px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0; background: none; }}
    """


def icon_for(icon_name: str):
    """QIcon dal tema, con fallback ai file installati da branding."""
    from PyQt6.QtGui import QIcon
    icon = QIcon.fromTheme(icon_name)
    if icon.isNull():
        here = Path(__file__).resolve().parent
        for path in (
                f"/usr/share/icons/hicolor/scalable/apps/{icon_name}.svg",
                f"/usr/share/icons/hicolor/128x128/apps/{icon_name}.png",
                # repo (sviluppo/screenshot host): asset accanto al modulo
                str(here.parent / "assets" / "icons-svg"
                    / f"{icon_name}.svg"),
                str(here.parent / "assets" / "icons"
                    / f"{icon_name}-128.png"),
                str(here.parent / "assets" / "tushios.png"),
                "/usr/share/pixmaps/tushios.png"):
            if Path(path).exists():
                icon = QIcon(path)
                break
    return icon


def apply_app(app, app_id: str, display_name: str,
              icon_name: str = "tushios", dark=None) -> bool:
    """Identita' comune: nome, desktop file, font Inter, icona, stile.

    Ritorna True se il tema applicato e' scuro.
    """
    from PyQt6.QtGui import QFont, QFontDatabase
    app.setApplicationName(app_id)
    app.setApplicationDisplayName(display_name)
    app.setOrganizationName("TushiOS")
    app.setDesktopFileName(app_id)
    families = QFontDatabase.families()
    for preferred in (FONT_FAMILY, "Noto Sans", "DejaVu Sans"):
        if preferred in families:
            size = app.font().pointSizeF()
            app.setFont(QFont(preferred, round(size) if size > 0 else 11))
            break
    icon = icon_for(icon_name)
    if not icon.isNull():
        app.setWindowIcon(icon)
    dark = is_dark(app) if dark is None else dark
    app.setStyleSheet(stylesheet(dark))
    return dark


def header(title: str, subtitle: str, icon_name: str = "tushios",
           badge: str | None = None):
    """Header gradiente con logo: la firma visiva di ogni app."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout
    frame = QFrame()
    frame.setObjectName("tushiosHeader")
    row = QHBoxLayout(frame)
    row.setContentsMargins(22, 18, 22, 18)
    row.setSpacing(16)
    logo = QLabel()
    icon = icon_for(icon_name)
    if not icon.isNull():
        logo.setPixmap(icon.pixmap(56, 56))
    else:
        logo.setText("T")
        logo.setObjectName("tushiosTitle")
    logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    row.addWidget(logo)
    texts = QVBoxLayout()
    texts.setSpacing(4)
    title_label = QLabel(title)
    title_label.setObjectName("tushiosTitle")
    texts.addWidget(title_label)
    sub = QLabel(subtitle)
    sub.setObjectName("tushiosSubtitle")
    sub.setWordWrap(True)
    texts.addWidget(sub)
    row.addLayout(texts, 1)
    if badge:
        badge_label = QLabel(badge)
        badge_label.setObjectName("tushiosBadge")
        row.addWidget(badge_label, 0, Qt.AlignmentFlag.AlignTop)
    return frame


def card(title: str | None = None):
    """Card famiglia: ritorna (frame, layout verticale interno)."""
    from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout
    frame = QFrame()
    frame.setObjectName("tushiosCard")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 14, 18, 14)
    layout.setSpacing(8)
    if title:
        label = QLabel(title)
        label.setObjectName("tushiosCardTitle")
        layout.addWidget(label)
    return frame, layout


def button(text: str, primary: bool = False, danger: bool = False):
    from PyQt6.QtWidgets import QPushButton
    btn = QPushButton(text)
    if primary:
        btn.setObjectName("tushiosPrimary")
    elif danger:
        btn.setObjectName("tushiosDanger")
    return btn


def message(parent, title: str, text: str, kind: str = "info") -> None:
    """Dialogo informativo/avviso in stile, pulsanti in italiano."""
    from PyQt6.QtWidgets import QMessageBox
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Warning if kind == "warning"
                else QMessageBox.Icon.Information)
    box.addButton("Ho capito", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def confirm(parent, title: str, text: str, yes: str = "Sì",
            no: str = "Annulla", danger: bool = False) -> bool:
    """Conferma in stile: default sicuro (Annulla) se distruttiva."""
    from PyQt6.QtWidgets import QMessageBox
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Warning if danger
                else QMessageBox.Icon.Question)
    yes_btn = box.addButton(yes, QMessageBox.ButtonRole.AcceptRole)
    if danger:
        yes_btn.setObjectName("tushiosDanger")
    else:
        yes_btn.setObjectName("tushiosPrimary")
    no_btn = box.addButton(no, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(no_btn if danger else yes_btn)
    box.exec()
    return box.clickedButton() is yes_btn
