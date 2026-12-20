#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Benvenuto di TushiOS: prime azioni senza terminale.

Interfaccia grafica PyQt6 (importata solo quando serve la GUI, così
--check/--version funzionano anche senza Qt e senza display).

Comportamento all'avvio automatico (--autostart):
- sessione live: la finestra si mostra sempre;
- sistema installato: si mostra una sola volta, al primo accesso.
  Chi la vuole rivedere all'avvio successivo toglie la spunta da
  "Non mostrare più all'avvio" (oppure la riapre dal menu).
"""
from __future__ import annotations

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

VERSION = "0.2.0"
# Ritardo welcome in live+autostart (ISO10): lascia assestare
# pannello/desktop prima della finestra; installato/manuale subito.
AUTOSTART_LIVE_DELAY_MS = 25000


def autostart_delay_ms(autostart: bool, live: bool) -> int:
    return AUTOSTART_LIVE_DELAY_MS if autostart and live else 0
APP_NAME = "Benvenuto in TushiOS"


def resolve_config_dir(env: dict | None = None, home: Path | None = None) -> Path:
    """Cartella di configurazione utente (XDG), sempre assoluta.

    Un XDG_CONFIG_HOME relativo va ignorato (specifica XDG): altrimenti
    il file "non mostrare più" finirebbe in una cartella diversa a ogni
    avvio, a seconda della directory corrente, e la finestra
    ricomparirebbe a ogni login nonostante la spunta.
    """
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    xdg = env.get("XDG_CONFIG_HOME", "")
    base = Path(xdg) if xdg and Path(xdg).is_absolute() else home / ".config"
    return base / "tushios"


CONFIG_DIR = resolve_config_dir()
DONE_FILE = CONFIG_DIR / "welcome-done"

URL_WIKI_IT = "https://wiki.archlinux.org/title/Main_page_(Italiano)"
URL_WIKI_NVIDIA = "https://wiki.archlinux.org/title/NVIDIA"
URL_FLATHUB = "https://flathub.org/it"
# Kernel di default di TushiOS: linux-lts -> driver per LTS (vedi NOTION-SPEC).
NVIDIA_COMMAND = "sudo pacman -Syu nvidia-open-lts nvidia-utils"
# Modulo Backup di KDE (pacchetto kup, da ISO6): id KCM da verificare
# in VM sull'ISO6 (etichetta italiana reale inclusa). Se l'id fosse
# diverso, systemsettings apre comunque le Impostazioni: degrado
# accettabile, mai un crash.
KUP_KCM = "kcm_kup"
# Segnali di presenza di kup: eseguibili nel PATH oppure file del
# modulo KCM. Più segnali perché i nomi possono variare tra versioni.
KUP_BINARIES = ("kup-daemon", "kup-filedigger")
KUP_MARKERS = (
    "/usr/share/applications/kcm_kup.desktop",
    "/usr/lib/qt6/plugins/plasma/kcms/systemsettings_qwidgets/kcm_kup.so",
    "/usr/lib/qt6/plugins/plasma/kcms/kcm_kup.so",
)
# Stamp scritto da tushios-firstboot SOLO a Flathub configurato
# (iso/airootfs/usr/local/bin/tushios-firstboot, servizio
# tushios-flathub.service con retry dispatcher NM + timer 30 min).
FLATHUB_STAMP = Path("/var/lib/tushios/flathub-done")

# Palette ufficiale (packages/tushios-branding/branding/palette.json).
NAVY = "#0B1533"
BLUE = "#2563EB"
SKY = "#38BDF8"
CYAN = "#22D3EE"
VIOLET = "#7C3AED"
PURPLE = "#A855F7"
TEAL = "#0E7490"
# Varianti scure per superfici con testo bianco (contrasto WCAG >= 4.5:1,
# audit docs/I18N-A11Y.md §2.2): il ciano pieno #22D3EE sotto il titolo
# dava 1.7:1, inutilizzabile anche per testo grande.
BLUE_DARK = "#1D4ED8"
VIOLET_DARK = "#6D28D9"
LIGHT = "#F4F7FF"
TEXT_DARK = "#111827"
TEXT_LIGHT = "#F8FAFC"
TEXT_MUTED = "#52607A"
BORDER = "#DCE4F5"
ICON_PATHS = (
    "/usr/share/icons/hicolor/scalable/apps/tushios.svg",
    "/usr/share/icons/hicolor/256x256/apps/tushios.png",
    "/usr/share/pixmaps/tushios.png",
)


# ---------------------------------------------------------------- sistema
def is_live(run_archiso: Path = Path("/run/archiso"),
            cmdline_path: Path = Path("/proc/cmdline")) -> bool:
    """True se siamo nella sessione live di archiso.

    Solo segnali del sistema di avvio (mount archiso, parametri kernel
    che i bootloader live passano sempre): MAI il nome utente. Un utente
    installato chiamato "tushios" (nome plausibilissimo su TushiOS)
    veniva scambiato per la live per sempre: finestra a ogni login,
    scheda "Installa" sul sistema già installato e aggiornamenti
    bloccati dal messaggio "in live non servono".
    """
    if run_archiso.exists():
        return True
    try:
        cmdline = cmdline_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        cmdline = ""
    return "archisobasedir" in cmdline or "archisolabel" in cmdline


def process_running(name: str, proc: Path = Path("/proc")) -> bool:
    """True se un processo con quel nome (comm) è già in esecuzione."""
    try:
        entries = list(proc.iterdir())
    except OSError:
        return False
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            comm = (entry / "comm").read_text(
                encoding="utf-8", errors="ignore").strip()
        except OSError:
            continue
        if comm == name:
            return True
    return False


def ram_gib() -> float | None:
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) / 1024 / 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def parse_lspci_nvidia(out: str) -> str | None:
    """Nome della GPU NVIDIA dall'output di lspci, se presente."""
    for line in out.splitlines():
        low = line.lower()
        if "nvidia" in low and ("vga" in low or "3d controller" in low
                                or "display controller" in low):
            return line.split(":", 2)[-1].strip()
    return None


