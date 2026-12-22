#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""TushiOS Gaming: giochi su TushiOS, solo se li vuoi tu (opt-in).

Una finestra semplice in italiano (+ CLI per assistenza/test):
- scheda grafica rilevata (produttore, modello, Vulkan giudicato dai
  device enumerati, non dai file ICD) tramite il modulo condiviso
  tushios_hardware, lo stesso del Benvenuto: una sola verità, anche
  per la 920MX e le altre NVIDIA pre-Turing (mai nvidia-open);
- Steam / Heroic / Lutris / MangoHud / gamescope installabili con un
  clic, anche come bundle unico in una sola transazione pacman (+
  Heroic Flatpak a seguire), MAI preinstallati: prima si verifica che
  esistano davvero nei repo configurati (pacman -Si / flatpak
  remote-info), si mostra la dimensione stimata e si chiede conferma;
  gli errori arrivano in italiano umano;
- modalità Gaming con stato persistente on/off
  (~/.config/tushios/gaming.json): da accesa applica subito profilo
  energetico «prestazioni» (power-profiles-daemon, se disponibile,
  con ripristino del profilo precedente allo spegnimento) e
  «Non disturbare» (inibizione notifiche), e fa usare GameMode
  per-gioco (gamemoderun %command% in Steam, `tushios-gaming run`);
  il launcher (Steam/Heroic/Lutris) NON viene mai avvolto in
  gamemoderun, altrimenti resterebbe «da gioco» in tray a tempo
  indeterminato. Nessun processo viene mai chiuso a sorpresa;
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

VERSION = "0.2.0"
APP_NAME = "TushiOS Gaming"

# Modulo hardware condiviso (tushios-hardware): in repo sta nella
# cartella sorella, installato in /usr/lib/tushios-hardware.
for _candidate in (
        os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "..", "tushios-hardware"),
        "/usr/lib/tushios-hardware"):
    if os.path.isfile(os.path.join(_candidate, "tushios_hardware.py")):
        sys.path.insert(0, os.path.normpath(_candidate))
        break

import tushios_hardware as hw  # noqa: E402

# Modulo UI condiviso (tushios-branding, ISO13 I1/I7): header, card,
# pulsanti e dialoghi famiglia TushiOS, chiaro/scuro da palette.json.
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
    "mangohud": {
        "name": "MangoHud (FPS a schermo)",
        "desc": "Piccolo indicatore sopra il gioco con FPS e uso di "
                "scheda grafica/processore, per capire se un gioco "
                "va bene o va alleggerito.",
        "kind": "pacman", "packages": ("mangohud", "lib32-mangohud"),
        "source": "repo Arch extra + multilib (ufficiali)",
        "launch": None,
        "note": "Spento di serie: si accende con la spunta "
                "«Mostra gli FPS» qui sotto. Porta con sé librerie "
                "per i grafici (matplotlib/numpy): la dimensione "
                "reale la vedi nella conferma. In qualche gioco "
                "l'indicatore può dare fastidio: in quel caso "
                "spegnilo per quel gioco.",
    },
    "gamescope": {
        "name": "gamescope (schermo intero dedicato)",
        "desc": "Sessione grafica leggera per un singolo gioco a "
                "schermo intero: utile se un gioco si comporta male "
                "con la risoluzione o il ridimensionamento.",
        "kind": "pacman", "packages": ("gamescope",),
        "source": "repo Arch extra (ufficiale)",
        "launch": None,
        "note": "Facoltativo e mai imposto: in Steam si usa come "
                "opzione di avvio del singolo gioco "
                "(gamescope -f -- %command%).",
    },
    "bundle": {
        "name": "Tutto il necessario (bundle)",
        "desc": "Steam, Lutris, modalità Gaming, MangoHud e "
                "gamescope in una sola installazione, più Heroic "
                "da Flathub subito dopo: una conferma, una password.",
        "kind": "bundle",
        "packages": ("steam", "lutris", "gamemode", "lib32-gamemode",
                     "mangohud", "lib32-mangohud", "gamescope"),
        "source": "repo Arch extra + multilib (ufficiali) e Flathub",
        "launch": None,
        "note": "Ti serviranno i tuoi account Steam ed Epic/GOG/"
                "Amazon. Se Heroic da Flathub non fosse pronto, il "
                "resto si installa comunque e te lo dico: Heroic lo "
                "aggiungi dopo da qui o da Discover.",
    },
}
APP_IDS = ("bundle", "steam", "heroic", "lutris", "gamemode",
           "mangohud", "gamescope")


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


