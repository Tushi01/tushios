#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Benvenuto / Centro di controllo di TushiOS, senza terminale.

ISO13 G4 (audit B): il Benvenuto evolve in hub «Centro di controllo»
(stato + lancio delle sezioni Sistema/Prestazioni/Gaming/Manutenzione/
Aspetto/Sicurezza/Recovery riusando gli strumenti esistenti, nessun
secondo Impostazioni KDE). Primo avvio e live restano il Benvenuto;
riaperto dal menu sul sistema installato è il Centro di controllo.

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
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

VERSION = "0.4.0"
# Ritardo welcome in autostart: lascia assestare pannello/desktop
# (e KWin coi primi frame) prima che la finestra esista. Il ritardo
# avviene in main(), PRIMA di importare Qt/creare QApplication: un
# processo Python che dorme non contende GPU/compositor con
# plasmashell in avvio, una finestra Qt sì. Manuale: subito.
AUTOSTART_LIVE_DELAY_MS = 25000
AUTOSTART_INSTALLED_DELAY_MS = 8000


def autostart_delay_ms(autostart: bool, live: bool) -> int:
    if not autostart:
        return 0
    return AUTOSTART_LIVE_DELAY_MS if live else AUTOSTART_INSTALLED_DELAY_MS


def claim_autostart_session(env: dict | None = None) -> bool:
    """True solo alla prima welcome autostart di questa sessione.

    Stamp in XDG_RUNTIME_DIR (tmpfs per-sessione, sparisce al logout),
    con XDG_SESSION_ID nel nome: se la welcome crasha e qualcosa la
    rilancia nella stessa sessione (restart di plasmashell/ksmserver,
    autostart rieseguito) la seconda copia esce in silenzio invece di
    entrare in loop; a un nuovo login (nuova sessione) si mostra di
    nuovo. Best-effort: senza runtime dir utilizzabile si mostra
    comunque (meglio una welcome in più che nessuna, in silenzio).
    Lo stamp si scrive PRIMA del ritardo e della GUI: anche un crash
    durante l'attesa/costruzione non viene ritentato in sessione.
    """
    env = os.environ if env is None else env
    runtime = env.get("XDG_RUNTIME_DIR", "")
    if not runtime or not Path(runtime).is_absolute():
        return True
    session = re.sub(r"[^A-Za-z0-9_.-]", "_",
                     env.get("XDG_SESSION_ID", "") or "sessione")
    stamp = Path(runtime) / f"tushios-welcome-autostart-{session}.stamp"
    try:
        fd = os.open(stamp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return False
    except OSError:
        return True
    os.close(fd)
    return True
APP_NAME = "Benvenuto in TushiOS"
CONTROL_NAME = "Centro di controllo TushiOS"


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
# ATTENZIONE generazione: nvidia-open supporta SOLO Turing e successive
# (GTX 16xx, RTX 20xx+). Su Maxwell/Pascal/Volta (es. GeForce 920MX
# dell'ASUS X541U) e prima il modulo open non si carica: proporlo
# lascerebbe il PC senza grafica. Lì resta nouveau (incluso); il
# proprietario legacy esiste solo in AUR (non ufficiale, DKMS):
# 580xx per Maxwell/Pascal/Volta, 470xx per Kepler (non più supportato
# da NVIDIA). Vedi nvidia_generation(): il driver si propone
# solo a GPU verificate Turing+.
# Driver guidati via helper pkexec con allowlist chiusa (G4): mai più
# un comando sudo da copiare/incollare. La GUI decide SE proporre
# (guardia generazione), l'helper decide COSA installare.
DRIVER_HELPER = Path("/usr/lib/tushios-welcome/tushios-driver-helper")
DRIVER_PACKAGES = {
    "nvidia": ("nvidia-open-lts", "nvidia-utils"),
    "broadcom": ("broadcom-wl-dkms", "linux-lts-headers"),
}
NVIDIA_LEGACY_580_AUR = "nvidia-580xx-dkms"
NVIDIA_LEGACY_470_AUR = "nvidia-470xx-dkms"
# Wi-Fi Broadcom che non si connette: driver proprietario wl via DKMS
# (servono gli header del kernel LTS). Solo opt-in manuale, come NVIDIA:
# mai installato in silenzio, e solo se il Wi-Fi non funziona già.
# (pacchetti in DRIVER_PACKAGES["broadcom"], helper allowlist)
# Modulo Stampanti di KDE (pacchetto print-manager, in ISO): id KCM da
# verificare in VM; se fosse diverso systemsettings apre comunque le
# Impostazioni (degrado accettabile), e restano i fallback
# system-config-printer e interfaccia web CUPS.
PRINTER_KCM = "kcm_printer_manager"
CUPS_URL = "http://localhost:631"
# App suggerite dall'Assistant: (nome, a cosa serve, id AppStream).
# Il pulsante apre la pagina dell'app in Discover (appstream://):
# l'installazione resta un clic esplicito lì, mai silenziosa qui.
# Id da verificare in VM (gate hardware/ISO in docs/ASSISTANT.md).
SUGGESTED_APPS = (
    ("Thunderbird", "Posta elettronica", "org.mozilla.Thunderbird"),
    ("Signal", "Messaggi privati", "org.signal.Signal"),
    ("OBS Studio", "Registrare schermo e video", "com.obsproject.Studio"),
    ("Discord", "Chat e community", "com.discordapp.Discord"),
)
# Modulo Backup di KDE (pacchetto kup, da ISO6): id KCM da verificare
# in VM sull'ISO6 (etichetta italiana reale inclusa). Se l'id fosse
# diverso, systemsettings apre comunque le Impostazioni: degrado
# accettabile, mai un crash.
KUP_KCM = "kcm_kup"
# Moduli KCM lanciati dalle sezioni del Centro di controllo (deep-link
# alle Impostazioni esistenti, mai un secondo pannello). Se un id
# cambiasse, systemsettings apre comunque le Impostazioni: degrado
# accettabile, da verificare in VM come gli altri KCM.
POWER_KCM = "kcm_powerdevil"
AUTOSTART_KCM = "kcm_autostart"
THEME_KCM = "kcm_lookandfeel"
COLORS_KCM = "kcm_colors"
USERS_KCM = "kcm_users"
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

# Palette ufficiale: sorgente unica palette.json via modulo UI
# condiviso tushios_ui/tushios_tokens (tushios-branding, ISO13 I1).
# I letterali sono solo fallback se il branding non e' installato.
for _candidate in (
        "/usr/share/tushios/ui",
        os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "..", "tushios-branding", "ui")):
    if os.path.isfile(os.path.join(_candidate, "tushios_ui.py")):
        sys.path.insert(0, os.path.normpath(_candidate))
        break
try:
    import tushios_ui as ui  # noqa: E402
except ImportError:
    ui = None
_C = ui.C if ui is not None else {}
NAVY = _C.get("navy", "#0B1533")
BLUE = _C.get("blue", "#2563EB")
SKY = _C.get("sky", "#38BDF8")
CYAN = _C.get("cyan", "#22D3EE")
VIOLET = _C.get("violet", "#7C3AED")
PURPLE = _C.get("purple", "#A855F7")
TEAL = _C.get("teal", "#0E7490")
# Varianti scure per superfici con testo bianco (contrasto WCAG >= 4.5:1,
# audit docs/I18N-A11Y.md §2.2): il ciano pieno sotto il titolo
# dava 1.7:1, inutilizzabile anche per testo grande.
BLUE_DARK = _C.get("blueDarkText", "#1D4ED8")
VIOLET_DARK = _C.get("violetDarkText", "#6D28D9")
LIGHT = _C.get("light", "#F4F7FF")
TEXT_DARK = _C.get("textDark", "#111827")
TEXT_LIGHT = _C.get("textLight", "#F8FAFC")
TEXT_MUTED = _C.get("textMutedOnLight", "#52607A")
BORDER = _C.get("borderLight", "#DCE4F5")
# Superfici revamp vetro calmo (token surface, fallback = valori palette).
_SURF = ui.SURFACE if ui is not None else {
    "light": {"bg": "#EEF2FB", "s1": "#FFFFFF", "s2": "#F4F7FF",
              "s3": "#E7EDFA", "line": "#D3DCF2", "text": "#111827",
              "muted": "#52607A"},
    "dark": {"bg": "#0D1226", "s1": "#131A34", "s2": "#192242",
             "s3": "#212C52", "line": "#344270", "text": "#F8FAFC",
             "muted": "#A8B3C7"}}
SL, SD = _SURF["light"], _SURF["dark"]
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


def _load_nvidia_generation():
    """Generazione NVIDIA dal modulo condiviso tushios_hardware
    (stessa verità di TushiOS Gaming: sulla 920MX i due messaggi non
    possono più contraddirsi). Se il modulo manca, fallback sicuro
    «sconosciuta»: nvidia-open non si propone mai alla cieca."""
    for candidate in (
            os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "..", "tushios-hardware"),
            "/usr/lib/tushios-hardware"):
        if os.path.isfile(os.path.join(candidate,
                                       "tushios_hardware.py")):
            if os.path.normpath(candidate) not in sys.path:
                sys.path.insert(0, os.path.normpath(candidate))
            try:
                import tushios_hardware
                return tushios_hardware.nvidia_generation
            except ImportError:
                break
    return lambda nome: "sconosciuta"