def nvidia_status() -> tuple[str, str | None]:
    """("presente", nome) | ("assente", None) | ("sconosciuto", None).

    "Sconosciuto" (lspci assente o in errore) va distinto da "assente":
    dire "nessuna scheda rilevata" a chi ce l'ha perché manca pciutils
    è un falso negativo che manda l'utente sulla strada sbagliata.
    """
    lspci = shutil.which("lspci")
    if not lspci:
        return ("sconosciuto", None)
    try:
        out = subprocess.run(
            [lspci], capture_output=True, text=True, timeout=5, check=False
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ("sconosciuto", None)
    gpu = parse_lspci_nvidia(out)
    return ("presente", gpu) if gpu else ("assente", None)


def tool_status() -> dict[str, str | None]:
    return {
        "calamares": shutil.which("calamares"),
        "pkexec": shutil.which("pkexec"),
        "tushios-update": shutil.which("tushios-update"),
        "konsole": shutil.which("konsole"),
        "plasma-discover": shutil.which("plasma-discover") or shutil.which("discover"),
        "systemsettings": shutil.which("systemsettings"),
        "lspci": shutil.which("lspci"),
        "xdg-open": shutil.which("xdg-open"),
        "flatpak": shutil.which("flatpak"),
        "kup-daemon": shutil.which("kup-daemon"),
        "dolphin": shutil.which("dolphin"),
        "tushios-windows": shutil.which("tushios-windows"),
    }


def kup_available(which=shutil.which,
                  markers: tuple[str, ...] = KUP_MARKERS) -> bool:
    """True se il modulo Backup KDE (kup) risulta installato.

    In ISO5 (e se l'utente lo rimuove) kup non c'è: la scheda deve
    dirlo onestamente invece di aprire Impostazioni a vuoto.
    """
    if any(which(name) for name in KUP_BINARIES):
        return True
    return any(Path(marker).exists() for marker in markers)


def flathub_status(stamp: Path = FLATHUB_STAMP,
                   flatpak: str | None = None,
                   run=subprocess.run) -> str:
    """("pronto" | "non-pronto" | "sconosciuto") per il remote Flathub.

    - stamp firstboot presente: pronto. Se poi l'utente ha rimosso il
      remote a mano, la sua scelta va rispettata (come fa il servizio):
      niente avvisi.
    - stamp assente e flatpak presente: si guarda `flatpak remotes`
      con timeout breve; remote presente = pronto (stamp solo non
      scritto), assente = non-pronto (retry automatico in corso).
    - flatpak assente o controllo fallito/lento: sconosciuto, e la GUI
      NON mostra avvisi: mai falsi allarmi.
    """
    if stamp.exists():
        return "pronto"
    flatpak = shutil.which("flatpak") if flatpak is None else flatpak
    if not flatpak:
        return "sconosciuto"
    try:
        out = run([flatpak, "remotes", "--system", "--columns=name"],
                  capture_output=True, text=True, timeout=3, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return "sconosciuto"
    if out.returncode != 0:
        return "sconosciuto"
    remotes = {line.strip() for line in out.stdout.splitlines()}
    return "pronto" if "flathub" in remotes else "non-pronto"


def pyqt6_available() -> bool:
    try:
        import PyQt6.QtWidgets  # noqa: F401
    except Exception:
        return False
    return True


def set_done(done: bool) -> None:
    """Ricorda (o dimentica) che la finestra è già stata mostrata."""
    if done:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        DONE_FILE.touch()
    else:
        DONE_FILE.unlink(missing_ok=True)


def run_check() -> int:
    ram = ram_gib()
    print(f"tushios-welcome {VERSION}")
    print(f"modalità: {'live' if is_live() else 'installato'}")
    print(f"kernel: {platform.release()} ({platform.machine()})")
    print(f"ram: {f'{ram:.1f} GiB' if ram else 'sconosciuta'}")
    print(f"pyqt6: {'sì' if pyqt6_available() else 'no'}")
    print(f"display: {'sì' if os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY') else 'no'}")
    for name, path in tool_status().items():
        print(f"{name}: {path or 'non trovato'}")
    print(f"kup (backup): {'presente' if kup_available() else 'assente'}")
    print(f"flathub: {flathub_status()}")
    print(f"file-non-mostrare-più: {DONE_FILE} ({'presente' if DONE_FILE.exists() else 'assente'})")
    return 0


# ------------------------------------------------------------------- GUI
def launch(argv: list[str]) -> subprocess.Popen | None:
    """Avvia un programma scollegato dalla finestra di benvenuto.

    Restituisce il processo (per accorgersi se muore subito) o None se
    non è partito affatto.
    """
    try:
        return subprocess.Popen(argv, start_new_session=True,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
    except OSError:
        return None


def scaled_stylesheet(css: str, scale: float) -> str:
    """Ingrandisce le dimensioni px del foglio di stile.

    I px di Qt sono già logici (HiDPI ok), ma ignorano la dimensione
    testo scelta dall'utente in KDE: chi usa caratteri grandi per
    ipovisione si ritroverebbe questa finestra piccola come prima.
    Con scale=1 (default) il foglio resta identico.
    """
    if scale <= 1.0:
        return css
    return re.sub(r"(\d+)px",
                  lambda m: f"{max(1, round(int(m.group(1)) * scale))}px",
                  css)


STYLESHEET = f"""
    QWidget {{ color: {TEXT_DARK}; font-size: 14px; }}
    /* Header: gradiente scurito (teal -> blu scuro -> viola scuro) così
       titolo e sottotitolo chiari superano 4.5:1 su tutta la larghezza:
       5.1:1 sul teal, 6.4:1 sul blu, 6.8:1 sul viola (prima: 1.7:1
       sul ciano iniziale). Badge/logo su velo navy scuro, non bianco:
       il velo chiaro schiariva il fondo e abbassava il contrasto. */
    QFrame#header {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 {TEAL}, stop:0.45 {BLUE_DARK}, stop:1 {VIOLET_DARK});
        border: none;
    }}
    QLabel#titolo {{ color: {TEXT_LIGHT}; font-size: 30px; font-weight: 700; }}
    QLabel#sottotitolo {{ color: {TEXT_LIGHT}; font-size: 15px; }}
    QLabel#badge {{
        color: #FFFFFF; font-size: 11px; font-weight: 700;
        background: rgba(11, 16, 38, 0.40);
        border: 1px solid rgba(255, 255, 255, 0.55);
        border-radius: 10px; padding: 4px 10px;
    }}
    QLabel#logoFallback {{
        color: {TEXT_LIGHT}; font-size: 38px; font-weight: 800;
        background: rgba(11, 16, 38, 0.35);
        border: 1px solid rgba(255, 255, 255, 0.55);
        border-radius: 18px;
    }}
    QWidget#body {{ background: {LIGHT}; }}
    QLabel#sezione {{
        color: {TEXT_MUTED}; font-size: 12px; font-weight: 700;
        letter-spacing: 1px;
    }}
    QPushButton#card {{
        background: #FFFFFF; border: 1px solid {BORDER};
        border-radius: 16px; padding: 0; text-align: left;
    }}
    QPushButton#card:hover {{ background: #EFF4FF; border-color: {BLUE}; }}
    QPushButton#card:pressed {{ background: #E2EAFB; }}
    QPushButton#card:focus {{ border: 2px solid {VIOLET}; }}
    QPushButton#primario {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {BLUE}, stop:1 {VIOLET});
        border: none; border-radius: 16px; padding: 0; text-align: left;
    }}
    QPushButton#primario:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {BLUE_DARK}, stop:1 {VIOLET_DARK});
    }}
    QPushButton#primario:pressed {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #1E40AF, stop:1 #5B21B6);
    }}
    QPushButton#primario:focus {{ border: 2px solid {NAVY}; }}
    QLabel#cardTitolo {{ font-size: 16px; font-weight: 700; }}
    QLabel#cardTesto {{ color: {TEXT_MUTED}; font-size: 13px; }}
    QLabel#cardTitoloPrimario {{
        color: #FFFFFF; font-size: 18px; font-weight: 700;
    }}
    /* Bianco pieno (non #E0EAFF): 5.2:1 sul blu e 5.7:1 sul viola del
       gradiente scheda, sopra il minimo 4.5:1 per testo da 13px. */
    QLabel#cardTestoPrimario {{ color: #FFFFFF; font-size: 13px; }}
    /* Chevron blu scuro, non SKY: #38BDF8 su bianco è 2.1:1, sotto
       anche il minimo 3:1 per elementi grafici grandi. */
    QLabel#chevron {{ color: {BLUE_DARK}; font-size: 24px; font-weight: 700; }}
    QLabel#chevronPrimario {{ color: #FFFFFF; font-size: 24px; font-weight: 700; }}
    QLabel#chipPrimario {{
        color: #FFFFFF; font-size: 20px; font-weight: 800;
        font-family: "Inter", "Noto Sans", "DejaVu Sans";
        background: rgba(11, 16, 38, 0.30); border-radius: 12px;
    }}
    QFrame#footer {{
        background: #FFFFFF; border: none;
        border-top: 1px solid {BORDER};
    }}
    QLabel#info {{ color: {TEXT_MUTED}; font-size: 12px; }}
    QCheckBox {{ color: {TEXT_DARK}; font-size: 13px; spacing: 8px; }}
    /* Senza questa regola lo stile sopprime l'indicatore di focus
       nativo e la casella è invisibile da tastiera. */
    QCheckBox:focus {{
        border: 2px solid {VIOLET}; border-radius: 6px; padding: 2px;
    }}
    QFrame#hint {{
        background: #E0EAFF; border: 1px solid {BORDER};
        border-radius: 12px;
    }}
    QLabel#hintTesto {{ color: {NAVY}; font-size: 13px; }}
    QFrame#avviso {{
        background: #FEF3C7; border: 1px solid #F59E0B;
        border-radius: 12px;
    }}
    /* #92400E su #FEF3C7: ~7:1, sopra il minimo 4.5:1. */
    QLabel#avvisoTesto {{ color: #92400E; font-size: 13px; }}
    QPushButton#chiudi, QDialog QPushButton, QMessageBox QPushButton {{
        background: #FFFFFF; border: 1px solid {BORDER};
        border-radius: 10px; padding: 8px 20px; font-weight: 600;
    }}
    QPushButton#chiudi:hover, QDialog QPushButton:hover,
    QMessageBox QPushButton:hover {{
        background: #EFF4FF; border-color: {BLUE};
    }}
    QPushButton#chiudi:focus, QDialog QPushButton:focus,
    QPushButton#avvisoBtn:focus {{
        border: 2px solid {VIOLET};
    }}
    QPushButton#avvisoBtn {{
        background: #FFFFFF; border: 1px solid #F59E0B;
        border-radius: 10px; padding: 6px 14px; font-weight: 600;
        color: #92400E;
    }}
    QPushButton#avvisoBtn:hover {{ background: #FFFBEB; }}
    QDialog, QMessageBox {{ background: {LIGHT}; }}
    QLabel#dialogTitolo {{ font-size: 22px; font-weight: 700; }}
    QLabel#dialogTesto {{ font-size: 14px; }}
    QScrollArea {{ border: none; background: transparent; }}
    QScrollArea:focus {{ border: 2px solid {VIOLET}; border-radius: 8px; }}
    /* Il contenuto scorrevole non deve disegnare il proprio sfondo
       (di default grigiastro): si vede quello della finestra/dialog. */
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QWidget#scrollContenuto {{ background: transparent; }}
    QScrollBar:vertical {{
        background: transparent; width: 12px; margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: #A8BEEB; border-radius: 5px; min-height: 32px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0; background: none;
    }}
"""


def run_gui(autostart: bool = False) -> int:
    try:
        from PyQt6.QtCore import QLockFile, QSize, Qt, QTimer, QUrl
        from PyQt6.QtGui import (
            QDesktopServices, QFont, QFontDatabase, QIcon, QKeySequence,
            QShortcut,
        )
        from PyQt6.QtWidgets import (
            QApplication, QCheckBox, QDialog, QFrame, QGridLayout,
            QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea,
            QSizePolicy, QVBoxLayout, QWidget,
        )
    except Exception as exc:  # Qt assente: messaggio chiaro, niente crash
        print(f"Impossibile avviare l'interfaccia grafica (PyQt6): {exc}",
              file=sys.stderr)
        print("Installa il pacchetto python-pyqt6, oppure usa --check.",
              file=sys.stderr)
        return 2

    live = is_live()
    tools = tool_status()
    app = QApplication(sys.argv)
    app.setApplicationName("tushios-welcome")
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("TushiOS")
    # Senza desktopFileName, su Wayland la barra delle applicazioni non
    # abbina la finestra alla sua icona/launcher (icona generica).
    app.setDesktopFileName("tushios-welcome")

    # Una sola finestra: riaprirla dal menu mentre è già aperta (es.
    # dall'avvio automatico) non deve duplicarla. Il lock è però
    # best-effort: se la cartella runtime manca o non è scrivibile si
    # apre comunque (meglio due finestre che nessuna, in silenzio).
    runtime = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    lock = QLockFile(str(Path(runtime) / "tushios-welcome.lock"))
    if not lock.tryLock(0) and \
            lock.error() == QLockFile.LockError.LockFailedError:
        return 0

    # Font Inter se presente (è il font del branding), altrimenti un
    # sans di sistema leggibile: mai un fallback casuale. La dimensione
    # scelta dall'utente (testo grande in KDE) va rispettata, non
    # schiacciata a 11pt: da lì deriva anche la scala del foglio stile.
    user_pt = app.font().pointSizeF()
    base_pt = max(11.0, user_pt) if user_pt > 0 else 11.0
    scale = min(1.6, base_pt / 11.0)
    families = QFontDatabase.families()
    for preferred in ("Inter", "Noto Sans", "DejaVu Sans"):
        if preferred in families:
            app.setFont(QFont(preferred, round(base_pt)))
            break

    icon = QIcon.fromTheme("tushios")
    if icon.isNull():
        for path in ICON_PATHS:
            if Path(path).exists():
                icon = QIcon(path)
                break
    if not icon.isNull():
        app.setWindowIcon(icon)

    # Primo avvio sul sistema installato: "già mostrata" si segna DOPO
    # che la finestra è comparsa davvero (in fondo a run_gui), non
    # prima: se qualcosa va storto nella costruzione, al prossimo login
    # deve riprovarci. Se l'utente toglie la spunta in basso, il file
    # viene rimosso e la rivedrà al prossimo accesso.
    # In live non si segna nulla: lì la finestra serve sempre.
    segna_mostrata = autostart and not live

    win = QWidget()
    win.setWindowTitle(APP_NAME)
    win.resize(round(900 * scale), round(690 * scale))
    win.setMinimumSize(round(720 * scale), round(560 * scale))
    # Tetto alla dimensione: massimizzata su un 1080p la finestra
    # resterebbe mezza vuota (le schede non hanno altro da mostrare).
    win.setMaximumSize(round(1024 * scale), round(790 * scale))
    win.setStyleSheet(scaled_stylesheet(STYLESHEET, scale))
    # Da tastiera: Esc o Ctrl+Q chiudono, come nelle altre finestre.
    QShortcut(QKeySequence("Esc"), win, win.close)
    QShortcut(QKeySequence("Ctrl+Q"), win, win.close)
    if not icon.isNull():
        win.setWindowIcon(icon)

    def warn(titolo: str, testo: str) -> None:
        QMessageBox.warning(win, titolo, testo)

    def info_box(titolo: str, testo: str) -> None:
        QMessageBox.information(win, titolo, testo)

    def open_url(url: str) -> None:
        if not QDesktopServices.openUrl(QUrl(url)):
            warn("Non riesco ad aprire il link", f"Apri manualmente:\n{url}")

    # --- azioni -------------------------------------------------------
    # Chi arriva da Windows fa doppio clic sulle schede: senza guardia
    # partirebbero due installer / due aggiornamenti. Ogni azione ha un
    # tempo morto dopo l'avvio, e per installer/aggiornamento si guarda
    # anche se il programma è già aperto.
    ultimi_avvii: dict[str, float] = {}

    def gia_avviata(chiave: str, secondi: float = 5.0) -> bool:
        adesso = time.monotonic()
        if adesso - ultimi_avvii.get(chiave, -secondi) < secondi:
            return True
        ultimi_avvii[chiave] = adesso
        return False

    def avvia(chiave: str, argv: list[str], nome: str) -> bool:
        """Avvia e, se il programma muore subito, lo dice all'utente.

        Prima un avvio fallito (programma che si chiude all'istante con
        errore) era silenzio totale: clic, niente, nessuna spiegazione.
        Uscita rapida con codice 0 = normale (es. Discover già aperto
        che passa la palla alla finestra esistente): nessun avviso.
        """
        if gia_avviata(chiave):
            return True
        proc = launch(argv)
        if proc is None:
            ultimi_avvii.pop(chiave, None)
            warn("Avvio non riuscito", f"Non riesco ad avviare {nome}.")
            return False

        def controlla() -> None:
            rc = proc.poll()
            if rc not in (None, 0):
                ultimi_avvii.pop(chiave, None)
                warn(f"{nome} si è chiuso subito",
                     f"{nome} si è chiuso subito con un errore "
                     f"(codice {rc}). Riprova tra qualche secondo; se "
                     "succede ancora, riavvia il PC e riprova.")

        QTimer.singleShot(2500, controlla)
        return True

    def act_install() -> None:
        if not tools["calamares"]:
            warn("Installer non trovato",
                 "L'installer non risulta presente in questa sessione "
                 "live. Riavvia dalla chiavetta e riprova.")
            return
        if process_running("calamares"):
            info_box("Installazione già aperta",
                     "L'installazione guidata è già aperta in un'altra "
                     "finestra: continua da lì.")
            return
        cmd = (["pkexec", "calamares"] if tools["pkexec"] else ["calamares"])
        avvia("installa", cmd, "L'installazione guidata")

    def act_update() -> None:
        if live:
            info_box(
                "Aggiornamenti dopo l'installazione",
                "In modalità live TushiOS gira da chiavetta USB o DVD e "
                "non si aggiorna: gli aggiornamenti si installano sul "
                "sistema installato, dove restano salvati.\n\n"
                "Una volta installato TushiOS, da qui potrai aggiornare "
                "in sicurezza, con uno snapshot di ripristino creato "
                "automaticamente prima di ogni aggiornamento.")
            return
        # tushios-update --apply ha bisogno di un terminale vero: mostra
        # l'avanzamento e le domande di pacman (conflitti, sostituzioni).
        # Senza argomenti uscirebbe con errore; senza terminale le domande
        # resterebbero invisibili. Konsole è il terminale di KDE/TushiOS.
        if not tools["tushios-update"]:
            warn("Aggiornamento non disponibile",
                 "Il programma di aggiornamento non risulta installato "
                 "(pacchetto tushios-updater).")
        elif process_running("tushios-update"):
            info_box("Aggiornamento già in corso",
                     "Un aggiornamento è già in corso in un'altra "
                     "finestra: lascialo finire, senza chiuderla e senza "
                     "spegnere il PC.")
        elif tools["konsole"]:
            # --pause: senza, Konsole si chiudeva appena l'aggiornamento
            # finiva e l'esito (riavvio consigliato, errori, password
            # annullata) spariva prima di essere letto. Come il launcher
            # «Aggiorna TushiOS» del menu, che già lo passava.
            avvia("aggiorna",
                  [tools["konsole"], "-e", "tushios-update", "--apply",
                   "--pause"],
                  "L'aggiornamento")
        else:
            warn("Terminale non trovato",
                 "Per aggiornare serve Konsole, oppure apri un terminale ed esegui:\n\n"
                 "    tushios-update --apply")

    def act_apps() -> None:
        if tools["plasma-discover"]:
            avvia("app", [tools["plasma-discover"]], "Discover")
            return
        # Discover assente: NON buttare l'utente sul sito Flathub senza
        # spiegazioni (penserebbe di installare dal browser, come con
        # gli installer di Windows). Il sito serve solo a guardare il
        # catalogo; le app si installano da Discover.
        box = QMessageBox(win)
        box.setWindowTitle("Discover non è disponibile")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(
            "Discover, il negozio delle app di TushiOS, non risulta "
            "installato, quindi da qui non posso installare programmi.\n\n"
            "Sul sito di Flathub puoi guardare il catalogo delle app, "
            "ma per installarle serve Discover: se hai appena installato "
            "TushiOS, aggiorna il sistema e riprova.")
        btn_sito = box.addButton("Guarda il catalogo Flathub",
                                 QMessageBox.ButtonRole.ActionRole)
        box.addButton("Ho capito", QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() is btn_sito:
            open_url(URL_FLATHUB)

    def act_network() -> None:
        # Prima cosa da fare su un portatile appena installato (e da
        # provare in live): senza rete niente aggiornamenti né app.
        if tools["systemsettings"]:
            avvia("rete",
                  [tools["systemsettings"], "kcm_networkmanagement"],
                  "Le impostazioni di rete")
        else:
            info_box(
                "Connettiti al Wi-Fi",
                "Clicca l'icona di rete in basso a destra, sulla barra "
                "delle applicazioni: scegli la tua rete Wi-Fi e inserisci "
                "la password, come su Windows.")

    def act_settings() -> None:
        if tools["systemsettings"]:
            avvia("impostazioni", [tools["systemsettings"]],
                  "Le Impostazioni di sistema")
        else:
            warn("Impostazioni non trovate",
                 "Le Impostazioni di sistema non risultano installate. "
                 "Puoi cercarle dal menu Start scrivendo «Impostazioni».")

    def act_nvidia() -> None:
        if live:
            # In live il driver installato sparirebbe al riavvio (e
            # scaricarlo riempirebbe la RAM): si fa sul sistema
            # installato, come gli aggiornamenti.
            info_box(
                "Driver dopo l'installazione",
                "I driver NVIDIA si installano sul sistema installato: "
                "in modalità live sparirebbero al riavvio. Una volta "
                "installato TushiOS, da questa finestra troverai la "
                "guida passo passo.")
            return
        stato, gpu = nvidia_status()
        if stato == "presente":
            rilevata = f"Scheda rilevata: {gpu}\n\n"
        elif stato == "assente":
            rilevata = ("Nessuna scheda NVIDIA rilevata: se il PC non ne "
                        "ha una, non ti serve fare nulla.\n\n")
        else:
            rilevata = ("Non riesco a verificare se hai una scheda "
                        "NVIDIA (manca lo strumento di rilevamento): "
                        "procedi solo se sai di averne una.\n\n")
        box = QMessageBox(win)
        box.setWindowTitle("Driver NVIDIA (opzionali)")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(
            rilevata +
            "TushiOS funziona già con i driver liberi inclusi. I driver "
            "NVIDIA ufficiali servono soprattutto per giochi e programmi 3D "
            "pesanti, e vanno installati solo se hai una scheda NVIDIA.\n\n"
            "Non installo nulla da solo: se vuoi procedere, copia questo "
            "comando e incollalo in Konsole (ti chiederà la tua password; "
            "usa il kernel LTS, quello predefinito di TushiOS):\n\n"
            f"    {NVIDIA_COMMAND}\n\n"
            "Dopo l'installazione riavvia il PC. In caso di problemi, dal "
            "menu di avvio GRUB puoi partire da una copia di sicurezza "
            "precedente del sistema (snapshot, se presente), oppure "
            "rimuovere i pacchetti nvidia-open-lts e nvidia-utils da una "
            "console di testo (Ctrl+Alt+F3)."
        )
        btn_copy = box.addButton(
            "Copia comando e apri Konsole" if tools["konsole"]
            else "Copia comando",
            QMessageBox.ButtonRole.ActionRole)
        btn_wiki = box.addButton("Guida Arch Wiki (in inglese)",
                                 QMessageBox.ButtonRole.ActionRole)
        box.addButton("Ho capito", QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is btn_copy:
            app.clipboard().setText(NVIDIA_COMMAND)
            if tools["konsole"]:
                # Apre Konsole vuota: incollare e premere Invio resta
                # una scelta esplicita dell'utente, niente esecuzione
                # automatica di comandi con sudo.
                avvia("konsole-nvidia", [tools["konsole"]], "Konsole")
            else:
                info_box(
                    "Comando copiato",
                    "Comando copiato negli appunti. Incollalo in Konsole "
                    "solo se hai una scheda NVIDIA e vuoi installare i "
                    "driver.")
        elif clicked is btn_wiki:
            open_url(URL_WIKI_NVIDIA)

    def act_backup() -> None:
        # Solo sul sistema installato (la scheda non esiste in live):
        # in live i file spariscono al riavvio, un backup non ha senso.
        if not kup_available():
            # ISO5 o kup rimosso: dirlo onestamente e offrire la copia
            # manuale con Dolphin, che funziona già oggi (docs/BACKUP.md).
            box = QMessageBox(win)
            box.setWindowTitle("Backup non ancora disponibile")
            box.setIcon(QMessageBox.Icon.Information)
            box.setText(
                "Il programma di backup guidato non risulta installato "
                "su questo sistema, quindi non posso aprirlo.\n\n"
                "Intanto puoi proteggere i tuoi file a mano: collega un "
                "disco esterno USB e copia Documenti, Immagini e le "
                "altre cartelle importanti con Dolphin (il programma "
                "dei file). Ricorda: lo snapshot automatico protegge "
                "il sistema, non i tuoi file: per quelli serve una "
                "copia su un altro disco.")
            btn_dolphin = None
            if tools.get("dolphin"):
                btn_dolphin = box.addButton(
                    "Apri Dolphin", QMessageBox.ButtonRole.ActionRole)
            box.addButton("Ho capito", QMessageBox.ButtonRole.AcceptRole)
            box.exec()
            if btn_dolphin is not None and \
                    box.clickedButton() is btn_dolphin:
                avvia("backup-dolphin", [tools["dolphin"]], "Dolphin")
            return
        if tools["systemsettings"]:
            avvia("backup", [tools["systemsettings"], KUP_KCM],
                  "Il backup dei file")
        else:
            info_box(
                "Proteggi i tuoi file",
                "Apri le Impostazioni di sistema dal menu Start e cerca "
                "«Backup»: da lì imposti la copia dei tuoi documenti e "
                "foto su un disco esterno USB.\n\n"
                "Lo snapshot automatico protegge il sistema dagli "
                "aggiornamenti andati male, ma non i tuoi file: per "
                "quelli serve una copia su un altro disco.")

    def act_windows() -> None:
        box = QMessageBox(win)
        box.setWindowTitle("Hai un programma Windows?")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(
            "Fai doppio click sul suo file .exe o .msi: TushiOS prova "
            "a farlo funzionare, senza Windows e senza emulazione.\n\n"
            "Molti programmi vanno bene, alcuni no — soprattutto giochi "
            "con anti-cheat e programmi che richiedono driver Windows. "
            "Prima cerca l'alternativa in Discover: è gratis, si "
            "aggiorna da sola ed è pensata per TushiOS.\n\n"
            "Installa solo programmi scaricati dal sito ufficiale: un "
            "programma Windows su TushiOS vede i tuoi file, proprio "
            "come su Windows.")
        btn_open = None
        if tools.get("tushios-windows"):
            btn_open = box.addButton(
                "Apri Programmi Windows",
                QMessageBox.ButtonRole.ActionRole)
        box.addButton("Ho capito", QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if btn_open is not None and box.clickedButton() is btn_open:
            avvia("windows", [tools["tushios-windows"]],
                  "Programmi Windows")

    def act_help() -> None:
        dialog = QDialog(win)
        dialog.setWindowTitle("Primi passi in TushiOS")
        dialog.resize(640, 530)
        dialog.setMinimumSize(520, 440)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(14)

        titolo = QLabel("Primi passi in TushiOS")
        titolo.setObjectName("dialogTitolo")
        layout.addWidget(titolo)

        intro = QLabel(
            "Arrivi da Windows? Le abitudini restano quasi tutte: cambia "
            "solo qualche nome. Ecco la mappa per orientarti subito.")
        intro.setObjectName("dialogTesto")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        righe = [
            ("Menu Start",
             "il pulsante con il logo TushiOS sulla barra in basso apre "
             "menu e ricerca (funziona anche il tasto Windows della tastiera)."),
            ("Esplora file",
             "qui si chiama Dolphin: Documenti, Scaricati e le chiavette "
             "USB sono dove te li aspetti."),
            ("Microsoft Store",
             "qui è Discover: installi e aggiorni le app da un unico "
             "posto, senza cercare installer in giro per il web."),
            ("Impostazioni",
             "schermo, Wi-Fi, audio e account stanno nelle Impostazioni "
             "di sistema, cercabili dal menu."),
            ("Wi-Fi",
             "l'icona di rete in basso a destra, come su Windows: scegli "
             "la rete, inserisci la password, fatto. Oppure usa la "
             "scheda «Wi-Fi e rete» in questa finestra."),
            ("Windows Update",
             "qui aggiorni quando vuoi tu, da «Aggiorna il sistema» in "
             "questa finestra: prima viene creata una copia di sicurezza "
             "del sistema (snapshot), così puoi tornare indietro se "
             "qualcosa va storto."),
            ("Hai un programma Windows?",
             "fai doppio click sul suo file .exe o .msi: TushiOS prova "
             "a farlo funzionare senza Windows e senza emulazione. "
             "Molti programmi vanno bene, alcuni no (giochi con "
             "anti-cheat, programmi che richiedono driver Windows). "
             "Prima cerca l'alternativa in Discover. Installa solo "
             "programmi dal sito ufficiale: un programma Windows su "
             "TushiOS vede i tuoi file, proprio come su Windows."),
            ("Copia, incolla, scorciatoie",
             "Ctrl+C, Ctrl+V, Alt+Tab e tasto destro funzionano come "
             "sempre."),
        ]
        # Una QLabel per riga dentro un contenitore: l'altezza totale
        # è calcolata dal layout, niente stime a mano (un'unica QLabel
        # a capo in QScrollArea veniva centrata verticalmente e
        # lasciava una banda vuota in alto, con scroll inutile).
        contenuto = QWidget()
        contenuto.setObjectName("scrollContenuto")
        contenuto_layout = QVBoxLayout(contenuto)
        contenuto_layout.setContentsMargins(0, 0, 8, 0)
        contenuto_layout.setSpacing(14)
        for nome, descrizione in righe:
            riga = QLabel(f"<b>{nome} →</b> {descrizione}")
            riga.setObjectName("dialogTesto")
            riga.setWordWrap(True)
            riga.setTextFormat(Qt.TextFormat.RichText)
            riga.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            contenuto_layout.addWidget(riga)
        contenuto_layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        scroll.setWidget(contenuto)
        layout.addWidget(scroll, 1)

        pulsanti = QHBoxLayout()
        btn_wiki = QPushButton("Arch Wiki in italiano")
        btn_wiki.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_wiki.clicked.connect(lambda: open_url(URL_WIKI_IT))
        pulsanti.addWidget(btn_wiki)
        pulsanti.addStretch(1)
        btn_chiudi = QPushButton("Ho capito, grazie")
        btn_chiudi.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_chiudi.clicked.connect(dialog.accept)
        pulsanti.addWidget(btn_chiudi)
        layout.addLayout(pulsanti)

        dialog.exec()

    # --- layout -------------------------------------------------------
    root = QVBoxLayout(win)
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(0)

    # Intestazione brandizzata: gradiente teal scuro -> blu -> viola
    # (estremo iniziale scurito per il contrasto del titolo, vedi STYLESHEET).
    header = QFrame()
    header.setObjectName("header")
    header_layout = QHBoxLayout(header)
    header_layout.setContentsMargins(36, 28, 36, 28)
    header_layout.setSpacing(20)

    logo = QLabel()
    logo.setFixedSize(72, 72)
    logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pixmap = icon.pixmap(QSize(72, 72)) if not icon.isNull() else None
    if pixmap is not None and not pixmap.isNull():
        logo.setPixmap(pixmap)
    else:
        logo.setText("T")
        logo.setObjectName("logoFallback")
    header_layout.addWidget(logo)

    header_text = QVBoxLayout()
    header_text.setSpacing(6)
    titolo = QLabel("Benvenuto in TushiOS")
    titolo.setObjectName("titolo")
    header_text.addWidget(titolo)
    sottotitolo = QLabel(
        "Stai provando TushiOS senza installarlo: esplora pure, il disco "
        "non viene toccato. Quando sei pronto, installalo da qui."
        if live else
        "Familiare come Windows, libero come Linux. "
        "Le prime cose utili per iniziare, senza terminale.")
    sottotitolo.setObjectName("sottotitolo")
    sottotitolo.setWordWrap(True)
    header_text.addWidget(sottotitolo)
    header_layout.addLayout(header_text, 1)

    if live:
        badge = QLabel("SESSIONE LIVE")
        badge.setObjectName("badge")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(
            badge, 0, Qt.AlignmentFlag.AlignTop)
    root.addWidget(header)

    # Corpo scorrevole: a finestra piccola le schede scorrono invece di
    # schiacciarsi o tagliare il testo.
    body = QWidget()
    body.setObjectName("body")
    body_layout = QVBoxLayout(body)
    body_layout.setContentsMargins(36, 22, 36, 22)
    body_layout.setSpacing(12)

    sezione = QLabel("DA DOVE VUOI INIZIARE?" if live
                     else "LE PRIME COSE DA FARE")
    sezione.setObjectName("sezione")
    body_layout.addWidget(sezione)

    # Avviso Flathub (solo installato, solo se davvero non pronto):
    # nascosto finché il controllo asincrono in fondo a run_gui non
    # conferma "non-pronto". Niente pulsante systemctl: il retry è già
    # automatico (dispatcher NetworkManager a connessione attiva +
    # timer ogni 30 min) e avviare il servizio a mano chiederebbe la
    # password di amministratore senza alcun beneficio.
    avviso = QFrame()
    avviso.setObjectName("avviso")
    avviso_layout = QHBoxLayout(avviso)
    avviso_layout.setContentsMargins(18, 12, 18, 12)
    avviso_layout.setSpacing(12)
    avviso_testo = QLabel(
        "Le app non sono ancora pronte: connettiti a internet, "
        "ci pensa TushiOS. Appena sei online, il catalogo di Discover "
        "si completa da solo, senza fare altro.")
    avviso_testo.setObjectName("avvisoTesto")
    avviso_testo.setWordWrap(True)
    avviso_layout.addWidget(avviso_testo, 1)
    btn_avviso_wifi = QPushButton("Connettiti al Wi-Fi")
    btn_avviso_wifi.setObjectName("avvisoBtn")
    btn_avviso_wifi.setCursor(Qt.CursorShape.PointingHandCursor)
    btn_avviso_wifi.clicked.connect(act_network)
    avviso_layout.addWidget(btn_avviso_wifi)
    btn_avviso_chiudi = QPushButton("Ho capito")
    btn_avviso_chiudi.setObjectName("avvisoBtn")
    btn_avviso_chiudi.setCursor(Qt.CursorShape.PointingHandCursor)
    btn_avviso_chiudi.setAccessibleName("Nascondi avviso app non pronte")
    btn_avviso_chiudi.clicked.connect(avviso.hide)
    avviso_layout.addWidget(btn_avviso_chiudi)
    avviso.hide()
    body_layout.addWidget(avviso)

    def card(glifo: str, titolo_c: str, testo_c: str, azione,
             accento: str, tinta: str, primario: bool = False) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("primario" if primario else "card")
        # Installato: 8 schede in 4 righe,
        # altezza minima più bassa così tutto sta in finestra senza
        # scorrere a 1280×720; a 800×600 il corpo scorre (per design).
        btn.setMinimumHeight(round(
            (84 if primario else (100 if live else 76)) * scale))
        # Le schede della griglia si allungano per riempire il corpo
        # (in modalità installata senza scheda primaria resterebbe
        # una banda vuota sopra il suggerimento).
        btn.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed if primario
            else QSizePolicy.Policy.Expanding)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setAccessibleName(titolo_c)
        btn.setAccessibleDescription(testo_c)
        btn.clicked.connect(azione)

        interno = QHBoxLayout(btn)
        interno.setContentsMargins(18, 12, 18, 12)
        interno.setSpacing(16)

        chip = QLabel(glifo)
        chip.setFixedSize(44, 44)
        chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if primario:
            chip.setObjectName("chipPrimario")
        else:
            chip.setStyleSheet(
                f"color: {accento}; background: {tinta};"
                f"border-radius: 12px; font-size: {round(20 * scale)}px;"
                "font-weight: 800;"
                # Catena esplicita: i glifi ↓ ↻ ◆ devono venire da un
                # font che li ha, non da un fallback casuale.
                'font-family: "Inter", "Noto Sans", "DejaVu Sans";')
        interno.addWidget(chip)

        testi = QVBoxLayout()
        testi.setSpacing(2)
        # Titolo+descrizione centrati verticalmente nella scheda,
        # anche quando la scheda si allunga per riempire il corpo.
        testi.addStretch(1)
        lbl_titolo = QLabel(titolo_c)
        lbl_titolo.setObjectName(
            "cardTitoloPrimario" if primario else "cardTitolo")
        testi.addWidget(lbl_titolo)
        lbl_testo = QLabel(testo_c)
        lbl_testo.setObjectName(
            "cardTestoPrimario" if primario else "cardTesto")
        lbl_testo.setWordWrap(True)
        testi.addWidget(lbl_testo)
        testi.addStretch(1)
        interno.addLayout(testi, 1)

        chevron = QLabel("›")
        chevron.setObjectName("chevronPrimario" if primario else "chevron")
        chevron.setAlignment(Qt.AlignmentFlag.AlignCenter)
        interno.addWidget(chevron)

        # Le etichette dentro il pulsante non devono rubare i clic.
        for lbl in (chip, lbl_titolo, lbl_testo, chevron):
            lbl.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        return btn

    if live:
        body_layout.addWidget(card(
            "↓", "Installa TushiOS",
            "Installazione guidata passo passo: scegli il disco, "
            "nulla viene toccato finché non confermi.",
            act_install, BLUE, "#DBEAFE", primario=True))

    # Le altre azioni in griglia a 2 colonne: tutto visibile senza
    # scorrere già a 1280×720, come nelle schermate di benvenuto "vere".
    # Live (2×2): aggiornamenti/driver/impostazioni/backup non hanno
    # senso su un sistema che sparisce al riavvio; al loro posto il
    # Wi-Fi, da provare prima di installare. Installato (4 righe,
    # Aiuto a tutta larghezza): tutto, Wi-Fi in testa perché senza
    # rete aggiornamenti e app non partono.
    griglia = QGridLayout()
    griglia.setSpacing(12)
    griglia.setColumnStretch(0, 1)
    griglia.setColumnStretch(1, 1)
    schede = [
        card("↻", "Aggiorna il sistema",
             "Gli aggiornamenti si installano dopo l'installazione: "
             "in live non servono."
             if live else
             "Aggiornamenti guidati, con copia di sicurezza "
             "automatica prima di iniziare. Ti chiederà la password.",
             act_update, TEAL, "#CCFBF1"),
        card("+", "Installa app",
             "Guarda il catalogo in Discover: le app si installano "
             "dopo l'installazione."
             if live else
             "Come uno store, ma gratuito e senza account: cerca, "
             "clicca, installato.",
             act_apps, VIOLET, "#EDE9FE"),
        card("≋", "Wi-Fi e rete",
             "Prova la connessione: scegli la rete e inserisci la "
             "password, come su Windows."
             if live else
             "Scegli la rete Wi-Fi e inserisci la password: serve "
             "per aggiornare e installare app.",
             act_network, BLUE, "#DBEAFE"),
    ]
    if not live:
        schede += [
            card("⚙", "Impostazioni",
                 "Schermo, audio, account e tutto il resto, in un "
                 "unico posto.",
                 act_settings, TEXT_MUTED, "#E2E8F0"),
            # ◆ (non ◈): presente in Inter e leggibile a 20px; ◈ manca
            # in Inter/Noto e arrivava minuscolo da un font di ripiego.
            # ⧉ (due quadrati uniti = copia): presente in DejaVu Sans,
            # ultimo della catena font del chip.
            card("⧉", "Proteggi i tuoi file",
                 "Lo snapshot salva il sistema, non i tuoi file: "
                 "copia documenti e foto su un disco esterno.",
                 act_backup, TEAL, "#CCFBF1"),
            card("◆", "Driver NVIDIA opzionali",
                 "Solo per schede NVIDIA: spiegazione e comando guidato.",
                 act_nvidia, PURPLE, "#FAE8FF"),
        ]
    schede.append(
        card("⊞", "Hai un programma Windows?",
             "Doppio click su .exe/.msi: TushiOS prova a farlo "
             "funzionare, senza Windows. Solo da siti ufficiali: "
             "vede i tuoi file.",
             act_windows, BLUE, "#DBEAFE"))
    schede.append(
        card("?", "Aiuto e primi passi",
             "Dove sono Start, file e app, più le guide in italiano.",
             act_help, BLUE_DARK, "#DBEAFE"))
    for riga in range((len(schede) + 1) // 2):
        griglia.setRowStretch(riga, 1)
    for indice, scheda in enumerate(schede):
        # Ultima scheda dispari (Aiuto, live): tutta la larghezza,
        # niente mezza riga vuota.
        span = 2 if indice == len(schede) - 1 and len(schede) % 2 else 1
        griglia.addWidget(scheda, indice // 2, indice % 2, 1, span)
    # La griglia assorbe lo spazio verticale in più: niente banda
    # vuota tra schede e suggerimento in modalità installata.
    body_layout.addLayout(griglia, 1)

    hint = QFrame()
    hint.setObjectName("hint")
    hint_layout = QHBoxLayout(hint)
    hint_layout.setContentsMargins(18, 12, 18, 12)
    hint_testo = QLabel(
        "Puoi provare tutto senza installare nulla: quando hai finito, "
        "riavvia e rimuovi il supporto di avvio per tornare al sistema "
        "di prima, intatto."
        if live else
        "Suggerimento: premi il tasto Windows della tastiera e inizia a "
        "scrivere per cercare app, file e impostazioni, proprio come "
        "sei abituato.")
    hint_testo.setObjectName("hintTesto")
    hint_testo.setWordWrap(True)
    hint_layout.addWidget(hint_testo)
    body_layout.addWidget(hint)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    # Niente fermata Tab invisibile sull'area di scorrimento: da
    # tastiera si naviga tra le schede (lo scorrimento segue il focus).
    scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    scroll.setWidget(body)
    root.addWidget(scroll, 1)

    # Piè di pagina: info sistema, scelta di riapertura, chiusura.
    footer = QFrame()
    footer.setObjectName("footer")
    footer_layout = QHBoxLayout(footer)
    footer_layout.setContentsMargins(36, 14, 36, 14)
    footer_layout.setSpacing(16)

    footer_text = QVBoxLayout()
    footer_text.setSpacing(6)
    ram = ram_gib()
    info = QLabel(
        f"{'Modalità live' if live else 'Sistema installato'}   ·   "
        f"Kernel {platform.release()}   ·   "
        f"RAM {f'{ram:.1f} GiB' if ram else 'sconosciuta'}   ·   "
        f"{platform.machine()}")
    info.setObjectName("info")
    info.setWordWrap(True)
    footer_text.addWidget(info)

    if live:
        nota = QLabel(
            "In modalità live questa finestra si apre a ogni avvio: "
            "è da qui che installi TushiOS.")
        nota.setObjectName("info")
        nota.setWordWrap(True)
        footer_text.addWidget(nota)
    else:
        check = QCheckBox("Non mostrare più all'avvio")
        # In avvio automatico la finestra si segna "già mostrata" appena
        # compare: la spunta deve già dirlo, anche se il file non è
        # ancora stato scritto.
        check.setChecked(DONE_FILE.exists() or segna_mostrata)
        check.setCursor(Qt.CursorShape.PointingHandCursor)

        def toggle_done(checked: bool) -> None:
            try:
                set_done(checked)
            except OSError as exc:
                # La spunta non deve mentire: se il salvataggio fallisce
                # torna com'era.
                check.blockSignals(True)
                check.setChecked(not checked)
                check.blockSignals(False)
                warn("Impostazione non salvata",
                     "Non riesco a salvare la scelta "
                     f"({exc.strerror or exc}). La finestra potrebbe "
                     "ricomparire al prossimo avvio.")

        check.toggled.connect(toggle_done)
        footer_text.addWidget(check)
    footer_layout.addLayout(footer_text, 1)

    chiudi = QPushButton("Chiudi")
    chiudi.setObjectName("chiudi")
    chiudi.setCursor(Qt.CursorShape.PointingHandCursor)
    chiudi.clicked.connect(win.close)
    footer_layout.addWidget(chiudi, 0, Qt.AlignmentFlag.AlignVCenter)
    root.addWidget(footer)

    # Centra sullo schermo: a 1280×720 la finestra (900×660) resta
    # interamente visibile, barra delle applicazioni compresa.
    screen = app.primaryScreen()
    if screen is not None:
        area = screen.availableGeometry()
        # Su schermi piccoli (o testo ingrandito) la finestra non deve
        # uscire dall'area disponibile: il piè di pagina con Chiudi e
        # la spunta resterebbe irraggiungibile. Il corpo scorre.
        win.resize(min(win.width(), area.width()),
                   min(win.height(), area.height()))
        win.move(area.x() + (area.width() - win.width()) // 2,
                 area.y() + (area.height() - win.height()) // 2)

    if not live:
        # Controllo Flathub fuori dal thread GUI: `flatpak remotes` può
        # metterci secondi e la finestra non deve mai bloccarsi per un
        # avviso. Un thread daemon scrive il risultato, un timer lo
        # raccoglie; dopo ~6 s si smette di guardare (niente polling
        # pesante, niente avviso = nessun falso allarme).
        import threading
        esito_flathub: dict[str, str] = {}

        def controlla_flathub() -> None:
            esito_flathub["stato"] = flathub_status()

        threading.Thread(target=controlla_flathub, daemon=True).start()
        tentativi = {"n": 0}

        def raccogli_flathub() -> None:
            tentativi["n"] += 1
            stato = esito_flathub.get("stato")
            if stato is None and tentativi["n"] < 20:
                QTimer.singleShot(300, raccogli_flathub)
            elif stato == "non-pronto":
                avviso.show()

        QTimer.singleShot(300, raccogli_flathub)

    def mostra() -> None:
        win.show()
        if segna_mostrata:
            try:
                set_done(True)
            except OSError:
                pass

    ritardo = autostart_delay_ms(autostart, live)
    if ritardo:
        QTimer.singleShot(ritardo, mostra)
    else:
        mostra()
    return app.exec()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tushios-welcome",
        description="Finestra di benvenuto di TushiOS (prime azioni senza terminale).")
    parser.add_argument("--version", action="version",
                        version=f"tushios-welcome {VERSION}")
    parser.add_argument("--check", action="store_true",
                        help="diagnostica testuale (niente GUI) ed esci")
    parser.add_argument("--autostart", action="store_true",
                        help="avvio automatico: in live si mostra sempre, "
                             "sul sistema installato una sola volta")
    args = parser.parse_args(argv)

    if args.check:
        return run_check()
    if args.autostart and not is_live() and DONE_FILE.exists():
        return 0
    return run_gui(autostart=args.autostart)


if __name__ == "__main__":
    raise SystemExit(main())
