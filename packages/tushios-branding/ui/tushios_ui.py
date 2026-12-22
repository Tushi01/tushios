# SPDX-License-Identifier: GPL-3.0-or-later
"""Modulo UI condiviso delle app TushiOS (revamp vetro calmo).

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
    from tushios_tokens import (COLORS, ELEVATION, FOCUS, FONT_FAMILY,
                                GLASS, ICON_TINTS, MOTION, RADIUS,
                                RADIUS_CARD, RADIUS_CONTROL, SEMANTIC,
                                SPACING, SURFACE, TYPE_SCALE)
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
    RADIUS_CARD = 18
    RADIUS_CONTROL = 12
    SURFACE = {
        "dark": {"bg": "#0D1226", "s1": "#131A34", "s2": "#192242",
                 "s3": "#212C52", "line": "#344270", "text": "#F8FAFC",
                 "muted": "#A8B3C7"},
        "light": {"bg": "#EEF2FB", "s1": "#FFFFFF", "s2": "#F4F7FF",
                  "s3": "#E7EDFA", "line": "#D3DCF2", "text": "#111827",
                  "muted": "#52607A"}}
    SEMANTIC = {
        "light": {"ok": "#15803D", "warn": "#92400E", "error": "#B91C1C",
                  "info": "#1D4ED8", "okBg": "#DCFCE7", "warnBg": "#FEF3C7",
                  "errorBg": "#FEE2E2", "infoBg": "#DBEAFE"},
        "dark": {"ok": "#86EFAC", "warn": "#FCD34D", "error": "#FCA5A5",
                 "info": "#67E8F9", "okBg": "#14532D", "warnBg": "#713F12",
                 "errorBg": "#7F1D1D", "infoBg": "#1E3A8A"}}
    SPACING = {"grid": [4, 8, 12, 16, 24, 32, 48], "cardPadding": 20,
               "cardGap": 16, "windowMargin": 24, "panelTargetMin": 40}
    RADIUS = {"small": 8, "control": 12, "card": 18, "panel": 26,
              "window": 16, "pill": 999}
    ELEVATION = {}
    GLASS = {"blurRadiusMax": 24, "kwinBlurStrength": 4,
             "darkOpacity": 0.82, "lightOpacity": 0.88}
    MOTION = {"fastMs": 120, "baseMs": 180, "slowMs": 220,
              "desktopSwitchMs": 240, "easing": "cubic-bezier(.2,.8,.25,1)",
              "startScaleFrom": 0.96, "animationDurationFactor": 0.7}
    FOCUS = {"color": "#22D3EE", "widthPx": 2, "offsetPx": 2}
    TYPE_SCALE = {"display": 30, "title": 19, "subtitle": 15, "body": 14,
                  "secondary": 13, "minimum": 12}
    ICON_TINTS = {}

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


def surface(dark: bool = False) -> dict:
    return SURFACE["dark" if dark else "light"]


def semantic(dark: bool = False) -> dict:
    return SEMANTIC["dark" if dark else "light"]


def stylesheet(dark: bool = False) -> str:
    """Vetro calmo: superfici neutre a livelli, gradiente solo firma
    (azione primaria, progresso, selezione, indicatore attivo).
    Focus ciano 2px ovunque, testo minimo 12px (token TYPE_SCALE)."""
    s = surface(dark)
    sem = semantic(dark)
    bg, card, hover = s["bg"], s["s1"], s["s2"]
    text, muted, border = s["text"], s["muted"], s["line"]
    input_bg = s["s1"] if not dark else s["bg"]
    focus = FOCUS["color"]
    pills = "\n".join(
        f"    QLabel#tushiosPill-{kind} {{ color: {sem[kind]}; "
        f"background: {sem[kind + 'Bg']}; border: 1px solid {sem[kind]}; "
        f"border-radius: 999px; padding: 3px 10px; font-size: 12px; "
        f"font-weight: 700; }}"
        for kind in ("ok", "warn", "error", "info"))
    return f"""
    QWidget {{ color: {text}; font-family: "{FONT_FAMILY}", "Noto Sans",
        sans-serif; font-size: {TYPE_SCALE['body']}px; }}
    QWidget#tushiosBody, QDialog, QMessageBox {{ background: {bg}; }}
    QFrame#tushiosHeader {{ background: {card};
        border: 1px solid {border}; border-radius: {RADIUS['card']}px; }}
    QFrame#tushiosAccent {{ border: none; border-radius: 3px;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {C['cyan']}, stop:0.45 {C['blue']},
            stop:1 {C['violet']}); }}
    QLabel#tushiosTitle {{ color: {text};
        font-size: {TYPE_SCALE['display'] - 4}px; font-weight: 700;
        background: transparent; }}
    QLabel#tushiosSubtitle {{ color: {muted};
        font-size: {TYPE_SCALE['subtitle']}px; background: transparent; }}
    QLabel#tushiosBadge {{ color: {sem['info']};
        background: {sem['infoBg']}; border: 1px solid {sem['info']};
        font-size: 11px; font-weight: 700; border-radius: 999px;
        padding: 4px 10px; }}
    QFrame#tushiosCard {{ background: {card};
        border: 1px solid {border}; border-radius: {RADIUS['card']}px; }}
    QFrame#tushiosCardRecommended {{ background: {card};
        border: 2px solid {C['cyan']}; border-radius: {RADIUS['card']}px; }}
    QFrame#tushiosHero {{ background: {hover};
        border: 1px solid {border}; border-radius: {RADIUS['card']}px; }}
    QLabel#tushiosCardTitle {{ font-size: {TYPE_SCALE['title'] - 2}px;
        font-weight: 700; background: transparent; }}
    QLabel#tushiosSection {{ color: {muted}; font-size: 12px;
        font-weight: 700; letter-spacing: 1px; background: transparent; }}
    QLabel#tushiosMuted, QLabel#sotto {{ color: {muted};
        background: transparent; }}
    QLabel#titolo {{ color: {text}; font-size: 20px; font-weight: 700;
        background: transparent; }}
    QLabel#tushiosChip {{ color: {muted}; font-size: 12px;
        font-weight: 600; background: {hover};
        border: 1px solid {border}; border-radius: 999px;
        padding: 3px 9px; }}
{pills}
    QFrame#tushiosSidebar {{ background: {hover};
        border: 1px solid {border}; border-radius: {RADIUS['card']}px; }}
    QPushButton#tushiosNav {{ background: transparent; color: {text};
        border: none; border-radius: {RADIUS['control']}px;
        padding: 9px 12px; text-align: left; font-weight: 600; }}
    QPushButton#tushiosNav:hover {{ background: {s['s3']}; }}
    QPushButton#tushiosNavActive {{ background: {s['s3']}; color: {text};
        border: none; border-left: 3px solid {C['cyan']};
        border-radius: {RADIUS['control']}px; padding: 9px 12px;
        text-align: left; font-weight: 700; }}
    QPushButton#tushiosNav:focus, QPushButton#tushiosNavActive:focus {{
        border: 2px solid {focus}; }}
    QFrame#tushiosDropZone {{ background: {hover};
        border: 2px dashed {C['blue']};
        border-radius: {RADIUS['card']}px; }}
    QFrame#tushiosDropZone[dragActive="true"] {{
        background: {sem['infoBg']}; border-color: {C['cyan']}; }}
    QLabel#tushiosTimelineDot {{ color: {C['cyan']}; font-size: 18px;
        background: transparent; }}
    QPushButton {{ background: {card}; color: {text};
        border: 1px solid {border}; border-radius: {RADIUS['control']}px;
        padding: 8px 18px; font-weight: 600; min-height: 22px; }}
    QPushButton:hover {{ background: {hover}; border-color: {C['blue']}; }}
    QPushButton:focus {{ border: 2px solid {focus}; padding: 7px 17px; }}
    QPushButton:disabled {{ color: {muted}; background: {hover}; }}
    QPushButton#tushiosPrimary, QPushButton#primario {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {C['blue']}, stop:1 {C['violet']});
        color: {C['white']}; border: none; }}
    QPushButton#tushiosPrimary:hover, QPushButton#primario:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {C['blueDeep']}, stop:1 {C['violetDarkText']}); }}
    QPushButton#tushiosPrimary:pressed, QPushButton#primario:pressed {{ background: {C['violetPressed']}; }}
    QPushButton#tushiosPrimary:focus, QPushButton#primario:focus {{ border: 2px solid {focus};
        padding: 7px 17px; }}
    QPushButton#tushiosPrimary:disabled, QPushButton#primario:disabled {{ background: {border};
        color: {muted}; }}
    QPushButton#tushiosDanger {{ background: {C['error']};
        color: {C['white']}; border: none; }}
    QCheckBox {{ spacing: 8px; background: transparent; }}
    QCheckBox::indicator {{ width: 18px; height: 18px;
        border: 2px solid {border}; border-radius: 5px;
        background: {card}; }}
    QCheckBox::indicator:checked {{ background: {C['blue']};
        border-color: {C['blue']}; }}
    QCheckBox:focus::indicator {{ border-color: {focus}; }}
    QCheckBox#tushiosToggle::indicator {{ width: 42px; height: 22px;
        border-radius: 11px; background: {s['s3']};
        border: 1px solid {border}; }}
    QCheckBox#tushiosToggle::indicator:checked {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {C['blue']}, stop:1 {C['violet']});
        border-color: {C['blue']}; }}
    QLineEdit, QListWidget, QPlainTextEdit#tushiosLog {{
        background: {input_bg}; color: {text};
        border: 1px solid {border}; border-radius: {RADIUS['control']}px;
        padding: 6px; }}
    QListWidget::item {{ padding: 10px; border-radius: {RADIUS['control']}px; }}
    QListWidget::item:selected {{ background: {sem['infoBg']};
        color: {text}; }}
    QListWidget:focus, QLineEdit:focus {{ border: 2px solid {focus}; }}
    QProgressBar {{ background: {s['s3']}; border: none;
        border-radius: 8px; text-align: center; min-height: 16px; }}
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
           badge: str | None = None, pills: list | None = None):
    """Header calmo revamp: superficie neutra, barra accento gradiente
    firma, icona tinta-app, pillole di stato opzionali (stato prima
    delle azioni). Niente piu' header a gradiente pieno."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout
    frame = QFrame()
    frame.setObjectName("tushiosHeader")
    row = QHBoxLayout(frame)
    row.setContentsMargins(18, 16, 20, 16)
    row.setSpacing(16)
    accent = QFrame()
    accent.setObjectName("tushiosAccent")
    accent.setFixedWidth(6)
    row.addWidget(accent)
    logo = QLabel()
    icon = icon_for(icon_name)
    if not icon.isNull():
        logo.setPixmap(icon.pixmap(52, 52))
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
    if pills:
        pill_row = QHBoxLayout()
        pill_row.setSpacing(8)
        for text, kind in pills:
            pill_row.addWidget(status_pill(text, kind))
        pill_row.addStretch(1)
        texts.addLayout(pill_row)
    row.addLayout(texts, 1)
    if badge:
        badge_label = QLabel(badge)
        badge_label.setObjectName("tushiosBadge")
        row.addWidget(badge_label, 0, Qt.AlignmentFlag.AlignTop)
    return frame


def status_pill(text: str, kind: str = "ok"):
    """Pillola di stato semantica: ok/warn/error/info (mai solo colore:
    il testo dice lo stato)."""
    from PyQt6.QtWidgets import QLabel
    label = QLabel(text)
    label.setObjectName(f"tushiosPill-{kind if kind in SEMANTIC['light'] else 'info'}")
    label.setAccessibleName(text)
    return label


def sidebar(items: list, current: str | None = None, on_select=None):
    """Sidebar di navigazione (Centro di controllo): items = [(id, testo)]
    oppure [(id, testo, stato)]; on_select(id) al clic."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout
    frame = QFrame()
    frame.setObjectName("tushiosSidebar")
    frame.setMinimumWidth(208)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(12, 12, 12, 12)
    layout.setSpacing(4)
    buttons = {}
    for item in items:
        item_id, text = item[0], item[1]
        btn = QPushButton(text)
        btn.setObjectName("tushiosNavActive" if item_id == current
                          else "tushiosNav")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setAccessibleName(text)
        if on_select is not None:
            btn.clicked.connect(lambda _=False, i=item_id: on_select(i))
        layout.addWidget(btn)
        buttons[item_id] = btn
        if len(item) > 2 and item[2]:
            state = QLabel(item[2])
            state.setObjectName("tushiosMuted")
            state.setWordWrap(True)
            layout.addWidget(state)
    layout.addStretch(1)
    frame.nav_buttons = buttons  # per aggiornare l'attivo senza rebuild
    return frame


