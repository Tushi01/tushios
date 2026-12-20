#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ripristina il desktop: layout TushiOS (stile Windows 11) da capo.

Logica pura, senza GUI e senza Qt: la usa tushios-recovery.py, la
testano tests/test_kde_reset.py con HOME temporanea e skel finto.

Cosa fa, in ordine:
1. copia di sicurezza con data/ora delle configurazioni del desktop
   dell'utente in ~/.local/share/tushios-recovery/desktop-backups/;
2. reset copiando le configurazioni predefinite da /etc/skel/.config
   (le stesse di un utente nuovo: barra in basso, menu Start, tema);
3. il backup si può rimettere quando si vuole (e anche quel
   ripristino salva prima lo stato attuale: sempre reversibile).

Regole non negoziabili:
- MAI root: sono file dell'utente, si toccano solo da utente normale
  (niente pkexec, niente helper privilegiato per questo flusso);
- solo l'elenco chiuso KDE_CONFIG_ENTRIES dentro ~/.config: documenti,
  foto e configurazioni delle altre app non vengono mai toccati;
- se qualcosa va storto a metà, si rimette il backup e si segnala
  l'errore in italiano semplice, mai un desktop a metà in silenzio.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

SKEL_CONFIG = Path("/etc/skel/.config")
BACKUPS_REL = Path(".local/share/tushios-recovery/desktop-backups")
MANIFEST_NAME = "manifest.json"
MANIFEST_VERSION = 1

# Elenco chiuso delle configurazioni del desktop (relative a
# ~/.config). Layout/pannello, tema, finestre, scorciatoie, mouse,
# blocco schermo, risparmio energetico, attività. NON le app
# (dolphinrc, konsolerc, mimeapps.list, autostart...): ripristinare
# il desktop non deve azzerare le preferenze dei programmi.
KDE_CONFIG_ENTRIES = (
    "plasma-org.kde.plasma.desktop-appletsrc",  # pannello, widget, sfondo
    "plasmashellrc",
    "plasmarc",
    "kdeglobals",          # tema, colori, caratteri
    "kdedefaults",         # cartella: valori predefiniti del tema
    "kwinrc",              # finestre ed effetti
    "kwinrulesrc",         # regole finestre personalizzate
    "kglobalshortcutsrc",  # scorciatoie da tastiera
    "kcminputrc",          # mouse/touchpad
    "breezerc",
    "kscreenlockerrc",
    "powerdevilrc",
    "kactivitymanagerdrc",
    "gtk-3.0/settings.ini",  # tema coerente per le app GTK
    "gtk-4.0/settings.ini",
)
# Senza questi nello skel il reset non ha senso: meglio fermarsi
# prima di toccare qualunque cosa.
CORE_ENTRIES = (
    "plasma-org.kde.plasma.desktop-appletsrc",
    "kdeglobals",
    "kwinrc",
)


