#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Programmi Windows di TushiOS: installare un .exe/.msi con un doppio clic.

Obiettivo: chi arriva da Windows non deve mai vedere le parole tecniche
dietro le quinte (ambienti isolati, configurazioni, componenti mancanti,
codici di errore). Doppio clic sul file scaricato -> una finestra semplice
in italiano -> icona vera nel menu Start e sul desktop, come su Windows.

- Ogni programma vive in un ambiente isolato suo, invisibile all'utente:
  se un programma si rompe o viene rimosso, gli altri non ne risentono.
- Preparazione automatica e silenziosa: caratteri di sistema, componenti
  grafici se presenti, nessuna domanda tecnica, nessun pannello di
  configurazione esposto.
- Gli errori sono tradotti in italiano umano con un'azione suggerita;
  i dettagli tecnici finiscono solo nei log
  (~/.local/share/tushios-windows/logs/), utili a chi dà assistenza.

La logica è testabile senza Qt e senza Wine veri (vedi tests/): l'import
di PyQt6 è pigro, così --check/--version/list funzionano ovunque.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

VERSION = "0.3.0"
# Modulo UI condiviso (tushios-branding, ISO13 I1/I7): identita' e
# tema chiaro/scuro famiglia TushiOS da palette.json.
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


APP_NAME = "Programmi Windows"

# Palette ufficiale TushiOS (come tushios-welcome).
NAVY = "#0B1533"
BLUE = "#2563EB"
BLUE_DARK = "#1D4ED8"
CYAN = "#22D3EE"
VIOLET = "#7C3AED"
VIOLET_DARK = "#6D28D9"
LIGHT = "#F4F7FF"
TEXT_DARK = "#111827"
TEXT_MUTED = "#52607A"
BORDER = "#DCE4F5"

TRUST_TEXT = ("I programmi Windows non sono controllati da TushiOS e, "
              "come su Windows, possono vedere i tuoi file: installa "
              "solo programmi di cui ti fidi, scaricati dal sito "
              "ufficiale di chi li produce. Se a un programma manca "
              "un componente gratuito (per esempio di Microsoft), "
              "TushiOS può scaricarlo dal sito ufficiale e "
              "installarlo da solo, senza chiederti nulla di tecnico.")
FALLBACK_ICON = "tushios-windows"
SUPPORTED_EXT = (".exe", ".msi")

# Percorsi di sistema dove possono trovarsi i componenti opzionali.
# Se mancano, si salta in silenzio (log) e si evita che Wine mostri
# all'utente finestre tecniche di richiesta installazione.
MONO_DIRS = (Path("/usr/share/wine/mono"), Path.home() / ".cache/wine")
GECKO_DIRS = (Path("/usr/share/wine/gecko"), Path.home() / ".cache/wine")
FONT_DIRS = (Path("/usr/share/fonts"),)
DXVK_DIRS = (Path("/usr/share/dxvk"), Path("/usr/lib/dxvk"),
             Path("/usr/lib64/dxvk"))
VKD3D_DIRS = (Path("/usr/share/vkd3d"), Path("/usr/lib/vkd3d"),
              Path("/usr/lib64/vkd3d"))

# Ricette di compatibilità (dato versionato, aggiornabile col pacchetto):
# installate in /usr/share/tushios-windows-apps/recipes.json; in sviluppo
# si usa il file accanto allo script. Formato in docs/WINDOWS-APPS.md.
RECIPES_SYSTEM_FILE = Path("/usr/share/tushios-windows-apps/recipes.json")
RECIPES_LOCAL_FILE = Path(__file__).resolve().parent / "recipes.json"
# Unici verbi winetricks che una ricetta può chiedere: lista chiusa, così
# un recipes.json sbagliato/malevolo non può eseguire verbi arbitrari.
# Tutti scaricano componenti dai siti dei produttori (Microsoft ecc.):
# mai eseguiti senza che l'utente abbia accettato l'avviso compatibilità.
WINETRICKS_ALLOWLIST = frozenset({
    "vcrun2010", "vcrun2012", "vcrun2013", "vcrun2019", "vcrun2022",
    "d3dx9", "d3dx11_43", "dotnet40", "dotnet472", "dotnet48", "mf",
    "corefonts", "msxml6", "riched20", "mfc42",
})
TRAFFIC_LIGHTS = ("green", "yellow", "red")

# ------------------------------------------------- supporto giochi (S1)
# GE-Proton pinnato, MAI "ultima versione" a sorpresa: la 11-18 è stata
# ritirata dal manutentore (patch mancanti), la 11-19 è l'hotfix buono.
# Aggiornare il pin = una riga qui + checksum nuovi, dopo verifica.
# Il tarball (~600 MB) NON sta nell'ISO: si scarica una volta sola, al
# primo gioco o dal pulsante nella finestra, dal repo ufficiale
# GloriousEggroll/proton-ge-custom, con verifica dimensione+SHA512.
# Niente ProtonUp-Qt preinstallato: è solo AUR/Flathub, espone scelte
# tecniche (incluse versioni ritirate) e gestisce solo Steam; chi lo
# vuole lo trova in Discover. Qui: un pulsante, una versione buona.
GE_PROTON_VERSION = "GE-Proton11-19"
GE_PROTON_URL = ("https://github.com/GloriousEggroll/proton-ge-custom/"
                 "releases/download/GE-Proton11-19/"
                 "GE-Proton11-19-x86_64.tar.gz")
GE_PROTON_SIZE = 599002993            # byte, metadati release 2026-12-14
GE_PROTON_SHA512 = ("b50f3727df97500a25964e17325383498a9aab774851197cb"
                    "08f78b3c4dd91a05b40b299b33816eb5dfbadabe8bb8ac988"
                    "a1cd9890c9aef3c5c2eee596e71dc5")
GE_PROTON_SHA256 = ("84f8a906b3bf0597489050ddc709f205ba13668debeb412e"
                    "26c921675b877f9f")   # digest asset GitHub
# Versioni mai da offrire/installare/selezionare, anche se trovate su disco.
GE_PROTON_BLOCKED = frozenset({"GE-Proton11-18"})
ENGINES = ("standard", "gioco")       # Wine di sistema | GE-Proton+umu
GAME_MODES = ("auto", "always", "never")


class FriendlyError(Exception):
    """Errore già tradotto per l'utente: titolo + cosa fare, niente gergo."""

    def __init__(self, title: str, advice: str):
        super().__init__(f"{title} {advice}")
        self.title = title
        self.advice = advice


def translate_error(kind: str, detail: str = "") -> FriendlyError:
    """Traduce un problema tecnico in italiano umano + azione suggerita.

    Il dettaglio tecnico (detail) NON entra nel messaggio: va solo nel log.
    """
    low = detail.lower()
    if kind == "wine-missing":
        return FriendlyError(
            "Il supporto ai programmi Windows non è ancora pronto su "
            "questo computer.",
            "Aggiorna TushiOS e riprova: se il problema resta, chiedi "
            "assistenza a chi ti ha installato il sistema.")
    if kind == "file-missing":
        return FriendlyError(
            "Non trovo più il file del programma.",
            "Controlla che sia ancora nella cartella Scaricati e riprova "
            "con un doppio clic.")
    if kind == "unsupported":
        return FriendlyError(
            "Questo file non è un programma Windows installabile.",
            "Servono file che finiscono in .exe o .msi, scaricati dal "
            "sito ufficiale del programma.")
    if kind == "cancelled":
        return FriendlyError("Installazione annullata.",
                             "Non è stato installato nulla.")
    if kind == "disk-full" or "no space left" in low:
        return FriendlyError(
            "Non c'è abbastanza spazio libero sul disco.",
            "Libera un po' di spazio (per esempio svuotando il Cestino) "
            "e riprova.")
    if "bad exe format" in low or "exec format" in low or "pe32" in low:
        return FriendlyError(
            "Questo programma è fatto per un tipo di computer diverso.",
            "Sul sito ufficiale cerca la versione per Windows a 64 bit "
            "e riprova con quella.")
    if kind == "installer-failed":
        return FriendlyError(
            "L'installazione non è andata a buon fine.",
            "Riprova una volta: se succede ancora, scarica di nuovo il "
            "programma dal sito ufficiale. Alcuni programmi Windows, "
            "purtroppo, non funzionano su TushiOS.")
    if kind == "app-missing":
        return FriendlyError(
            "Questo programma non si trova più: forse è stato rimosso "
            "o spostato.",
            "Puoi rimuoverlo dall'elenco e installarlo di nuovo dal "
            "file originale.")
    if kind == "launch-failed":
        return FriendlyError(
            "Il programma si è chiuso subito, senza partire.",
            "Riprova una volta. Se succede ancora, rimuovilo e "
            "reinstallalo dal file originale: alcuni programmi Windows "
            "non sono compatibili con TushiOS.")
    if kind == "proton-download-failed":
        return FriendlyError(
            "Non sono riuscito a scaricare il supporto giochi avanzato.",
            "Controlla la connessione a internet e riprova: il download "
            "è grande (circa 600 MB) e serve una sola volta.")
    if kind == "proton-verify-failed":
        return FriendlyError(
            "Il supporto giochi scaricato non è integro, l'ho scartato.",
            "Riprova il download: se succede ancora, chiedi assistenza "
            "prima di usarlo.")
    if kind == "proton-missing":
        return FriendlyError(
            "Per questo gioco serve il supporto giochi avanzato, che "
            "non è ancora scaricato.",
            "Apri «Programmi Windows» dal menu e premi il pulsante per "
            "scaricarlo (circa 600 MB, una sola volta), poi riprova.")
    if kind == "umu-missing":
        return FriendlyError(
            "Il supporto giochi avanzato non è ancora pronto su questo "
            "computer.",
            "Aggiorna TushiOS e riprova: se il problema resta, chiedi "
            "assistenza a chi ti ha installato il sistema.")
    if kind == "unknown-app":
        return FriendlyError(
            "Questo programma non è nell'elenco.",
            "Apri «Programmi Windows» dal menu e scegli uno dei "
            "programmi installati.")
    return FriendlyError(
        "Qualcosa non ha funzionato.",
        "Riprova una volta: se succede ancora, chiedi assistenza.")


# ------------------------------------------------------------------ percorsi
class Paths:
    """Tutti i percorsi utente, iniettabile nei test."""

    def __init__(self, base: Path, applications_dir: Path,
                 desktop_dir: Path, font_dirs: tuple = FONT_DIRS,
                 dxvk_dirs: tuple = DXVK_DIRS,
                 vkd3d_dirs: tuple = VKD3D_DIRS,
                 mono_dirs: tuple = MONO_DIRS,
                 gecko_dirs: tuple = GECKO_DIRS,
                 recipes_file: Path | None = None,
                 steam_dirs: tuple = ()):
        self.base = base                    # ~/.local/share/tushios-windows
        self.applications_dir = applications_dir
        self.desktop_dir = desktop_dir      # ~/Desktop (o Scrivania)
        self.font_dirs = font_dirs
        self.dxvk_dirs = dxvk_dirs
        self.vkd3d_dirs = vkd3d_dirs
        self.mono_dirs = mono_dirs
        self.gecko_dirs = gecko_dirs
        self.recipes_file = recipes_file  # None: sistema o accanto script
        # Cartelle dati Steam esistenti: GE-Proton viene collegato anche
        # lì (compatibilitytools.d), così è selezionabile nei giochi Steam.
        self.steam_dirs = steam_dirs

    @property
    def prefixes_dir(self) -> Path:
        return self.base / "prefixes"

    @property
    def logs_dir(self) -> Path:
        return self.base / "logs"

    @property
    def icons_dir(self) -> Path:
        return self.base / "icons"

    @property
    def registry_file(self) -> Path:
        return self.base / "registry.json"

    @property
    def trust_file(self) -> Path:
        return self.base / "trust-ack"

    @property
    def prepared_file(self) -> Path:
        return self.base / "prepared"

    @property
    def proton_dir(self) -> Path:
        return self.base / "proton"

    @property
    def ge_proton_dir(self) -> Path:
        return self.proton_dir / GE_PROTON_VERSION

    @property
    def settings_file(self) -> Path:
        return self.base / "settings.json"