# ------------------------------------------------------- GPU / Vulkan
# Rilevamento condiviso col Benvenuto (tushios_hardware): Vulkan dai
# device enumerati, generazione NVIDIA unica, messaggi 920MX coerenti.
# I nomi restano esposti qui per CLI/test esistenti.
parse_lspci = hw.parse_lspci
parse_sys_drm = hw.parse_sys_drm
detect_gpus = hw.detect_gpus
vulkan_status = hw.vulkan_status
gpu_report = hw.gpu_report
nvidia_generation = hw.nvidia_generation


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
    if app["kind"] in ("pacman", "bundle"):
        status["installed"] = _pacman_installed(app["packages"], run, which)
        if app["kind"] == "bundle":
            status["installed"] = status["installed"] and (
                _flatpak_installed(HEROIC_ID, run, which)
                or bool(which("heroic")))
        if not status["installed"]:
            est = pacman_closure_estimate(app["packages"], run, which)
            if est is None:
                status["available"] = False
                status["problem"] = (
                    f"{app['name']} non risulta nei repository "
                    "configurati su questo PC"
                    + (" (serve il repo multilib attivo)"
                       if app_id in ("steam", "gamemode", "mangohud",
                                     "bundle") else "")
                    + ". Non installo niente alla cieca: controlla la "
                    "connessione e riprova dopo un aggiornamento di "
                    "sistema.")
            else:
                status.update(available=True, version=est["version"],
                              download_bytes=est["download_bytes"],
                              installed_bytes=est["installed_bytes"])
                if app["kind"] == "bundle":
                    # Heroic è Flatpak: seconda tappa dopo la
                    # transazione pacman unica. Se Flathub non è
                    # pronto il bundle resta installabile e la
                    # conferma lo dichiara (niente blocco totale).
                    heroic = app_status("heroic", run, which)
                    status["heroic_available"] = bool(
                        heroic["installed"] or heroic["available"])
                    if heroic["available"]:
                        for key in ("download_bytes", "installed_bytes"):
                            if heroic[key]:
                                status[key] = (status[key] or 0) + heroic[key]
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


# -------------------------------------------------- modalità Gaming
# Stato persistente on/off + GameMode per-gioco + «Non disturbare» +
# profilo energetico. Mai kill: allo spegnimento il processo che
# tiene l'inibizione notifiche si accorge da solo (legge la config)
# e si chiude; il profilo energetico precedente viene ripristinato
# solo se nel frattempo l'utente non l'ha cambiato a mano.

def gaming_config_path(home=None, env=None) -> Path:
    env = os.environ if env is None else env
    xdg = env.get("XDG_CONFIG_HOME", "")
    base = Path(xdg) if xdg and Path(xdg).is_absolute() else \
        (Path(home) if home else Path.home()) / ".config"
    return base / "tushios" / "gaming.json"


_CONFIG_DEFAULTS = {"enabled": False, "overlay": False,
                    "previous_ppd": None, "dnd_holder_pid": None}


def load_gaming_config(path=None) -> dict:
    path = Path(path) if path else gaming_config_path()
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return dict(_CONFIG_DEFAULTS)
    if not isinstance(data, dict):
        return dict(_CONFIG_DEFAULTS)
    config = dict(_CONFIG_DEFAULTS)
    config["enabled"] = bool(data.get("enabled"))
    config["overlay"] = bool(data.get("overlay"))
    if data.get("previous_ppd") in ("performance", "balanced",
                                    "power-saver"):
        config["previous_ppd"] = data["previous_ppd"]
    if isinstance(data.get("dnd_holder_pid"), int):
        config["dnd_holder_pid"] = data["dnd_holder_pid"]
    return config


def save_gaming_config(config: dict, path=None) -> Path:
    path = Path(path) if path else gaming_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(config, ensure_ascii=False, indent=2))
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)          # atomico: mai config a metà
    return path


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
        text = ("GameMode pronto: si attiva per-gioco (opzione di "
                "avvio Steam «gamemoderun %command%» o "
                "«tushios-gaming run -- <gioco>»)" +
                (" — ora è attivo: un gioco è in esecuzione."
                 if active else "."))
    else:
        text = ("GameMode non installato: puoi aggiungerlo qui "
                "sotto, è piccolo e facoltativo.")
    return {"available": bool(runner), "active": active, "text": text}