nvidia_generation = _load_nvidia_generation()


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
        # Timeout breve come le altre sonde: gira sul thread GUI al
        # clic, non deve mai congelare la finestra più di così.
        out = subprocess.run(
            [lspci], capture_output=True, text=True, timeout=2, check=False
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
        "lsusb": shutil.which("lsusb"),
        "lpstat": shutil.which("lpstat"),
        "system-config-printer": shutil.which("system-config-printer"),
        "btrfs-assistant": shutil.which("btrfs-assistant"),
        "tushios-recovery": shutil.which("tushios-recovery"),
        "tushios-gaming": shutil.which("tushios-gaming"),
        "tushios-emergency": shutil.which("tushios-emergency"),
        "plasma-systemmonitor": shutil.which("plasma-systemmonitor"),
        "kinfocenter": shutil.which("kinfocenter"),
        "filelight": shutil.which("filelight"),
        "gufw": shutil.which("gufw"),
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


# ------------------------------------------------- Assistant (I3)
# "Configura il tuo PC": rilevamento SOLO in lettura (lspci/lsusb/
# lpstat, niente shell, timeout breve, fallback "sconosciuto" se lo
# strumento manca o fallisce) e suggerimenti prudenti. Nessuna
# installazione silenziosa: driver proprietari (NVIDIA, Wi-Fi
# Broadcom) solo opt-in esplicito con avviso snapshot, app solo via
# Discover, stampanti/backup/aggiornamenti aprono gli strumenti
# esistenti. Saltabile sempre: è una finestra, non un wizard.
def _vendor(nome: str) -> str:
    low = nome.lower()
    for chiave, vendor in (("nvidia", "nvidia"), ("intel", "intel"),
                           ("advanced micro devices", "amd"),
                           ("amd", "amd"), ("ati", "amd"),
                           ("broadcom", "broadcom"),
                           ("qualcomm", "qualcomm"), ("atheros", "qualcomm"),
                           ("realtek", "realtek"), ("mediatek", "mediatek")):
        if chiave in low:
            return vendor
    return "altro"


def parse_lspci_hardware(out: str) -> dict:
    """GPU e Wi-Fi dall'output di lspci (classi VGA/3D/Display e
    Network controller; l'Ethernet via cavo non è Wi-Fi)."""
    gpu, wifi = [], []
    for line in out.splitlines():
        low = line.lower()
        nome = line.split(":", 2)[-1].strip()
        if "vga compatible controller" in low or "3d controller" in low \
                or "display controller" in low:
            vendor = _vendor(nome)
            gpu.append({"nome": nome, "vendor": vendor,
                        "generazione": nvidia_generation(nome)
                        if vendor == "nvidia" else None})
        elif "network controller" in low:
            wifi.append({"nome": nome, "vendor": _vendor(nome)})
    return {"gpu": gpu, "wifi": wifi}


def parse_lsusb(out: str) -> list[str]:
    """Nomi periferiche USB (senza gli hub interni "root hub")."""
    nomi = []
    for line in out.splitlines():
        m = re.search(r"ID [0-9a-fA-F]{4}:[0-9a-fA-F]{4}\s+(.+)$", line)
        if m and "root hub" not in m.group(1).lower():
            nomi.append(m.group(1).strip())
    return nomi


def parse_lpstat(out: str) -> list[str]:
    """Stampanti configurate da `lpstat -p` ("printer NOME is idle…")."""
    nomi = []
    for line in out.splitlines():
        m = re.match(r"printer\s+(\S+)\s+", line)
        if m:
            nomi.append(m.group(1))
    return nomi


def run_readonly(argv: list[str], which=shutil.which,
                 run=subprocess.run, timeout: float = 2.0):
    """Esegue un comando di sola lettura; (rc, stdout, stderr) o None
    se lo strumento manca, va in timeout o non parte. Mai shell."""
    exe = which(argv[0])
    if not exe:
        return None
    try:
        out = run([exe, *argv[1:]], capture_output=True, text=True,
                  timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (out.returncode, out.stdout or "", out.stderr or "")


def detect_hardware(which=shutil.which, run=subprocess.run) -> dict:
    """Fotografia hardware read-only; ogni voce ha il suo stato:
    "ok" | "nessuna" | "sconosciuto" (strumento assente/errore:
    mai spacciato per "assente"). Le tre sonde girano in parallelo:
    nel peggiore dei casi la finestra aspetta un solo timeout."""
    from concurrent.futures import ThreadPoolExecutor
    sonde = {"lspci": ["lspci"], "lsusb": ["lsusb"],
             "lpstat": ["lpstat", "-p"]}
    with ThreadPoolExecutor(max_workers=3) as pool:
        esiti = dict(zip(sonde, pool.map(
            lambda a: run_readonly(a, which, run), sonde.values())))
    hw: dict = {"gpu": [], "gpu_stato": "sconosciuto",
                "wifi": [], "wifi_stato": "sconosciuto",
                "stampanti": [], "stampanti_stato": "sconosciuto",
                "usb": [], "usb_stato": "sconosciuto"}
    if esiti["lspci"] and esiti["lspci"][0] == 0:
        parsed = parse_lspci_hardware(esiti["lspci"][1])
        hw.update(gpu=parsed["gpu"], wifi=parsed["wifi"],
                  gpu_stato="ok" if parsed["gpu"] else "nessuna",
                  wifi_stato="ok" if parsed["wifi"] else "nessuna")
    if esiti["lsusb"] and esiti["lsusb"][0] == 0:
        hw.update(usb=parse_lsusb(esiti["lsusb"][1]),
                  usb_stato="ok")
    lp = esiti["lpstat"]
    if lp:
        stampanti = parse_lpstat(lp[1])
        if stampanti:
            hw.update(stampanti=stampanti, stampanti_stato="ok")
        elif "no destinations" in (lp[1] + lp[2]).lower() or lp[0] == 0:
            # CUPS risponde: semplicemente nessuna stampante aggiunta.
            hw["stampanti_stato"] = "nessuna"
    return hw


def assistant_suggestions(hw: dict, live: bool, kup: bool,
                          discover: bool) -> list[dict]:
    """Suggerimenti prudenti dalla fotografia hardware (funzione pura).

    Ogni voce: id, stato (ok|info|attenzione), titolo, testo, azione
    (chiave gestita dalla GUI o None), opt_in (True = scelta esplicita
    dell'utente, mai automatica). In live driver/backup/aggiornamenti
    rimandano a dopo l'installazione: lì sparirebbero al riavvio.
    """
    s: list[dict] = []

    def add(id_, stato, titolo, testo, azione=None, opt_in=False):
        s.append({"id": id_, "stato": stato, "titolo": titolo,
                  "testo": testo, "azione": azione, "opt_in": opt_in})

    # --- scheda video / driver
    if hw["gpu_stato"] == "sconosciuto":
        add("gpu", "info", "Scheda video non verificabile",
            "Non riesco a leggere l'hardware grafico (strumento di "
            "rilevamento assente o in errore). TushiOS usa i driver "
            "liberi inclusi: se lo schermo si vede bene, non serve "
            "fare nulla.")
    elif hw["gpu_stato"] == "nessuna":
        add("gpu", "info", "Nessuna scheda video rilevata",
            "Strano, ma non preoccuparti: se lo schermo si vede bene, "
            "i driver inclusi stanno già facendo il loro lavoro.")
    else:
        nomi = ", ".join(g["nome"] for g in hw["gpu"])
        nvidia = [g for g in hw["gpu"] if g["vendor"] == "nvidia"]
        if nvidia:
            generazioni = {
                g.get("generazione") or nvidia_generation(g["nome"])
                for g in nvidia}
            if generazioni == {"turing+"}:
                if live:
                    add("gpu", "info", "Scheda NVIDIA rilevata",
                        f"{nomi}. I driver NVIDIA ufficiali si installano "
                        "dopo l'installazione di TushiOS: in live "
                        "sparirebbero al riavvio. Intanto i driver liberi "
                        "inclusi bastano per provare il sistema.")
                else:
                    add("gpu", "attenzione", "Scheda NVIDIA: driver opzionali",
                        f"{nomi}. Funziona già con i driver liberi inclusi; "
                        "quelli NVIDIA ufficiali servono soprattutto per "
                        "giochi e 3D pesante. Non installo nulla da solo: "
                        "se vuoi, ti spiego come, con copia di sicurezza "
                        "(snapshot) prima di iniziare.",
                        azione="nvidia", opt_in=True)
            elif generazioni <= {"maxwell-pascal-volta",
                                 "kepler-o-prima"}:
                # Pre-Turing (es. 920MX Maxwell): nvidia-open NON la
                # supporta, proporlo lascerebbe il PC senza grafica.
                legacy = (NVIDIA_LEGACY_580_AUR
                          if "maxwell-pascal-volta" in generazioni
                          else NVIDIA_LEGACY_470_AUR)
                add("gpu", "ok", "Scheda NVIDIA: driver inclusi giusti",
                    f"{nomi}. È una scheda NVIDIA di generazione "
                    "precedente a Turing: il driver NVIDIA attuale "
                    "(nvidia-open) non la supporta, quindi non va "
                    "installato. Resta il driver libero incluso "
                    "(nouveau), che è la scelta consigliata. Esiste "
                    f"un driver proprietario legacy ({legacy}, solo "
                    "in AUR, non ufficiale e non supportato da "
                    "TushiOS): solo per esperti, con snapshot prima, "
                    "e può smettere di funzionare con kernel nuovi.",
                    azione="nvidia")
            else:
                # Generazione non verificata (o mista): mai proporre
                # nvidia-open alla cieca.
                add("gpu", "info", "Scheda NVIDIA rilevata",
                    f"{nomi}. Non riesco a verificare la generazione "
                    "della scheda: il driver NVIDIA attuale "
                    "(nvidia-open) funziona solo da Turing in poi "
                    "(GTX 16xx, RTX 20xx e successive) e su schede "
                    "più vecchie lascerebbe il PC senza grafica. "
                    "Resta il driver libero incluso (nouveau), che "
                    "va bene per l'uso normale.",
                    azione="nvidia")
        else:
            add("gpu", "ok", "Scheda video a posto",
                f"{nomi}. I driver liberi inclusi in TushiOS sono già "
                "quelli giusti: non devi installare nulla.")

    # --- Wi-Fi
    if hw["wifi_stato"] == "sconosciuto":
        add("wifi", "info", "Wi-Fi non verificabile",
            "Non riesco a verificare la scheda Wi-Fi. Se la rete "
            "funziona (icona in basso a destra), sei a posto.",
            azione="wifi")
    elif hw["wifi_stato"] == "nessuna":
        add("wifi", "info", "Nessuna scheda Wi-Fi rilevata",
            "Se questo PC usa il cavo di rete, è normale. Se invece "
            "dovrebbe avere il Wi-Fi, controlla che non sia spento "
            "con l'interruttore o il tasto funzione del portatile.",
            azione="wifi")
    else:
        nomi = ", ".join(w["nome"] for w in hw["wifi"])
        if any(w["vendor"] == "broadcom" for w in hw["wifi"]) and not live:
            add("wifi", "attenzione", "Wi-Fi Broadcom",
                f"{nomi}. Se il Wi-Fi si connette già, non fare nulla: "
                "il driver incluso va bene. Solo se non si connette "
                "mai, esiste un driver proprietario Broadcom da "
                "installare a mano, con snapshot prima: ti spiego "
                "come, decidi tu.", azione="broadcom", opt_in=True)
        else:
            add("wifi", "ok", "Wi-Fi rilevato",
                f"{nomi}. Scegli la tua rete dall'icona in basso a "
                "destra e inserisci la password, come su Windows.",
                azione="wifi")

    # --- stampanti (CUPS)
    if hw["stampanti_stato"] == "ok":
        add("stampanti", "ok", "Stampanti configurate",
            "Già pronte: " + ", ".join(hw["stampanti"]) + ". "
            "Da qui puoi aggiungerne altre o controllare la coda di "
            "stampa.", azione="stampanti")
    elif hw["stampanti_stato"] == "nessuna":
        add("stampanti", "info", "Nessuna stampante ancora",
            "Collega la stampante (USB o Wi-Fi, accesa) e aggiungila "
            "dalle impostazioni: la maggior parte funziona subito, "
            "senza driver da cercare in giro.",
            azione="stampanti")
    else:
        add("stampanti", "info", "Stampanti non verificabili",
            "Il servizio di stampa (CUPS) non risponde o non è "
            "presente: apri le impostazioni stampanti per controllare.",
            azione="stampanti")

    # --- periferiche USB
    if hw["usb_stato"] == "ok" and hw["usb"]:
        elenco = ", ".join(hw["usb"][:6])
        if len(hw["usb"]) > 6:
            elenco += f" e altre {len(hw['usb']) - 6}"
        add("usb", "ok", "Periferiche collegate", elenco + ".")
    elif hw["usb_stato"] == "ok":
        add("usb", "info", "Nessuna periferica USB collegata",
            "Mouse, tastiera, chiavette e stampanti USB si collegano "
            "e funzionano subito, senza installare nulla.")
    else:
        add("usb", "info", "Periferiche non verificabili",
            "Non riesco a elencare le periferiche USB (strumento di "
            "rilevamento assente). In genere funzionano appena "
            "collegate.")

    # --- app suggerite (Discover/Flatpak esistente)
    if discover:
        add("app", "info", "App suggerite",
            "Qualche app utile, gratis: un clic apre la sua pagina "
            "in Discover, dove confermi tu l'installazione.",
            azione="app")
    else:
        add("app", "info", "App suggerite",
            "Discover, il negozio delle app, non risulta installato: "
            "aggiorna il sistema e riprova.", azione="app")

    # --- backup e aggiornamenti/recovery
    if live:
        add("backup", "info", "Backup e aggiornamenti: dopo",
            "Backup dei file, aggiornamenti e copie di sicurezza "
            "(snapshot) arrivano sul sistema installato: in live "
            "sparirebbe tutto al riavvio.")
    else:
        add("backup", "info" if kup else "attenzione",
            "Proteggi i tuoi file",
            "Imposta la copia di documenti e foto su un disco "
            "esterno USB: lo snapshot salva il sistema, non i tuoi "
            "file." if kup else
            "Il backup guidato (kup) non risulta installato: intanto "
            "copia documenti e foto su un disco esterno con Dolphin.",
            azione="backup")
        add("aggiornamenti", "info", "Aggiornamenti e ripristino",
            "Aggiorna quando vuoi tu, con snapshot automatico prima "
            "di iniziare. Se qualcosa va storto, dal menu di avvio "
            "o da Ripristino torni alla copia precedente.",
            azione="aggiorna")
    return s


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
    hw = detect_hardware()
    print(f"gpu: {hw['gpu_stato']}"
          + (": " + ", ".join(
              g['nome'] + (f" [{g['generazione']}]"
                           if g.get('generazione') else "")
              for g in hw['gpu']) if hw['gpu'] else ""))
    print(f"wifi: {hw['wifi_stato']}"
          + (": " + ", ".join(w['nome'] for w in hw['wifi']) if hw['wifi'] else ""))
    print(f"stampanti: {hw['stampanti_stato']}"
          + (": " + ", ".join(hw['stampanti']) if hw['stampanti'] else ""))
    print(f"usb: {hw['usb_stato']}"
          + (": " + ", ".join(hw['usb']) if hw['usb'] else ""))
    for sug in assistant_suggestions(
            hw, live=is_live(), kup=kup_available(),
            discover=bool(tool_status()["plasma-discover"])):
        print(f"assistant[{sug['stato']}] {sug['titolo']}"
              + (" (opt-in)" if sug["opt_in"] else ""))
    print(f"file-non-mostrare-più: {DONE_FILE} ({'presente' if DONE_FILE.exists() else 'assente'})")
    print(f"aggiornamenti: {report_summary(read_update_report())}")
    print("centro-di-controllo: " + ", ".join(
        sez["titolo"] for sez in control_sections(hub_status(), tool_status())))
    return 0



# ------------------------------------------- Centro di controllo (G4)
# Hub di stato e lancio: qui stanno solo sonde in sola lettura e
# funzioni pure (testabili senza Qt); la GUI lancia gli strumenti
# esistenti e non duplica logica di sistema. Stato "sconosciuto" mai
# spacciato per "tutto bene" (stesso contratto dell'Assistant).
def resolve_state_dir(env: dict | None = None,
                      home: Path | None = None) -> Path:
    """Cartella di stato utente (XDG), sempre assoluta."""
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    xdg = env.get("XDG_STATE_HOME", "")
    base = Path(xdg) if xdg and Path(xdg).is_absolute()         else home / ".local" / "state"
    return base / "tushios-update"


def read_update_report(path: Path | None = None) -> dict | None:
    """Ultimo report Smart Update (JSON di tushios-update) o None.

    Assente/corrotto/non-oggetto = sconosciuto (None), mai un esito
    inventato: l'hub deve dire "non lo so", non "aggiornato"."""
    path = resolve_state_dir() / "last-report.json" if path is None else path
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def update_history(path: Path | None = None, limit: int = 5) -> list:
    """Ultimi eventi della cronologia Smart Update (history.jsonl)."""
    path = resolve_state_dir() / "history.jsonl" if path is None else path
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    eventi = []
    for line in lines[-limit:]:
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if isinstance(data, dict):
            eventi.append(data)
    return eventi


_ESITI_REPORT = {
    "aggiornato": "sistema aggiornato",
    "aggiornamenti-disponibili": "aggiornamenti disponibili",
    "controllo-non-riuscito": "controllo non riuscito (rete?)",
    "riuscito": "aggiornamento riuscito",
    "installato-con-problemi": "aggiornato, ma verifica con problemi",
    "interrotto": "aggiornamento interrotto",
    "annullato-rete": "aggiornamento annullato (rete)",
    "annullato-lock": "aggiornamento annullato (altro gestore attivo)",
    "fallito": "aggiornamento non riuscito",
}


def report_summary(report: dict | None) -> str:
    """Una riga umana sullo stato aggiornamenti, per hub e schede."""
    if not report:
        return "Ultimo aggiornamento: sconosciuto (nessun report registrato)"
    esito = _ESITI_REPORT.get(str(report.get("outcome", "")),
                              "esito sconosciuto")
    quando = str(report.get("timestamp", ""))[:16].replace("T", " ")
    testo = f"Ultimo controllo/aggiornamento: {esito}"
    if quando:
        testo += f" ({quando})"
    if report.get("outcome") == "aggiornamenti-disponibili" and \
            isinstance(report.get("pacman_count"), int):
        testo += f": {report['pacman_count']} pacchetti di sistema"
    if report.get("reboot_needed"):
        testo += " · riavvio consigliato"
    return testo


def format_bytes(n: int | float | None) -> str:
    if n is None:
        return "sconosciuto"
    for unita, soglia in (("GiB", 1024 ** 3), ("MiB", 1024 ** 2),
                          ("KiB", 1024)):
        if n >= soglia:
            return f"{n / soglia:.1f} {unita}"
    return f"{int(n)} B"


def parse_failed_units(out: str) -> list[str]:
    """Unità da `systemctl --failed --no-legend --plain`."""
    unita = []
    for line in out.splitlines():
        parti = line.split()
        if parti and "." in parti[0] and \
                parti[0].rsplit(".", 1)[-1] in (
                    "service", "mount", "socket", "timer", "target",
                    "path", "device", "scope", "slice"):
            unita.append(parti[0])
    return unita


def parse_journal_bytes(out: str) -> int | None:
    """Byte da `journalctl --disk-usage` ("... take up 1.2G in ...")."""
    m = re.search(r"([\d.]+)\s*([KMGT])i?B?\b", out)
    if not m:
        return None
    fattore = {"K": 1024, "M": 1024 ** 2, "G": 1024 ** 3,
               "T": 1024 ** 4}[m.group(2)]
    return int(float(m.group(1)) * fattore)


def parse_mirrorlist(text: str) -> dict | None:
    """Primo Server attivo di /etc/pacman.d/mirrorlist: {url, host}."""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("Server") and "=" in line:
            url = line.split("=", 1)[1].strip()
            m = re.match(r"(https?)://([^/]+)", url)
            if m:
                return {"url": url, "host": m.group(2),
                        "porta": 443 if m.group(1) == "https" else 80}
    return None


def dir_size_bytes(path: Path, max_entries: int = 20000):
    """(byte, troncato) o None se la cartella non è leggibile.

    Sola lettura, niente symlink seguiti, tetto alle voci scandite:
    misurare la cache non deve diventare il problema su un PC lento.
    """
    if not path.is_dir() or path.is_symlink():
        return None
    totale = 0
    voci = 0
    stack = [path]
    while stack:
        corrente = stack.pop()
        try:
            with os.scandir(corrente) as it:
                for entry in it:
                    voci += 1
                    if voci > max_entries:
                        return (totale, True)
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            totale += entry.stat(
                                follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            if corrente == path:
                return None
            continue
    return (totale, False)


def _sonda(stato: str, dettaglio: str, **extra) -> dict:
    return {"stato": stato, "dettaglio": dettaglio, **extra}


def maintenance_status(which=shutil.which, run=subprocess.run,
                       connect=None, now: float | None = None,
                       paths: dict | None = None,
                       disk_usage=shutil.disk_usage) -> dict:
    """Manutenzione in SOLA LETTURA (audit B P1): misura e spiega.

    Orfani, cache (pacman/journal/Flatpak), mirror (età lista +
    raggiungibilità), servizi falliti (sistema+utente), spazio.
    Nessuna azione, nessuna pulizia: rimuovere orfani o svuotare la
    cache senza consenso e anteprima è il modo classico per rompere
    un Arch o perdere il downgrade offline. Ogni sonda degrada a
    "sconosciuto", mai a un falso "tutto bene".
    """
    paths = paths or {}
    now = time.time() if now is None else now
    connect = socket.create_connection if connect is None else connect
    esito: dict = {}

    # Orfani: pacchetti installati come dipendenza e non più richiesti.
    sonda = run_readonly(["pacman", "-Qdtq"], which, run)
    if sonda is None or sonda[0] not in (0, 1):
        esito["orfani"] = _sonda(
            "sconosciuto", "Non riesco a controllare i pacchetti orfani.")
    else:
        orfani = [r.strip() for r in sonda[1].splitlines() if r.strip()]
        if orfani:
            esito["orfani"] = _sonda(
                "attenzione",
                f"{len(orfani)} pacchetti non servono più a nulla "
                f"({', '.join(orfani[:5])}"
                f"{'…' if len(orfani) > 5 else ''}). Non li rimuovo da "
                "solo: potrebbero servirti ancora. Se vuoi, chiedi a "
                "chi ti aiuta di valutarli uno a uno.",
                elementi=orfani)
        else:
            esito["orfani"] = _sonda(
                "ok", "Nessun pacchetto orfano: tutto ciò che è "
                "installato serve a qualcosa.", elementi=[])

    # Cache: quanto occupano, senza toccarle (la cache pacman è anche
    # la via di downgrade senza rete).
    cache = {}
    for chiave, percorso in (
            ("pacman", paths.get("pacman_cache",
                                 Path("/var/cache/pacman/pkg"))),
            ("flatpak", paths.get("flatpak",
                                  Path.home() / ".local/share/flatpak"))):
        misura = dir_size_bytes(percorso)
        cache[chiave] = misura[0] if misura else None
        cache[chiave + "_troncato"] = bool(misura and misura[1])
    sonda = run_readonly(["journalctl", "--disk-usage"], which, run)
    cache["journal"] = parse_journal_bytes(sonda[1]) \
        if sonda and sonda[0] == 0 else None
    noti = [v for v in (cache["pacman"], cache["flatpak"],
                        cache["journal"]) if v is not None]
    if not noti:
        esito["cache"] = _sonda(
            "sconosciuto", "Non riesco a misurare le cache.", **cache)
    else:
        totale = sum(noti)
        esito["cache"] = _sonda(
            "attenzione" if totale > 5 * 1024 ** 3 else "ok",
            f"Cache pacchetti {format_bytes(cache['pacman'])}, "
            f"app Flatpak {format_bytes(cache['flatpak'])}, "
            f"registro di sistema {format_bytes(cache['journal'])}. "
            "Non svuoto nulla da solo: la cache dei pacchetti serve "
            "anche a tornare indietro senza rete.",
            totale=totale, **cache)

    # Mirror: età della lista + raggiungibilità del primo server.
    mirrorlist = paths.get("mirrorlist",
                           Path("/etc/pacman.d/mirrorlist"))
    try:
        testo = mirrorlist.read_text(encoding="utf-8", errors="ignore")
        eta_giorni = max(0, int((now - mirrorlist.stat().st_mtime)
                                // 86400))
    except OSError:
        testo, eta_giorni = "", None
    mirror = parse_mirrorlist(testo) if testo else None
    if mirror is None:
        esito["mirror"] = _sonda(
            "sconosciuto",
            "Non riesco a leggere la lista dei server di "
            "aggiornamento (mirror).")
    else:
        raggiungibile = None
        try:
            with connect((mirror["host"], mirror["porta"]), timeout=2):
                raggiungibile = True
        except OSError:
            raggiungibile = False
        stato = "ok"
        if raggiungibile is False or (eta_giorni is not None
                                      and eta_giorni > 90):
            stato = "attenzione"
        esito["mirror"] = _sonda(
            stato,
            f"Server principale: {mirror['host']} "
            f"({'raggiungibile' if raggiungibile else 'non raggiungibile ora: rete o server giù'}); "
            f"lista aggiornata {eta_giorni} giorni fa. "
            "Non riscrivo la lista da solo: un mirror lento si "
            "diagnostica, non si sostituisce alla cieca.",
            host=mirror["host"], eta_giorni=eta_giorni,
            raggiungibile=raggiungibile)

    # Servizi falliti, sistema e utente (fuori dall'aggiornamento
    # prima erano invisibili finché qualcosa non si rompeva).
    falliti: list[str] = []
    noti_servizi = 0
    for argv in (["systemctl", "--failed", "--no-legend", "--plain"],
                 ["systemctl", "--user", "--failed", "--no-legend",
                  "--plain"]):
        sonda = run_readonly(argv, which, run)
        if sonda is not None and sonda[0] == 0:
            noti_servizi += 1
            falliti += parse_failed_units(sonda[1])
    if noti_servizi == 0:
        esito["servizi"] = _sonda(
            "sconosciuto", "Non riesco a controllare i servizi.")
    elif falliti:
        esito["servizi"] = _sonda(
            "attenzione",
            f"{len(falliti)} servizi in errore "
            f"({', '.join(falliti[:5])}). Non li riavvio da solo: "
            "se il PC funziona, segnalalo a chi ti aiuta.",
            elementi=falliti)
    else:
        esito["servizi"] = _sonda(
            "ok", "Nessun servizio in errore.", elementi=[])

    # Spazio su / (soglie allineate a Smart Update: <3 GiB avviso).
    try:
        uso = disk_usage("/")
        libero, totale_disco = uso.free, uso.total
    except OSError:
        libero = totale_disco = None
    if libero is None:
        esito["spazio"] = _sonda(
            "sconosciuto", "Non riesco a misurare lo spazio libero.")
    else:
        esito["spazio"] = _sonda(
            "attenzione" if libero < 3 * 1024 ** 3 else "ok",
            f"Spazio libero: {format_bytes(libero)} su "
            f"{format_bytes(totale_disco)}."
            + (" È poco: gli aggiornamenti potrebbero fallire. "
               "Guarda cosa occupa spazio prima di installare altro."
               if libero < 3 * 1024 ** 3 else ""),
            libero=libero, totale=totale_disco)
    return esito


def hub_status(report: dict | None = None,
               disk_usage=shutil.disk_usage) -> dict:
    """Stato sintetico per l'intestazione dell'hub (leggero: niente
    sonde lente all'apertura, la manutenzione misura su richiesta)."""
    report = read_update_report() if report is None else report
    try:
        libero = disk_usage("/").free
    except OSError:
        libero = None
    return {"report": report, "aggiornamenti": report_summary(report),
            "spazio_libero": libero, "ram_gib": ram_gib()}


def control_sections(status: dict, tools: dict) -> list[dict]:
    """Le 7 sezioni dell'hub: stato + azioni (chiavi gestite dalla GUI
    riusando gli strumenti esistenti). Funzione pura."""
    report = status.get("report") or {}
    esito = report.get("outcome")
    if esito == "aggiornamenti-disponibili":
        stato_sistema = report_summary(report)
    elif esito in ("installato-con-problemi", "interrotto", "fallito"):
        stato_sistema = report_summary(report) + " — da guardare"
    else:
        stato_sistema = report_summary(report)
    libero = status.get("spazio_libero")
    ram = status.get("ram_gib")
    stato_prestazioni = (
        f"RAM {ram:.1f} GiB · spazio libero {format_bytes(libero)}"
        if ram else f"Spazio libero {format_bytes(libero)}")
    return [
        {"id": "sistema", "titolo": "Sistema", "glifo": "⚙",
         "stato": stato_sistema,
         "azioni": [("assistant", "Configura il tuo PC"),
                    ("aggiorna", "Aggiorna il sistema"),
                    ("rete", "Wi-Fi e rete"),
                    ("nvidia", "Driver NVIDIA (decidi tu)"),
                    ("broadcom", "Wi-Fi Broadcom (solo se non va)"),
                    ("utenti", "Utenti e account"),
                    ("info", "Informazioni sul sistema")]},
        {"id": "prestazioni", "titolo": "Prestazioni", "glifo": "◔",
         "stato": stato_prestazioni,
         "azioni": [("monitor", "Monitor di sistema"),
                    ("energia", "Energia e batteria"),
                    ("autostart", "App all'avvio"),
                    ("manutenzione", "Controlla servizi e spazio")]},
        {"id": "gaming", "titolo": "Gaming", "glifo": "▶",
         "stato": "Steam, Heroic, Lutris e GameMode: si installano "
                  "solo se lo chiedi tu, niente è preinstallato.",
         "azioni": [("gaming", "Apri TushiOS Gaming"),
                    ("windows", "Programmi Windows")]},
        {"id": "manutenzione", "titolo": "Manutenzione", "glifo": "✚",
         "stato": "Orfani, cache, mirror, servizi e spazio misurati "
                  "in sola lettura: nessuna pulizia automatica.",
         "azioni": [("manutenzione", "Misura lo stato (sola lettura)"),
                    ("aggiorna", "Aggiorna il sistema"),
                    ("backup", "Proteggi i tuoi file (backup)"),
                    ("spazio", "Cosa occupa spazio (Filelight)")]},
        {"id": "aspetto", "titolo": "Aspetto", "glifo": "◐",
         "stato": "Tema, colori e sfondo dalle Impostazioni di "
                  "sistema, reversibili in ogni momento.",
         "azioni": [("tema", "Tema globale"),
                    ("colori", "Colori"),
                    ("impostazioni", "Tutte le Impostazioni")]},
        {"id": "sicurezza", "titolo": "Sicurezza", "glifo": "⛨",
         "stato": "Firewall, backup dei file e copie di sicurezza "
                  "del sistema (snapshot).",
         "azioni": [("firewall", "Firewall (gufw)"),
                    ("backup", "Proteggi i tuoi file (backup)"),
                    ("recovery", "Ripristino e snapshot")]},
        {"id": "recovery", "titolo": "Recovery", "glifo": "↩",
         "stato": "Se un aggiornamento va storto: torna a una copia "
                  "di sicurezza precedente, file intatti.",
         "azioni": [("recovery", "Ripristina TushiOS"),
                    ("emergency", "TushiOS Emergenza (da live USB)"),
                    ("rollback-info", "Come tornare indietro (GRUB)")]},
    ]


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
    /* Revamp vetro calmo: header superficie neutra con barra accento
       gradiente firma; gradiente pieno solo su azione primaria. */
    QFrame#header {{ background: {SL['s1']}; border: none;
        border-bottom: 1px solid {SL['line']}; }}
    QFrame#accento {{ border: none; border-radius: 3px;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {CYAN}, stop:0.45 {BLUE}, stop:1 {VIOLET}); }}
    QLabel#titolo {{ color: {TEXT_DARK}; font-size: 28px;
        font-weight: 700; }}
    QLabel#sottotitolo {{ color: {TEXT_MUTED}; font-size: 15px; }}
    QLabel#badge {{ color: {BLUE_DARK}; font-size: 11px;
        font-weight: 700; background: #DBEAFE;
        border: 1px solid {BLUE}; border-radius: 999px;
        padding: 4px 10px; }}
    QLabel#logoFallback {{ color: #FFFFFF; font-size: 38px;
        font-weight: 800; border: none; border-radius: 18px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 {CYAN}, stop:0.45 {BLUE}, stop:1 {VIOLET}); }}
    QWidget#body {{ background: {SL['bg']}; }}
    QFrame#sidebar {{ background: {SL['s2']}; border: none;
        border-right: 1px solid {SL['line']}; }}
    QPushButton#nav {{ background: transparent; color: {TEXT_DARK};
        border: none; border-radius: 12px; padding: 9px 12px;
        text-align: left; font-weight: 600; }}
    QPushButton#nav:hover {{ background: {SL['s3']}; }}
    QPushButton#navAttiva {{ background: {SL['s3']};
        color: {TEXT_DARK}; border: none;
        border-left: 3px solid {CYAN}; border-radius: 12px;
        padding: 9px 12px; text-align: left; font-weight: 700; }}
    QPushButton#nav:focus, QPushButton#navAttiva:focus {{
        border: 2px solid {CYAN}; }}
    QLabel#sezione {{ color: {TEXT_MUTED}; font-size: 12px;
        font-weight: 700; letter-spacing: 1px; }}
    QPushButton#card {{ background: {SL['s1']};
        border: 1px solid {SL['line']}; border-radius: 18px;
        padding: 0; text-align: left; }}
    QPushButton#card:hover {{ background: {SL['s2']};
        border-color: {BLUE}; }}
    QPushButton#card:pressed {{ background: {SL['s3']}; }}
    QPushButton#card:focus {{ border: 2px solid {CYAN}; }}
    QPushButton#primario {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {BLUE}, stop:1 {VIOLET});
        border: none; border-radius: 18px; padding: 0;
        text-align: left; }}
    QPushButton#primario:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {BLUE_DARK}, stop:1 {VIOLET_DARK}); }}
    QPushButton#primario:pressed {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #1E40AF, stop:1 #5B21B6); }}
    QPushButton#primario:focus {{ border: 2px solid {CYAN}; }}
    QLabel#cardTitolo {{ font-size: 16px; font-weight: 700; }}
    QLabel#cardTesto {{ color: {TEXT_MUTED}; font-size: 13px; }}
    QLabel#cardTitoloPrimario {{ color: #FFFFFF; font-size: 18px;
        font-weight: 700; }}
    QLabel#cardTestoPrimario {{ color: #FFFFFF; font-size: 13px; }}
    QLabel#chevron {{ color: {BLUE_DARK}; font-size: 24px;
        font-weight: 700; }}
    QLabel#chevronPrimario {{ color: #FFFFFF; font-size: 24px;
        font-weight: 700; }}
    QLabel#chipPrimario {{ color: #FFFFFF; font-size: 20px;
        font-weight: 800;
        font-family: "Inter", "Noto Sans", "DejaVu Sans";
        background: rgba(11, 16, 38, 0.30); border-radius: 12px; }}
    QFrame#footer {{ background: {SL['s1']}; border: none;
        border-top: 1px solid {SL['line']}; }}
    QLabel#info {{ color: {TEXT_MUTED}; font-size: 12px; }}
    QCheckBox {{ color: {TEXT_DARK}; font-size: 13px; spacing: 8px; }}
    QCheckBox:focus {{ border: 2px solid {CYAN}; border-radius: 6px;
        padding: 2px; }}
    QFrame#hint {{ background: {SL['s3']};
        border: 1px solid {SL['line']}; border-radius: 18px; }}
    QLabel#hintTesto {{ color: {TEXT_DARK}; font-size: 13px; }}
    QFrame#avviso {{ background: #FEF3C7; border: 1px solid #F59E0B;
        border-radius: 18px; }}
    QLabel#avvisoTesto {{ color: #92400E; font-size: 13px; }}
    QPushButton#chiudi, QDialog QPushButton, QMessageBox QPushButton {{
        background: {SL['s1']}; border: 1px solid {SL['line']};
        border-radius: 12px; padding: 8px 20px; font-weight: 600; }}
    QPushButton#chiudi:hover, QDialog QPushButton:hover,
    QMessageBox QPushButton:hover {{ background: {SL['s2']};
        border-color: {BLUE}; }}
    QPushButton#chiudi:focus, QDialog QPushButton:focus,
    QPushButton#avvisoBtn:focus {{ border: 2px solid {CYAN}; }}
    QPushButton#avvisoBtn {{ background: {SL['s1']};
        border: 1px solid #F59E0B; border-radius: 12px;
        padding: 6px 14px; font-weight: 600; color: #92400E; }}
    QPushButton#avvisoBtn:hover {{ background: #FFFBEB; }}
    QDialog, QMessageBox {{ background: {SL['bg']}; }}
    QLabel#dialogTitolo {{ font-size: 22px; font-weight: 700; }}
    QLabel#dialogTesto {{ font-size: 14px; }}
    QScrollArea {{ border: none; background: transparent; }}
    QScrollArea:focus {{ border: 2px solid {CYAN};
        border-radius: 8px; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QWidget#scrollContenuto {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 12px;
        margin: 2px; }}
    QScrollBar::handle:vertical {{ background: #A8BEEB;
        border-radius: 5px; min-height: 32px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0; background: none; }}