class DesktopResetError(Exception):
    """Errore con codice stabile: la GUI lo traduce in italiano."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.code = code
        self.detail = detail


@dataclass
class BackupInfo:
    path: Path
    created: datetime | None
    entries: dict = field(default_factory=dict)  # rel -> {present, type...}
    kind: str = "reset"  # reset | pre-restore


@dataclass
class ResetResult:
    backup: BackupInfo
    copied: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)


# ------------------------------------------------------------ testi umani
def confirm_reset_text() -> str:
    return (
        "Vuoi riportare il desktop com'era all'inizio?\n\n"
        "Barra delle applicazioni, menu Start, tema, sfondo e "
        "scorciatoie tornano alle impostazioni originali di TushiOS "
        "(quelle in stile Windows 11).\n\n"
        "Cosa succede:\n"
        "• I tuoi file personali (documenti, foto, musica) NON "
        "vengono toccati.\n"
        "• I programmi installati restano tutti.\n"
        "• Prima di iniziare salvo una copia del desktop com'è "
        "adesso: se cambi idea, puoi rimetterlo com'era da questa "
        "stessa finestra, con «Recupera il desktop precedente».\n"
        "• Il desktop sparirà per qualche secondo e poi ricomparirà "
        "con il nuovo aspetto: è normale. Le finestre aperte "
        "restano aperte.\n\n"
        "Per vedere tutto al completo potrebbe servire uscire e "
        "rientrare nella sessione."
    )


def confirm_restore_text(backup: BackupInfo, now: datetime | None = None,
                         human_date=None) -> str:
    quando = ""
    if backup.created is not None:
        quando = (human_date(backup.created, now) if human_date
                  else backup.created.strftime("%d/%m/%Y, ore %H:%M"))
    return (
        f"Vuoi rimettere il desktop salvato {quando}?\n\n"
        "Barra, menu Start, tema e scorciatoie tornano com'erano in "
        "quella copia.\n\n"
        "• I tuoi file personali NON vengono toccati.\n"
        "• Anche adesso salvo prima una copia del desktop attuale: "
        "puoi tornare indietro anche da questo recupero.\n"
        "• Il desktop sparirà per qualche secondo e poi ricomparirà: "
        "è normale."
    )


def desktop_error_text(code: str, detail: str = "") -> tuple[str, str]:
    known = {
        "root": (
            "Non da amministratore",
            "Il desktop si ripristina dal tuo utente normale, non da "
            "amministratore: così i file restano tuoi. Apri "
            "«Ripristina TushiOS» dal menu, senza password."),
        "skel-missing": (
            "Impostazioni originali non trovate",
            "Non trovo le impostazioni originali del desktop di "
            "TushiOS su questo computer, quindi non ho toccato "
            "nulla. Il desktop è rimasto com'era."),
        "home-missing": (
            "Cartella utente non trovata",
            "Non trovo la tua cartella personale, quindi non ho "
            "toccato nulla."),
        "backup-failed": (
            "Copia di sicurezza non riuscita",
            "Non sono riuscito a salvare la copia del desktop "
            "attuale, quindi mi sono fermato prima di modificare "
            "qualcosa. Controlla di avere spazio libero sul disco "
            "e riprova."),
        "reset-failed": (
            "Ripristino non riuscito",
            "Qualcosa è andato storto durante il ripristino del "
            "desktop. Ho rimesso le impostazioni di prima: il "
            "desktop dovrebbe essere com'era. Se lo vedi strano, "
            "esci e rientra nella sessione."),
        "restore-failed": (
            "Recupero non riuscito",
            "Qualcosa è andato storto durante il recupero. Ho "
            "rimesso le impostazioni che c'erano prima del "
            "tentativo. Se il desktop sembra strano, esci e "
            "rientra nella sessione."),
        "backup-invalid": (
            "Copia non valida",
            "Questa copia del desktop non si riesce a leggere o "
            "non è una copia creata da TushiOS: non ho toccato "
            "nulla."),
        "shell-stuck": (
            "Desktop occupato",
            "Il desktop non si è chiuso per lasciarsi ripristinare, "
            "quindi non ho toccato nulla. Chiudi le finestre aperte "
            "e riprova; se succede ancora, riavvia il computer e "
            "riprova."),
        "shell-restart-failed": (
            "Desktop da riavviare",
            "Le impostazioni sono state ripristinate, ma la barra "
            "del desktop non è ripartita da sola. Esci dalla "
            "sessione e rientra (oppure riavvia il computer): "
            "troverai il desktop ripristinato."),
    }
    titolo, testo = known.get(code, (
        "Qualcosa non ha funzionato",
        "Si è verificato un problema imprevisto con il desktop. "
        "Esci e rientra nella sessione e riprova."))
    if detail:
        testo += f"\n\nDettaglio tecnico: {detail}"
    return titolo, testo


# ------------------------------------------------------------ utilità file
def _check_user(home: Path, euid: int | None) -> None:
    if (os.geteuid() if euid is None else euid) == 0:
        raise DesktopResetError("root")
    if not home.is_dir():
        raise DesktopResetError("home-missing", str(home))


def _entry_type(path: Path) -> str | None:
    if path.is_symlink():
        return "symlink"
    if path.is_dir():
        return "dir"
    if path.is_file():
        return "file"
    return None


def _remove(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def _copy_entry(src: Path, dst: Path) -> None:
    """Copia file/cartella/link. I file passano da un temporaneo
    nella stessa cartella + sostituzione atomica: mai un file di
    configurazione scritto a metà se qualcosa si interrompe."""
    kind = _entry_type(src)
    if kind is None:
        raise FileNotFoundError(str(src))
    dst.parent.mkdir(parents=True, exist_ok=True)
    if kind == "symlink":
        _remove(dst) if _entry_type(dst) else None
        dst.symlink_to(os.readlink(src))
    elif kind == "dir":
        tmp = dst.with_name(dst.name + ".tushios-tmp")
        _remove(tmp) if _entry_type(tmp) else None
        shutil.copytree(src, tmp, symlinks=True)
        _remove(dst) if _entry_type(dst) else None
        tmp.replace(dst)
    else:
        tmp = dst.with_name(dst.name + ".tushios-tmp")
        shutil.copy2(src, tmp)
        tmp.replace(dst)


def backups_dir(home: Path) -> Path:
    return home / BACKUPS_REL


def _new_backup_dir(home: Path, now: datetime) -> Path:
    base = backups_dir(home)
    base.mkdir(parents=True, exist_ok=True)
    stamp = now.strftime("%Y-%m-%d_%H-%M-%S")
    candidate = base / stamp
    suffix = 2
    while candidate.exists():
        candidate = base / f"{stamp}-{suffix}"
        suffix += 1
    candidate.mkdir()
    return candidate


def backup_desktop_config(home: Path, now: datetime | None = None,
                          kind: str = "reset",
                          euid: int | None = None) -> BackupInfo:
    """Copia timestamped delle config desktop in cartella dedicata,
    con manifest (anche cosa NON c'era: per rimettere tutto com'era
    serve saperlo)."""
    home = Path(home)
    _check_user(home, euid)
    now = now or datetime.now()
    config = home / ".config"
    try:
        dest = _new_backup_dir(home, now)
        entries: dict[str, dict] = {}
        for rel in KDE_CONFIG_ENTRIES:
            src = config / rel
            kind_e = _entry_type(src)
            if kind_e is None:
                entries[rel] = {"present": False}
                continue
            _copy_entry(src, dest / "config" / rel)
            entry = {"present": True, "type": kind_e}
            if kind_e == "symlink":
                entry["target"] = os.readlink(src)
            entries[rel] = entry
        manifest = {"version": MANIFEST_VERSION, "kind": kind,
                    "created": now.isoformat(timespec="seconds"),
                    "entries": entries}
        (dest / MANIFEST_NAME).write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    except DesktopResetError:
        raise
    except OSError as exc:
        raise DesktopResetError("backup-failed", str(exc)) from exc
    return BackupInfo(path=dest, created=now, entries=entries, kind=kind)


def _read_backup(path: Path) -> BackupInfo | None:
    try:
        manifest = json.loads(
            (path / MANIFEST_NAME).read_text(encoding="utf-8"))
        if manifest.get("version") != MANIFEST_VERSION:
            return None
        entries = manifest["entries"]
        if not isinstance(entries, dict) or not (path / "config").is_dir():
            return None
        # Solo voci dell'elenco chiuso: un manifest manomesso non
        # deve far scrivere fuori da ~/.config.
        if not set(entries) <= set(KDE_CONFIG_ENTRIES):
            return None
        created = datetime.fromisoformat(manifest["created"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return BackupInfo(path=path, created=created, entries=entries,
                      kind=str(manifest.get("kind", "reset")))


def list_desktop_backups(home: Path) -> list[BackupInfo]:
    """Copie valide, dalla più recente. Cartelle estranee ignorate."""
    base = backups_dir(Path(home))
    if not base.is_dir():
        return []
    found = [b for p in base.iterdir() if p.is_dir()
             for b in [_read_backup(p)] if b is not None]
    return sorted(found, key=lambda b: (b.created, b.path.name),
                  reverse=True)


def _apply_entries(home: Path, source_config: Path,
                   entries: dict | None) -> tuple[list[str], list[str]]:
    """Rende ~/.config uguale a source_config per l'elenco chiuso.
    entries=None: sorgente = skel (presente = copia, assente =
    rimuovi, cioè torna il valore predefinito del programma).
    entries=manifest: rispetta anche gli «assenti» registrati."""
    config = home / ".config"
    copied, removed = [], []
    for rel in KDE_CONFIG_ENTRIES:
        dst = config / rel
        if entries is not None:
            info = entries.get(rel, {"present": False})
            present = bool(info.get("present"))
        else:
            present = _entry_type(source_config / rel) is not None
        if present:
            _copy_entry(source_config / rel, dst)
            copied.append(rel)
        elif _entry_type(dst) is not None:
            _remove(dst)
            removed.append(rel)
    return copied, removed


def reset_desktop(home: Path, skel_config: Path = SKEL_CONFIG,
                  now: datetime | None = None,
                  euid: int | None = None) -> ResetResult:
    """Backup + reset layout da skel. In caso di errore a metà
    rimette il backup appena fatto e solleva DesktopResetError."""
    home, skel_config = Path(home), Path(skel_config)
    _check_user(home, euid)
    if any(_entry_type(skel_config / rel) is None
           for rel in CORE_ENTRIES):
        raise DesktopResetError("skel-missing", str(skel_config))
    backup = backup_desktop_config(home, now=now, kind="reset",
                                   euid=euid)
    try:
        copied, removed = _apply_entries(home, skel_config, None)
    except OSError as exc:
        _rollback(home, backup)
        raise DesktopResetError("reset-failed", str(exc)) from exc
    return ResetResult(backup=backup, copied=copied, removed=removed)


def _rollback(home: Path, backup: BackupInfo) -> None:
    try:
        _apply_entries(home, backup.path / "config", backup.entries)
    except OSError:
        pass  # l'errore originale conta di più; il backup resta su disco


def restore_desktop_backup(home: Path, backup_path: Path,
                           now: datetime | None = None,
                           euid: int | None = None) -> ResetResult:
    """Rimette una copia salvata. Prima salva lo stato attuale
    (kind=pre-restore): anche il recupero è reversibile. Accetta
    solo copie dentro la cartella dedicata dei backup."""
    home, backup_path = Path(home), Path(backup_path)
    _check_user(home, euid)
    try:
        inside = backup_path.resolve().parent == \
            backups_dir(home).resolve()
    except OSError:
        inside = False
    backup = _read_backup(backup_path) if inside else None
    if backup is None:
        raise DesktopResetError("backup-invalid", str(backup_path))
    safety = backup_desktop_config(home, now=now, kind="pre-restore",
                                   euid=euid)
    try:
        copied, removed = _apply_entries(
            home, backup.path / "config", backup.entries)
    except OSError as exc:
        _rollback(home, safety)
        raise DesktopResetError("restore-failed", str(exc)) from exc
    return ResetResult(backup=safety, copied=copied, removed=removed)


# ------------------------------------------------- shell del desktop
# Plasma tiene la configurazione del pannello in memoria e la
# riscrive all'uscita: sostituire appletsrc a shell accesa verrebbe
# annullato al logout. Quindi: chiudi plasmashell, cambia i file,
# riavviala. Le finestre (KWin) non si toccano.
def _plasmashell_running(runner) -> bool:
    try:
        return runner(["pgrep", "-x", "plasmashell"],
                      capture_output=True).returncode == 0
    except OSError:
        return False


def stop_plasmashell(runner=subprocess.run, which=shutil.which,
                     sleep=time.sleep, attempts: int = 25) -> bool:
    """True se la shell è chiusa (o non era accesa). False se non
    si chiude: il chiamante NON deve resettare in quel caso."""
    if not _plasmashell_running(runner):
        return True
    kquit = which("kquitapp6") or which("kquitapp5")
    if not kquit:
        return False
    try:
        runner([kquit, "plasmashell"], capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False
    for _ in range(attempts):
        if not _plasmashell_running(runner):
            return True
        sleep(0.2)
    return False


def start_plasmashell(popen=subprocess.Popen, which=shutil.which,
                      runner=subprocess.run) -> bool:
    """Riavvia la shell e chiede a KWin di rileggere kwinrc.
    False = l'utente deve uscire/rientrare (config già a posto)."""
    shell = which("plasmashell")
    if not shell:
        return False
    try:
        popen([shell], stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False
    qdbus = which("qdbus6") or which("qdbus")
    if qdbus:  # best-effort: tema/effetti si aggiornano anche al login
        try:
            runner([qdbus, "org.kde.KWin", "/KWin", "reconfigure"],
                   capture_output=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return True