def ppd_status(run=_run, which=shutil.which) -> dict:
    """Profilo energetico (power-profiles-daemon), se disponibile."""
    tool = which("powerprofilesctl")
    if not tool:
        return {"available": False, "profile": None, "profiles": []}
    proc = _safe(run, [tool, "get"], timeout=10)
    profile = proc.stdout.strip() if proc and proc.returncode == 0 \
        else None
    profiles = []
    proc = _safe(run, [tool, "list"], timeout=10)
    if proc and proc.returncode == 0:
        for line in proc.stdout.splitlines():
            m = re.match(r"^\s*\*?\s*(performance|balanced|power-saver):",
                         line)
            if m:
                profiles.append(m.group(1))
    return {"available": bool(profile), "profile": profile or None,
            "profiles": profiles}


def _ppd_set(profile, run, which) -> bool:
    tool = which("powerprofilesctl")
    if not tool:
        return False
    proc = _safe(run, [tool, "set", profile], timeout=10)
    return bool(proc and proc.returncode == 0)


def dnd_holder_alive(pid, proc_root=Path("/proc")) -> bool:
    if not pid:
        return False
    try:
        cmdline = (Path(proc_root) / str(pid) / "cmdline") \
            .read_bytes().replace(b"\0", b" ").decode(errors="replace")
    except OSError:
        return False
    return "_dnd-hold" in cmdline