"""

# Variante scura revamp: stesse superfici surface dark dei token.
DARK_OVERRIDES = f"""
    QWidget {{ color: {SD['text']}; }}
    QWidget#body, QDialog, QMessageBox {{ background: {SD['bg']}; }}
    QFrame#header {{ background: {SD['s1']};
        border-bottom-color: {SD['line']}; }}
    QLabel#titolo {{ color: {SD['text']}; }}
    QLabel#sottotitolo, QLabel#sezione, QLabel#cardTesto,
    QLabel#info {{ color: {SD['muted']}; }}
    QFrame#sidebar {{ background: {SD['s1']};
        border-right-color: {SD['line']}; }}
    QPushButton#nav, QPushButton#navAttiva {{ color: {SD['text']}; }}
    QPushButton#nav:hover, QPushButton#navAttiva {{
        background: {SD['s3']}; }}
    QPushButton#card {{ background: {SD['s1']};
        border-color: {SD['line']}; }}
    QPushButton#card:hover {{ background: {SD['s2']};
        border-color: {CYAN}; }}
    QPushButton#card:pressed {{ background: {SD['s3']}; }}
    QLabel#chevron {{ color: {CYAN}; }}
    QFrame#footer {{ background: {SD['s1']};
        border-top-color: {SD['line']}; }}
    QCheckBox {{ color: {SD['text']}; }}
    QFrame#hint {{ background: {SD['s2']};
        border-color: {SD['line']}; }}
    QLabel#hintTesto {{ color: {SD['text']}; }}
    QPushButton#chiudi, QDialog QPushButton, QMessageBox QPushButton {{
        background: {SD['s1']}; border-color: {SD['line']};
        color: {SD['text']}; }}
    QPushButton#chiudi:hover, QDialog QPushButton:hover,
    QMessageBox QPushButton:hover {{ background: {SD['s2']};
        border-color: {CYAN}; }}