def _xdg_data_home(env: dict, home: Path) -> Path:
    xdg = env.get("XDG_DATA_HOME", "")
    return Path(xdg) if xdg and Path(xdg).is_absolute() \
        else home / ".local" / "share"


def resolve_desktop_dir(env: dict | None = None, home: Path | None = None,
                        run=subprocess.run, which=shutil.which) -> Path:
    """Cartella desktop vera (Desktop/Scrivania...) via xdg-user-dir."""
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    tool = which("xdg-user-dir")
    if tool:
        try:
            out = run([tool, "DESKTOP"], capture_output=True, text=True,
                      timeout=5, check=False, env=dict(env)).stdout.strip()
            if out and Path(out).is_absolute() and Path(out) != home:
                return Path(out)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return home / "Desktop"


def default_paths(env: dict | None = None, home: Path | None = None) -> Paths:
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    data = _xdg_data_home(env, home)
    steam_dirs = tuple(d for d in (data / "Steam", home / ".steam" / "root",
                                   home / ".steam" / "steam")
                       if d.is_dir())
    return Paths(base=data / "tushios-windows",
                 applications_dir=data / "applications",
                 desktop_dir=resolve_desktop_dir(env, home),
                 steam_dirs=steam_dirs)


# ------------------------------------------------------------------ nomi
_NOISE = re.compile(
    r"[\s._-]*(setup|installer|install|win64|win32|x64|x86|amd64|64bit|"
    r"32bit|portable|final|release|v?\d+(\.\d+){1,3})[\s._-]*$",
    re.IGNORECASE)


def human_name(filename: str) -> str:
    """'Notepad++_Setup_8.6_x64.exe' -> 'Notepad++'; 'setup.exe' -> generico."""
    stem = Path(filename).stem
    name = re.sub(r"[_-]+", " ", stem).strip()
    previous = None
    while previous != name:            # toglie code ripetute: setup 1.2 x64
        previous = name
        name = _NOISE.sub("", name).strip(" .-_")
    if not name or name.lower() in ("setup", "installer", "install"):
        return "Programma Windows"
    if name.islower() or name.isupper():
        name = name.title()
    return name


def slugify(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name) \
        .encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    return slug or "programma-windows"


def unique_slug(base_slug: str, taken: set[str]) -> str:
    if base_slug not in taken:
        return base_slug
    n = 2
    while f"{base_slug}-{n}" in taken:
        n += 1
    return f"{base_slug}-{n}"


def guess_categories(name: str) -> str:
    low = name.lower()
    if any(k in low for k in ("game", "gioco", "steam", "minecraft")):
        return "Game;"
    if any(k in low for k in ("word", "excel", "office", "writer",
                              "powerpoint", "calc")):
        return "Office;"
    if any(k in low for k in ("paint", "photo", "image", "grafica",
                              "photoshop", "gimp")):
        return "Graphics;"
    if any(k in low for k in ("music", "musica", "player", "video",
                              "vlc", "spotify")):
        return "AudioVideo;"
    return "Utility;"


def format_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            text = f"{size:.0f}" if unit in ("B", "KB") \
                else f"{size:.1f}".replace(".", ",")
            return f"{text} {unit}"
        size /= 1024
    return f"{size:.1f} GB"  # pragma: no cover