def _spawn_dnd_holder(config_path) -> int | None:
    """Avvia il detentore dell'inibizione notifiche (stesso binario,
    sottocomando nascosto). Si chiude da solo quando la modalità si
    spegne: qui non si uccide mai niente."""
    exe = shutil.which("tushios-gaming") or os.path.abspath(__file__)
    try:
        proc = subprocess.Popen(
            [sys.executable, exe, "_dnd-hold", str(config_path)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return None
    # Se muore subito (niente session bus / QtDBus / server
    # notifiche senza Inhibit) non dichiarare «Non disturbare»
    # attivo a vuoto.
    try:
        proc.wait(timeout=0.5)
        return None
    except subprocess.TimeoutExpired:
        return proc.pid


def set_gaming_mode(enabled: bool, config_path=None, run=_run,
                    which=shutil.which, spawner=None) -> dict:
    """Accende/spegne la modalità Gaming e la rende persistente.

    Accesa: profilo «prestazioni» se ppd lo offre (salvando il
    precedente), «Non disturbare» via inibizione notifiche, GameMode
    per-gioco. Spenta: ripristino profilo precedente (solo se è
    ancora «prestazioni»: una scelta manuale dell'utente non si
    calpesta), inibizione rilasciata dal detentore stesso.
    """
    path = Path(config_path) if config_path else gaming_config_path()
    config = load_gaming_config(path)
    actions, warnings = [], []
    ppd = ppd_status(run, which)
    if enabled:
        config["enabled"] = True
        save_gaming_config(config, path)   # prima: il detentore la legge
        if ppd["available"] and "performance" in ppd["profiles"]:
            if ppd["profile"] != "performance":
                if not config["previous_ppd"]:
                    config["previous_ppd"] = ppd["profile"]
                if _ppd_set("performance", run, which):
                    actions.append("Profilo energetico: prestazioni "
                                   f"(prima: {ppd['profile']}).")
                else:
                    warnings.append("Profilo energetico non cambiato: "
                                    "power-profiles-daemon non ha "
                                    "risposto.")
            else:
                actions.append("Profilo energetico: già prestazioni.")
        elif ppd["available"]:
            warnings.append("Questo PC non offre il profilo "
                            "«prestazioni»: profilo energetico "
                            "invariato.")
        if not dnd_holder_alive(config["dnd_holder_pid"]):
            pid = (spawner or _spawn_dnd_holder)(path)
            config["dnd_holder_pid"] = pid
            if pid:
                actions.append("«Non disturbare» attivo: le notifiche "
                               "aspettano finché la modalità è accesa.")
            else:
                warnings.append("«Non disturbare» non attivabile su "
                                "questo PC: le notifiche restano "
                                "visibili.")
        if not which("gamemoderun"):
            warnings.append("GameMode non è installato: la modalità "
                            "resta accesa, ma senza ottimizzazione "
                            "per-gioco finché non lo aggiungi qui sotto.")
        save_gaming_config(config, path)
    else:
        config["enabled"] = False
        config["dnd_holder_pid"] = None    # il detentore si chiude solo
        save_gaming_config(config, path)
        actions.append("«Non disturbare» spento.")
        previous = config["previous_ppd"]
        if previous and ppd["available"]:
            if ppd["profile"] == "performance":
                if _ppd_set(previous, run, which):
                    actions.append("Profilo energetico ripristinato: "
                                   f"{previous}.")
                else:
                    warnings.append("Profilo energetico non "
                                    "ripristinato: cambialo dalle "
                                    "impostazioni batteria se vuoi.")
            else:
                actions.append("Profilo energetico lasciato com'è "
                               f"({ppd['profile']}): l'hai cambiato "
                               "tu durante il gioco.")
        config["previous_ppd"] = None
        save_gaming_config(config, path)
    return {"enabled": enabled, "actions": actions,
            "warnings": warnings, "config": config}


def set_overlay(enabled: bool, config_path=None) -> dict:
    path = Path(config_path) if config_path else gaming_config_path()
    config = load_gaming_config(path)
    config["overlay"] = bool(enabled)
    save_gaming_config(config, path)
    return config


def gaming_mode_status(config_path=None, run=_run,
                       which=shutil.which) -> dict:
    path = Path(config_path) if config_path else gaming_config_path()
    config = load_gaming_config(path)
    gamemode = gamemode_status(run, which)
    ppd = ppd_status(run, which)
    dnd = dnd_holder_alive(config["dnd_holder_pid"])
    if config["enabled"]:
        text = ("Modalità Gaming ACCESA (resta accesa finché non la "
                "spegni tu): " +
                ("profilo prestazioni, " if ppd["profile"] ==
                 "performance" else "") +
                ("«Non disturbare» attivo, " if dnd else "") +
                ("GameMode per-gioco pronto." if gamemode["available"]
                 else "GameMode da installare qui sotto."))
    else:
        text = ("Modalità Gaming spenta. Accendila per profilo "
                "prestazioni, «Non disturbare» e GameMode per-gioco; "
                "non chiude mai programmi a sorpresa.")
    return {"enabled": config["enabled"], "overlay": config["overlay"],
            "gamemode": gamemode, "ppd": ppd, "dnd_active": dnd,
            "text": text}


def wrap_launch(argv, use_gamemode=True, overlay=False,
                which=shutil.which):
    """gamemoderun/mangohud davanti a UN GIOCO (mai al launcher:
    resterebbe «da gioco» in tray). Mai kill, mai trucchi."""
    argv = list(argv)
    warnings = []
    if overlay:
        hud = which("mangohud")
        if hud:
            argv = [hud, *argv]
        else:
            warnings.append("MangoHud non installato: avvio senza "
                            "indicatore FPS.")
    if use_gamemode:
        runner = which("gamemoderun")
        if runner:
            argv = [runner, *argv]
        else:
            warnings.append("GameMode non installato: avvio normale, "
                            "il gioco funziona lo stesso.")
    return argv, (" ".join(warnings) or None)


def run_command(cmd, config=None, which=shutil.which):
    """Comando per un singolo gioco secondo la modalità persistente."""
    config = config if config is not None else load_gaming_config()
    return wrap_launch(cmd, use_gamemode=config["enabled"],
                       overlay=config["overlay"], which=which)


# Guida per-gioco mostrata in finestra/CLI: il modo giusto per Steam
# è l'opzione di avvio del singolo gioco, non avvolgere il launcher.
STEAM_LAUNCH_OPTION = "gamemoderun %command%"
STEAM_LAUNCH_OPTION_OVERLAY = "mangohud gamemoderun %command%"


def _dnd_hold(config_path) -> int:
    """Detentore «Non disturbare»: tiene l'inibizione notifiche
    (org.freedesktop.Notifications.Inhibit) finché la config dice
    modalità accesa, poi la rilascia e si chiude da solo."""
    try:
        from PyQt6.QtCore import QCoreApplication, QTimer
        from PyQt6.QtDBus import QDBusConnection, QDBusInterface
    except ImportError:
        return 1
    app = QCoreApplication(sys.argv)
    iface = QDBusInterface("org.freedesktop.Notifications",
                           "/org/freedesktop/Notifications",
                           "org.freedesktop.Notifications",
                           QDBusConnection.sessionBus())
    if not iface.isValid():
        return 1
    reply = iface.call("Inhibit", APP_NAME,
                       "Modalità Gaming attiva", {})
    args = reply.arguments()
    if not args:
        return 1
    cookie = args[0]

    def check():
        if not load_gaming_config(config_path)["enabled"]:
            iface.call("UnInhibit", cookie)
            app.quit()

    timer = QTimer()
    timer.timeout.connect(check)
    timer.start(2000)
    return app.exec()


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
                        if app["kind"] in ("pacman", "bundle") else
                        " (più componenti condivisi Flatpak, se "
                        "mancano)."))
    if status.get("installed_bytes"):
        lines.append("Spazio occupato stimato: circa "
                     f"{human_size(status['installed_bytes'])}.")
    if free_bytes is not None:
        lines.append(f"Spazio libero sul disco: {human_size(free_bytes)}.")
    if app["kind"] in ("pacman", "bundle"):
        lines.append("Per sicurezza l'installazione aggiorna anche "
                     "tutto il sistema (mai aggiornamenti parziali) e "
                     "chiede la password di amministratore. Prima "
                     "viene creata una copia di sicurezza automatica "
                     "(snap-pac), come per gli aggiornamenti.")
    if app["kind"] == "bundle":
        lines.append("Una sola transazione per Steam, Lutris, "
                     "GameMode, MangoHud e gamescope; subito dopo, "
                     "Heroic da Flathub"
                     + ("." if status.get("heroic_available") else
                        " — ma Flathub non risulta pronto: il resto "
                        "si installa e Heroic lo aggiungi dopo."))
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
    def execute(cmd):
        if stream is not None:
            return stream(cmd)
        proc = _safe(run, cmd, timeout=3600)
        if proc is None:
            raise FriendlyError(translate_install_error(app_id, 1, ""))
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")

    rc, output = execute(command)
    if rc != 0:
        raise FriendlyError(translate_install_error(app_id, rc, output))
    if app_id == "bundle":
        heroic = app_status("heroic", run, which)
        if heroic["installed"]:
            extra = " Heroic c'era già."
        elif heroic["available"]:
            rc2, out2 = execute(install_command("heroic", which))
            extra = (" Heroic installato da Flathub." if rc2 == 0 else
                     " Heroic non è stato installato ("
                     + translate_install_error("heroic", rc2, out2)
                     + ") Il resto del bundle è a posto: riprova "
                       "Heroic da qui quando vuoi.")
        else:
            extra = (" Heroic non installato: Flathub non è pronto. "
                     "Il resto del bundle è a posto: aggiungi Heroic "
                     "da qui o da Discover più tardi.")
        return {"id": app_id, "result": "installed", "command": command,
                "message": "Fatto: bundle installato in una sola "
                           "transazione (Steam, Lutris, GameMode, "
                           "MangoHud, gamescope)." + extra}
    return {"id": app_id, "result": "installed", "command": command,
            "message": f"Fatto: {status['name']} è installato. "
                       "Lo trovi nel menu Start."}


