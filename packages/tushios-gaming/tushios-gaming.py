#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""TushiOS Gaming: giochi su TushiOS, solo se li vuoi tu (opt-in).

Una finestra semplice in italiano (+ CLI per assistenza/test):
- scheda grafica rilevata (produttore, modello, Vulkan vero o software);
- Steam / Heroic / Lutris installabili con un clic, MAI preinstallati:
  prima si verifica che esistano davvero nei repo configurati
  (pacman -Si / flatpak remote-info), si mostra la dimensione stimata
  e si chiede conferma; gli errori arrivano in italiano umano;
- modalità Gaming tramite GameMode se presente (si attiva per-gioco
  con gamemoderun): nessun processo viene mai chiuso a sorpresa;
- stato del supporto giochi GE-Proton (S1): qui si LEGGE soltanto,
  scaricarlo/gestirlo resta compito di «Programmi Windows»
  (tushios-windows-apps), niente duplicazioni.

Installazioni di sistema: GUI/CLI girano come utente normale; solo
l'helper /usr/lib/tushios-gaming/tushios-gaming-helper diventa root
via pkexec (policy org.tushios.gaming) e sa fare una cosa sola:
`pacman -Syu --needed` di pacchetti in allowlist (mai aggiornamenti
parziali: -Syu completo, come tushios-update; lo snapshot pre-
transazione lo fa snap-pac, già in ISO). Heroic non è nei repo Arch
(verificato sui db sync 2026-12-20): arriva da Flathub, remoto di
sistema già configurato al primo avvio, come in Discover.

Qt è importato solo per la GUI: stato/--check/--dry-run funzionano
senza PyQt6 e senza display, e tutta la logica è testabile con mock.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "0.1.0"
APP_NAME = "TushiOS Gaming"
HELPER = "/usr/lib/tushios-gaming/tushios-gaming-helper"
FLATHUB = "flathub"
HEROIC_ID = "com.heroicgameslauncher.hgl"

# Catalogo CHIUSO (allowlist): nessun nome pacchetto arriva dall'utente.
# Disponibilità verificata il 2026-12-20 sui db sync locali
# (.build-env/archroot/var/lib/pacman/sync) e docs/WINDOWS-APPS.md:
#   steam   multilib 1.0.0.87-3  (multilib attivo in iso/pacman.conf)
#   lutris  extra    0.5.23-2
#   gamemode extra 1.8.2-3 + lib32-gamemode multilib 1.8.2-1
#   heroic  assente da core/extra/multilib -> Flatpak/Flathub
# Le versioni/dimensioni qui NON sono fissate: a runtime si rileggono
# dai repo veri (pacman -Si / flatpak remote-info) prima di proporre
# l'installazione. Se il repo non lo offre, non si installa niente.
CATALOG = {
    "steam": {
        "name": "Steam",
        "desc": "La libreria di giochi più grande: molti giochi Windows "
                "girano con Proton, integrato in Steam.",
        "kind": "pacman", "packages": ("steam",),
        "source": "repo Arch multilib (ufficiale)",
        "launch": ("steam",),
        "note": "Ti servirà il tuo account Steam. Al primo avvio Steam "
                "scarica i suoi componenti (qualche centinaio di MB).",
    },
    "heroic": {
        "name": "Heroic Games Launcher",
        "desc": "I tuoi giochi Epic Games, GOG e Amazon in un'unica "
                "libreria, senza aprire il browser.",
        "kind": "flatpak", "flatpak_id": HEROIC_ID,
        "source": "Flathub (Flatpak, come in Discover)",
        "launch": ("flatpak", "run", HEROIC_ID),
        "note": "Ti servirà il tuo account Epic/GOG/Amazon. Non è nei "
                "repo Arch: per questo arriva da Flathub.",
    },
    "lutris": {
        "name": "Lutris",
        "desc": "Libreria unica per giochi di ogni provenienza, con "
                "installazioni guidate per molti titoli.",
        "kind": "pacman", "packages": ("lutris",),
        "source": "repo Arch extra (ufficiale)",
        "launch": ("lutris",),
        "note": "È lo strumento più «da smanettoni» dei tre: se vuoi "
                "solo giocare, Steam o Heroic sono più semplici.",
    },
    "gamemode": {
        "name": "Modalità Gaming (GameMode)",
        "desc": "Quando un gioco la chiede, il PC gli dà priorità: "
                "prestazioni al massimo finché giochi, poi tutto "
                "torna normale da solo.",
        "kind": "pacman", "packages": ("gamemode", "lib32-gamemode"),
        "source": "repo Arch extra + multilib (ufficiali)",
        "launch": None,
        "note": "Non chiude mai programmi a sorpresa: ottimizza solo "
                "mentre un gioco è in esecuzione.",
    },
}
APP_IDS = ("steam", "heroic", "lutris", "gamemode")


class FriendlyError(Exception):
    """Errore già tradotto in italiano umano, pronto da mostrare."""


# ------------------------------------------------------------------ util

def human_size(nbytes) -> str:
    if nbytes is None:
        return "dimensione non nota"
    n = float(nbytes)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            txt = f"{n:.1f}".replace(".", ",")
            if txt.endswith(",0"):
                txt = txt[:-2]
            return f"{txt} {unit}"
        n /= 1024
    return f"{nbytes} B"