"""

def run_gui(autostart: bool = False, assistant: bool = False,
            control: bool = False) -> int:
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
    # In live niente Centro di controllo: lì serve il Benvenuto con
    # Installa; le sezioni di gestione hanno senso sul sistema vero.
    control = control and not live
    tools = tool_status()
    # Eccezione in uno slot Qt: di default PyQt6 chiama qFatal e il
    # processo muore di colpo. Con un excepthook proprio l'errore va
    # su stderr (journal) e la finestra resta viva: la welcome non
    # deve mai trascinare giù la sessione né sparire senza traccia.
    # (È un processo separato da plasmashell: un suo crash non può
    # ucciderlo direttamente, ma un abort a ogni clic sarebbe un
    # loop di riaperture dal menu.)
    def _excepthook(exc_type, exc, tb) -> None:
        print(f"tushios-welcome: errore non fatale: {exc!r}",
              file=sys.stderr)
    sys.excepthook = _excepthook
    app = QApplication(sys.argv)
    app.setApplicationName("tushios-welcome")
    app.setApplicationDisplayName(CONTROL_NAME if control else APP_NAME)
    app.setOrganizationName("TushiOS")
    # Senza desktopFileName, su Wayland la barra delle applicazioni non
    # abbina la finestra alla sua icona/launcher (icona generica).
    app.setDesktopFileName("tushios-control" if control
                           else "tushios-welcome")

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
    win.setWindowTitle(CONTROL_NAME if control else APP_NAME)
    win.resize(round((1080 if control else 900) * scale),
               round(690 * scale))
    win.setMinimumSize(round(720 * scale), round(560 * scale))
    # Tetto alla dimensione: massimizzata su un 1080p la finestra
    # resterebbe mezza vuota (le schede non hanno altro da mostrare).
    win.setMaximumSize(round((1220 if control else 1024) * scale),
                       round(790 * scale))
    dark = ui.is_dark(app) if ui is not None else False
    win.setStyleSheet(scaled_stylesheet(
        STYLESHEET + (DARK_OVERRIDES if dark else ""), scale))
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

    def act_driver_install(driver_id: str, nome: str) -> None:
        """Installazione guidata via helper pkexec allowlist (G4).

        La conferma umana è già avvenuta nel dialogo; qui si lancia
        solo l'helper con un id chiuso (mai nomi pacchetto, mai shell,
        mai sudo da incollare). Konsole mostra avanzamento ed esito,
        come Smart Update; --pause tiene aperta la finestra."""
        if live:
            info_box("Driver dopo l'installazione",
                     "I driver si installano sul sistema installato: "
                     "in modalità live sparirebbero al riavvio.")
            return
        if not DRIVER_HELPER.exists() or not tools["pkexec"]:
            warn("Installazione guidata non disponibile",
                 "Il componente di installazione driver non risulta "
                 "presente su questo sistema. Aggiorna TushiOS e "
                 "riprova: non serve nessun comando a mano.")
            return
        if process_running("tushios-driver-helper"):
            info_box("Installazione già in corso",
                     "Un'installazione driver è già in corso in "
                     "un'altra finestra: lasciala finire senza "
                     "spegnere il PC.")
            return
        if tools["konsole"]:
            avvia(f"driver-{driver_id}",
                  [tools["konsole"], "-e", "pkexec", str(DRIVER_HELPER),
                   "install", driver_id, "--pause"],
                  f"L'installazione del driver {nome}")
        else:
            warn("Terminale non trovato",
                 "Per mostrare l'avanzamento dell'installazione "
                 "serve Konsole, che non risulta installato. "
                 "Aggiorna TushiOS e riprova.")

    def act_nvidia() -> None:
        stato, gpu = nvidia_status()
        generazione = nvidia_generation(gpu) if gpu else None
        if stato != "presente" or generazione != "turing+":
            # Il comando nvidia-open si mostra SOLO a una GPU
            # verificata Turing+: su Maxwell/Pascal e prima (es.
            # 920MX) il modulo open non si carica e il PC resterebbe
            # senza grafica; assente/non verificabile idem, niente
            # installazioni alla cieca.
            if stato == "assente":
                testo = ("Nessuna scheda NVIDIA rilevata: non ti serve "
                         "fare nulla, i driver inclusi sono già quelli "
                         "giusti.")
            elif stato == "sconosciuto":
                testo = ("Non riesco a verificare la scheda video "
                         "(manca lo strumento di rilevamento), quindi "
                         "non ti propongo nessun driver da installare "
                         "alla cieca: il driver NVIDIA attuale "
                         "(nvidia-open) funziona solo da Turing in poi "
                         "(GTX 16xx, RTX 20xx e successive). Se lo "
                         "schermo si vede bene, resta col driver "
                         "incluso.")
            elif generazione == "sconosciuta":
                testo = (f"Scheda rilevata: {gpu}\n\n"
                         "Non riesco a verificare la generazione della "
                         "scheda: il driver NVIDIA attuale "
                         "(nvidia-open) funziona solo da Turing in poi "
                         "(GTX 16xx, RTX 20xx e successive) e su schede "
                         "più vecchie lascerebbe il PC senza grafica. "
                         "Resta il driver libero incluso (nouveau), "
                         "che va bene per l'uso normale.")
            else:
                legacy = (NVIDIA_LEGACY_580_AUR
                          if generazione == "maxwell-pascal-volta"
                          else NVIDIA_LEGACY_470_AUR)
                testo = (f"Scheda rilevata: {gpu}\n\n"
                         "È una scheda NVIDIA di generazione precedente "
                         "a Turing: il driver NVIDIA attuale "
                         "(nvidia-open) non la supporta, quindi non va "
                         "installato. Resta il driver libero incluso "
                         "(nouveau), che è la scelta consigliata e "
                         "funziona già.\n\n"
                         "Esiste un driver proprietario legacy "
                         f"({legacy}, solo in AUR): non è ufficiale, "
                         "non è supportato da TushiOS, va ricompilato "
                         "a ogni kernel (DKMS) e può smettere di "
                         "funzionare con kernel nuovi. Solo per "
                         "esperti, con una copia di sicurezza "
                         "(snapshot) prima di iniziare e sapendo come "
                         "tornare indietro dal menu di avvio GRUB.")
            box = QMessageBox(win)
            box.setWindowTitle("Driver NVIDIA")
            box.setIcon(QMessageBox.Icon.Information)
            box.setText(testo)
            btn_wiki = box.addButton("Guida Arch Wiki (in inglese)",
                                     QMessageBox.ButtonRole.ActionRole)
            box.addButton("Ho capito", QMessageBox.ButtonRole.AcceptRole)
            box.exec()
            if box.clickedButton() is btn_wiki:
                open_url(URL_WIKI_NVIDIA)
            return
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
        rilevata = f"Scheda rilevata: {gpu}\n\n"
        box = QMessageBox(win)
        box.setWindowTitle("Driver NVIDIA (opzionali)")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(
            rilevata +
            "TushiOS funziona già con i driver liberi inclusi. I driver "
            "NVIDIA ufficiali servono soprattutto per giochi e programmi 3D "
            "pesanti, e vanno installati solo se hai una scheda NVIDIA.\n\n"
            "Se vuoi procedere, l'installazione è guidata: prima viene "
            "creata e verificata una copia di sicurezza del sistema "
            "(snapshot, se configurata), poi il sistema si aggiorna "
            "tutto insieme col driver "
            f"({' e '.join(DRIVER_PACKAGES['nvidia'])}). "
            "Ti chiederà la password di amministratore e alla fine "
            "dovrai riavviare. Nessun comando da copiare a mano.\n\n"
            "In caso di problemi, dal menu di avvio GRUB puoi partire "
            "da una copia di sicurezza precedente del sistema "
            "(snapshot, se presente).")
        btn_install = box.addButton(
            "Installa guidato (decido io)",
            QMessageBox.ButtonRole.ActionRole)
        btn_wiki = box.addButton("Guida Arch Wiki (in inglese)",
                                 QMessageBox.ButtonRole.ActionRole)
        box.addButton("Lascia stare", QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is btn_install:
            act_driver_install("nvidia", "NVIDIA")
        elif clicked is btn_wiki:
            open_url(URL_WIKI_NVIDIA)

    def act_broadcom() -> None:
        # Come NVIDIA: spiega, chiede, mai installa da solo. E solo se
        # il Wi-Fi non funziona: col driver incluso che va, il wl
        # proprietario può solo peggiorare le cose.
        box = QMessageBox(win)
        box.setWindowTitle("Wi-Fi Broadcom (solo se non si connette)")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(
            "Se il Wi-Fi si connette già, chiudi questa finestra: non "
            "ti serve nulla.\n\n"
            "Solo se la rete Wi-Fi non si connette mai, il driver "
            "proprietario Broadcom (wl) può aiutare. Se vuoi "
            "procedere, l'installazione è guidata: prima una copia "
            "di sicurezza del sistema (snapshot, se configurata), "
            "poi aggiornamento completo col driver "
            f"({' e '.join(DRIVER_PACKAGES['broadcom'])}). "
            "Ti chiederà la password di amministratore e alla fine "
            "dovrai riavviare. Nessun comando da copiare a mano.\n\n"
            "In caso di problemi, dal menu di avvio GRUB puoi partire "
            "da una copia di sicurezza precedente del sistema "
            "(snapshot, se presente).")
        btn_install = box.addButton(
            "Installa guidato (decido io)",
            QMessageBox.ButtonRole.ActionRole)
        box.addButton("Lascia stare", QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() is btn_install:
            act_driver_install("broadcom", "Broadcom")

    def act_printers() -> None:
        # Guidato ma con gli strumenti esistenti: modulo Stampanti di
        # KDE, poi system-config-printer, poi interfaccia web CUPS.
        if tools["systemsettings"]:
            avvia("stampanti", [tools["systemsettings"], PRINTER_KCM],
                  "Le impostazioni stampanti")
        elif tools.get("system-config-printer"):
            avvia("stampanti", [tools["system-config-printer"]],
                  "Le impostazioni stampanti")
        else:
            box = QMessageBox(win)
            box.setWindowTitle("Aggiungi una stampante")
            box.setIcon(QMessageBox.Icon.Information)
            box.setText(
                "Le impostazioni stampanti di KDE non risultano "
                "installate. Puoi comunque gestire le stampanti "
                "dall'interfaccia di CUPS nel browser (collega la "
                "stampante accesa, USB o Wi-Fi, poi «Administration» "
                "→ «Add Printer»).")
            btn_cups = box.addButton("Apri CUPS nel browser",
                                     QMessageBox.ButtonRole.ActionRole)
            box.addButton("Ho capito", QMessageBox.ButtonRole.AcceptRole)
            box.exec()
            if box.clickedButton() is btn_cups:
                open_url(CUPS_URL)

    def act_recovery() -> None:
        # Link agli strumenti esistenti (recovery/updater di altri
        # pacchetti): qui si apre soltanto, niente logica duplicata.
        if tools.get("tushios-recovery"):
            avvia("recovery", [tools["tushios-recovery"]], "Ripristino")
        elif tools.get("btrfs-assistant"):
            avvia("recovery", [tools["btrfs-assistant"]],
                  "Btrfs Assistant")
        else:
            info_box(
                "Ripristino da copia di sicurezza",
                "Se un aggiornamento va storto, riavvia e dal menu di "
                "avvio GRUB scegli una copia di sicurezza precedente "
                "del sistema (snapshot): torni a com'era prima, i "
                "tuoi file restano dove sono.")

    def act_gaming() -> None:
        # Link alla finestra Gaming (I5): qui si apre soltanto,
        # installazioni opt-in e rilevamento GPU restano lì dentro.
        if tools.get("tushios-gaming"):
            avvia("gaming", [tools["tushios-gaming"]], "TushiOS Gaming")
        else:
            info_box(
                "Giochi su TushiOS",
                "La finestra «TushiOS Gaming» non risulta installata. "
                "Puoi comunque installare Steam, Lutris o Heroic da "
                "Discover o dal gestore pacchetti, quando vuoi tu: "
                "non sono preinstallati per tenere TushiOS leggero.")

    def act_emergency() -> None:
        # Emergenza (dalla live): ripara un'installazione che non si
        # avvia. Qui si apre soltanto, la logica resta nel suo
        # pacchetto (helper pkexec, conferme, niente shell).
        if tools.get("tushios-emergency"):
            avvia("emergency", [tools["tushios-emergency"]],
                  "TushiOS Emergenza")
        else:
            info_box(
                "TushiOS Emergenza",
                "«TushiOS Emergenza» non risulta installata in "
                "questa live. Per riparare un sistema che non si "
                "avvia, riavvia dalla chiavetta TushiOS e cercala "
                "nel menu Start.")

    def act_suggested_app(app_id: str) -> None:
        # Un clic alla pagina dell'app in Discover: installare resta
        # un secondo clic esplicito lì dentro, mai silenzioso.
        if tools["plasma-discover"]:
            avvia(f"app-{app_id}",
                  [tools["plasma-discover"], f"appstream://{app_id}"],
                  "Discover")
        else:
            act_apps()

    def act_assistant() -> None:
        """«Configura il tuo PC»: finestra saltabile, non un wizard.

        Rilevamento read-only al clic (sonde in parallelo, timeout
        2 s), suggerimenti con pulsante solo dove serve un'azione;
        chiudere in qualsiasi momento non lascia nulla a metà.
        """
        hw = detect_hardware()
        suggerimenti = assistant_suggestions(
            hw, live=live, kup=kup_available(),
            discover=bool(tools["plasma-discover"]))
        azioni = {"nvidia": act_nvidia, "broadcom": act_broadcom,
                  "wifi": act_network, "stampanti": act_printers,
                  "app": act_apps, "backup": act_backup,
                  "aggiorna": act_update}
        etichette = {"nvidia": "Driver guidato (decidi tu)",
                     "broadcom": "Driver guidato (decidi tu)",
                     "wifi": "Apri Wi-Fi e rete",
                     "stampanti": "Apri impostazioni stampanti",
                     "app": "Apri Discover",
                     "backup": "Imposta il backup",
                     "aggiorna": "Aggiorna il sistema"}
        dialog = QDialog(win)
        dialog.setWindowTitle("Configura il tuo PC")
        dialog.resize(round(680 * scale), round(600 * scale))
        dialog.setMinimumSize(round(540 * scale), round(440 * scale))
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(14)
        titolo = QLabel("Configura il tuo PC")
        titolo.setObjectName("dialogTitolo")
        layout.addWidget(titolo)
        intro = QLabel(
            "Ho dato un'occhiata al tuo PC (solo lettura: non ho "
            "installato né cambiato nulla). Ecco cosa va già bene e "
            "cosa potresti sistemare. Salta pure tutto: puoi "
            "riaprire questa finestra quando vuoi dal Benvenuto.")
        intro.setObjectName("dialogTesto")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        contenuto = QWidget()
        contenuto.setObjectName("scrollContenuto")
        contenuto_layout = QVBoxLayout(contenuto)
        contenuto_layout.setContentsMargins(0, 0, 8, 0)
        contenuto_layout.setSpacing(10)
        simboli = {"ok": "✓", "info": "i", "attenzione": "!"}
        for sug in suggerimenti:
            riga = QFrame()
            riga.setObjectName(
                "avviso" if sug["stato"] == "attenzione" else "hint")
            riga_layout = QHBoxLayout(riga)
            riga_layout.setContentsMargins(16, 12, 16, 12)
            riga_layout.setSpacing(12)
            simbolo = QLabel(simboli[sug["stato"]])
            simbolo.setObjectName("chevron")
            simbolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            simbolo.setFixedWidth(round(24 * scale))
            riga_layout.addWidget(simbolo)
            testi = QVBoxLayout()
            testi.setSpacing(2)
            lbl_titolo = QLabel(sug["titolo"])
            lbl_titolo.setObjectName("cardTitolo")
            lbl_titolo.setWordWrap(True)
            testi.addWidget(lbl_titolo)
            lbl_testo = QLabel(sug["testo"])
            lbl_testo.setObjectName("dialogTesto")
            lbl_testo.setWordWrap(True)
            testi.addWidget(lbl_testo)
            if sug["id"] == "app" and tools["plasma-discover"]:
                # App suggerite: un pulsante per app, apre Discover
                # sulla sua pagina (installazione confermata lì).
                app_layout = QHBoxLayout()
                app_layout.setSpacing(8)
                for nome, descr, app_id in SUGGESTED_APPS:
                    btn_app = QPushButton(nome)
                    btn_app.setCursor(Qt.CursorShape.PointingHandCursor)
                    btn_app.setToolTip(descr)
                    btn_app.setAccessibleName(f"Apri {nome} in Discover")
                    btn_app.clicked.connect(
                        lambda _=False, a=app_id: act_suggested_app(a))
                    app_layout.addWidget(btn_app)
                app_layout.addStretch(1)
                testi.addLayout(app_layout)
            riga_layout.addLayout(testi, 1)
            if sug["azione"] and sug["id"] != "app":
                btn = QPushButton(etichette[sug["azione"]])
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setAccessibleName(
                    f"{etichette[sug['azione']]}: {sug['titolo']}")
                btn.clicked.connect(azioni[sug["azione"]])
                riga_layout.addWidget(
                    btn, 0, Qt.AlignmentFlag.AlignVCenter)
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
        if not live:
            btn_recovery = QPushButton("Ripristino e snapshot")
            btn_recovery.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_recovery.clicked.connect(act_recovery)
            pulsanti.addWidget(btn_recovery)
        pulsanti.addStretch(1)
        btn_salta = QPushButton("Salta per ora")
        btn_salta.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_salta.setAccessibleName("Salta per ora e chiudi")
        btn_salta.clicked.connect(dialog.accept)
        pulsanti.addWidget(btn_salta)
        layout.addLayout(pulsanti)
        dialog.exec()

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


    # --- Centro di controllo: azioni di lancio (riuso strumenti) -----
    def act_kcm(kcm: str, nome: str) -> None:
        if tools["systemsettings"]:
            avvia(f"kcm-{kcm}", [tools["systemsettings"], kcm], nome)
        else:
            act_settings()

    def act_tool(chiave: str, nome: str, assente: str) -> None:
        if tools.get(chiave):
            avvia(chiave, [tools[chiave]], nome)
        else:
            info_box(nome, assente)

    def act_emergency() -> None:
        # Emergenza ha senso soprattutto dalla live USB: dall'hub si
        # spiega e si lancia lo strumento esistente, niente duplicati.
        if tools.get("tushios-emergency"):
            avvia("emergency", [tools["tushios-emergency"]],
                  "TushiOS Emergenza")
        else:
            info_box(
                "TushiOS Emergenza",
                "Se il PC non si avvia più: parti dalla chiavetta USB "
                "di TushiOS (la stessa dell'installazione) e apri "
                "«TushiOS Emergenza» dal menu: da lì puoi tornare a "
                "una copia di sicurezza del sistema installato, "
                "riparare l'avvio e resettare il desktop, senza "
                "toccare i tuoi file.")

    def act_rollback_info() -> None:
        if tools["konsole"] and tools["tushios-update"]:
            avvia("rollback-info",
                  [tools["konsole"], "-e", "tushios-update",
                   "--rollback-info", "--pause"],
                  "Le istruzioni di ripristino")
        else:
            act_recovery()

    def act_maintenance() -> None:
        """Manutenzione in sola lettura: misura e spiega, mai pulisce.

        Le sonde girano in un thread (timeout brevi): la finestra non
        si congela e all'apertura non parte nessuna azione."""
        dialog = QDialog(win)
        dialog.setWindowTitle("Manutenzione (sola lettura)")
        dialog.resize(680, 560)
        dialog.setMinimumSize(540, 440)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(12)
        titolo = QLabel("Manutenzione: il PC sta bene?")
        titolo.setObjectName("dialogTitolo")
        layout.addWidget(titolo)
        intro = QLabel(
            "Misuro orfani, cache, server di aggiornamento, servizi "
            "in errore e spazio libero. È solo lettura: non rimuovo "
            "e non svuoto nulla da solo, perché una pulizia automatica "
            "può rompere il sistema o toglierti la via di ritorno.")
        intro.setObjectName("dialogTesto")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        contenuto = QWidget()
        contenuto.setObjectName("scrollContenuto")
        contenuto_layout = QVBoxLayout(contenuto)
        contenuto_layout.setContentsMargins(0, 0, 8, 0)
        contenuto_layout.setSpacing(12)
        righe: dict[str, QLabel] = {}
        for chiave, nome in (("spazio", "Spazio libero"),
                             ("servizi", "Servizi"),
                             ("orfani", "Pacchetti orfani"),
                             ("cache", "Cache"),
                             ("mirror", "Server di aggiornamento")):
            riga = QLabel(f"<b>{nome} →</b> misuro…")
            riga.setObjectName("dialogTesto")
            riga.setWordWrap(True)
            riga.setTextFormat(Qt.TextFormat.RichText)
            righe[chiave] = riga
            contenuto_layout.addWidget(riga)
        cronologia = update_history(limit=5)
        if cronologia:
            testo_cron = "<b>Cronologia aggiornamenti →</b> " + " · ".join(
                report_summary(e).replace(
                    "Ultimo controllo/aggiornamento: ", "")
                for e in reversed(cronologia))
        else:
            testo_cron = ("<b>Cronologia aggiornamenti →</b> nessun "
                          "evento registrato finora (sconosciuto).")
        riga_cron = QLabel(testo_cron)
        riga_cron.setObjectName("dialogTesto")
        riga_cron.setWordWrap(True)
        riga_cron.setTextFormat(Qt.TextFormat.RichText)
        contenuto_layout.addWidget(riga_cron)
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
        btn_update = QPushButton("Aggiorna il sistema")
        btn_update.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_update.clicked.connect(
            lambda: (dialog.accept(), act_update()))
        pulsanti.addWidget(btn_update)
        if tools.get("filelight"):
            btn_spazio = QPushButton("Cosa occupa spazio")
            btn_spazio.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_spazio.clicked.connect(lambda: (
                dialog.accept(),
                act_tool("filelight", "Filelight",
                         "Filelight non risulta installato.")))
            pulsanti.addWidget(btn_spazio)
        pulsanti.addStretch(1)
        btn_chiudi = QPushButton("Chiudi")
        btn_chiudi.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_chiudi.clicked.connect(dialog.accept)
        pulsanti.addWidget(btn_chiudi)
        layout.addLayout(pulsanti)

        import threading
        esito: dict = {}

        def misura() -> None:
            try:
                esito["stato"] = maintenance_status()
            except Exception:
                esito["stato"] = {}

        threading.Thread(target=misura, daemon=True).start()
        tentativi = {"n": 0}
        nomi = {"spazio": "Spazio libero", "servizi": "Servizi",
                "orfani": "Pacchetti orfani", "cache": "Cache",
                "mirror": "Server di aggiornamento"}
        simboli = {"ok": "✓", "attenzione": "!", "sconosciuto": "?"}

        def raccogli() -> None:
            tentativi["n"] += 1
            stato = esito.get("stato")
            if stato is None and tentativi["n"] < 40:
                QTimer.singleShot(250, raccogli)
                return
            for chiave, riga in righe.items():
                voce = (stato or {}).get(chiave) or {}
                simbolo = simboli.get(voce.get("stato"), "?")
                dettaglio = voce.get(
                    "dettaglio", "Non riesco a misurarlo (sconosciuto).")
                riga.setText(
                    f"<b>{simbolo} {nomi[chiave]} →</b> {dettaglio}")

        QTimer.singleShot(250, raccogli)
        dialog.exec()

    def act_section(sezione: dict) -> None:
        """Dialogo di sezione: stato + lancio strumenti esistenti."""
        azioni = {
            "assistant": act_assistant, "aggiorna": act_update,
            "rete": act_network, "nvidia": act_nvidia,
            "broadcom": act_broadcom,
            "utenti": lambda: act_kcm(USERS_KCM, "Utenti e account"),
            "info": lambda: act_tool(
                "kinfocenter", "Informazioni sul sistema",
                "Il centro informazioni non risulta installato: "
                "cerca «Informazioni» nel menu."),
            "monitor": lambda: act_tool(
                "plasma-systemmonitor", "Monitor di sistema",
                "Il Monitor di sistema non risulta installato."),
            "energia": lambda: act_kcm(POWER_KCM, "Energia e batteria"),
            "autostart": lambda: act_kcm(AUTOSTART_KCM, "App all'avvio"),
            "manutenzione": act_maintenance,
            "gaming": act_gaming, "windows": act_windows,
            "backup": act_backup,
            "spazio": lambda: act_tool(
                "filelight", "Filelight",
                "Filelight non risulta installato: apri Dolphin per "
                "vedere le cartelle più grandi."),
            "tema": lambda: act_kcm(THEME_KCM, "Tema globale"),
            "colori": lambda: act_kcm(COLORS_KCM, "Colori"),
            "impostazioni": act_settings,
            "firewall": lambda: act_tool(
                "gufw", "Firewall",
                "Il firewall grafico (gufw) non risulta installato. "
                "Il firewall di TushiOS resta attivo comunque: "
                "nessuna porta è aperta di default."),
            "recovery": act_recovery, "emergency": act_emergency,
            "rollback-info": act_rollback_info,
        }
        dialog = QDialog(win)
        dialog.setWindowTitle(sezione["titolo"])
        dialog.resize(620, 480)
        dialog.setMinimumSize(500, 380)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(12)
        titolo = QLabel(sezione["titolo"])
        titolo.setObjectName("dialogTitolo")
        layout.addWidget(titolo)
        stato = QLabel(sezione["stato"])
        stato.setObjectName("dialogTesto")
        stato.setWordWrap(True)
        layout.addWidget(stato)
        for chiave, etichetta in sezione["azioni"]:
            btn = QPushButton(etichetta)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setAccessibleName(etichetta)
            azione = azioni[chiave]
            btn.clicked.connect(
                lambda _=False, a=azione: (dialog.accept(), a()))
            layout.addWidget(btn)
        layout.addStretch(1)
        btn_chiudi = QPushButton("Chiudi")
        btn_chiudi.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_chiudi.clicked.connect(dialog.accept)
        layout.addWidget(btn_chiudi)
        dialog.exec()

    # --- layout -------------------------------------------------------
    # Revamp Centro di controllo: sidebar di navigazione a sinistra
    # (sezioni con stato), contenuto a destra. Benvenuto/live: layout
    # a colonna invariato, niente sidebar.
    if control:
        outer = QHBoxLayout(win)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setMinimumWidth(round(208 * scale))
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(12, 16, 12, 16)
        sidebar_layout.setSpacing(4)
        nav_titolo = QLabel("CENTRO DI CONTROLLO")
        nav_titolo.setObjectName("sezione")
        sidebar_layout.addWidget(nav_titolo)
        nav_buttons = {}
        for sez in control_sections(hub_status(), tools):
            btn = QPushButton(f"{sez['glifo']}  {sez['titolo']}")
            btn.setObjectName("nav")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setAccessibleName(sez["titolo"])
            btn.setAccessibleDescription(sez["stato"])
            btn.clicked.connect(
                lambda _=False, s=sez, b=btn: (
                    [x.setObjectName("nav") for x in nav_buttons.values()],
                    b.setObjectName("navAttiva"),
                    [x.style().unpolish(x) or x.style().polish(x)
                     for x in nav_buttons.values()],
                    act_section(s)))
            sidebar_layout.addWidget(btn)
            nav_buttons[sez["id"]] = btn
        sidebar_layout.addStretch(1)
        outer.addWidget(sidebar)
        content = QWidget()
        outer.addWidget(content, 1)
        root = QVBoxLayout(content)
    else:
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
    accento = QFrame()
    accento.setObjectName("accento")
    accento.setFixedWidth(6)
    header_layout.addWidget(accento)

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
    titolo = QLabel(CONTROL_NAME if control else "Benvenuto in TushiOS")
    titolo.setObjectName("titolo")
    header_text.addWidget(titolo)
    sottotitolo = QLabel(
        "Stai provando TushiOS senza installarlo: esplora pure, il disco "
        "non viene toccato. Quando sei pronto, installalo da qui."
        if live else
        "Un unico posto per capire se il PC sta bene: stato vero e "
        "strumenti esistenti, senza terminale."
        if control else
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
                     else "IL PC STA BENE? SCEGLI UNA SEZIONE" if control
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

    if control:
        stato_hub = hub_status()
        striscia = QFrame()
        striscia.setObjectName("hint")
        striscia_layout = QHBoxLayout(striscia)
        striscia_layout.setContentsMargins(18, 12, 18, 12)
        if ui is not None:
            # Stato prima delle azioni: pillole semantiche.
            striscia_layout.addWidget(ui.status_pill(
                stato_hub["aggiornamenti"], "info"))
            striscia_layout.addWidget(ui.status_pill(
                f"Spazio libero "
                f"{format_bytes(stato_hub['spazio_libero'])}", "ok"))
            striscia_layout.addStretch(1)
        else:
            striscia_testo = QLabel(
                stato_hub["aggiornamenti"]
                + f"   ·   Spazio libero "
                  f"{format_bytes(stato_hub['spazio_libero'])}")
            striscia_testo.setObjectName("hintTesto")
            striscia_testo.setWordWrap(True)
            striscia_layout.addWidget(striscia_testo)
        body_layout.addWidget(striscia)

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
    if control:
        colori = [(TEAL, "#CCFBF1"), (BLUE, "#DBEAFE"),
                  (VIOLET, "#EDE9FE"), (TEAL, "#CCFBF1"),
                  (PURPLE, "#FAE8FF"), (BLUE_DARK, "#DBEAFE"),
                  (TEXT_MUTED, "#E2E8F0")]
        schede = [
            card(sez["glifo"], sez["titolo"], sez["stato"],
                 lambda _=False, s=sez: act_section(s),
                 colori[i % len(colori)][0], colori[i % len(colori)][1])
            for i, sez in enumerate(
                control_sections(hub_status(), tools))
        ]
        schede.append(
            card("?", "Aiuto e primi passi",
                 "Dove sono Start, file e app, più le guide in italiano.",
                 act_help, BLUE_DARK, "#DBEAFE"))
        for riga in range((len(schede) + 1) // 2):
            griglia.setRowStretch(riga, 1)
        for indice, scheda in enumerate(schede):
            griglia.addWidget(scheda, indice // 2, indice % 2)
        body_layout.addLayout(griglia, 1)
        schede = None  # griglia hub già aggiunta: salta quella welcome
    schede = schede if control else [
        # Assistant leggero (I3): prima scheda, saltabile, in live
        # serve a verificare l'hardware prima di installare.
        card("✓", "Configura il tuo PC",
             "Controllo rapido di scheda video, Wi-Fi, stampanti e "
             "periferiche, con suggerimenti prudenti. Solo lettura: "
             "non installa nulla da solo, salta pure.",
             act_assistant, TEAL, "#CCFBF1"),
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
    if not live and not control:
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
                 "Solo per schede NVIDIA: il driver giusto per la tua "
                 "scheda, spiegato senza rischi.",
                 act_nvidia, PURPLE, "#FAE8FF"),
            # Gaming (I5) solo su installato: in live le installazioni
            # sparirebbero al riavvio (come driver/backup). La finestra
            # resta comunque nel menu Start anche in live.
            card("▶", "Giochi: Steam e altro",
                 "Scheda grafica, Steam, Heroic e Lutris: si installano "
                 "solo se lo chiedi tu, niente è preinstallato.",
                 act_gaming, VIOLET, "#EDE9FE"),
        ]
    if live:
        # Emergenza solo in live: è lì che serve (sistema installato
        # che non si avvia), e in live deve trovarsi senza cercare
        # nel menu. Su installato resta nel Centro di controllo
        # (sezione Recovery) e nel menu Start.
        schede.append(
            card("✚", "Il PC installato non si avvia?",
                 "TushiOS Emergenza: torna a una copia di sicurezza, "
                 "ripara l'avvio o reimposta il desktop del sistema "
                 "installato, senza terminale.",
                 act_emergency, TEAL, "#CCFBF1"))
    if not control:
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
    elif control:
        nota = QLabel(
            "Il Benvenuto resta qui dentro: «Configura il tuo PC» "
            "nella sezione Sistema. Riapri questa finestra dal menu "
            "quando vuoi controllare il PC.")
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
        if assistant:
            # Richiamabile da menu/terminale: apre subito
            # «Configura il tuo PC» sopra il Benvenuto.
            QTimer.singleShot(0, act_assistant)
        if segna_mostrata:
            try:
                set_done(True)
            except OSError:
                pass

    # Niente ritardo qui: in autostart main() ha già aspettato PRIMA
    # di creare QApplication, così durante l'attesa non esiste
    # nessuna finestra/client Wayland che contenda con plasmashell.
    mostra()
    return app.exec()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tushios-welcome",
        description="Benvenuto / Centro di controllo di TushiOS "
                    "(prime azioni e gestione del PC senza terminale).")
    parser.add_argument("--version", action="version",
                        version=f"tushios-welcome {VERSION}")
    parser.add_argument("--check", action="store_true",
                        help="diagnostica testuale (niente GUI) ed esci")
    parser.add_argument("--autostart", action="store_true",
                        help="avvio automatico: in live si mostra sempre, "
                             "sul sistema installato una sola volta")
    parser.add_argument("--assistant", action="store_true",
                        help="apri subito «Configura il tuo PC» "
                             "(Assistant leggero, saltabile)")
    parser.add_argument("--control", action="store_true",
                        help="apri il Centro di controllo (hub di stato "
                             "e sezioni); sul sistema installato è già "
                             "il comportamento riaprendo dal menu")
    parser.add_argument("--welcome", action="store_true",
                        help="apri il Benvenuto anche sul sistema "
                             "installato (invece del Centro di controllo)")
    parser.add_argument("--maintenance", action="store_true",
                        help="manutenzione in sola lettura in JSON "
                             "(orfani/cache/mirror/servizi/spazio) ed esci")
    parser.add_argument("--status-json", action="store_true",
                        help="stato hub e sezioni in JSON ed esci")
    args = parser.parse_args(argv)

    if args.check:
        return run_check()
    if args.maintenance:
        print(json.dumps(maintenance_status(), ensure_ascii=False,
                         indent=1))
        return 0
    if args.status_json:
        stato = hub_status()
        print(json.dumps(
            {"aggiornamenti": stato["aggiornamenti"],
             "report": stato["report"],
             "spazio_libero": stato["spazio_libero"],
             "sezioni": control_sections(stato, tool_status())},
            ensure_ascii=False, indent=1))
        return 0
    live = is_live()
    if args.autostart and not live and DONE_FILE.exists():
        return 0
    if args.autostart:
        # Anti-loop: una sola welcome autostart per sessione, anche
        # se crasha e l'autostart viene rieseguito (vedi
        # claim_autostart_session). Da menu resta sempre apribile.
        if not claim_autostart_session():
            return 0
        # Desktop stabile prima della finestra: si dorme qui, prima
        # di importare Qt/creare QApplication in run_gui().
        ritardo = autostart_delay_ms(True, live)
        if ritardo:
            time.sleep(ritardo / 1000)
    # Evoluzione G4: riaperto a mano sul sistema installato il
    # Benvenuto è il Centro di controllo; primo avvio (autostart),
    # live e --welcome restano il Benvenuto di sempre.
    control = args.control or (
        not args.autostart and not args.assistant
        and not args.welcome and not live)
    try:
        return run_gui(autostart=args.autostart,
                       assistant=args.assistant, control=control)
    except Exception as exc:
        # Mai un traceback/crash a login: in autostart si esce in
        # silenzio (errore nel journal), a mano si segnala.
        print(f"tushios-welcome: avvio GUI fallito: {exc!r}",
              file=sys.stderr)
        return 0 if args.autostart else 2


if __name__ == "__main__":
    raise SystemExit(main())