def launch_command(app_id: str, config=None, which=shutil.which):
    """Avvia il LAUNCHER senza gamemoderun: avvolgerlo terrebbe il PC
    «da gioco» finché Steam/Heroic/Lutris restano in tray. GameMode
    va sul singolo gioco: opzione di avvio Steam, prefisso in
    Lutris, o «tushios-gaming run». Per Heroic (Flatpak) il client
    GameMode dentro la sandbox non parla col demone senza permessi
    dedicati: dichiarato, non finto equivalente."""
    app = CATALOG.get(app_id)
    if app is None or not app["launch"]:
        raise FriendlyError("Questo elemento non si avvia da solo: "
                            "è un supporto per gli altri giochi.")
    argv = list(app["launch"])
    if argv[0] == "flatpak":
        argv[0] = which("flatpak") or "flatpak"
    elif which(argv[0]):
        argv[0] = which(argv[0])
    config = config if config is not None else load_gaming_config()
    note = None
    if config["enabled"]:
        if app_id == "steam":
            option = (STEAM_LAUNCH_OPTION_OVERLAY if config["overlay"]
                      else STEAM_LAUNCH_OPTION)
            note = ("Modalità Gaming accesa. Per ogni gioco Steam: "
                    "tasto destro sul gioco > Proprietà > Opzioni di "
                    f"avvio, scrivi «{option}». Così l'ottimizzazione "
                    "dura solo mentre giochi, anche se Steam resta "
                    "aperto.")
        elif app_id == "heroic":
            note = ("Modalità Gaming accesa (profilo prestazioni e "
                    "«Non disturbare»). Limite onesto: Heroic è "
                    "Flatpak, GameMode per-gioco dentro la sandbox "
                    "non è garantito.")
        elif app_id == "lutris":
            note = ("Modalità Gaming accesa. In Lutris attiva "
                    "GameMode nelle opzioni del singolo gioco "
                    "(o prefisso «gamemoderun»).")
    return argv, note