def set_sidebar_current(frame, current: str) -> None:
    for item_id, btn in getattr(frame, "nav_buttons", {}).items():
        btn.setObjectName("tushiosNavActive" if item_id == current
                          else "tushiosNav")
        btn.style().unpolish(btn)
        btn.style().polish(btn)


def toggle(text: str, checked: bool = False):
    """Interruttore a pillola (QCheckBox stilizzato, tastiera nativa)."""
    from PyQt6.QtWidgets import QCheckBox
    box = QCheckBox(text)
    box.setObjectName("tushiosToggle")
    box.setChecked(checked)
    return box


def drop_zone(title: str, subtitle: str, on_files,
              suffixes=(".exe", ".msi")):
    """Zona di rilascio file (Programmi Windows): trascina .exe/.msi,
    on_files([percorsi]) solo per i suffissi accettati."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout

    class _DropZone(QFrame):
        def __init__(self):
            super().__init__()
            self.setObjectName("tushiosDropZone")
            self.setAcceptDrops(True)
            self.setAccessibleName(title)
            self.setAccessibleDescription(subtitle)
            layout = QVBoxLayout(self)
            layout.setContentsMargins(20, 18, 20, 18)
            layout.setSpacing(4)
            head = QLabel(title)
            head.setObjectName("tushiosCardTitle")
            head.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(head)
            sub = QLabel(subtitle)
            sub.setObjectName("tushiosMuted")
            sub.setWordWrap(True)
            sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(sub)

        def _paths(self, event):
            return [url.toLocalFile() for url in event.mimeData().urls()
                    if url.isLocalFile()
                    and url.toLocalFile().lower().endswith(suffixes)]

        def dragEnterEvent(self, event):  # noqa: N802 (Qt)
            if self._paths(event):
                self.setProperty("dragActive", True)
                self.style().unpolish(self)
                self.style().polish(self)
                event.acceptProposedAction()

        def dragLeaveEvent(self, event):  # noqa: N802 (Qt)
            self.setProperty("dragActive", False)
            self.style().unpolish(self)
            self.style().polish(self)

        def dropEvent(self, event):  # noqa: N802 (Qt)
            paths = self._paths(event)
            self.dragLeaveEvent(event)
            if paths:
                event.acceptProposedAction()
                on_files(paths)

    return _DropZone()


def timeline(items: list):
    """Timeline verticale (Recovery): items = dict con title, subtitle,
    badge opzionale, recommended bool. Ritorna (frame, righe cliccabili
    via callback in item['on_click'] se presente)."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel,
                                 QPushButton, QVBoxLayout)
    frame = QFrame()
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(SPACING["cardGap"] // 2)
    for item in items:
        row_frame = QFrame()
        row_frame.setObjectName(
            "tushiosCardRecommended" if item.get("recommended")
            else "tushiosCard")
        row = QHBoxLayout(row_frame)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(12)
        dot = QLabel("●")
        dot.setObjectName("tushiosTimelineDot")
        dot.setAlignment(Qt.AlignmentFlag.AlignTop)
        row.addWidget(dot)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel(item["title"])
        title.setObjectName("tushiosCardTitle")
        texts.addWidget(title)
        if item.get("subtitle"):
            sub = QLabel(item["subtitle"])
            sub.setObjectName("tushiosMuted")
            sub.setWordWrap(True)
            texts.addWidget(sub)
        row.addLayout(texts, 1)
        if item.get("badge"):
            row.addWidget(status_pill(item["badge"],
                                      item.get("badge_kind", "info")),
                          0, Qt.AlignmentFlag.AlignTop)
        if item.get("on_click") is not None:
            btn = QPushButton(item.get("action", "Scegli"))
            if item.get("recommended"):
                btn.setObjectName("tushiosPrimary")
            btn.clicked.connect(
                lambda _=False, cb=item["on_click"]: cb())
            row.addWidget(btn, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(row_frame)
    return frame


def hero(title: str, subtitle: str, icon_name: str = "tushios"):
    """Hero calmo (Gaming): superficie s2 + accento, non gradiente pieno.
    Ritorna (frame, layout) per toggle/stato sotto il titolo."""
    from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout
    frame = QFrame()
    frame.setObjectName("tushiosHero")
    outer = QVBoxLayout(frame)
    outer.setContentsMargins(20, 16, 20, 16)
    outer.setSpacing(10)
    row = QHBoxLayout()
    row.setSpacing(14)
    accent = QFrame()
    accent.setObjectName("tushiosAccent")
    accent.setFixedWidth(6)
    row.addWidget(accent)
    logo = QLabel()
    icon = icon_for(icon_name)
    if not icon.isNull():
        logo.setPixmap(icon.pixmap(48, 48))
    row.addWidget(logo)
    texts = QVBoxLayout()
    head = QLabel(title)
    head.setObjectName("tushiosTitle")
    texts.addWidget(head)
    sub = QLabel(subtitle)
    sub.setObjectName("tushiosSubtitle")
    sub.setWordWrap(True)
    texts.addWidget(sub)
    row.addLayout(texts, 1)
    outer.addLayout(row)
    return frame, outer

def card(title: str | None = None):
    """Card famiglia: ritorna (frame, layout verticale interno)."""
    from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout
    frame = QFrame()
    frame.setObjectName("tushiosCard")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(SPACING['cardPadding'], 16,
                              SPACING['cardPadding'], 16)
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