_SIZE_RE = re.compile(r"([\d.,]+)\s*([KMGT]i?B|B)\b", re.IGNORECASE)


def parse_size(text: str):
    """'19.43 MiB' / '123.4 MB' -> byte (None se illeggibile)."""
    m = _SIZE_RE.search(text or "")
    if not m:
        return None
    value = float(m.group(1).replace(",", "."))
    unit = m.group(2).upper()
    mult = {"B": 1, "KB": 1000, "MB": 1000**2, "GB": 1000**3,
            "TB": 1000**4, "KIB": 1024, "MIB": 1024**2,
            "GIB": 1024**3, "TIB": 1024**4}[unit]
    return int(value * mult)


def _run(argv, timeout=30):
    """Runner di default: argv senza shell, output in inglese (C)
    così il parsing non dipende dalla lingua di sistema."""
    env = dict(os.environ, LC_ALL="C", LANG="C")
    return subprocess.run(argv, capture_output=True, text=True,
                          timeout=timeout, check=False, env=env)


def _safe(run, argv, timeout=30):
    try:
        return run(argv, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


# ------------------------------------------------------------------ GPU

VENDOR_NAMES = {
    "10de": "NVIDIA", "1002": "AMD", "8086": "Intel",
    "1af4": "VirtIO (macchina virtuale)", "1234": "QEMU (virtuale)",
    "15ad": "VMware (virtuale)", "1414": "Microsoft (virtuale)",
}
_GPU_CLASSES = {"0300", "0302", "0380"}  # VGA, 3D, Display
_LSPCI_RE = re.compile(
    r"^(\S+)\s+.*\[(\d{4})\]:\s+(.*?)\s*\[([0-9a-f]{4}):([0-9a-f]{4})\]")


def _clean_model(desc: str) -> str:
    # 'NVIDIA Corporation GA106 [GeForce RTX 3060]' -> 'GeForce RTX 3060'
    m = re.search(r"\[([^\]]+)\]\s*$", desc)
    model = m.group(1) if m else desc
    for prefix in ("NVIDIA Corporation ", "Advanced Micro Devices, "
                   "Inc. [AMD/ATI] ", "Intel Corporation "):
        if model.startswith(prefix):
            model = model[len(prefix):]
    return model.strip() or desc.strip()


def parse_lspci(text: str) -> list:
    """Output di `lspci -nnk` -> schede grafiche (vendor/modello/driver)."""
    gpus, current = [], None
    for line in (text or "").splitlines():
        m = _LSPCI_RE.match(line)
        if m:
            slot, klass, desc, vendor_id, _dev = m.groups()
            current = None
            if klass in _GPU_CLASSES:
                current = {
                    "slot": slot,
                    "vendor_id": vendor_id.lower(),
                    "vendor": VENDOR_NAMES.get(vendor_id.lower(),
                                               "Produttore " + vendor_id),
                    "model": _clean_model(desc),
                    "driver": None,
                }
                gpus.append(current)
        elif current and "Kernel driver in use:" in line:
            current["driver"] = line.split(":", 1)[1].strip()
    return gpus


def parse_sys_drm(root=Path("/sys/class/drm")) -> list:
    """Fallback senza pciutils: /sys/class/drm/card*/device."""
    gpus = []
    try:
        cards = sorted(Path(root).glob("card[0-9]*"))
    except OSError:
        return gpus
    for card in cards:
        if "-" in card.name:      # connettori card0-HDMI-A-1 ecc.
            continue
        dev = card / "device"
        try:
            vendor_id = (dev / "vendor").read_text().strip().lower()
            device_id = (dev / "device").read_text().strip().lower()
        except OSError:
            continue
        vendor_id = vendor_id.removeprefix("0x")
        driver = None
        try:
            driver = os.path.basename(os.readlink(dev / "driver"))
        except OSError:
            pass
        gpus.append({
            "slot": card.name, "vendor_id": vendor_id,
            "vendor": VENDOR_NAMES.get(vendor_id, "Produttore " + vendor_id),
            "model": f"scheda {device_id}", "driver": driver,
        })
    return gpus


def detect_gpus(run=_run, which=shutil.which, sys_root=Path("/sys/class/drm")):
    tool = which("lspci")
    if tool:
        proc = _safe(run, [tool, "-nnk"])
        if proc is not None and proc.returncode == 0:
            gpus = parse_lspci(proc.stdout)
            if gpus:
                return gpus
    return parse_sys_drm(sys_root)


# --------------------------------------------------------------- Vulkan

def vulkan_status(icd_dir=Path("/usr/share/vulkan/icd.d"),
                  run=_run, which=shutil.which) -> dict:
    """Vulkan vero (GPU) o solo software (lavapipe, tipico in VM)?

    vulkan-tools non è in ISO: la fonte primaria sono i file ICD
    installati (vulkan-intel/radeon/swrast in ISO, NVIDIA se il driver
    è stato installato). vulkaninfo, se presente, arricchisce.
    """
    hardware, software = [], []
    try:
        icds = sorted(Path(icd_dir).glob("*.json"))
    except OSError:
        icds = []
    for icd in icds:
        name = icd.name.lower()
        library = ""
        try:
            data = json.loads(icd.read_text())
            library = str(data.get("ICD", {}).get("library_path", "")).lower()
        except (OSError, ValueError):
            pass
        blob = name + " " + library
        if any(k in blob for k in ("lvp", "lavapipe", "swrast", "swiftshader")):
            software.append(icd.name)
        else:
            hardware.append(icd.name)
    devices = []
    tool = which("vulkaninfo")
    if tool:
        proc = _safe(run, [tool, "--summary"], timeout=20)
        if proc is not None and proc.returncode == 0:
            for line in proc.stdout.splitlines():
                line = line.strip()
                if line.startswith("deviceName"):
                    devices.append(line.split("=", 1)[1].strip())
    if hardware:
        level, text = "hardware", "Vulkan è pronto sulla scheda grafica."
    elif software:
        level, text = ("software",
                       "Vulkan c'è solo in modalità software (CPU): "
                       "tipico di una macchina virtuale. I giochi "
                       "pesanti andranno lenti o non partiranno.")
    else:
        level, text = ("assente",
                       "Vulkan non risulta disponibile: molti giochi "
                       "moderni non partiranno finché non c'è un "
                       "driver grafico completo.")
    return {"level": level, "text": text, "hardware_icd": hardware,
            "software_icd": software, "devices": devices}


def gpu_report(run=_run, which=shutil.which,
               sys_root=Path("/sys/class/drm"),
               icd_dir=Path("/usr/share/vulkan/icd.d")) -> dict:
    gpus = detect_gpus(run, which, sys_root)
    vulkan = vulkan_status(icd_dir, run, which)
    notes = []
    if not gpus:
        notes.append("Nessuna scheda grafica rilevata: su questo PC "
                     "i giochi potrebbero non partire.")
    if any(g["vendor_id"] == "10de" for g in gpus) and \
            vulkan["level"] != "hardware":
        notes.append("Scheda NVIDIA senza Vulkan completo: per giocare "
                     "serve il driver NVIDIA opzionale (scheda "
                     "«Driver NVIDIA» in Benvenuto in TushiOS).")
    if len(gpus) > 1:
        notes.append("Due schede grafiche (tipico dei portatili): i "
                     "giochi pesanti dovrebbero usare quella dedicata; "
                     "se un gioco va lento, controlla nelle sue "
                     "impostazioni quale scheda sta usando.")
    return {"gpus": gpus, "vulkan": vulkan, "notes": notes}


# ------------------------------------------------- disponibilità / stato

def parse_pacman_si(text: str) -> dict:
    fields = {}
    for line in (text or "").splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    deps = fields.get("Depends On", "")
    return {
        "repository": fields.get("Repository"),
        "version": fields.get("Version"),
        "download_bytes": parse_size(fields.get("Download Size", "")),
        "installed_bytes": parse_size(fields.get("Installed Size", "")),
        "depends": [] if deps in ("", "None") else deps.split(),
    }


def _dep_name(dep: str) -> str:
    return re.split(r"[<>=]", dep)[0].strip()


def pacman_closure_estimate(packages, run=_run, which=shutil.which,
                            max_packages=250):
    """Stima download/installato del pacchetto + dipendenze mancanti.

    Solo lettura (pacman -Si / -Qq): nessuna modifica, nessun -Sy.
    Le dipendenze virtuali (es. vulkan-driver) non si risolvono con
    -Si e vengono saltate: è una stima, dichiarata come tale.
    Ritorna None se un pacchetto richiesto non è nei repo.
    """
    pacman = which("pacman")
    if not pacman:
        return None
    installed = set()
    proc = _safe(run, [pacman, "-Qq"])
    if proc is not None and proc.returncode == 0:
        installed = set(proc.stdout.split())
    seen, queue = set(), list(packages)
    download = installed_bytes = 0
    version = repository = None
    while queue and len(seen) < max_packages:
        pkg = queue.pop(0)
        if pkg in seen:
            continue
        seen.add(pkg)
        proc = _safe(run, [pacman, "-Si", "--", pkg])
        if proc is None or proc.returncode != 0:
            if pkg in packages:
                return None        # richiesto ma non nei repo: stop
            continue               # dipendenza virtuale: si salta
        info = parse_pacman_si(proc.stdout)
        if pkg == packages[0]:
            version, repository = info["version"], info["repository"]
        if pkg not in installed:
            download += info["download_bytes"] or 0
            installed_bytes += info["installed_bytes"] or 0
            queue.extend(_dep_name(d) for d in info["depends"])
    return {"version": version, "repository": repository,
            "download_bytes": download or None,
            "installed_bytes": installed_bytes or None,
            "packages_considered": len(seen)}


def flatpak_remote_info(flatpak_id, run=_run, which=shutil.which):
    """Verifica REALE su Flathub prima di proporre l'installazione."""
    flatpak = which("flatpak")
    if not flatpak:
        return None
    proc = _safe(run, [flatpak, "remotes", "--system",
                       "--columns=name"])
    if proc is None or proc.returncode != 0 or \
            FLATHUB not in proc.stdout.split():
        return {"available": False, "reason": "flathub-mancante"}
    proc = _safe(run, [flatpak, "remote-info", "--system", FLATHUB,
                       flatpak_id], timeout=60)
    if proc is None or proc.returncode != 0:
        return {"available": False, "reason": "non-trovata"}
    fields = {}
    for line in proc.stdout.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return {"available": True, "version": fields.get("Version"),
            "download_bytes": parse_size(fields.get("Download", "")),
            "installed_bytes": parse_size(fields.get("Installed", ""))}


def _pacman_installed(packages, run, which) -> bool:
    pacman = which("pacman")
    if not pacman:
        return False
    proc = _safe(run, [pacman, "-Q", "--", *packages])
    return proc is not None and proc.returncode == 0


def _flatpak_installed(flatpak_id, run, which) -> bool:
    flatpak = which("flatpak")
    if not flatpak:
        return False
    for scope in ("--system", "--user"):
        proc = _safe(run, [flatpak, "list", scope, "--app",
                           "--columns=application"])
        if proc is not None and proc.returncode == 0 and \
                flatpak_id in proc.stdout.split():
            return True
    return False


def app_status(app_id: str, run=_run, which=shutil.which) -> dict:
    app = CATALOG[app_id]
    status = {"id": app_id, "name": app["name"], "desc": app["desc"],
              "source": app["source"], "note": app["note"],
              "installed": False, "available": None, "version": None,
              "download_bytes": None, "installed_bytes": None,
              "problem": None}
    if app["kind"] == "pacman":
        status["installed"] = _pacman_installed(app["packages"], run, which)
        if not status["installed"]:
            est = pacman_closure_estimate(app["packages"], run, which)
            if est is None:
                status["available"] = False
                status["problem"] = (
                    f"{app['name']} non risulta nei repository "
                    "configurati su questo PC"
                    + (" (serve il repo multilib attivo)"
                       if app_id in ("steam", "gamemode") else "")
                    + ". Non installo niente alla cieca: controlla la "
                    "connessione e riprova dopo un aggiornamento di "
                    "sistema.")
            else:
                status.update(available=True, version=est["version"],
                              download_bytes=est["download_bytes"],
                              installed_bytes=est["installed_bytes"])
    else:
        status["installed"] = _flatpak_installed(app["flatpak_id"],
                                                 run, which) or \
            bool(which("heroic"))
        if not status["installed"]:
            info = flatpak_remote_info(app["flatpak_id"], run, which)
            if info is None:
                status["available"] = False
                status["problem"] = ("Flatpak non è disponibile su "
                                     "questo PC: Heroic non si può "
                                     "installare da qui.")
            elif not info["available"]:
                status["available"] = False
                if info["reason"] == "flathub-mancante":
                    status["problem"] = (
                        "Flathub non è ancora pronto (o Heroic non si "
                        "trova): controlla la connessione, aspetta "
                        "qualche minuto dal primo avvio e riprova. In "
                        "alternativa cerca Heroic in Discover.")
                else:
                    status["problem"] = (
                        "Heroic non si trova su Flathub in questo "
                        "momento: controlla la connessione e riprova, "
                        "oppure cercalo in Discover.")
            else:
                status.update(available=True, version=info["version"],
                              download_bytes=info["download_bytes"],
                              installed_bytes=info["installed_bytes"])
    return status


# ------------------------------------------------------------ GameMode

def gamemode_status(run=_run, which=shutil.which) -> dict:
    runner = which("gamemoderun")
    daemon = which("gamemoded")
    active = None
    if daemon:
        proc = _safe(run, [daemon, "-s"], timeout=10)
        if proc is not None:
            out = (proc.stdout + proc.stderr).lower()
            if "is active" in out:
                active = True
            elif "is inactive" in out or "not active" in out:
                active = False
    if runner:
        text = ("Modalità Gaming pronta: si attiva da sola quando un "
                "gioco la chiede" +
                (" (ora è attiva: un gioco è in esecuzione)."
                 if active else "."))
    else:
        text = ("Modalità Gaming non installata: puoi aggiungerla "
                "qui sotto, è piccola e facoltativa.")
    return {"available": bool(runner), "active": active, "text": text}


def wrap_launch(argv, use_gamemode=True, which=shutil.which):
    """Prepende gamemoderun se c'è; mai kill, mai trucchi."""
    argv = list(argv)
    if use_gamemode:
        runner = which("gamemoderun")
        if runner:
            return [runner, *argv], None
        return argv, ("Modalità Gaming non installata: avvio normale, "
                      "il gioco funziona lo stesso.")
    return argv, None


# ------------------------------------------------------------ GE-Proton

def ge_proton_status(home=None, run=_run, which=shutil.which) -> dict:
    """Stato S1 in SOLA LETTURA. Fonte canonica: tushios-windows
    giochi stato; fallback: file noti di tushios-windows-apps.
    Scaricare/rimuovere GE-Proton resta compito suo."""
    tool = which("tushios-windows")
    if tool:
        proc = _safe(run, [tool, "giochi", "stato"], timeout=20)
        if proc is not None and proc.returncode == 0 and proc.stdout:
            out = proc.stdout
            m = re.search(r"(GE-Proton[\w.-]+)", out)
            return {
                "version": m.group(1) if m else None,
                "installed": " pronto" in out,
                "steam_linked": "Collegato a Steam: sì" in out,
                "blocked_found": "ritirata" in out,
                "manager": True,
                "text": out.strip().splitlines()[0],
            }
    home = Path(home) if home else Path.home()
    data = home / ".local" / "share"
    proton_dir = data / "tushios-windows" / "proton"
    installed_dirs = sorted(p.name for p in proton_dir.glob("GE-Proton*")
                            if (p / "proton").is_file()) \
        if proton_dir.is_dir() else []
    blocked = [p.name for p in proton_dir.glob("GE-Proton11-18")] \
        if proton_dir.is_dir() else []
    version = installed_dirs[-1] if installed_dirs else None
    return {
        "version": version, "installed": bool(installed_dirs),
        "steam_linked": any(
            (d / "compatibilitytools.d" / (version or "")).exists()
            for d in (data / "Steam", home / ".steam" / "root",
                      home / ".steam" / "steam")) if version else False,
        "blocked_found": bool(blocked), "manager": bool(tool),
        "text": (f"Supporto giochi avanzato: {version} pronto"
                 if version else
                 "Supporto giochi avanzato: da scaricare da "
                 "«Programmi Windows» (circa 600 MB, una sola volta)"),
    }


# --------------------------------------------------------- installazione

def install_command(app_id: str, which=shutil.which) -> list:
    """Comando esatto, argv senza shell, solo catalogo chiuso."""
    app = CATALOG[app_id]
    if app["kind"] == "flatpak":
        flatpak = which("flatpak") or "flatpak"
        return [flatpak, "install", "--system", "-y", FLATHUB,
                app["flatpak_id"]]
    pkexec = which("pkexec") or "pkexec"
    return [pkexec, HELPER, "install", app_id]


def confirmation_text(status: dict, free_bytes=None) -> str:
    app = CATALOG[status["id"]]
    lines = [f"Installare {status['name']}?",
             f"Fonte: {status['source']}."]
    if status.get("version"):
        lines.append(f"Versione: {status['version']}.")
    if status.get("download_bytes"):
        lines.append("Download stimato: circa "
                     f"{human_size(status['download_bytes'])}"
                     + (" (dipendenze incluse, aggiornamenti di "
                        "sistema esclusi)."
                        if app["kind"] == "pacman" else
                        " (più componenti condivisi Flatpak, se "
                        "mancano)."))
    if status.get("installed_bytes"):
        lines.append("Spazio occupato stimato: circa "
                     f"{human_size(status['installed_bytes'])}.")
    if free_bytes is not None:
        lines.append(f"Spazio libero sul disco: {human_size(free_bytes)}.")
    if app["kind"] == "pacman":
        lines.append("Per sicurezza l'installazione aggiorna anche "
                     "tutto il sistema (mai aggiornamenti parziali) e "
                     "chiede la password di amministratore. Prima "
                     "viene creata una copia di sicurezza automatica "
                     "(snap-pac), come per gli aggiornamenti.")
    lines.append(app["note"])
    lines.append("Niente viene installato senza il tuo sì: puoi "
                 "annullare adesso senza conseguenze.")
    return "\n".join(lines)


def check_disk(status: dict, free_bytes) -> None:
    need = status.get("installed_bytes")
    if need and free_bytes is not None and free_bytes < need + 512 * 1024**2:
        raise FriendlyError(
            f"Spazio sul disco insufficiente per {status['name']}: "
            f"servono circa {human_size(need)} più un margine, liberi "
            f"ce ne sono {human_size(free_bytes)}. Libera spazio "
            "(file grandi, vecchi giochi) e riprova.")


def translate_install_error(app_id: str, returncode: int,
                            output: str = "") -> str:
    name = CATALOG[app_id]["name"]
    low = (output or "").lower()
    if returncode in (126, 127):
        return ("Installazione annullata: la password di amministratore "
                "non è stata inserita (o non è corretta). Nessuna "
                "modifica è stata fatta; riprova quando vuoi.")
    if "unable to lock database" in low or "could not lock" in low:
        return ("Un altro aggiornamento o installazione è già in "
                "corso: aspetta che finisca, poi riprova. "
                f"{name} non è stato installato.")
    if "target not found" in low or "not found in" in low:
        return (f"{name} non si trova nei repository configurati "
                "(per Steam serve il repo multilib attivo). Aggiorna "
                "il sistema e riprova; se persiste, segnalalo come "
                "problema di TushiOS.")
    if any(k in low for k in ("failed retrieving", "could not resolve",
                              "network is unreachable", "timed out",
                              "connection", "no address")):
        return ("La connessione è caduta durante il download: "
                f"{name} non è stato installato (o non del tutto). "
                "Controlla Wi-Fi/cavo e riprova: il download riprende "
                "da dove si era fermato, se possibile.")
    if "no space left" in low or "not enough" in low and "space" in low:
        return ("Spazio sul disco esaurito durante l'installazione: "
                "libera spazio e riprova.")
    if "remote" in low and ("not found" in low or "doesn't exist" in low):
        return ("Flathub non è ancora configurato su questo PC: "
                "aspetta qualche minuto dal primo avvio (serve la "
                "connessione) e riprova, oppure cerca l'app in Discover.")
    return (f"L'installazione di {name} non è andata a buon fine. "
            "Riprova una volta: se succede ancora, aggiorna il sistema "
            "da «Aggiornamenti» e riprova. Il dettaglio tecnico è nel "
            "registro qui sotto / nell'output del comando.")


def install_app(app_id: str, confirm=None, dry_run=False, run=_run,
                which=shutil.which, free_bytes=None,
                stream=None) -> dict:
    """Flusso opt-in completo. confirm(text)->bool obbligatorio se
    non dry_run e non già confermato dal chiamante (GUI)."""
    if app_id not in CATALOG:
        raise FriendlyError(f"«{app_id}» non è nel catalogo Gaming: "
                            "scelte possibili: " + ", ".join(APP_IDS) + ".")
    status = app_status(app_id, run, which)
    if status["installed"]:
        return {"id": app_id, "result": "already-installed",
                "message": f"{status['name']} è già installato."}
    if not status["available"]:
        raise FriendlyError(status["problem"] or
                            f"{status['name']} non è disponibile.")
    if free_bytes is None:
        try:
            free_bytes = shutil.disk_usage("/").free
        except OSError:
            free_bytes = None
    check_disk(status, free_bytes)
    command = install_command(app_id, which)
    if dry_run:
        return {"id": app_id, "result": "dry-run", "command": command,
                "confirmation": confirmation_text(status, free_bytes),
                "message": "Prova a vuoto: nessun comando eseguito."}
    if confirm is not None and not confirm(
            confirmation_text(status, free_bytes)):
        return {"id": app_id, "result": "cancelled",
                "message": "Installazione annullata: nessuna modifica."}
    if stream is not None:
        rc, output = stream(command)
    else:
        proc = _safe(run, command, timeout=3600)
        if proc is None:
            raise FriendlyError(translate_install_error(app_id, 1, ""))
        rc, output = proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    if rc != 0:
        raise FriendlyError(translate_install_error(app_id, rc, output))
    return {"id": app_id, "result": "installed", "command": command,
            "message": f"Fatto: {status['name']} è installato. "
                       "Lo trovi nel menu Start."}


def launch_command(app_id: str, use_gamemode=True, which=shutil.which):
    app = CATALOG.get(app_id)
    if app is None or not app["launch"]:
        raise FriendlyError("Questo elemento non si avvia da solo: "
                            "è un supporto per gli altri giochi.")
    argv = list(app["launch"])
    if argv[0] == "flatpak":
        argv[0] = which("flatpak") or "flatpak"
    elif which(argv[0]):
        argv[0] = which(argv[0])
    return wrap_launch(argv, use_gamemode, which)


def full_status(run=_run, which=shutil.which, home=None) -> dict:
    return {
        "gpu": gpu_report(run, which),
        "apps": [app_status(a, run, which) for a in APP_IDS],
        "gamemode": gamemode_status(run, which),
        "ge_proton": ge_proton_status(home, run, which),
    }


def status_text(report: dict) -> str:
    lines = [APP_NAME, ""]
    gpus = report["gpu"]["gpus"]
    if gpus:
        for g in gpus:
            lines.append(f"Scheda grafica: {g['vendor']} {g['model']}"
                         + (f" (driver {g['driver']})" if g["driver"]
                            else ""))
    else:
        lines.append("Scheda grafica: non rilevata")
    lines.append(report["gpu"]["vulkan"]["text"])
    lines.extend(report["gpu"]["notes"])
    lines.append("")
    for app in report["apps"]:
        if app["installed"]:
            state = "installato"
        elif app["available"]:
            state = ("non installato, disponibile da " + app["source"]
                     + (f", download stimato circa "
                        f"{human_size(app['download_bytes'])}"
                        if app["download_bytes"] else ""))
        else:
            state = "non disponibile: " + (app["problem"] or "")
        lines.append(f"- {app['name']}: {state}")
    lines.append("")
    lines.append(report["gamemode"]["text"])
    lines.append(report["ge_proton"]["text"] + ".")
    lines.append("Nota onesta: i giochi con anti-cheat che rifiuta "
                 "Linux (molti competitivi online) non funzioneranno "
                 "su TushiOS, come su ogni Linux: per quelli serve "
                 "Windows in dual boot.")
    return "\n".join(lines)


# ------------------------------------------------------------------ GUI

def run_gui() -> int:
    try:
        from PyQt6 import QtCore, QtWidgets
    except ImportError:
        print("La finestra Gaming richiede PyQt6, che non è "
              "installato. Puoi usare i comandi: tushios-gaming stato",
              file=sys.stderr)
        return 1

    class Window(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(APP_NAME)
            self.resize(760, 720)
            self.proc = None
            layout = QtWidgets.QVBoxLayout(self)
            title = QtWidgets.QLabel(
                "<h2>TushiOS Gaming</h2>"
                "<p>Giochi su TushiOS, <b>solo se li vuoi tu</b>: "
                "niente è preinstallato. Ogni installazione mostra "
                "prima dimensione e fonte, e chiede conferma.</p>")
            title.setWordWrap(True)
            layout.addWidget(title)
            self.gpu_label = QtWidgets.QLabel("Rilevo la scheda grafica…")
            self.gpu_label.setWordWrap(True)
            layout.addWidget(self.gpu_label)
            self.gamemode_check = QtWidgets.QCheckBox(
                "Usa la modalità Gaming quando possibile "
                "(non chiude mai programmi a sorpresa)")
            self.gamemode_check.setChecked(True)
            layout.addWidget(self.gamemode_check)
            self.cards = {}
            for app_id in APP_IDS:
                box = QtWidgets.QGroupBox(CATALOG[app_id]["name"])
                inner = QtWidgets.QVBoxLayout(box)
                desc = QtWidgets.QLabel(CATALOG[app_id]["desc"])
                desc.setWordWrap(True)
                state = QtWidgets.QLabel("Controllo…")
                state.setWordWrap(True)
                row = QtWidgets.QHBoxLayout()
                install = QtWidgets.QPushButton("Installa…")
                launch = QtWidgets.QPushButton("Avvia")
                install.clicked.connect(
                    lambda _=False, a=app_id: self.install(a))
                launch.clicked.connect(
                    lambda _=False, a=app_id: self.launch(a))
                row.addWidget(install)
                row.addWidget(launch)
                row.addStretch(1)
                inner.addWidget(desc)
                inner.addWidget(state)
                inner.addLayout(row)
                layout.addWidget(box)
                self.cards[app_id] = (state, install, launch)
            self.proton_label = QtWidgets.QLabel("")
            self.proton_label.setWordWrap(True)
            layout.addWidget(self.proton_label)
            proton_btn = QtWidgets.QPushButton(
                "Apri «Programmi Windows» (supporto giochi GE-Proton)")
            proton_btn.clicked.connect(self.open_windows_apps)
            layout.addWidget(proton_btn)
            self.log = QtWidgets.QPlainTextEdit()
            self.log.setReadOnly(True)
            self.log.setMaximumBlockCount(500)
            layout.addWidget(self.log)
            refresh = QtWidgets.QPushButton("Aggiorna stato")
            refresh.clicked.connect(self.refresh)
            layout.addWidget(refresh)
            self.refresh()

        def refresh(self):
            report = full_status()
            gpu_lines = []
            for g in report["gpu"]["gpus"]:
                gpu_lines.append(f"Scheda grafica: {g['vendor']} "
                                 f"{g['model']}" +
                                 (f" (driver {g['driver']})"
                                  if g["driver"] else ""))
            if not gpu_lines:
                gpu_lines.append("Scheda grafica: non rilevata")
            gpu_lines.append(report["gpu"]["vulkan"]["text"])
            gpu_lines.extend(report["gpu"]["notes"])
            gpu_lines.append(report["gamemode"]["text"])
            self.gpu_label.setText("\n".join(gpu_lines))
            self.gamemode_check.setEnabled(
                report["gamemode"]["available"])
            for app in report["apps"]:
                state, install, launch = self.cards[app["id"]]
                if app["installed"]:
                    state.setText("Installato ✓")
                elif app["available"]:
                    state.setText(
                        "Non installato · disponibile da "
                        f"{app['source']}" +
                        (f" · download stimato circa "
                         f"{human_size(app['download_bytes'])}"
                         if app["download_bytes"] else ""))
                else:
                    state.setText(app["problem"] or "Non disponibile.")
                install.setEnabled(bool(app["available"])
                                   and not app["installed"]
                                   and self.proc is None)
                launch.setEnabled(bool(app["installed"])
                                  and CATALOG[app["id"]]["launch"]
                                  is not None)
            self.proton_label.setText(
                report["ge_proton"]["text"] +
                ". Si scarica e si gestisce da «Programmi Windows»: "
                "qui ne leggi solo lo stato.")

        def install(self, app_id):
            try:
                status = app_status(app_id)
            except FriendlyError as exc:
                QtWidgets.QMessageBox.warning(self, APP_NAME, str(exc))
                return
            if not status["available"] or status["installed"]:
                self.refresh()
                return
            try:
                free = shutil.disk_usage("/").free
            except OSError:
                free = None
            answer = QtWidgets.QMessageBox.question(
                self, APP_NAME, confirmation_text(status, free))
            if answer != QtWidgets.QMessageBox.StandardButton.Yes:
                return
            try:
                check_disk(status, free)
            except FriendlyError as exc:
                QtWidgets.QMessageBox.warning(self, APP_NAME, str(exc))
                return
            command = install_command(app_id)
            self.log.appendPlainText(
                f"Installo {status['name']}… (può volerci qualche "
                "minuto; non chiudere questa finestra)")
            self.proc = QtCore.QProcess(self)
            self.proc.setProcessChannelMode(
                QtCore.QProcess.ProcessChannelMode.MergedChannels)
            self.proc.readyReadStandardOutput.connect(
                lambda: self.log.appendPlainText(
                    bytes(self.proc.readAllStandardOutput())
                    .decode(errors="replace").rstrip()))
            self.proc.finished.connect(
                lambda rc, _s, a=app_id: self.install_done(a, rc))
            self.proc.start(command[0], command[1:])
            self.refresh_buttons_only()

        def refresh_buttons_only(self):
            for _state, install, _launch in self.cards.values():
                install.setEnabled(False)

        def install_done(self, app_id, rc):
            output = self.log.toPlainText()
            self.proc = None
            if rc == 0:
                QtWidgets.QMessageBox.information(
                    self, APP_NAME,
                    f"Fatto: {CATALOG[app_id]['name']} è installato. "
                    "Lo trovi nel menu Start.")
            else:
                QtWidgets.QMessageBox.warning(
                    self, APP_NAME,
                    translate_install_error(app_id, rc, output))
            self.refresh()

        def launch(self, app_id):
            try:
                argv, warning = launch_command(
                    app_id, self.gamemode_check.isChecked())
            except FriendlyError as exc:
                QtWidgets.QMessageBox.warning(self, APP_NAME, str(exc))
                return
            if warning:
                self.log.appendPlainText(warning)
            QtCore.QProcess.startDetached(argv[0], argv[1:])

        def open_windows_apps(self):
            tool = shutil.which("tushios-windows")
            if tool:
                QtCore.QProcess.startDetached(tool, [])
            else:
                QtWidgets.QMessageBox.information(
                    self, APP_NAME,
                    "«Programmi Windows» non è installato su questo "
                    "PC: il supporto giochi GE-Proton si gestisce da lì.")

    app = QtWidgets.QApplication(sys.argv)
    window = Window()
    window.show()
    return app.exec()


# ------------------------------------------------------------------ CLI

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="tushios-gaming",
        description="TushiOS Gaming: Steam/Heroic/Lutris opt-in, "
                    "scheda grafica, modalità Gaming, stato GE-Proton.")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--check", action="store_true",
                        help="controllo rapido senza finestra")
    sub = parser.add_subparsers(dest="command")
    p_stato = sub.add_parser("stato", help="stato completo in italiano")
    p_stato.add_argument("--json", action="store_true")
    p_inst = sub.add_parser("installa",
                            help="installa steam|heroic|lutris|gamemode")
    p_inst.add_argument("app", choices=APP_IDS)
    p_inst.add_argument("--yes", action="store_true",
                        help="niente conferma (script/test)")
    p_inst.add_argument("--dry-run", action="store_true",
                        help="mostra conferma e comando, non esegue")
    p_avvia = sub.add_parser("avvia", help="avvia un'app installata")
    p_avvia.add_argument("app", choices=("steam", "heroic", "lutris"))
    p_avvia.add_argument("--senza-gamemode", action="store_true")
    p_avvia.add_argument("--dry-run", action="store_true")
    p_run = sub.add_parser(
        "run", help="avvia un comando con la modalità Gaming se c'è: "
                    "tushios-gaming run -- <comando> [argomenti]")
    p_run.add_argument("--dry-run", action="store_true")
    p_run.add_argument("cmd", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)

    if args.version:
        print(f"tushios-gaming {VERSION}")
        return 0
    if args.check:
        print(f"tushios-gaming {VERSION}")
        print("helper:", HELPER if Path(HELPER).exists() else
              "non installato (pacchetto non installato su questo PC)")
        for tool in ("pacman", "flatpak", "pkexec", "lspci",
                     "gamemoderun", "tushios-windows"):
            print(f"{tool}: {shutil.which(tool) or 'assente'}")
        return 0
    try:
        if args.command == "stato":
            report = full_status()
            print(json.dumps(report, ensure_ascii=False, indent=2)
                  if args.json else status_text(report))
            return 0
        if args.command == "installa":
            def confirm(text):
                print(text)
                if args.yes:
                    return True
                if not sys.stdin.isatty():
                    print("Nessun terminale per confermare: usa --yes "
                          "solo se sai cosa stai facendo.",
                          file=sys.stderr)
                    return False
                return input("Vuoi installare? [s/N] ").strip().lower() \
                    in ("s", "si", "sì", "y", "yes")

            def stream(command):
                proc = subprocess.run(command, check=False)
                return proc.returncode, ""

            result = install_app(args.app, confirm=confirm,
                                 dry_run=args.dry_run, stream=stream)
            if args.dry_run:
                print(result["confirmation"])
                print("Comando (non eseguito):",
                      " ".join(result.get("command", [])))
            print(result["message"])
            return 0 if result["result"] != "cancelled" else 1
        if args.command == "avvia":
            argv_cmd, warning = launch_command(
                args.app, use_gamemode=not args.senza_gamemode)
            if warning:
                print(warning, file=sys.stderr)
            if args.dry_run:
                print("Comando (non eseguito):", " ".join(argv_cmd))
                return 0
            os.execvp(argv_cmd[0], argv_cmd)
        if args.command == "run":
            cmd = [c for c in args.cmd if c != "--"] \
                if args.cmd[:1] == ["--"] else list(args.cmd)
            if not cmd:
                parser.error("run richiede un comando dopo --")
            argv_cmd, warning = wrap_launch(cmd)
            if warning:
                print(warning, file=sys.stderr)
            if args.dry_run:
                print("Comando (non eseguito):", " ".join(argv_cmd))
                return 0
            os.execvp(argv_cmd[0], argv_cmd)
    except FriendlyError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        return run_gui()
    print(status_text(full_status()))
    print("\n(Nessuna finestra disponibile: ecco lo stato. "
          "Comandi: tushios-gaming installa steam|heroic|lutris|gamemode)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