def full_status(run=_run, which=shutil.which, home=None,
                config_path=None) -> dict:
    if config_path is None and home is not None:
        config_path = gaming_config_path(home=home)
    mode = gaming_mode_status(config_path, run, which)
    return {
        "gpu": gpu_report(run, which),
        "apps": [app_status(a, run, which) for a in APP_IDS],
        "mode": mode,
        "gamemode": mode["gamemode"],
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
    lines.append(report["mode"]["text"])
    lines.append(report["gamemode"]["text"])
    lines.append("In Steam, per ogni gioco: Proprietà > Opzioni di "
                 f"avvio «{STEAM_LAUNCH_OPTION}»"
                 + (f" (con FPS: «{STEAM_LAUNCH_OPTION_OVERLAY}»)"
                    if report["mode"]["overlay"] else "") + ".")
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
    if ui is None:
        print("La finestra Gaming richiede tushios-branding "
              "(modulo UI condiviso). Puoi usare i comandi: "
              "tushios-gaming stato", file=sys.stderr)
        return 1

    class Window(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.setObjectName("tushiosBody")
            self.setWindowTitle(APP_NAME)
            self.resize(820, 760)
            self.setMinimumSize(640, 560)
            self.proc = None
            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(18, 18, 18, 18)
            layout.setSpacing(14)
            # Hero revamp: Modalità Giochi e stato GPU in testa,
            # superficie calma, gradiente solo su toggle/primario.
            hero_frame, gpu_layout = ui.hero(
                "Modalità Giochi",
                "Giochi su TushiOS, solo se li vuoi tu: niente è "
                "preinstallato. Ogni installazione mostra prima "
                "dimensione e fonte, e chiede conferma.",
                icon_name="tushios-gaming")
            layout.addWidget(hero_frame)
            self.gpu_label = QtWidgets.QLabel("Rilevo la scheda grafica…")
            self.gpu_label.setObjectName("tushiosMuted")
            self.gpu_label.setWordWrap(True)
            gpu_layout.addWidget(self.gpu_label)
            # Stato persistente: la spunta È la modalità Gaming
            # on/off, resta come l'hai lasciata anche riaprendo.
            self.mode_check = ui.toggle(
                "Modalità Gaming attiva (profilo prestazioni, "
                "«Non disturbare», GameMode per-gioco; resta attiva "
                "finché non la spegni, non chiude mai programmi)")
            self.mode_check.setChecked(load_gaming_config()["enabled"])
            self.mode_check.toggled.connect(self.toggle_mode)
            gpu_layout.addWidget(self.mode_check)
            self.overlay_check = ui.toggle(
                "Mostra gli FPS sopra il gioco (MangoHud, se "
                "installato; spento di serie)")
            self.overlay_check.setChecked(
                load_gaming_config()["overlay"])
            self.overlay_check.toggled.connect(
                lambda on: set_overlay(on))
            gpu_layout.addWidget(self.overlay_check)
            self.guide_label = QtWidgets.QLabel(
                "In Steam, per ogni gioco: tasto destro > Proprietà "
                "> Opzioni di avvio, scrivi "
                f"«{STEAM_LAUNCH_OPTION}» (con FPS: "
                f"«{STEAM_LAUNCH_OPTION_OVERLAY}»). Il launcher non "
                "viene mai avvolto: l'ottimizzazione dura solo "
                "mentre giochi.")
            self.guide_label.setObjectName("tushiosMuted")
            self.guide_label.setWordWrap(True)
            gpu_layout.addWidget(self.guide_label)
            cards_box = QtWidgets.QWidget()
            cards_layout = QtWidgets.QVBoxLayout(cards_box)
            cards_layout.setContentsMargins(0, 0, 0, 0)
            cards_layout.setSpacing(12)
            self.cards = {}
            for app_id in APP_IDS:
                frame, inner = ui.card(CATALOG[app_id]["name"])
                desc = QtWidgets.QLabel(CATALOG[app_id]["desc"])
                desc.setWordWrap(True)
                inner.addWidget(desc)
                state = QtWidgets.QLabel("Controllo…")
                state.setObjectName("tushiosChip")
                state.setWordWrap(True)
                inner.addWidget(state)
                row = QtWidgets.QHBoxLayout()
                install = ui.button("Installa…", primary=True)
                launch = ui.button("Avvia")
                install.clicked.connect(
                    lambda _=False, a=app_id: self.install(a))
                launch.clicked.connect(
                    lambda _=False, a=app_id: self.launch(a))
                row.addWidget(install)
                row.addWidget(launch)
                row.addStretch(1)
                inner.addLayout(row)
                cards_layout.addWidget(frame)
                self.cards[app_id] = (state, install, launch)
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(cards_box)
            layout.addWidget(scroll, 1)
            self.proton_label = QtWidgets.QLabel("")
            self.proton_label.setObjectName("tushiosMuted")
            self.proton_label.setWordWrap(True)
            layout.addWidget(self.proton_label)
            row = QtWidgets.QHBoxLayout()
            proton_btn = ui.button(
                "Apri «Programmi Windows» (supporto giochi GE-Proton)")
            proton_btn.clicked.connect(self.open_windows_apps)
            row.addWidget(proton_btn)
            refresh = ui.button("Aggiorna stato")
            refresh.clicked.connect(self.refresh)
            row.addWidget(refresh)
            self.details_btn = ui.button("Dettagli")
            self.details_btn.setCheckable(True)
            self.details_btn.toggled.connect(
                lambda on: self.log.setVisible(on))
            row.addWidget(self.details_btn)
            row.addStretch(1)
            layout.addLayout(row)
            # Log tecnico collassato: visibile solo su richiesta (I7),
            # si apre da solo quando un'installazione parte.
            self.log = QtWidgets.QPlainTextEdit()
            self.log.setObjectName("tushiosLog")
            self.log.setReadOnly(True)
            self.log.setMaximumBlockCount(500)
            self.log.setVisible(False)
            layout.addWidget(self.log)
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
            gpu_lines.append(report["mode"]["text"])
            gpu_lines.append(report["gamemode"]["text"])
            self.gpu_label.setText("\n".join(gpu_lines))
            self.mode_check.blockSignals(True)
            self.mode_check.setChecked(report["mode"]["enabled"])
            self.mode_check.blockSignals(False)
            self.overlay_check.blockSignals(True)
            self.overlay_check.setChecked(report["mode"]["overlay"])
            self.overlay_check.blockSignals(False)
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

        def toggle_mode(self, on):
            result = set_gaming_mode(on)
            for line in result["actions"] + result["warnings"]:
                self.log.appendPlainText(line)
            self.refresh()

        def _start_install(self, app_id):
            command = install_command(app_id)
            self.details_btn.setChecked(True)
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

        def install(self, app_id):
            try:
                status = app_status(app_id)
            except FriendlyError as exc:
                ui.message(self, APP_NAME, str(exc), kind="warning")
                return
            if not status["available"] or status["installed"]:
                self.refresh()
                return
            try:
                free = shutil.disk_usage("/").free
            except OSError:
                free = None
            if not ui.confirm(self, APP_NAME,
                              confirmation_text(status, free),
                              yes="Sì, installa", no="Annulla"):
                return
            try:
                check_disk(status, free)
            except FriendlyError as exc:
                ui.message(self, APP_NAME, str(exc), kind="warning")
                return
            self.log.appendPlainText(
                f"Installo {status['name']}… (può volerci qualche "
                "minuto; non chiudere questa finestra)")
            self._start_install(app_id)

        def refresh_buttons_only(self):
            for _state, install, _launch in self.cards.values():
                install.setEnabled(False)

        def install_done(self, app_id, rc):
            output = self.log.toPlainText()
            self.proc = None
            if rc == 0 and app_id == "bundle":
                # Seconda tappa dichiarata in conferma: Heroic
                # Flatpak (la transazione pacman unica è finita).
                heroic = app_status("heroic")
                if heroic["available"] and not heroic["installed"]:
                    self.log.appendPlainText(
                        "Bundle installato. Ora Heroic da Flathub…")
                    self._start_install("heroic")
                    return
                if not heroic["installed"]:
                    self.log.appendPlainText(
                        "Heroic non installato: Flathub non è "
                        "pronto. Il resto del bundle è a posto.")
            if rc == 0:
                ui.message(
                    self, APP_NAME,
                    f"Fatto: {CATALOG[app_id]['name']} è installato. "
                    "Lo trovi nel menu Start.")
            else:
                ui.message(
                    self, APP_NAME,
                    translate_install_error(app_id, rc, output),
                    kind="warning")
            self.refresh()

        def launch(self, app_id):
            try:
                argv, warning = launch_command(app_id)
            except FriendlyError as exc:
                ui.message(self, APP_NAME, str(exc), kind="warning")
                return
            if warning:
                self.log.appendPlainText(warning)
            QtCore.QProcess.startDetached(argv[0], argv[1:])

        def open_windows_apps(self):
            tool = shutil.which("tushios-windows")
            if tool:
                QtCore.QProcess.startDetached(tool, [])
            else:
                ui.message(
                    self, APP_NAME,
                    "«Programmi Windows» non è installato su questo "
                    "PC: il supporto giochi GE-Proton si gestisce da lì.")

    app = QtWidgets.QApplication(sys.argv)
    ui.apply_app(app, "tushios-gaming", APP_NAME,
                 icon_name="tushios-gaming")
    window = Window()
    window.show()
    return app.exec()


# ------------------------------------------------------------------ CLI

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="tushios-gaming",
        description="TushiOS Gaming: Steam/Heroic/Lutris opt-in, "
                    "scheda grafica, modalità Gaming persistente, "
                    "stato GE-Proton.")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--check", action="store_true",
                        help="controllo rapido senza finestra")
    sub = parser.add_subparsers(dest="command")
    p_stato = sub.add_parser("stato", help="stato completo in italiano")
    p_stato.add_argument("--json", action="store_true")
    p_inst = sub.add_parser(
        "installa",
        help="installa bundle|steam|heroic|lutris|gamemode|"
             "mangohud|gamescope")
    p_inst.add_argument("app", choices=APP_IDS)
    p_inst.add_argument("--yes", action="store_true",
                        help="niente conferma (script/test)")
    p_inst.add_argument("--dry-run", action="store_true",
                        help="mostra conferma e comando, non esegue")
    p_avvia = sub.add_parser("avvia", help="avvia un'app installata")
    p_avvia.add_argument("app", choices=("steam", "heroic", "lutris"))
    p_avvia.add_argument("--dry-run", action="store_true")
    p_mode = sub.add_parser(
        "modalita",
        help="modalità Gaming persistente: on|off|stato")
    p_mode.add_argument("azione", choices=("on", "off", "stato"))
    p_mode.add_argument("--json", action="store_true")
    p_dnd = sub.add_parser("_dnd-hold", help=argparse.SUPPRESS)
    p_dnd.add_argument("config")
    p_run = sub.add_parser(
        "run", help="avvia un singolo gioco secondo la modalità "
                    "Gaming persistente: "
                    "tushios-gaming run -- <comando> [argomenti]")
    p_run.add_argument("--dry-run", action="store_true")
    p_run.add_argument("--senza-gamemode", action="store_true",
                       help="non usare GameMode per questo avvio")
    p_run.add_argument("--fps", action="store_true",
                       help="mostra gli FPS (MangoHud) per questo avvio")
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
                     "vulkaninfo", "gamemoderun", "mangohud",
                     "gamescope", "powerprofilesctl",
                     "tushios-windows"):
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
        if args.command == "_dnd-hold":
            return _dnd_hold(Path(args.config))
        if args.command == "modalita":
            if args.azione == "stato":
                status = gaming_mode_status()
                print(json.dumps(status, ensure_ascii=False, indent=2)
                      if args.json else status["text"])
                return 0
            result = set_gaming_mode(args.azione == "on")
            for line in result["actions"]:
                print(line)
            for line in result["warnings"]:
                print(line, file=sys.stderr)
            print(gaming_mode_status()["text"])
            return 0
        if args.command == "avvia":
            argv_cmd, warning = launch_command(args.app)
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
            config = load_gaming_config()
            if args.senza_gamemode:
                config["enabled"] = False
            if args.fps:
                config["overlay"] = True
            argv_cmd, warning = run_command(cmd, config)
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
          "Comandi: tushios-gaming modalita on|off|stato, "
          "installa bundle|steam|heroic|lutris|gamemode|mangohud|"
          "gamescope)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