def format_date(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y")
    except (ValueError, TypeError):
        return "—"


def dir_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                pass
    return total


# ------------------------------------------------------------------ registro
def load_registry(paths: Paths) -> dict:
    """Registro JSON; se corrotto lo mette da parte e riparte pulito.

    Mai un crash per un file rovinato: l'utente vedrebbe solo un elenco
    vuoto e può reinstallare; la copia .corrupt resta per l'assistenza.
    """
    empty = {"version": 1, "apps": {}}
    try:
        raw = paths.registry_file.read_text(encoding="utf-8")
    except FileNotFoundError:
        return empty
    except OSError:
        return empty
    try:
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(
                data.get("apps"), dict):
            raise ValueError("struttura non valida")
        data.setdefault("version", 1)
        return data
    except (ValueError, TypeError):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        try:
            paths.registry_file.replace(
                paths.base / f"registry.json.corrupt-{stamp}")
        except OSError:
            pass
        return empty


def save_registry(paths: Paths, registry: dict) -> None:
    """Scrittura atomica: tmp nella stessa cartella + replace."""
    paths.base.mkdir(parents=True, exist_ok=True)
    tmp = paths.base / f".registry.json.tmp-{os.getpid()}"
    tmp.write_text(json.dumps(registry, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    os.replace(tmp, paths.registry_file)


def list_apps(paths: Paths) -> list[dict]:
    apps = list(load_registry(paths)["apps"].values())
    return sorted(apps, key=lambda a: a.get("name", "").lower())


# ------------------------------------------------------------------ log
def _log(paths: Paths, slug: str, message: str) -> Path:
    paths.logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = paths.logs_dir / f"{slug}.log"
    stamp = datetime.now().isoformat(timespec="seconds")
    try:
        with log_file.open("a", encoding="utf-8") as fh:
            fh.write(f"[{stamp}] {message}\n")
    except OSError:
        pass
    return log_file


def _wine_env(paths: Paths, prefix: Path,
              extra_env: dict | None = None) -> dict:
    env = dict(os.environ)
    if extra_env:                      # variabili da ricetta (per-app)
        env.update({str(k): str(v) for k, v in extra_env.items()})
    env["WINEPREFIX"] = str(prefix)
    env["WINEARCH"] = "win64"
    env["WINEDEBUG"] = "-all"          # niente rumore tecnico in faccia
    # Niente voci di menu create da Wine alle spalle dell'utente
    # (~/.local/share/applications/wine/): la voce nel menu Start la
    # creiamo noi, una sola, prevedibile, con azione Disinstalla.
    overrides = ["winemenubuilder.exe=d"]
    # Se i componenti opzionali non sono sul sistema, disattivarli evita
    # le finestre tecniche con cui Wine ne chiede l'installazione.
    if not any(d.exists() for d in paths.mono_dirs):
        overrides.append("mscoree=")
    if not any(d.exists() for d in paths.gecko_dirs):
        overrides.append("mshtml=")
    env["WINEDLLOVERRIDES"] = ";".join(overrides)
    return env


def _run_logged(paths: Paths, slug: str, cmd: list[str], env: dict,
                run=subprocess.run) -> subprocess.CompletedProcess:
    log_file = _log(paths, slug, f"comando: {cmd!r}")
    result = run(cmd, env=env, capture_output=True, text=True,
                 errors="replace", check=False)
    detail = (result.stdout or "") + (result.stderr or "")
    _log(paths, slug,
         f"codice di uscita {result.returncode}\n{detail}".rstrip())
    return result


# ------------------------------------------ supporto giochi GE-Proton
def load_settings(paths: Paths) -> dict:
    """Impostazioni utente semplici; file assente/corrotto = default."""
    settings = {"game_mode": "auto"}
    try:
        data = json.loads(paths.settings_file.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("game_mode") in GAME_MODES:
            settings["game_mode"] = data["game_mode"]
    except (OSError, ValueError):
        pass
    return settings


def save_settings(paths: Paths, settings: dict) -> None:
    paths.base.mkdir(parents=True, exist_ok=True)
    tmp = paths.base / f".settings.json.tmp-{os.getpid()}"
    tmp.write_text(json.dumps(settings, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    os.replace(tmp, paths.settings_file)


def is_game_like(name: str, recipe: dict | None = None,
                 analysis: dict | None = None) -> bool:
    """Segnali da gioco: ricetta dedicata, nome, Direct3D 11/12 importato."""
    if recipe and recipe.get("engine") == "gioco":
        return True
    if guess_categories(name) == "Game;":
        return True
    imports = (analysis or {}).get("imports", [])
    return any(d in imports for d in ("d3d11.dll", "d3d12.dll"))


def resolve_engine(explicit: str | None, existing: dict | None,
                   recipe: dict | None, name: str,
                   analysis: dict | None, settings: dict) -> str:
    """Motore per un'installazione: scelta esplicita > motore già usato
    da questo programma (reinstallazione) > ricetta > preferenza utente
    (always/never) > automatico (gioco riconosciuto -> GE-Proton)."""
    if explicit in ENGINES:
        return explicit
    if existing and existing.get("engine") in ENGINES:
        return existing["engine"]
    if recipe and recipe.get("engine") in ENGINES:
        return recipe["engine"]
    mode = settings.get("game_mode", "auto")
    if mode == "always":
        return "gioco"
    if mode == "never":
        return "standard"
    return "gioco" if is_game_like(name, recipe, analysis) else "standard"


def ge_proton_installed(paths: Paths) -> bool:
    """Solo la versione pinnata e integra: eseguibile proton presente.
    Una 11-18 trovata su disco non conta mai come pronta."""
    return (paths.ge_proton_dir / "proton").is_file()


def proton_status(paths: Paths, which=shutil.which) -> dict:
    blocked = [name for name in sorted(GE_PROTON_BLOCKED)
               if (paths.proton_dir / name).exists()
               or any((d / "compatibilitytools.d" / name).exists()
                      for d in paths.steam_dirs)]
    return {"version": GE_PROTON_VERSION, "installed": ge_proton_installed(paths),
            "download_bytes": GE_PROTON_SIZE, "blocked_found": blocked,
            "runner_ready": bool(which("umu-run")),
            "steam_linked": any(
                (d / "compatibilitytools.d" / GE_PROTON_VERSION).exists()
                for d in paths.steam_dirs)}


def _link_into_steam(paths: Paths) -> list[Path]:
    """Collega GE-Proton in Steam (se Steam esiste già): selezionabile
    in Proprietà > Compatibilità di ogni gioco, dopo riavvio di Steam.
    Non crea alberi Steam dal nulla, non sovrascrive cartelle vere."""
    linked = []
    for steam_dir in paths.steam_dirs:
        tools = steam_dir / "compatibilitytools.d"
        target = tools / GE_PROTON_VERSION
        try:
            tools.mkdir(parents=True, exist_ok=True)
            if target.is_symlink():
                if target.resolve() == paths.ge_proton_dir.resolve():
                    linked.append(target)
                    continue
                target.unlink()
            elif target.exists():
                _log(paths, "giochi",
                     f"{target} esiste già (non nostro): non tocco")
                continue
            target.symlink_to(paths.ge_proton_dir, target_is_directory=True)
            linked.append(target)
        except OSError as exc:
            _log(paths, "giochi", f"collegamento Steam fallito: {exc}")
    return linked


def _safe_extract_proton(archive: Path, dest_parent: Path) -> Path:
    """Estrae solo GE-Proton11-19/... : niente percorsi assoluti, niente
    .., niente link che escono dalla cartella. Archivio ostile = scarto."""
    tmp = dest_parent / f".{GE_PROTON_VERSION}.extract-{os.getpid()}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        with tarfile.open(archive, "r:gz") as tar:
            for member in tar.getmembers():
                name = member.name
                parts = Path(name).parts
                if Path(name).is_absolute() or ".." in parts \
                        or not parts or parts[0] != GE_PROTON_VERSION:
                    raise translate_error("proton-verify-failed", name)
                if member.issym() or member.islnk():
                    link = Path(member.linkname)
                    resolved = (tmp / name).parent.joinpath(link) \
                        if not link.is_absolute() else link
                    if ".." in link.parts and GE_PROTON_VERSION \
                            not in resolved.parts:
                        raise translate_error("proton-verify-failed", name)
            tar.extractall(tmp, filter="data")
    except FriendlyError:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    except (tarfile.TarError, OSError, EOFError) as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        raise translate_error("proton-verify-failed", str(exc)) from exc
    extracted = tmp / GE_PROTON_VERSION
    if not (extracted / "proton").is_file():
        shutil.rmtree(tmp, ignore_errors=True)
        raise translate_error("proton-verify-failed", "proton assente")
    return extracted


def ensure_ge_proton(paths: Paths, progress=None,
                     opener=urllib.request.urlopen) -> Path:
    """Scarica (una volta) e installa GE-Proton pinnato, verificato.

    Già presente = ritorno immediato. Download in .part con avanzamento
    in italiano, verifica dimensione+SHA512 prima di estrarre, cartella
    finale sostituita in modo atomico. La 11-18 non è mai scaricata né
    selezionata: l'URL è fisso sulla 11-19."""
    if ge_proton_installed(paths):
        _link_into_steam(paths)
        return paths.ge_proton_dir

    def say(message: str) -> None:
        if progress:
            progress(message)

    paths.proton_dir.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(paths.proton_dir).free
    if free < GE_PROTON_SIZE * 3:      # tarball + estratto + margine
        raise translate_error("disk-full", f"liberi {free}")
    archive = paths.proton_dir / f".{GE_PROTON_VERSION}.tar.gz.part"
    say("Scarico il supporto giochi avanzato (circa 600 MB, "
        "una sola volta)…")
    digest = hashlib.sha512()
    downloaded = 0
    last_pct = -10
    try:
        request = urllib.request.Request(
            GE_PROTON_URL, headers={"User-Agent": "tushios-windows"})
        with opener(request, timeout=60) as response, \
                archive.open("wb") as out:
            while chunk := response.read(1024 * 1024):
                out.write(chunk)
                digest.update(chunk)
                downloaded += len(chunk)
                pct = downloaded * 100 // GE_PROTON_SIZE
                if pct >= last_pct + 10:
                    last_pct = pct
                    say(f"Scarico il supporto giochi avanzato… {pct}%")
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        archive.unlink(missing_ok=True)
        _log(paths, "giochi", f"download GE-Proton fallito: {exc}")
        kind = "disk-full" if getattr(exc, "errno", None) == errno.ENOSPC \
            else "proton-download-failed"
        raise translate_error(kind, str(exc)) from exc
    if downloaded != GE_PROTON_SIZE or digest.hexdigest() != GE_PROTON_SHA512:
        archive.unlink(missing_ok=True)
        _log(paths, "giochi",
             f"verifica GE-Proton fallita: {downloaded} byte, "
             f"sha512 {digest.hexdigest()}")
        raise translate_error("proton-verify-failed")
    say("Quasi fatto: preparo il supporto giochi…")
    extracted = _safe_extract_proton(archive, paths.proton_dir)
    archive.unlink(missing_ok=True)
    (extracted / ".tushios-proton.json").write_text(json.dumps(
        {"version": GE_PROTON_VERSION, "sha512": GE_PROTON_SHA512,
         "installed_at": datetime.now().isoformat(timespec="seconds")},
        indent=2), encoding="utf-8")
    shutil.rmtree(paths.ge_proton_dir, ignore_errors=True)
    os.replace(extracted, paths.ge_proton_dir)
    shutil.rmtree(extracted.parent, ignore_errors=True)
    _link_into_steam(paths)
    _log(paths, "giochi", f"{GE_PROTON_VERSION} installato e verificato")
    say("Supporto giochi avanzato pronto.")
    return paths.ge_proton_dir


def remove_ge_proton(paths: Paths) -> bool:
    """Rimuove il nostro GE-Proton e il collegamento Steam. I giochi
    installati restano, ma non partiranno finché non lo riscarichi."""
    removed = paths.ge_proton_dir.exists()
    for steam_dir in paths.steam_dirs:
        target = steam_dir / "compatibilitytools.d" / GE_PROTON_VERSION
        if target.is_symlink() and target.resolve() \
                == paths.ge_proton_dir.resolve():
            target.unlink(missing_ok=True)
    shutil.rmtree(paths.ge_proton_dir, ignore_errors=True)
    _log(paths, "giochi", f"{GE_PROTON_VERSION} rimosso")
    return removed


def _umu_env(paths: Paths, prefix: Path, slug: str,
             extra_env: dict | None = None) -> dict:
    """Ambiente per umu-run: Proton fuori da Steam, stesso ambiente
    isolato per-app. DXVK/VKD3D-Proton sono già dentro GE-Proton:
    mai copie di sistema sopra (versioni incoerenti)."""
    env = dict(os.environ)
    if extra_env:
        env.update({str(k): str(v) for k, v in extra_env.items()})
    env["WINEPREFIX"] = str(prefix)
    env["PROTONPATH"] = str(paths.ge_proton_dir)
    env["GAMEID"] = "umu-default"      # nessuna correzione a sorpresa
    env["PROTON_VERB"] = "waitforexitandrun"
    env["WINEDEBUG"] = "-all"
    return env


def prefix_root(prefix: Path, engine: str) -> Path:
    """Dove vive drive_c: Proton (via umu) usa <ambiente>/pfx."""
    return prefix / "pfx" if engine == "gioco" else prefix


# ------------------------------------------------- preparazione silenziosa
def _copy_fonts(paths: Paths, prefix: Path, slug: str) -> int:
    """Caratteri di sistema nell'ambiente: testi leggibili da subito."""
    dest = prefix / "drive_c" / "windows" / "Fonts"
    copied = 0
    wanted = ("liberation", "dejavu", "notosans", "noto-sans")
    for font_dir in paths.font_dirs:
        if not font_dir.exists():
            continue
        for font in sorted(font_dir.rglob("*.[tT][tT][fF]")):
            if copied >= 16:
                break
            if any(k in font.name.lower() for k in wanted):
                try:
                    dest.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(font, dest / font.name)
                    copied += 1
                except OSError:
                    pass
    _log(paths, slug, f"caratteri copiati: {copied}")
    return copied


def _install_graphics(paths: Paths, prefix: Path, slug: str,
                      env: dict, run=subprocess.run,
                      which=shutil.which,
                      only: str | None = None) -> list[str]:
    """DXVK/VKD3D se già presenti sul sistema: copie + registro, in silenzio.

    Nessun download, nessuna domanda: se non ci sono, si salta e basta
    (il programma userà la grafica standard).
    """
    done = []
    system32 = prefix / "drive_c" / "windows" / "system32"
    for label, dirs in (("dxvk", paths.dxvk_dirs),
                        ("vkd3d", paths.vkd3d_dirs)):
        if only and label != only:
            continue
        dlls: list[Path] = []
        for d in dirs:
            if d.exists():
                dlls = sorted(d.rglob("*.dll"))
                if dlls:
                    break
        if not dlls:
            _log(paths, slug, f"{label}: non presente, salto")
            continue
        wine = which("wine")
        try:
            system32.mkdir(parents=True, exist_ok=True)
            for dll in dlls:
                shutil.copy2(dll, system32 / dll.name)
                if wine:
                    _run_logged(paths, slug,
                                [wine, "reg", "add",
                                 r"HKCU\Software\Wine\DllOverrides",
                                 "/v", dll.stem, "/d", "native", "/f"],
                                env, run=run)
            done.append(label)
            _log(paths, slug, f"{label}: installato ({len(dlls)} file)")
        except OSError as exc:
            _log(paths, slug, f"{label}: salto per errore {exc}")
    return done


def prepare_prefix(paths: Paths, prefix: Path, slug: str,
                   run=subprocess.run, which=shutil.which) -> None:
    """Crea l'ambiente isolato del programma, senza domande tecniche."""
    prefix.mkdir(parents=True, exist_ok=True)
    env = _wine_env(paths, prefix)
    wineboot = which("wineboot")
    wine = which("wine")
    cmd = [wineboot, "--init"] if wineboot else [wine, "wineboot", "--init"]
    result = _run_logged(paths, slug, cmd, env, run=run)
    if result.returncode != 0:
        raise translate_error("installer-failed",
                              (result.stdout or "") + (result.stderr or ""))
    mono = any(d.exists() for d in paths.mono_dirs)
    gecko = any(d.exists() for d in paths.gecko_dirs)
    _log(paths, slug,
         f"componenti opzionali: mono={'sì' if mono else 'assente, salto'}"
         f" gecko={'sì' if gecko else 'assente, salto'}")
    _copy_fonts(paths, prefix, slug)
    _install_graphics(paths, prefix, slug, env, run=run, which=which)


# ------------------------------------------------------- rilevamento app
# Mai il programma principale: disinstallatori/installer/aiutanti, anche
# con prefisso del produttore (es. "7zUninstall.exe", "AppUpdater.exe").
_SKIP_EXE = re.compile(
    r"(unins|uninstall|crashpad|crashreport|vcredist|vc_redist|dxsetup|"
    r"directx|redist)"
    r"|^(setup|install|update|updater|crash|helper|dotnet)",
    re.IGNORECASE)
# Cartelle di sistema Wine mai scansionate alla ricerca del programma.
_SKIP_DIRS = {"windows", "programdata"}


def _windows_path_to_unix(prefix: Path, win_path: str) -> Path | None:
    win_path = win_path.strip().strip('"')
    match = re.match(r"^([A-Za-z]):\\(.*)$", win_path)
    if not match:
        return None
    drive = "drive_c" if match.group(1).lower() == "c" \
        else f"dosdevices/{match.group(1).lower()}:"
    parts = [p for p in match.group(2).split("\\") if p]
    return prefix.joinpath(drive, *parts)


def _exe_from_shortcut(prefix: Path, desktop_file: Path) -> Path | None:
    """Estrae l'exe da una scorciatoia .desktop creata da Wine."""
    try:
        text = desktop_file.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    exec_line = next((ln[5:] for ln in text.splitlines()
                      if ln.startswith("Exec=")), "")
    # Forme note: wine start /unix "/percorso/app.exe"
    #             env WINEPREFIX=... wine "C:\Program Files\...\app.exe"
    quoted = re.findall(r'"([^"]+\.exe)"', exec_line, re.IGNORECASE)
    candidates = quoted or re.findall(r"(\S+\.exe)", exec_line,
                                      re.IGNORECASE)
    for cand in candidates:
        cand = cand.replace("\\\\", "\\")
        unix = _windows_path_to_unix(prefix, cand) \
            if re.match(r"^[A-Za-z]:", cand) else Path(cand)
        if unix and unix.exists() and not _SKIP_EXE.search(unix.name):
            return unix
    return None


def detect_installed_app(prefix: Path, preferred_name: str = ""
                         ) -> tuple[Path, str] | None:
    """Trova il programma appena installato. Ritorna (exe, nome) o None.

    Ordine: 1) scorciatoie create dall'installer (nome umano incluso),
    2) exe in Program Files, 3) exe altrove in drive_c (molti installer
    moderni installano in AppData o in C:\\NomeProgramma), escludendo
    cartelle di sistema, disinstallatori e aiutanti. A parità vince il
    nome più simile a quello atteso, poi il file più grande.
    """
    drive_c = prefix / "drive_c"
    shortcut_roots = []
    users = drive_c / "users"
    if users.exists():
        for user_dir in users.iterdir():
            shortcut_roots += [
                user_dir / "Desktop",
                user_dir / "AppData" / "Roaming" / "Microsoft" /
                "Windows" / "Start Menu" / "Programs",
                user_dir / "Start Menu" / "Programs",
            ]
    for root in shortcut_roots:
        if not root.exists():
            continue
        for shortcut in sorted(root.rglob("*.desktop")):
            exe = _exe_from_shortcut(prefix, shortcut)
            if exe:
                name = shortcut.stem.strip() or human_name(exe.name)
                if name.lower() not in ("desktop",):
                    return exe, name
    wanted = slugify(preferred_name)
    wanted_tokens = {t for t in wanted.split("-") if len(t) > 2}

    def score(p: Path) -> tuple:
        stem_tokens = set(re.split(r"[^a-z0-9]+", p.stem.lower()))
        similar = slugify(p.stem) == wanted or wanted in slugify(str(p))
        try:
            size = p.stat().st_size
        except OSError:
            size = 0
        return (similar, len(wanted_tokens & stem_tokens), size)

    for folder in ("Program Files", "Program Files (x86)"):
        base = drive_c / folder
        candidates = [p for p in base.rglob("*.[eE][xX][eE]")
                      if not _SKIP_EXE.search(p.name)] \
            if base.exists() else []
        if candidates:
            best = max(candidates, key=score)
            return best, human_name(best.name)
    if not drive_c.exists():
        return None
    candidates = []
    for p in drive_c.rglob("*.[eE][xX][eE]"):
        rel = p.relative_to(drive_c)
        if rel.parts and rel.parts[0].lower() in _SKIP_DIRS:
            continue
        if any(part.lower() in ("temp", "temporary internet files")
               for part in rel.parts):
            continue
        if not _SKIP_EXE.search(p.name):
            candidates.append(p)
    if not candidates:
        return None
    best = max(candidates, key=score)
    return best, human_name(best.name)


def extract_icon(paths: Paths, slug: str, exe: Path,
                 run=subprocess.run, which=shutil.which) -> str:
    """Icona vera dall'exe (wrestool/icotool se presenti), altrimenti tema."""
    wrestool, icotool = which("wrestool"), which("icotool")
    if not (wrestool and icotool):
        _log(paths, slug, "strumenti icona assenti: icona generica")
        return FALLBACK_ICON
    try:
        paths.icons_dir.mkdir(parents=True, exist_ok=True)
        ico = paths.icons_dir / f"{slug}.ico"
        out_dir = paths.icons_dir / f".{slug}-extract"
        out_dir.mkdir(parents=True, exist_ok=True)
        r1 = run([wrestool, "-x", "-t", "14", "-o", str(ico), str(exe)],
                 capture_output=True, text=True, check=False)
        r2 = run([icotool, "-x", "-o", str(out_dir), str(ico)],
                 capture_output=True, text=True, check=False)
        pngs = sorted(out_dir.glob("*.png"),
                      key=lambda p: p.stat().st_size, reverse=True)
        if r1.returncode == 0 and r2.returncode == 0 and pngs:
            dest = paths.icons_dir / f"{slug}.png"
            shutil.copy2(pngs[0], dest)
            shutil.rmtree(out_dir, ignore_errors=True)
            ico.unlink(missing_ok=True)
            return str(dest)
        shutil.rmtree(out_dir, ignore_errors=True)
        ico.unlink(missing_ok=True)
    except OSError as exc:
        _log(paths, slug, f"estrazione icona fallita: {exc}")
    return FALLBACK_ICON


def write_shortcuts(paths: Paths, slug: str, name: str, icon: str,
                    run=subprocess.run, which=shutil.which
                    ) -> tuple[Path, Path]:
    """Icona vera nel menu Start e sul desktop, come su Windows."""
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={name}\n"
        "Comment=Programma Windows installato con TushiOS\n"
        f"Exec=tushios-windows launch {slug}\n"
        f"Icon={icon}\n"
        "Terminal=false\n"
        f"Categories={guess_categories(name)}\n"
        "StartupNotify=true\n"
        "X-TushiOS-Windows=true\n"
        "Actions=Remove;\n"
        "\n"
        "[Desktop Action Remove]\n"
        "Name=Disinstalla\n"
        f"Exec=tushios-windows remove {slug}\n"
    )
    paths.applications_dir.mkdir(parents=True, exist_ok=True)
    menu_file = paths.applications_dir / f"tushios-windows-{slug}.desktop"
    menu_file.write_text(content, encoding="utf-8")
    paths.desktop_dir.mkdir(parents=True, exist_ok=True)
    desktop_file = paths.desktop_dir / f"{name}.desktop"
    if desktop_file.exists():      # omonimo sul desktop: non sovrascrivere
        desktop_file = paths.desktop_dir / f"{name} (Windows).desktop"
    desktop_file.write_text(content, encoding="utf-8")
    desktop_file.chmod(0o755)
    gio = which("gio")
    if gio:                        # Plasma/GNOME: icona "fidati ed esegui"
        try:
            run([gio, "set", str(desktop_file), "metadata::trusted",
                 "true"], capture_output=True, text=True, timeout=5,
                check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return menu_file, desktop_file


# ------------------------------------------- ricette e semaforo onesto
# Semaforo: verde = testata davvero da noi (tested=true in recipes.json);
# giallo = probabile (categoria nota o ricetta non ancora testata);
# rosso = impossibile per design (anti-cheat kernel, driver Windows,
# DRM kernel, app ARM...). Mai promettere il 100%: una ricetta verde ma
# non testata viene declassata a gialla. Nel dubbio giallo con avviso,
# mai blocco: anche sul rosso l'utente può provare comunque.
_RED_NAME_SIGNALS = (
    (r"vanguard|faceit|easyanticheat", "anti-trucchi a livello kernel"),
    (r"(avast|avg|avira|kaspersky|norton|mcafee|bitdefender|"
     r"eset|malwarebytes).*(setup|install|antivirus)",
     "antivirus con driver di sistema Windows"),
    (r"arm64|aarch64", "versione per computer ARM"),
    (r"(driver|drv)[ _-]?(setup|install|update)",
     "driver Windows"),
)
_YELLOW_NAME_SIGNALS = (
    (r"battleye", "sistema anti-trucchi: alcuni giochi funzionano, "
                  "altri no"),
    (r"openvpn|wireguard|vpn[ _-]?(client|setup|install)",
     "VPN: la parte che crea la connessione di rete richiede un "
     "driver Windows e potrebbe non funzionare"),
    (r"dongle|licen[cs]e[ _-]?key|hasp|sentinel[ _-]?driver",
     "chiave hardware di licenza: spesso richiede un driver Windows"),
)


def _recipes_path(paths: Paths) -> Path | None:
    env_file = os.environ.get("TUSHIOS_WINDOWS_RECIPES", "")
    candidates = [paths.recipes_file,
                  Path(env_file) if env_file else None,
                  RECIPES_SYSTEM_FILE, RECIPES_LOCAL_FILE]
    for cand in candidates:
        if cand and Path(cand).is_file():
            return Path(cand)
    return None


def load_recipes(paths: Paths) -> list[dict]:
    """Ricette dal JSON versionato; file assente/corrotto = nessuna
    ricetta (l'installazione procede come prima, mai un crash)."""
    path = _recipes_path(paths)
    if path is None:
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        recipes = data.get("recipes", [])
        if data.get("schema_version") != 1 or not isinstance(recipes, list):
            return []
    except (OSError, ValueError, AttributeError):
        return []
    valid = []
    for recipe in recipes:
        if not isinstance(recipe, dict) or not recipe.get("id"):
            continue
        if recipe.get("traffic_light") not in TRAFFIC_LIGHTS:
            continue
        if not isinstance(recipe.get("match", {}).get("patterns"), list):
            continue
        valid.append(recipe)
    return valid


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def match_recipe(source: Path, recipes: list[dict]) -> dict | None:
    """Prima ricetta che combacia col nome file; un hash SHA256
    dichiarato deve combaciare davvero (e vince sul solo nome)."""
    filename = source.name.lower()
    name_match = None
    for recipe in recipes:
        match = recipe.get("match", {})
        patterns = match.get("patterns", [])
        try:
            hit = any(re.search(p, filename, re.IGNORECASE)
                      for p in patterns)
        except re.error:
            continue                    # pattern rotto: ricetta saltata
        if not hit:
            continue
        hashes = [h.lower() for h in match.get("sha256", [])]
        if hashes:
            try:
                if _sha256_file(source) in hashes:
                    return recipe
            except OSError:
                pass
            continue                    # hash dichiarato ma diverso
        if name_match is None:
            name_match = recipe
    return name_match


def assess_compatibility(source: Path, paths: Paths) -> dict:
    """Semaforo per questo installer: {light, recipe, note_it,
    alternative_it, tested, specific}. `specific=False` = programma
    sconosciuto (giallo generico, nessun dialogo modale: si prova)."""
    recipe = match_recipe(source, load_recipes(paths))
    if recipe is not None:
        light = recipe["traffic_light"]
        tested = bool(recipe.get("tested"))
        if light == "green" and not tested:
            light = "yellow"            # verde solo se testata da noi
        return {"light": light, "recipe": recipe, "tested": tested,
                "specific": True,
                "note_it": recipe.get("note_it", ""),
                "alternative_it": recipe.get("alternative_it", "")}
    filename = source.name.lower()
    for pattern, why in _RED_NAME_SIGNALS:
        if re.search(pattern, filename):
            return {"light": "red", "recipe": None, "tested": False,
                    "specific": True,
                    "note_it": f"Questo programma sembra contenere un "
                               f"{why}: su TushiOS quasi certamente "
                               "non funzionerà.",
                    "alternative_it": "Cerca l'alternativa nativa in "
                                      "Discover o la versione web."}
    for pattern, why in _YELLOW_NAME_SIGNALS:
        if re.search(pattern, filename):
            return {"light": "yellow", "recipe": None, "tested": False,
                    "specific": True,
                    "note_it": f"Attenzione: {why}.",
                    "alternative_it": "Cerca l'alternativa nativa in "
                                      "Discover o la versione web."}
    return {"light": "yellow", "recipe": None, "tested": False,
            "specific": False,
            "note_it": "Non conosciamo questo programma: proviamo a "
                       "farlo funzionare. Molti programmi Windows "
                       "vanno bene, alcuni no.",
            "alternative_it": ""}


def compat_dialog_text(name: str, assessment: dict) -> tuple[str, str]:
    """Titolo+testo IT del dialogo giallo/rosso. Niente gergo/codici."""
    if assessment["light"] == "red":
        title = f"{name} quasi certamente non funzionerà su TushiOS"
    else:
        title = f"{name}: probabilmente funziona, con qualche limite"
    parts = [assessment.get("note_it", "")]
    if assessment.get("alternative_it"):
        parts.append(assessment["alternative_it"])
    parts.append("Vuoi provare comunque a installarlo?")
    return title, "\n\n".join(p for p in parts if p)


def recipe_needs_network(recipe: dict | None) -> bool:
    return bool(recipe) and any(
        a.get("type") == "winetricks" and a.get("requires_network")
        for a in recipe.get("actions", []))


def apply_recipe(paths: Paths, prefix: Path, slug: str,
                 recipe: dict | None, env: dict,
                 allow_network: bool = False,
                 run=subprocess.run, which=shutil.which) -> dict:
    """Applica le azioni dichiarative della ricetta, in silenzio, con
    log. Ritorna le variabili d'ambiente da conservare per l'avvio.
    Un'azione fallita non blocca mai l'installazione: si logga e si va
    avanti (il programma potrebbe funzionare lo stesso)."""
    recipe_env: dict = {}
    if not recipe:
        return recipe_env
    _log(paths, slug, f"ricetta {recipe.get('id')}: "
                      f"semaforo={recipe.get('traffic_light')} "
                      f"tested={bool(recipe.get('tested'))} "
                      f"confidenza={recipe.get('confidence', '?')}")
    wine = which("wine")
    for action in recipe.get("actions", []):
        kind = action.get("type")
        try:
            if kind == "env":
                for key, value in action.get("vars", {}).items():
                    if re.fullmatch(r"[A-Z_][A-Z0-9_]*", str(key)):
                        recipe_env[str(key)] = str(value)
                env.update(recipe_env)
                _log(paths, slug, f"ricetta: variabili {recipe_env}")
            elif kind == "dll_override" and wine:
                dll = str(action.get("dll", ""))
                mode = str(action.get("mode", "native"))
                if re.fullmatch(r"[A-Za-z0-9_.-]+", dll) and mode in (
                        "native", "builtin", "native,builtin",
                        "builtin,native", "disabled"):
                    _run_logged(paths, slug,
                                [wine, "reg", "add",
                                 r"HKCU\Software\Wine\DllOverrides",
                                 "/v", dll, "/d",
                                 "" if mode == "disabled" else mode,
                                 "/f"], env, run=run)
            elif kind == "registry" and wine:
                key = str(action.get("key", ""))
                if key.startswith(("HKCU\\", "HKLM\\")):
                    _run_logged(paths, slug,
                                [wine, "reg", "add", key, "/v",
                                 str(action.get("value_name", "")),
                                 "/d", str(action.get("data", "")),
                                 "/f"], env, run=run)
            elif kind == "runtime":
                name = str(action.get("name", ""))
                if name in ("dxvk", "vkd3d"):
                    _install_graphics(paths, prefix, slug, env,
                                      run=run, which=which, only=name)
                elif name in ("mono", "gecko"):
                    dirs = paths.mono_dirs if name == "mono" \
                        else paths.gecko_dirs
                    present = any(d.exists() for d in dirs)
                    _log(paths, slug,
                         f"ricetta: componente {name} "
                         f"{'presente' if present else 'assente'}")
                else:
                    _log(paths, slug, f"ricetta: runtime ignoto {name}")
            elif kind == "winetricks":
                verb = str(action.get("verb", ""))
                if verb not in WINETRICKS_ALLOWLIST:
                    _log(paths, slug,
                         f"ricetta: verbo non consentito, salto: {verb}")
                elif action.get("requires_network") and not allow_network:
                    _log(paths, slug,
                         f"ricetta: {verb} richiede un download e "
                         "l'utente non lo ha accettato: salto")
                else:
                    winetricks = which("winetricks")
                    if not winetricks:
                        _log(paths, slug,
                             f"ricetta: winetricks assente, salto {verb}")
                    else:
                        wt_env = dict(env)
                        wt_env["WINEPREFIX"] = str(prefix)
                        result = _run_logged(
                            paths, slug, [winetricks, "-q", verb],
                            wt_env, run=run)
                        _log(paths, slug,
                             f"ricetta: winetricks {verb} "
                             f"rc={result.returncode}")
            else:
                _log(paths, slug, f"ricetta: azione ignota {kind!r}")
        except OSError as exc:
            _log(paths, slug, f"ricetta: azione {kind} fallita: {exc}")
    return recipe_env


# ------------------------------------- analisi statica PE (strato 2)
# Il database ricette curate è l'ultimo strato, non il sistema: la
# maggioranza dei programmi deve funzionare con default intelligenti +
# analisi dell'eseguibile + auto-guarigione. Parser PE in Python puro,
# nessuna dipendenza: header, tabella import DLL, header CLR (.NET),
# firme installer. Se il parsing fallisce: fallback ai default, nessun
# errore all'utente.
_INSTALLER_SIGNATURES = (
    (b"Nullsoft.NSIS", "nsis"), (b"NSIS", "nsis"),
    (b"Inno Setup", "inno"), (b"InstallShield", "installshield"),
    (b"Wise Installation", "wise"), (b"7-Zip", "7z-sfx"),
)
# DLL importata -> azione dichiarativa (stesso formato delle ricette).
_DLL_ACTIONS = {
    "d3d9.dll": {"type": "runtime", "name": "dxvk"},
    "d3d10.dll": {"type": "runtime", "name": "dxvk"},
    "d3d10_1.dll": {"type": "runtime", "name": "dxvk"},
    "d3d11.dll": {"type": "runtime", "name": "dxvk"},
    "d3d12.dll": {"type": "runtime", "name": "vkd3d"},
    "vcruntime140.dll": {"type": "winetricks", "verb": "vcrun2022",
                         "requires_network": True},
    "msvcp140.dll": {"type": "winetricks", "verb": "vcrun2022",
                     "requires_network": True},
    "concrt140.dll": {"type": "winetricks", "verb": "vcrun2022",
                      "requires_network": True},
    "mfc140.dll": {"type": "winetricks", "verb": "vcrun2022",
                   "requires_network": True},
    "msvcr120.dll": {"type": "winetricks", "verb": "vcrun2013",
                     "requires_network": True},
    "msvcp120.dll": {"type": "winetricks", "verb": "vcrun2013",
                     "requires_network": True},
    "msvcr110.dll": {"type": "winetricks", "verb": "vcrun2012",
                     "requires_network": True},
    "msvcp110.dll": {"type": "winetricks", "verb": "vcrun2012",
                     "requires_network": True},
    "msvcr100.dll": {"type": "winetricks", "verb": "vcrun2010",
                     "requires_network": True},
    "msvcp100.dll": {"type": "winetricks", "verb": "vcrun2010",
                     "requires_network": True},
    "mfc42.dll": {"type": "winetricks", "verb": "mfc42",
                  "requires_network": True},
    "mfplat.dll": {"type": "winetricks", "verb": "mf",
                   "requires_network": True},
    "mfreadwrite.dll": {"type": "winetricks", "verb": "mf",
                        "requires_network": True},
    "d3dx11_43.dll": {"type": "winetricks", "verb": "d3dx11_43",
                      "requires_network": True},
    "mscoree.dll": {"type": "runtime", "name": "mono"},
}


def _u16(data: bytes, off: int) -> int:
    return int.from_bytes(data[off:off + 2], "little")


def _u32(data: bytes, off: int) -> int:
    return int.from_bytes(data[off:off + 4], "little")


def parse_pe(path: Path) -> dict | None:
    """Analisi statica di un .exe: {machine, is64, is_dotnet, imports,
    installer_type} oppure None se non è un PE leggibile (fallback)."""
    try:
        data = Path(path).read_bytes()[:64 * 1024 * 1024]
    except OSError:
        return None
    try:
        if len(data) < 0x40 or data[:2] != b"MZ":
            # .msi è un contenitore OLE: niente PE da analizzare.
            if data[:4] == b"\xd0\xcf\x11\xe0":
                return {"machine": None, "is64": None, "is_dotnet": False,
                        "imports": [], "installer_type": "msi"}
            return None
        pe_off = _u32(data, 0x3C)
        if data[pe_off:pe_off + 4] != b"PE\0\0":
            return None
        coff = pe_off + 4
        machine = _u16(data, coff)
        num_sections = _u16(data, coff + 2)
        opt_size = _u16(data, coff + 16)
        opt = coff + 20
        magic = _u16(data, opt)
        is64 = magic == 0x20B
        if magic not in (0x10B, 0x20B):
            return None
        dirs = opt + (112 if is64 else 96)

        def directory(index: int) -> tuple[int, int]:
            off = dirs + index * 8
            return _u32(data, off), _u32(data, off + 4)

        sections = []
        sec_off = opt + opt_size
        for i in range(min(num_sections, 96)):
            off = sec_off + i * 40
            vsize, vaddr = _u32(data, off + 8), _u32(data, off + 12)
            raw_size, raw_ptr = _u32(data, off + 16), _u32(data, off + 20)
            sections.append((vaddr, max(vsize, raw_size), raw_ptr))

        def rva_to_off(rva: int) -> int | None:
            for vaddr, size, raw_ptr in sections:
                if vaddr <= rva < vaddr + size:
                    return raw_ptr + (rva - vaddr)
            return rva if rva < len(data) else None

        imports: list[str] = []
        import_rva, _ = directory(1)
        if import_rva:
            desc = rva_to_off(import_rva)
            for _ in range(512):        # tetto anti-loop su PE ostili
                if desc is None or desc + 20 > len(data):
                    break
                name_rva = _u32(data, desc + 12)
                if name_rva == 0 and _u32(data, desc) == 0:
                    break
                name_off = rva_to_off(name_rva)
                if name_off is not None:
                    end = data.find(b"\0", name_off, name_off + 256)
                    if end > name_off:
                        imports.append(data[name_off:end]
                                       .decode("ascii", "ignore").lower())
                desc += 20
        clr_rva, clr_size = directory(14)
        installer_type = None
        for marker, label in _INSTALLER_SIGNATURES:
            if marker in data:
                installer_type = label
                break
        return {"machine": machine, "is64": is64,
                "is_dotnet": bool(clr_rva and clr_size),
                "imports": imports, "installer_type": installer_type}
    except (IndexError, ValueError, OverflowError):
        return None


def analysis_actions(analysis: dict | None) -> list[dict]:
    """Dipendenze note dedotte dagli import: azioni da applicare prima
    del primo avvio. Deduplicate, ordine stabile."""
    if not analysis:
        return []
    actions: list[dict] = []
    seen: set[str] = set()

    def add(action: dict) -> None:
        key = json.dumps(action, sort_keys=True)
        if key not in seen:
            seen.add(key)
            actions.append(dict(action))

    for dll in analysis.get("imports", []):
        if dll.startswith("d3dx9_"):
            add({"type": "winetricks", "verb": "d3dx9",
                 "requires_network": True})
        elif dll in _DLL_ACTIONS:
            add(_DLL_ACTIONS[dll])
    if analysis.get("is_dotnet"):
        add({"type": "runtime", "name": "mono"})
    return actions


# --------------------------------------- auto-guarigione (strato 3)
# Primo avvio/installazione fallisce per un componente mancante: si
# legge l'output Wine, si mappa il pattern noto a una correzione
# consentita, si applica e si riprova da soli (max 3 tentativi, stesso
# fix mai due volte). L'utente vede solo italiano umano.
def diagnose_wine_output(text: str) -> list[dict]:
    """Pattern noti nei log Wine -> azioni correttive dichiarative."""
    low = (text or "").lower()
    actions: list[dict] = []
    seen: set[str] = set()

    def add(action: dict) -> None:
        key = json.dumps(action, sort_keys=True)
        if key not in seen:
            seen.add(key)
            actions.append(dict(action))

    for dll in re.findall(
            r"library\s+([a-z0-9_.-]+\.dll)(?:\s*\([^)]*\))?\s+not found",
            low):
        if dll.startswith("d3dx9_"):
            add({"type": "winetricks", "verb": "d3dx9",
                 "requires_network": True})
        elif dll.startswith("api-ms-win-crt"):
            add({"type": "winetricks", "verb": "vcrun2022",
                 "requires_network": True})
        elif dll in _DLL_ACTIONS:
            add(_DLL_ACTIONS[dll])
    if "mscoree" in low and ("not found" in low or "failed to load" in low):
        # mono non è bastato: .NET Framework vero Microsoft (download).
        add({"type": "winetricks", "verb": "dotnet48",
             "requires_network": True})
    if "mfplat" in low and "not found" in low:
        add({"type": "winetricks", "verb": "mf", "requires_network": True})
    return actions


def run_with_self_healing(paths: Paths, prefix: Path, slug: str,
                          cmd: list[str], env: dict,
                          allow_network: bool = False, progress=None,
                          max_attempts: int = 3,
                          run=subprocess.run, which=shutil.which
                          ) -> tuple[subprocess.CompletedProcess, list[dict]]:
    """Esegue cmd; a ogni fallimento diagnostica, applica UNA correzione
    nuova e riprova. Anti-loop: stesso fix mai due volte, max tentativi.
    Ritorna (ultimo risultato, correzioni applicate da ricordare)."""
    applied: list[dict] = []
    tried: set[str] = set()
    result = _run_logged(paths, slug, cmd, env, run=run)
    attempts = 1
    while result.returncode != 0 and attempts < max_attempts:
        fixes = [a for a in diagnose_wine_output(
            (result.stdout or "") + (result.stderr or ""))
            if json.dumps(a, sort_keys=True) not in tried]
        if not fixes:
            break
        fix = fixes[0]
        tried.add(json.dumps(fix, sort_keys=True))
        if progress:
            progress("Sto sistemando una dipendenza del programma…")
        _log(paths, slug, f"auto-guarigione: provo {fix}")
        apply_recipe(paths, prefix, slug,
                     {"id": "auto-guarigione", "actions": [fix]},
                     env, allow_network=allow_network,
                     run=run, which=which)
        applied.append(fix)
        attempts += 1
        result = _run_logged(paths, slug, cmd, env, run=run)
    if applied:
        _log(paths, slug,
             f"auto-guarigione: {len(applied)} correzioni, "
             f"esito rc={result.returncode}")
    return result, applied


# ------------------------------------------------------------------ azioni
def trust_acknowledged(paths: Paths) -> bool:
    return paths.trust_file.exists()


def install_app(source: Path, paths: Paths, progress=None,
                confirm_trust=None, confirm_compat=None,
                allow_network_recipes: bool = False,
                engine: str | None = None, ensure_proton=None,
                run=subprocess.run, which=shutil.which) -> dict:
    """Installa un .exe/.msi dall'inizio alla fine, senza domande tecniche.

    progress(messaggio_it) aggiorna la finestra; confirm_trust() -> bool
    mostra una sola volta l'avviso di fiducia (la GUI lo passa sempre,
    la CLI interattiva pure; senza callback si procede, per gli script).
    confirm_compat(titolo, testo, semaforo) -> bool viene chiamato solo
    per giallo/rosso specifico (verde e sconosciuto: nessun dialogo);
    anche sul rosso si può provare comunque, mai un blocco.
    allow_network_recipes: consenso a scaricare componenti gratuiti
    ufficiali per ricette/analisi/auto-guarigione (l'avviso di fiducia
    una tantum lo copre già: vedi TRUST_TEXT).
    engine: "gioco" (GE-Proton pinnato via umu) o "standard" (Wine);
    None = automatico (vedi resolve_engine). ensure_proton iniettabile
    nei test: default ensure_ge_proton (download verificato, una volta).
    """
    def say(message: str) -> None:
        if progress:
            progress(message)

    source = Path(source).expanduser()
    if source.suffix.lower() not in SUPPORTED_EXT:
        raise translate_error("unsupported")
    if not source.is_file():
        raise translate_error("file-missing")
    wine = which("wine")
    name = human_name(source.name)
    registry = load_registry(paths)
    base_slug = slugify(name)
    # Reinstallare/aggiornare lo stesso programma riusa il suo ambiente
    # (come su Windows: niente doppioni "-2", dati e impostazioni restano).
    existing = registry["apps"].get(base_slug)
    reinstall = existing is not None
    if reinstall:
        slug = base_slug
    else:
        taken = set(registry["apps"]) | (
            {p.name for p in paths.prefixes_dir.iterdir()}
            if paths.prefixes_dir.exists() else set())
        slug = unique_slug(base_slug, taken)
    prefix = paths.prefixes_dir / slug
    _log(paths, slug, f"installazione da {source}"
         + (" (aggiornamento nello stesso ambiente)" if reinstall else ""))
    # Semaforo onesto + analisi statica: prima di toccare qualsiasi cosa.
    assessment = assess_compatibility(source, paths)
    analysis = parse_pe(source)
    _log(paths, slug,
         f"semaforo={assessment['light']} specifico="
         f"{assessment['specific']} ricetta="
         f"{(assessment['recipe'] or {}).get('id')} analisi={analysis}")
    explicit_engine = engine in ENGINES
    engine = resolve_engine(engine, existing, assessment["recipe"],
                            name, analysis, load_settings(paths))
    _log(paths, slug, f"motore={engine}")
    if existing and existing.get("engine", "standard") != engine:
        # Ambiente creato con l'altro motore: layout diverso, non si
        # mescola. Cambiare = rimuovere e reinstallare (dati interni
        # del programma persi, documenti nelle cartelle personali no).
        raise FriendlyError(
            "Questo programma è già installato con l'altra modalità.",
            "Per cambiarla, rimuovilo da «Programmi Windows» e "
            "installalo di nuovo: i documenti nelle tue cartelle "
            "restano dove sono.")
    if engine == "standard" and not wine:
        raise translate_error("wine-missing")
    if engine == "gioco" and not which("umu-run"):
        if explicit_engine:
            raise translate_error("umu-missing")
        _log(paths, slug, "umu-run assente: gioco in modalità normale")
        engine = "standard"
        if not wine:
            raise translate_error("wine-missing")
    if assessment["specific"] and assessment["light"] in ("yellow", "red") \
            and confirm_compat is not None:
        title, text = compat_dialog_text(name, assessment)
        if not confirm_compat(title, text, assessment["light"]):
            raise translate_error("cancelled")
        allow_network_recipes = True    # ha visto l'avviso e continua

    if not trust_acknowledged(paths):
        if confirm_trust is not None and not confirm_trust():
            raise translate_error("cancelled")
        paths.base.mkdir(parents=True, exist_ok=True)
        paths.trust_file.write_text(
            datetime.now().isoformat(timespec="seconds"), encoding="utf-8")

    first_time = not paths.prepared_file.exists()
    say("Sto preparando il programma Windows…"
        + (" La prima volta può richiedere qualche minuto."
           if first_time else ""))
    try:
        if engine == "gioco":
            # GE-Proton include già DXVK/VKD3D-Proton/font/codec: niente
            # preparazione Wine, niente copie grafiche di sistema sopra.
            try:
                (ensure_proton or ensure_ge_proton)(paths, progress=say)
            except FriendlyError:
                if explicit_engine:
                    raise
                # Offline/download fallito: il gioco si installa lo
                # stesso in modalità normale, con avviso umano.
                _log(paths, slug, "supporto giochi non scaricato: "
                                  "ripiego in modalità normale")
                say("Supporto giochi non disponibile ora: installo "
                    "in modalità normale.")
                engine = "standard"
                if not wine:
                    raise translate_error("wine-missing")
                prepare_prefix(paths, prefix, slug, run=run, which=which)
            else:
                prefix.mkdir(parents=True, exist_ok=True)
        else:
            prepare_prefix(paths, prefix, slug, run=run, which=which)
        paths.base.mkdir(parents=True, exist_ok=True)
        paths.prepared_file.touch()
        # Strati in ordine: ricetta curata (eccezione) + dipendenze
        # dedotte dall'analisi statica + correzioni già imparate per
        # questo programma (reinstallazione/aggiornamento). Tutto in
        # silenzio, con log; i download sono coperti dall'avviso di
        # fiducia una tantum o dall'avviso compatibilità accettato.
        allow_network = allow_network_recipes or trust_acknowledged(paths)
        learned_fixes = list((existing or {}).get("learned_fixes", [])) \
            if reinstall else []
        if engine == "gioco":
            # Solo variabili d'ambiente dalla ricetta: winetricks/DLL di
            # sistema non si mescolano col prefix Proton.
            recipe_env = {}
            for action in (assessment["recipe"] or {}).get("actions", []):
                if action.get("type") == "env":
                    recipe_env.update(
                        {str(k): str(v) for k, v in
                         action.get("vars", {}).items()
                         if re.fullmatch(r"[A-Z_][A-Z0-9_]*", str(k))})
            _log(paths, slug, "gioco: ricetta limitata a env "
                              f"{recipe_env}; DXVK/VKD3D inclusi in "
                              "GE-Proton, nessuna copia di sistema")
            env = _umu_env(paths, prefix, slug, recipe_env)
        else:
            env = _wine_env(paths, prefix,
                            (existing or {}).get("env")
                            if reinstall else None)
            recipe_env = apply_recipe(
                paths, prefix, slug, assessment["recipe"], env,
                allow_network=allow_network, run=run, which=which)
            extra_actions = analysis_actions(analysis) + learned_fixes
            if extra_actions:
                apply_recipe(paths, prefix, slug,
                             {"id": "analisi-e-apprendimento",
                              "actions": extra_actions},
                             env, allow_network=allow_network,
                             run=run, which=which)
            env = _wine_env(paths, prefix, recipe_env)

        say(f"Sto installando {name}… Segui le indicazioni del "
            "programma, se compaiono.")
        if engine == "gioco":
            cmd = [which("umu-run"), str(source)]
            # Niente auto-guarigione winetricks nel prefix Proton.
            result = _run_logged(paths, slug, cmd, env, run=run)
            healed = []
        elif source.suffix.lower() == ".msi":
            msiexec = which("msiexec")
            cmd = [msiexec, "/i", str(source)] if msiexec \
                else [wine, "msiexec", "/i", str(source)]
            result, healed = run_with_self_healing(
                paths, prefix, slug, cmd, env,
                allow_network=allow_network, progress=say, run=run,
                which=which)
        else:
            cmd = [wine, str(source)]
            result, healed = run_with_self_healing(
                paths, prefix, slug, cmd, env,
                allow_network=allow_network, progress=say, run=run,
                which=which)
        for fix in healed:
            if fix not in learned_fixes:
                learned_fixes.append(fix)

        say("Quasi fatto: sto creando l'icona nel menu e sul desktop…")
        root = prefix_root(prefix, engine)
        detected = detect_installed_app(root, name)
        if detected is None and engine == "standard":
            # Alcuni installer avviano un processo figlio e si chiudono
            # subito: aspetta che l'ambiente si quieti e riprova, senza
            # penalizzare chi lascia il programma già aperto (in quel
            # caso il rilevamento sopra è già riuscito).
            wineserver = which("wineserver")
            if wineserver:
                try:
                    run([wineserver, "-w"], env=env, capture_output=True,
                        text=True, timeout=60, check=False)
                except (OSError, subprocess.TimeoutExpired):
                    pass
                detected = detect_installed_app(root, name)
        if detected is None and result.returncode == 0 \
                and source.suffix.lower() == ".exe":
            # Nessun installer vero: è un programma "portatile" che si
            # avvia così com'è. Lo copiamo nel suo ambiente e via.
            portable_dir = root / "drive_c" / "TushiOS"
            portable_dir.mkdir(parents=True, exist_ok=True)
            portable = portable_dir / source.name
            shutil.copy2(source, portable)
            detected = (portable, name)
            _log(paths, slug, "programma portatile: copiato e pronto")
        if detected is None:
            detail = (result.stdout or "") + (result.stderr or "")
            raise translate_error("installer-failed", detail)
        exe, detected_name = detected
        if detected_name and slugify(detected_name) != "programma-windows":
            name = detected_name
        icon = extract_icon(paths, slug, exe, run=run, which=which)
        if reinstall and existing.get("desktop_file"):
            # Via la vecchia icona sul desktop: niente doppioni se il
            # nome rilevato è cambiato con la nuova versione.
            Path(existing["desktop_file"]).unlink(missing_ok=True)
        menu_file, desktop_file = write_shortcuts(
            paths, slug, name, icon, run=run, which=which)
    except FriendlyError:
        if not reinstall:      # un aggiornamento fallito non distrugge
            shutil.rmtree(prefix, ignore_errors=True)   # la vecchia app
        raise
    except OSError as exc:
        if not reinstall:
            shutil.rmtree(prefix, ignore_errors=True)
        kind = "disk-full" if exc.errno == errno.ENOSPC else "generic"
        _log(paths, slug, f"errore di sistema: {exc}")
        raise translate_error(kind, str(exc)) from exc

    entry = {
        "slug": slug,
        "name": name,
        "exe": str(exe),
        "prefix": str(prefix),
        "source": source.name,
        "installed_at": datetime.now().isoformat(timespec="seconds"),
        "size_bytes": dir_size(prefix),
        "icon": icon,
        "menu_file": str(menu_file),
        "desktop_file": str(desktop_file),
        # Apprendimento locale (mai inviato da nessuna parte): semaforo,
        # ricetta, analisi e correzioni che hanno funzionato, riusati a
        # reinstallazione/aggiornamento e a ogni avvio.
        "compat": {"light": assessment["light"],
                   "tested": assessment["tested"],
                   "recipe": (assessment["recipe"] or {}).get("id")},
        "env": recipe_env,
        "engine": engine,
        "learned_fixes": learned_fixes,
        "analysis": analysis,
    }
    registry = load_registry(paths)      # ricarica: niente scritture perse
    registry["apps"][slug] = entry
    save_registry(paths, registry)
    _log(paths, slug, f"installato: {name} -> {exe}")
    say(f"{name} è pronto: lo trovi nel menu e sul desktop.")
    return entry


def find_app(paths: Paths, slug_or_name: str) -> dict | None:
    apps = load_registry(paths)["apps"]
    if slug_or_name in apps:
        return apps[slug_or_name]
    wanted = slugify(slug_or_name)
    for slug, entry in apps.items():
        if slugify(entry.get("name", "")) == wanted:
            return entry
    return None


def launch_app(slug_or_name: str, paths: Paths, run=subprocess.run,
               which=shutil.which) -> dict:
    """Avvia il programma nel suo ambiente; errori tradotti, log dettagliati."""
    entry = find_app(paths, slug_or_name)
    if entry is None:
        raise translate_error("unknown-app")
    slug = entry["slug"]
    exe, prefix = Path(entry["exe"]), Path(entry["prefix"])
    if not exe.is_file() or not prefix.is_dir():
        _log(paths, slug, f"avvio impossibile: exe={exe} prefix={prefix}")
        raise translate_error("app-missing")
    engine = entry.get("engine", "standard")
    if engine == "gioco":
        if not which("umu-run"):
            raise translate_error("umu-missing")
        if not ge_proton_installed(paths):
            # Niente download silenzioso da 600 MB al clic sull'icona.
            raise translate_error("proton-missing")
        env = _umu_env(paths, prefix, slug, entry.get("env"))
        try:
            result = _run_logged(paths, slug,
                                 [which("umu-run"), str(exe)], env,
                                 run=run)
            healed = []
        except OSError as exc:
            _log(paths, slug, f"avvio gioco fallito: {exc}")
            raise translate_error("launch-failed", str(exc)) from exc
        if result.returncode != 0:
            detail = (result.stdout or "") + (result.stderr or "")
            raise translate_error("launch-failed", detail)
        return entry
    wine = which("wine")
    if not wine:
        raise translate_error("wine-missing")
    env = _wine_env(paths, prefix, entry.get("env"))
    try:
        # Auto-guarigione anche al primo avvio: componente mancante ->
        # correzione nota -> riprova, senza errori tecnici all'utente.
        result, healed = run_with_self_healing(
            paths, prefix, slug, [wine, str(exe)], env,
            allow_network=trust_acknowledged(paths),
            run=run, which=which)
    except OSError as exc:
        _log(paths, slug, f"avvio fallito: {exc}")
        raise translate_error("launch-failed", str(exc)) from exc
    if healed:                          # ricorda cosa ha funzionato
        registry = load_registry(paths)
        stored = registry["apps"].get(slug)
        if stored is not None:
            fixes = stored.setdefault("learned_fixes", [])
            for fix in healed:
                if fix not in fixes:
                    fixes.append(fix)
            save_registry(paths, registry)
            entry = stored
    if result.returncode != 0:
        detail = (result.stdout or "") + (result.stderr or "")
        raise translate_error("launch-failed", detail)
    return entry


def remove_app(slug_or_name: str, paths: Paths, run=subprocess.run,
               which=shutil.which) -> dict:
    """Rimozione pulita e tollerante: anche se l'utente ha già cancellato
    a mano cartelle o icone, non deve restare niente in giro né errori."""
    entry = find_app(paths, slug_or_name)
    if entry is None:
        raise translate_error("unknown-app")
    slug = entry["slug"]
    # Se il programma è ancora aperto, chiudi il suo ambiente prima di
    # cancellarlo: niente file bloccati né processi orfani.
    wineserver = which("wineserver")
    if wineserver and entry.get("prefix") \
            and entry.get("engine", "standard") == "standard":
        try:
            run([wineserver, "-k"],
                env=_wine_env(paths, Path(entry["prefix"])),
                capture_output=True, text=True, timeout=15, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
    shutil.rmtree(entry.get("prefix", ""), ignore_errors=True)
    for key in ("menu_file", "desktop_file"):
        try:
            Path(entry[key]).unlink(missing_ok=True)
        except (KeyError, OSError):
            pass
    # Icona estratta (solo se è un file nostro, non un nome di tema).
    icon = entry.get("icon", "")
    if icon and Path(icon).is_absolute() \
            and paths.icons_dir in Path(icon).parents:
        Path(icon).unlink(missing_ok=True)
    registry = load_registry(paths)
    registry["apps"].pop(slug, None)
    save_registry(paths, registry)
    _log(paths, slug, f"rimosso: {entry.get('name', slug)}")
    return entry


def check_report(paths: Paths, which=shutil.which) -> list[str]:
    lines = [f"{APP_NAME} {VERSION}"]
    lines.append("Supporto programmi Windows: "
                 + ("pronto" if which("wine") else
                    "non ancora installato su questo computer"))
    lines.append("Sincronizzazione veloce (ntsync): "
                 + ("attiva" if Path("/dev/ntsync").exists()
                    else "non attiva su questo computer"))
    status = proton_status(paths, which=which)
    lines.append("Supporto giochi avanzato: "
                 + (f"pronto ({GE_PROTON_VERSION})" if status["installed"]
                    else "da scaricare (circa 600 MB, una sola volta) "
                         "dalla finestra Programmi Windows"))
    if status["blocked_found"]:
        lines.append("Attenzione: trovata una versione del supporto "
                     "giochi ritirata e non sicura ("
                     + ", ".join(status["blocked_found"])
                     + "): non verrà usata.")
    lines.append(f"Ricette di compatibilità: {len(load_recipes(paths))}")
    lines.append(f"Programmi installati: {len(list_apps(paths))}")
    lines.append(f"Dati: {paths.base}")
    return lines


# ------------------------------------------------------------------ GUI
def _load_qt():
    try:
        from PyQt6 import QtCore, QtGui, QtWidgets
    except ImportError:
        return None
    return QtCore, QtGui, QtWidgets


def _gui_unavailable() -> int:
    print("L'interfaccia grafica non è disponibile su questo computer. "
          "Puoi comunque usare: tushios-windows install <file.exe>",
          file=sys.stderr)
    return 2


def _show_friendly_error(QtWidgets, error: FriendlyError) -> None:
    box = QtWidgets.QMessageBox()
    box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
    box.setWindowTitle(APP_NAME)
    box.setText(error.title)
    box.setInformativeText(error.advice)
    box.exec()


def _ask_trust(QtWidgets) -> bool:
    box = QtWidgets.QMessageBox()
    box.setIcon(QtWidgets.QMessageBox.Icon.Information)
    box.setWindowTitle(APP_NAME)
    box.setText("Prima di iniziare")
    box.setInformativeText(TRUST_TEXT + "\n\nVuoi continuare?")
    box.setStandardButtons(
        QtWidgets.QMessageBox.StandardButton.Yes
        | QtWidgets.QMessageBox.StandardButton.No)
    box.setDefaultButton(QtWidgets.QMessageBox.StandardButton.Yes)
    return box.exec() == QtWidgets.QMessageBox.StandardButton.Yes


def _ask_compat(QtWidgets, title: str, text: str, light: str) -> bool:
    """Dialogo semaforo giallo/rosso: italiano semplice, alternativa
    suggerita, mai un blocco (sul rosso il default è Annulla)."""
    box = QtWidgets.QMessageBox()
    box.setIcon(QtWidgets.QMessageBox.Icon.Warning
                if light == "red"
                else QtWidgets.QMessageBox.Icon.Information)
    box.setWindowTitle(APP_NAME)
    box.setText(title)
    box.setInformativeText(text)
    box.setStandardButtons(
        QtWidgets.QMessageBox.StandardButton.Yes
        | QtWidgets.QMessageBox.StandardButton.No)
    box.setDefaultButton(
        QtWidgets.QMessageBox.StandardButton.No if light == "red"
        else QtWidgets.QMessageBox.StandardButton.Yes)
    return box.exec() == QtWidgets.QMessageBox.StandardButton.Yes


def run_gui_install(source: Path, paths: Paths) -> int:
    """Doppio clic su .exe/.msi: finestra di progresso semplice, in italiano."""
    qt = _load_qt()
    if qt is None:
        return _gui_unavailable()
    QtCore, _QtGui, QtWidgets = qt
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    if source.suffix.lower() not in SUPPORTED_EXT or not source.is_file() \
            or not (shutil.which("wine") or shutil.which("umu-run")):
        kind = "unsupported" if source.suffix.lower() not in SUPPORTED_EXT \
            else "file-missing" if not source.is_file() else "wine-missing"
        _show_friendly_error(QtWidgets, translate_error(kind))
        return 1
    if not trust_acknowledged(paths) and not _ask_trust(QtWidgets):
        return 1
    # Semaforo: dialogo solo per giallo/rosso specifico, sul thread GUI.
    assessment = assess_compatibility(source, paths)
    compat_answer = [True]
    if assessment["specific"] and assessment["light"] in ("yellow", "red"):
        title, text = compat_dialog_text(human_name(source.name),
                                         assessment)
        compat_answer[0] = _ask_compat(QtWidgets, title, text,
                                       assessment["light"])
        if not compat_answer[0]:
            return 1
    dialog = QtWidgets.QProgressDialog(
        "Sto preparando il programma Windows…", None, 0, 0)
    dialog.setWindowTitle(APP_NAME)
    dialog.setCancelButton(None)
    dialog.setMinimumWidth(420)
    dialog.show()

    class Worker(QtCore.QThread):
        progress = QtCore.pyqtSignal(str)
        done = QtCore.pyqtSignal(object)
        failed = QtCore.pyqtSignal(object)

        def run(self):  # noqa: N802 - nome imposto da Qt
            try:
                entry = install_app(
                    source, paths,
                    progress=self.progress.emit,
                    confirm_trust=lambda: True,  # già chiesto sopra
                    # Il dialogo semaforo va mostrato sul thread GUI:
                    # qui lo chiediamo prima, sotto, e passiamo l'esito.
                    confirm_compat=lambda t, x, light: compat_answer[0])
                self.done.emit(entry)
            except FriendlyError as exc:
                self.failed.emit(exc)

    worker = Worker()
    outcome: dict = {}
    worker.progress.connect(dialog.setLabelText)

    def on_done(entry):
        outcome["entry"] = entry
        dialog.close()

    def on_failed(error):
        outcome["error"] = error
        dialog.close()

    worker.done.connect(on_done)
    worker.failed.connect(on_failed)
    worker.start()
    app.exec()
    worker.wait()
    if "error" in outcome:
        _show_friendly_error(QtWidgets, outcome["error"])
        return 1
    entry = outcome.get("entry", {})
    QtWidgets.QMessageBox.information(
        None, APP_NAME,
        f"{entry.get('name', 'Il programma')} è pronto: lo trovi nel "
        "menu Start e sul desktop, come su Windows.")
    return 0


def run_gui(paths: Paths) -> int:
    """Finestra «Programmi Windows»: elenco, Avvia, Rimuovi, Installa."""
    qt = _load_qt()
    if qt is None:
        return _gui_unavailable()
    QtCore, QtGui, QtWidgets = qt
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    if ui is not None:
        ui.apply_app(app, "tushios-windows", APP_NAME,
                     icon_name="tushios-windows")

    window = QtWidgets.QWidget()
    window.setWindowTitle(APP_NAME)
    window.resize(720, 520)
    window.setObjectName("tushiosBody")
    # Revamp: componenti tushios_ui condivisi (niente stylesheet locale).
    layout = QtWidgets.QVBoxLayout(window)

    layout.setContentsMargins(24, 20, 24, 20)
    layout.setSpacing(12)
    if ui is not None:
        layout.addWidget(ui.header(
            "Programmi Windows",
            "I programmi Windows che hai installato: avviali o "
            "rimuovili con un clic, senza pensieri. Zero gergo tecnico.",
            icon_name="tushios-windows",
            pills=[("Isolati dal resto del sistema", "info")]))
        # Drop-zone revamp: trascina qui il .exe/.msi scaricato dal
        # sito ufficiale; stessa installazione guidata del pulsante.
        def _on_drop(paths):
            if paths:
                run_gui_install(Path(paths[0]), paths_obj)
                refresh()
        paths_obj = paths
        layout.addWidget(ui.drop_zone(
            "Trascina qui un programma Windows (.exe o .msi)",
            "Scaricalo solo dal sito ufficiale del programma: "
            "pensiamo noi al resto.", _on_drop))
    else:
        header = QtWidgets.QLabel("Programmi Windows")
        header.setObjectName("titolo")
        layout.addWidget(header)

    listing = QtWidgets.QListWidget()
    listing.setIconSize(QtCore.QSize(40, 40))
    listing.setAccessibleName("Elenco dei programmi Windows installati")
    layout.addWidget(listing)

    empty = QtWidgets.QLabel(
        "Non hai ancora installato programmi Windows.\n"
        "Scarica un programma dal suo sito ufficiale e fai doppio clic "
        "sul file .exe o .msi: pensiamo noi al resto.")
    empty.setWordWrap(True)
    empty.setObjectName("tushiosMuted")
    layout.addWidget(empty)

    # Supporto giochi avanzato (GE-Proton pinnato): un pulsante, niente
    # scelte tecniche né versioni da scegliere (la ritirata non esiste).
    games_label = QtWidgets.QLabel()
    games_label.setWordWrap(True)
    games_label.setObjectName("tushiosMuted")
    layout.addWidget(games_label)
    games_row = QtWidgets.QHBoxLayout()
    games_btn = QtWidgets.QPushButton()
    games_check = (ui.toggle(
        "Usa il supporto giochi avanzato per i nuovi giochi")
        if ui is not None else QtWidgets.QCheckBox(
        "Usa il supporto giochi avanzato per i nuovi giochi"))
    games_row.addWidget(games_btn)
    games_row.addWidget(games_check)
    layout.addLayout(games_row)

    def refresh_games() -> None:
        status = proton_status(paths)
        games_check.setChecked(
            load_settings(paths)["game_mode"] != "never")
        if status["installed"]:
            games_label.setText(
                "Supporto giochi avanzato: pronto. I nuovi giochi lo "
                "usano da soli; è disponibile anche per i giochi Steam "
                "(Proprietà del gioco → Compatibilità, dopo aver "
                "riavviato Steam).")
            games_btn.setText("Supporto giochi pronto")
            games_btn.setEnabled(False)
        else:
            games_label.setText(
                "Giochi Windows impegnativi? Il supporto giochi "
                "avanzato li fa girare meglio. Si scarica una sola "
                "volta (circa 600 MB) e poi pensiamo noi a tutto.")
            games_btn.setText("Scarica il supporto giochi (circa 600 MB)")
            games_btn.setEnabled(True)
        if status["blocked_found"]:
            games_label.setText(games_label.text() + " Nota: sul "
                                "computer c'è una vecchia versione "
                                "ritirata del supporto giochi: non "
                                "verrà usata.")

    def on_games_check(checked: bool) -> None:
        settings = load_settings(paths)
        settings["game_mode"] = "auto" if checked else "never"
        save_settings(paths, settings)

    def on_games_download() -> None:
        dialog = QtWidgets.QProgressDialog(
            "Scarico il supporto giochi avanzato…", None, 0, 0, window)
        dialog.setWindowTitle(APP_NAME)
        dialog.setCancelButton(None)
        dialog.setMinimumWidth(420)
        dialog.show()

        class GamesWorker(QtCore.QThread):
            progress = QtCore.pyqtSignal(str)
            failed = QtCore.pyqtSignal(object)

            def run(self):  # noqa: N802
                try:
                    ensure_ge_proton(paths, progress=self.progress.emit)
                except FriendlyError as exc:
                    self.failed.emit(exc)

        worker = GamesWorker()
        worker.progress.connect(dialog.setLabelText)
        worker.failed.connect(
            lambda exc: (dialog.close(),
                         _show_friendly_error(QtWidgets, exc),
                         refresh_games()))
        worker.finished.connect(
            lambda: (dialog.close(), refresh_games()))
        worker.start()
        window._games_worker = worker   # niente GC durante il download

    games_btn.clicked.connect(on_games_download)
    games_check.toggled.connect(on_games_check)
    refresh_games()

    buttons = QtWidgets.QHBoxLayout()
    install_btn = QtWidgets.QPushButton("Installa un programma Windows…")
    install_btn.setObjectName("tushiosPrimary")
    launch_btn = QtWidgets.QPushButton("Avvia")
    remove_btn = QtWidgets.QPushButton("Rimuovi")
    for btn in (install_btn, launch_btn, remove_btn):
        buttons.addWidget(btn)
    layout.addLayout(buttons)

    def selected() -> dict | None:
        item = listing.currentItem()
        return item.data(QtCore.Qt.ItemDataRole.UserRole) if item else None

    def refresh() -> None:
        listing.clear()
        apps = list_apps(paths)
        for entry in apps:
            icon = entry.get("icon", FALLBACK_ICON)
            qicon = QtGui.QIcon(icon) if Path(icon).is_absolute() \
                else QtGui.QIcon.fromTheme(icon)
            item = QtWidgets.QListWidgetItem(
                qicon,
                f"{entry.get('name', '')}\n"
                f"Installato il {format_date(entry.get('installed_at',''))}"
                f"  ·  {format_size(entry.get('size_bytes', 0))}"
                + ("  ·  Modalità gioco"
                   if entry.get("engine") == "gioco" else ""))
            item.setData(QtCore.Qt.ItemDataRole.UserRole, entry)
            listing.addItem(item)
        empty.setVisible(not apps)
        listing.setVisible(bool(apps))
        has = bool(apps)
        launch_btn.setEnabled(has)
        remove_btn.setEnabled(has)
        if apps:
            listing.setCurrentRow(0)

    def on_launch() -> None:
        entry = selected()
        if not entry:
            return
        # Processo separato: la finestra resta libera, gli errori
        # tornano tradotti dal comando launch.
        try:
            subprocess.Popen(["tushios-windows", "launch", entry["slug"]])
        except OSError:
            _show_friendly_error(QtWidgets,
                                 translate_error("launch-failed"))

    def on_remove() -> None:
        entry = selected()
        if not entry:
            return
        answer = QtWidgets.QMessageBox.question(
            window, APP_NAME,
            f"Vuoi rimuovere {entry.get('name', 'questo programma')}?\n\n"
            "Spariranno il programma e le sue icone. I documenti che hai "
            "creato e salvato nelle tue cartelle restano dove sono.")
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        try:
            remove_app(entry["slug"], paths)
        except FriendlyError as exc:
            _show_friendly_error(QtWidgets, exc)
        refresh()

    def on_install() -> None:
        chosen, _ = QtWidgets.QFileDialog.getOpenFileName(
            window, "Scegli il programma Windows da installare",
            str(Path.home() / "Downloads"),
            "Programmi Windows (*.exe *.msi)")
        if chosen:
            run_gui_install(Path(chosen), paths)
            refresh()

    install_btn.clicked.connect(on_install)
    launch_btn.clicked.connect(on_launch)
    remove_btn.clicked.connect(on_remove)
    listing.itemDoubleClicked.connect(lambda _item: on_launch())
    refresh()
    window.show()
    return app.exec()


# ------------------------------------------------------------------ CLI
def _has_display() -> bool:
    return bool(os.environ.get("DISPLAY")
                or os.environ.get("WAYLAND_DISPLAY"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tushios-windows",
        description="Programmi Windows su TushiOS, senza terminale "
                    "e senza gergo tecnico.")
    parser.add_argument("--check", action="store_true",
                        help="controllo rapido e uscita")
    parser.add_argument("--version", action="store_true",
                        help="mostra la versione")
    sub = parser.add_subparsers(dest="command")
    p_install = sub.add_parser("install", help="installa un .exe/.msi")
    p_install.add_argument("file")
    p_install.add_argument("--gioco", action="store_true",
                           help="installa in modalità gioco (supporto "
                                "giochi avanzato)")
    p_install.add_argument("--normale", action="store_true",
                           help="installa in modalità normale")
    p_install.add_argument("--yes", action="store_true",
                           help="niente finestra né avviso di fiducia "
                                "(script e test automatici)")
    p_launch = sub.add_parser("launch", help="avvia un programma installato")
    p_launch.add_argument("app")
    p_remove = sub.add_parser("remove", help="rimuove un programma")
    p_remove.add_argument("app")
    p_remove.add_argument("--yes", action="store_true",
                          help="niente conferma (script e test automatici)")
    p_list = sub.add_parser("list", help="elenco dei programmi installati")
    p_list.add_argument("--json", action="store_true")
    p_giochi = sub.add_parser(
        "giochi", help="supporto giochi avanzato (GE-Proton pinnato)")
    p_giochi.add_argument("azione",
                          choices=("stato", "scarica", "rimuovi"))
    p_giochi.add_argument("--yes", action="store_true",
                          help="niente conferma (script e test)")
    args = parser.parse_args(argv)
    paths = default_paths()

    if args.version:
        print(f"tushios-windows {VERSION}")
        return 0
    if args.check:
        print("\n".join(check_report(paths)))
        return 0
    try:
        if args.command == "install":
            source = Path(args.file)
            if not args.yes and _has_display() and _load_qt() is not None:
                return run_gui_install(source, paths)
            confirm = (lambda: True) if args.yes else None
            if not args.yes and sys.stdin.isatty() \
                    and not trust_acknowledged(paths):
                def confirm() -> bool:
                    print(TRUST_TEXT)
                    return input("Vuoi continuare? [s/N] ") \
                        .strip().lower() in ("s", "si", "sì", "y", "yes")
            confirm_compat = None
            if not args.yes and sys.stdin.isatty():
                def confirm_compat(title, text, light) -> bool:
                    print(f"{title}\n{text}")
                    return input("Provo comunque? [s/N] ") \
                        .strip().lower() in ("s", "si", "sì", "y", "yes")
            entry = install_app(
                source, paths, progress=print, confirm_trust=confirm,
                confirm_compat=confirm_compat,
                engine="gioco" if args.gioco else
                "standard" if args.normale else None)
            print(f"Fatto: {entry['name']} è nel menu e sul desktop.")
            return 0
        if args.command == "launch":
            entry = launch_app(args.app, paths)
            print(f"{entry['name']} si è chiuso.")
            return 0
        if args.command == "remove":
            entry = find_app(paths, args.app)
            if entry is None:
                raise translate_error("unknown-app")
            if not args.yes and sys.stdin.isatty():
                answer = input(
                    f"Rimuovere {entry['name']} e le sue icone? [s/N] ")
                if answer.strip().lower() not in ("s", "si", "sì", "y"):
                    print("Nessuna modifica.")
                    return 1
            elif not args.yes and _has_display() and _load_qt() is not None:
                # Azione "Disinstalla" dal menu Start: conferma grafica,
                # mai rimozione silenziosa da un clic destro.
                QtWidgets = _load_qt()[2]
                app = QtWidgets.QApplication.instance() \
                    or QtWidgets.QApplication(sys.argv)
                answer = QtWidgets.QMessageBox.question(
                    None, APP_NAME,
                    f"Vuoi rimuovere {entry['name']}?\n\n"
                    "Spariranno il programma e le sue icone. I documenti "
                    "che hai creato e salvato nelle tue cartelle restano "
                    "dove sono.")
                if answer != QtWidgets.QMessageBox.StandardButton.Yes:
                    return 1
            removed = remove_app(args.app, paths)
            print(f"{removed['name']} rimosso.")
            return 0
        if args.command == "giochi":
            if args.azione == "stato":
                status = proton_status(paths)
                print(f"Supporto giochi avanzato: "
                      f"{GE_PROTON_VERSION} "
                      + ("pronto" if status["installed"] else
                         "da scaricare (circa 600 MB, una sola volta)"))
                print("Collegato a Steam: "
                      + ("sì" if status["steam_linked"] else "no"))
                if status["blocked_found"]:
                    print("Versione ritirata trovata e ignorata: "
                          + ", ".join(status["blocked_found"]))
                return 0
            if args.azione == "scarica":
                ensure_ge_proton(paths, progress=print)
                print("Fatto: i nuovi giochi useranno il supporto "
                      "giochi avanzato.")
                return 0
            if not args.yes and sys.stdin.isatty():
                answer = input("Rimuovere il supporto giochi avanzato? "
                               "I giochi installati restano, ma non "
                               "partiranno finché non lo riscarichi. "
                               "[s/N] ")
                if answer.strip().lower() not in ("s", "si", "sì", "y"):
                    print("Nessuna modifica.")
                    return 1
            print("Supporto giochi rimosso." if remove_ge_proton(paths)
                  else "Il supporto giochi non era scaricato.")
            return 0
        if args.command == "list":
            apps = list_apps(paths)
            if args.json:
                print(json.dumps(apps, ensure_ascii=False, indent=2))
            elif not apps:
                print("Nessun programma Windows installato. "
                      "Fai doppio clic su un file .exe o .msi per "
                      "installarne uno.")
            else:
                for entry in apps:
                    print(f"{entry['name']}  ·  installato il "
                          f"{format_date(entry.get('installed_at', ''))}"
                          f"  ·  {format_size(entry.get('size_bytes', 0))}"
                          f"  ·  avvia con: tushios-windows launch "
                          f"{entry['slug']}")
            return 0
    except FriendlyError as exc:
        if args.command == "launch" and _has_display() \
                and _load_qt() is not None:
            _show_friendly_error(_load_qt()[2], exc)
        print(f"{exc.title} {exc.advice}", file=sys.stderr)
        return 1
    # Nessun comando: la finestra «Programmi Windows».
    if _has_display():
        return run_gui(paths)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
