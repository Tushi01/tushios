#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Logica pura di «TushiOS Emergenza» (nessun effetto collaterale).

Qui stanno parsing, validazione e costruzione dei comandi: tutto ciò
che deve essere testabile su host senza dischi veri, senza root e
senza GUI. L'helper privilegiato esegue; la GUI/CLI presenta. Nessuna
funzione di questo modulo esegue processi o tocca il filesystem.

Regole di sicurezza che vivono qui:
- i dispositivi sono accettati solo se hanno forma /dev/... pulita
  (niente metacaratteri shell, niente "..") E, nell'helper, solo se
  compaiono davvero nell'elenco lsblk corrente;
- i comandi sono sempre liste argv, mai stringhe shell;
- numeri snapshot e nomi utente hanno validazione stretta;
- le operazioni distruttive richiedono un token di conferma esplicito
  diverso per operazione (RIPRISTINA / RIPARA / REIMPOSTA).
"""
from __future__ import annotations

import json
import re

VERSION = "0.1.0"
APP_NAME = "TushiOS Emergenza"

# Filesystem su cui può stare una root TushiOS installata. Btrfs ed
# ext4 sono quelli offerti dall'installer come scelta principale; xfs
# è selezionabile nel partizionamento manuale, quindi lo rileviamo
# comunque (rollback snapshot resta solo Btrfs).
ROOT_FSTYPES = ("btrfs", "ext4", "xfs")
LUKS_FSTYPE = "crypto_LUKS"

CONFIRM_TOKENS = {
    "rollback": "RIPRISTINA",
    "grub-repair": "RIPARA",
    "kde-reset": "REIMPOSTA",
}

_DEVICE_RE = re.compile(r"^/dev/[A-Za-z0-9][A-Za-z0-9._/-]*$")
_USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
_UUID_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")
# Punto di mount temporaneo dell'helper: solo sotto questa radice.
MOUNT_BASE = "/run/tushios-emergency"
# La seconda alternativa è la base dei test automatici su host
# (l'helper vero monta sempre sotto /run/tushios-emergency).
_MOUNTPOINT_RE = re.compile(
    r"^(/run/tushios-emergency|/tmp/tushios-emergency-test)"
    r"/target-[A-Za-z0-9_-]+$")

# Configurazioni KDE/Plasma che il reset sposta nel backup (mai
# cancellate). Elenco chiuso e conservativo: layout desktop, tema,
# finestre, scorciatoie, schermo di blocco. NON documenti, NON
# impostazioni delle singole app non-KDE, NON .local/share generico.
KDE_CONFIG_FILES = (
    "plasma-org.kde.plasma.desktop-appletsrc",
    "plasmashellrc",
    "plasmarc",
    "kdeglobals",
    "kwinrc",
    "kglobalshortcutsrc",
    "khotkeysrc",
    "kscreenlockerrc",
    "ksplashrc",
    "breezerc",
    "kcminputrc",
    "kactivitymanagerdrc",
)


class EmergencyError(Exception):
    """Errore con messaggio già in italiano umano + codice stabile."""

    def __init__(self, code: str, message: str, rc: int = 1):
        super().__init__(message)
        self.code = code
        self.message = message
        self.rc = rc


# ------------------------------------------------------------- validazione
def valid_device_path(value: object) -> bool:
    """Forma pulita di un percorso dispositivo. Non basta da sola:
    l'helper richiede anche che il device esista in lsblk."""
    if not isinstance(value, str) or not _DEVICE_RE.match(value):
        return False
    return ".." not in value.split("/") and not value.endswith("/")


def valid_username(value: object) -> bool:
    return (isinstance(value, str) and bool(_USERNAME_RE.match(value))
            and value not in ("root", "nobody"))


def valid_snapshot_number(value: object) -> int | None:
    """Intero 1..999999 o None. Accetta int e stringa di sole cifre."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        num = value
    elif isinstance(value, str) and value.isdigit():
        num = int(value)
    else:
        return None
    return num if 1 <= num <= 999999 else None


def valid_mountpoint(value: object) -> bool:
    return isinstance(value, str) and bool(_MOUNTPOINT_RE.match(value))


def require_confirm(action: str, token: object) -> None:
    """Conferma esplicita obbligatoria per le azioni che modificano."""
    expected = CONFIRM_TOKENS[action]
    if token != expected:
        raise EmergencyError(
            "confirm-required",
            f"Operazione non confermata: per procedere serve scrivere "
            f"«{expected}». Nessuna modifica è stata fatta.", rc=2)


def mapper_name_for_uuid(uuid: str) -> str:
    """Nome /dev/mapper deterministico e pulito per un volume LUKS."""
    if not isinstance(uuid, str) or not _UUID_RE.match(uuid):
        raise EmergencyError(
            "bad-uuid", "Identificativo del disco cifrato non valido.",
            rc=2)
    return "tushios-emergency-" + uuid.replace("-", "")[:12].lower()


# ---------------------------------------------------------------- parsing
def parse_os_release(text: str) -> dict:
    """Parse /etc/os-release senza eval: KEY=value, virgolette tolte."""
    out: dict[str, str] = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not re.match(r"^[A-Z_][A-Z0-9_]*$", key):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        out[key] = value
    return out


def is_tushios(os_release: dict) -> bool:
    return (os_release.get("ID", "").lower() == "tushios"
            or os_release.get("NAME", "").strip().lower() == "tushios")


def parse_lsblk_json(text: str) -> list[dict]:
    """Appiattisce `lsblk -J` in una lista di dispositivi normalizzati."""
    try:
        raw = json.loads(text)
    except (ValueError, TypeError):
        raise EmergencyError(
            "lsblk-failed",
            "Non riesco a leggere l'elenco dei dischi di questo "
            "computer.", rc=1)
    out: list[dict] = []

    def walk(node: dict, parent: str) -> None:
        if not isinstance(node, dict):
            return
        name = str(node.get("name") or "")
        path = str(node.get("path") or (f"/dev/{name}" if name else ""))
        mounts = node.get("mountpoints")
        if mounts is None:
            single = node.get("mountpoint")
            mounts = [single] if single else []
        mounts = [m for m in mounts if m]
        out.append({
            "name": name,
            "path": path,
            "type": str(node.get("type") or ""),
            "fstype": str(node.get("fstype") or ""),
            "label": str(node.get("label") or ""),
            "uuid": str(node.get("uuid") or ""),
            "size": str(node.get("size") or ""),
            "mountpoints": mounts,
            "parent": str(node.get("pkname") or parent or ""),
        })
        for child in node.get("children") or []:
            walk(child, name)

    for dev in raw.get("blockdevices") or []:
        walk(dev, "")
    return out


def candidate_roots(devices: list[dict],
                    exclude_paths: set[str] | None = None) -> list[dict]:
    """Partizioni/volumi che possono contenere una root installata."""
    exclude = exclude_paths or set()
    return [d for d in devices
            if d["fstype"] in ROOT_FSTYPES
            and d["type"] in ("part", "crypt", "lvm", "disk")
            and valid_device_path(d["path"])
            and d["path"] not in exclude]


def locked_volumes(devices: list[dict]) -> list[dict]:
    """Volumi LUKS ancora chiusi: vanno sbloccati prima di guardarci."""
    return [d for d in devices
            if d["fstype"] == LUKS_FSTYPE
            and valid_device_path(d["path"])]


def _unescape_fstab(value: str) -> str:
    return (value.replace("\\040", " ").replace("\\011", "\t")
            .replace("\\012", "\n").replace("\\134", "\\"))


def parse_fstab(text: str) -> list[dict]:
    """Voci fstab: source, mountpoint, fstype, options (lista)."""
    entries = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split()
        if len(fields) < 3:
            continue
        entries.append({
            "source": _unescape_fstab(fields[0]),
            "mountpoint": _unescape_fstab(fields[1]),
            "fstype": fields[2],
            "options": fields[3].split(",") if len(fields) > 3 else [],
        })
    return entries


def fstab_entry(entries: list[dict], mountpoint: str) -> dict | None:
    for entry in entries:
        if entry["mountpoint"] == mountpoint:
            return entry
    return None


def subvol_option(entry: dict | None) -> str:
    if not entry:
        return ""
    for opt in entry["options"]:
        if opt.startswith("subvol="):
            return opt[len("subvol="):].lstrip("/")
    return ""


def resolve_fstab_device(entry: dict | None,
                         devices: list[dict]) -> str:
    """UUID=/LABEL=/dev/... di fstab -> percorso device corrente."""
    if not entry:
        return ""
    source = entry["source"]
    if source.startswith("UUID="):
        uuid = source[5:]
        for dev in devices:
            if dev["uuid"] and dev["uuid"].lower() == uuid.lower():
                return dev["path"]
        return ""
    if source.startswith("LABEL="):
        label = source[6:]
        for dev in devices:
            if dev["label"] == label:
                return dev["path"]
        return ""
    if valid_device_path(source):
        return source
    return ""


def parse_passwd_users(text: str) -> list[dict]:
    """Utenti umani dell'installazione (uid>=1000, home /home/<nome>)."""
    users = []
    for line in (text or "").splitlines():
        parts = line.strip().split(":")
        if len(parts) < 7:
            continue
        name, _pw, uid, gid, _gecos, home, shell = parts[:7]
        try:
            uid_i, gid_i = int(uid), int(gid)
        except ValueError:
            continue
        if uid_i < 1000 or uid_i >= 65534:
            continue
        if shell.endswith(("nologin", "false")):
            continue
        if home != f"/home/{name}" or not valid_username(name):
            continue
        users.append({"name": name, "uid": uid_i, "gid": gid_i,
                      "home": home})
    return users


def parse_snapper_info(text: str) -> dict | None:
    """info.xml di snapper -> dict, o None se illeggibile.

    Parsing con regex su tag noti invece di un parser XML completo:
    il file è generato da snapper, i valori sono testo semplice, e
    così un XML ostile non può fare nulla di strano.
    """
    def tag(name: str) -> str:
        match = re.search(rf"<{name}>(.*?)</{name}>", text or "",
                          re.DOTALL)
        if not match:
            return ""
        value = match.group(1).strip()
        return (value.replace("&lt;", "<").replace("&gt;", ">")
                .replace("&quot;", '"').replace("&apos;", "'")
                .replace("&amp;", "&"))

    num = valid_snapshot_number(tag("num"))
    if num is None:
        return None
    return {
        "number": num,
        "type": tag("type"),
        "date": tag("date"),
        "description": tag("description"),
    }


# ------------------------------------------------------- piano di mount
def plan_mounts(install: dict, devices: list[dict],
                writable: bool) -> list[dict]:
    """Cosa montare, in ordine, per lavorare sull'installazione.

    install: dict da scan (device, fstype, fstab entries).
    Ogni passo: {device, target (relativo alla radice temporanea),
    fstype, options}. L'helper antepone il mountpoint temporaneo e
    smonta in ordine inverso. La root è sempre il primo passo.
    """
    device = install["device"]
    fstype = install["fstype"]
    entries = install.get("fstab") or []
    mode = "rw" if writable else "ro"
    base_opts = [mode, "nosuid", "nodev"]
    if not writable:
        base_opts.append("noexec")

    root_entry = fstab_entry(entries, "/")
    root_subvol = subvol_option(root_entry) or (
        "@" if fstype == "btrfs" else "")
    steps = [{
        "device": device, "target": "", "fstype": fstype,
        "options": base_opts + ([f"subvol={root_subvol}"]
                                if root_subvol else []),
        "role": "root",
    }]
    if fstype == "btrfs":
        # Subvolumi fratelli del layout TushiOS, solo se fstab li
        # dichiara sullo stesso device (niente supposizioni).
        for mountpoint, role in (("/home", "home"),
                                 ("/.snapshots", "snapshots"),
                                 ("/var/log", "var_log")):
            entry = fstab_entry(entries, mountpoint)
            if not entry or entry["fstype"] != "btrfs":
                continue
            if resolve_fstab_device(entry, devices) not in ("", device):
                continue
            subvol = subvol_option(entry)
            if not subvol:
                continue
            steps.append({
                "device": device, "target": mountpoint.lstrip("/"),
                "fstype": "btrfs",
                "options": base_opts + [f"subvol={subvol}"],
                "role": role,
            })
    else:
        # ext4/xfs: /home può essere una partizione separata.
        home_entry = fstab_entry(entries, "/home")
        home_dev = resolve_fstab_device(home_entry, devices)
        if home_entry and home_dev and home_dev != device:
            steps.append({
                "device": home_dev, "target": "home",
                "fstype": home_entry["fstype"],
                "options": list(base_opts), "role": "home",
            })
    # ESP / boot separata: servono alla riparazione GRUB.
    for mountpoint, role in (("/boot/efi", "esp"), ("/boot", "boot")):
        entry = fstab_entry(entries, mountpoint)
        dev = resolve_fstab_device(entry, devices)
        if entry and dev and dev != device:
            steps.append({
                "device": dev, "target": mountpoint.lstrip("/"),
                "fstype": entry["fstype"],
                "options": [mode, "nosuid", "nodev", "noexec"],
                "role": role,
            })
    return steps


def parent_disk(device: str, devices: list[dict]) -> str:
    """Disco intero che contiene la partizione (per GRUB BIOS)."""
    for dev in devices:
        if dev["path"] == device and dev["parent"]:
            parent = f"/dev/{dev['parent']}"
            if valid_device_path(parent):
                return parent
    return ""


# --------------------------------------------------- costruzione comandi
def _require_mountpoint(mountpoint: str) -> None:
    if not valid_mountpoint(mountpoint):
        raise EmergencyError(
            "bad-mountpoint",
            "Punto di lavoro temporaneo non valido: operazione "
            "annullata per sicurezza.", rc=2)


def build_rollback_command(mountpoint: str, number: object) -> list[str]:
    """Delega al meccanismo esistente: tushios-update --rollback.

    Gira in chroot sul sistema installato, dove quel comando già sa
    fare tutto (snapshot di sicurezza, sostituzione di @, vecchio
    sistema conservato, /home intatta). Qui non si duplica nulla.
    """
    _require_mountpoint(mountpoint)
    num = valid_snapshot_number(number)
    if num is None:
        raise EmergencyError(
            "bad-snapshot",
            "Numero di copia di sicurezza non valido.", rc=2)
    return ["arch-chroot", mountpoint,
            "/usr/bin/tushios-update", "--rollback", str(num), "--yes"]


def build_grub_repair_commands(mountpoint: str, *, uefi: bool,
                               bios_disk: str = "",
                               esp_dir: str = "/boot/efi",
                               ) -> list[list[str]]:
    """grub-install + grub-mkconfig in chroot, argv separati, no shell."""
    _require_mountpoint(mountpoint)
    if uefi:
        if esp_dir not in ("/boot/efi", "/efi", "/boot"):
            raise EmergencyError(
                "bad-esp",
                "Posizione della partizione di avvio non riconosciuta.",
                rc=2)
        install = ["arch-chroot", mountpoint, "grub-install",
                   "--target=x86_64-efi", f"--efi-directory={esp_dir}",
                   "--bootloader-id=TushiOS", "--recheck"]
    else:
        if not valid_device_path(bios_disk):
            raise EmergencyError(
                "bad-disk",
                "Disco di avvio non valido: riparazione annullata "
                "per sicurezza.", rc=2)
        install = ["arch-chroot", mountpoint, "grub-install",
                   "--target=i386-pc", "--recheck", bios_disk]
    mkconfig = ["arch-chroot", mountpoint, "grub-mkconfig",
                "-o", "/boot/grub/grub.cfg"]
    return [install, mkconfig]


def build_unlock_command(device: str, mapper_name: str) -> list[str]:
    """cryptsetup open con passphrase da stdin (--key-file -): la
    passphrase non finisce mai in argv (visibile in `ps`)."""
    if not valid_device_path(device):
        raise EmergencyError("bad-device",
                             "Disco cifrato non valido.", rc=2)
    if not re.match(r"^tushios-emergency-[a-z0-9]{12}$", mapper_name):
        raise EmergencyError("bad-mapper",
                             "Nome temporaneo non valido.", rc=2)
    return ["cryptsetup", "open", "--key-file", "-", device, mapper_name]


def plan_kde_reset(existing: list[str], skel: list[str]) -> dict:
    """Quali config spostare nel backup e quali ricopiare da /etc/skel.

    existing/skel: nomi presenti in ~/.config e in /etc/skel/.config.
    Solo nomi dell'elenco chiuso KDE_CONFIG_FILES: un nome ostile o
    con percorso (../) non passa mai.
    """
    allowed = set(KDE_CONFIG_FILES)
    move = [name for name in KDE_CONFIG_FILES if name in set(existing)]
    restore = [name for name in move if name in set(skel)]
    return {"move": [n for n in move if n in allowed],
            "restore_from_skel": restore}


# ------------------------------------------------------------ testi umani
def describe_install(install: dict) -> str:
    pretty = install.get("pretty_name") or "TushiOS"
    bits = [pretty]
    if install.get("hostname"):
        bits.append(f"computer «{install['hostname']}»")
    bits.append(f"disco {install['device']}")
    bits.append("copie di sicurezza disponibili"
                if install["fstype"] == "btrfs"
                else "senza copie di sicurezza automatiche")
    return " · ".join(bits)


def confirm_text(action: str, install: dict, extra: str = "") -> str:
    where = describe_install(install)
    if action == "rollback":
        return (f"Tornare alla copia di sicurezza {extra} di {where}?\n\n"
                "Programmi e impostazioni di sistema torneranno com'erano "
                "in quella copia. I tuoi file personali non vengono "
                "toccati. Prima di iniziare viene conservata una copia "
                "del sistema attuale, così anche questo passo è "
                "reversibile. Al termine dovrai riavviare senza la "
                "chiavetta USB.")
    if action == "grub-repair":
        return (f"Riparare l'avvio (GRUB) di {where}?\n\n"
                "Viene reinstallato il programma che fa partire il "
                "computer e rigenerato il menu di avvio. Se c'è anche "
                "Windows in dual boot, verrà rilevato di nuovo e "
                "rimesso nel menu. File e programmi non vengono "
                "toccati.")
    if action == "kde-reset":
        return (f"Reimpostare il desktop KDE di {extra} su {where}?\n\n"
                "Layout e aspetto del desktop tornano come appena "
                "installato. Le impostazioni attuali non vengono "
                "cancellate: vengono spostate in una cartella di "
                "backup nella home dell'utente, da cui si possono "
                "recuperare. Documenti e altre impostazioni non "
                "vengono toccati.")
    raise EmergencyError("bad-action", "Operazione sconosciuta.", rc=2)


def human_error(code: str, detail: str = "") -> str:
    messages = {
        "not-root": "Servono i privilegi di amministratore: riprova e "
                    "inserisci la password quando viene chiesta.",
        "pkexec-cancelled": "Password annullata: nessuna modifica è "
                            "stata fatta.",
        "no-install": "Non ho trovato nessuna installazione di TushiOS "
                      "su questo computer. Se il disco è cifrato, "
                      "sbloccalo prima; se TushiOS è su un disco "
                      "esterno, collegalo e riprova.",
        "not-tushios": "Su quel disco non c'è un'installazione di "
                       "TushiOS riconoscibile: non lo tocco.",
        "already-mounted": "Quel disco risulta già in uso: chiudi "
                           "l'installer e le finestre che lo stanno "
                           "usando, poi riprova.",
        "no-snapshots": "Su questa installazione non ci sono copie di "
                        "sicurezza da ripristinare (servono il disco "
                        "Btrfs e le copie automatiche attive).",
        "no-updater": "Su questa installazione manca il componente di "
                      "ripristino (tushios-update): non posso fare il "
                      "rollback in sicurezza da qui.",
        "no-esp": "Non trovo la partizione di avvio UEFI di questa "
                  "installazione: la riparazione automatica non è "
                  "possibile senza rischiare di fare danni.",
        "unlock-failed": "Sblocco non riuscito: controlla la "
                         "passphrase del disco cifrato e riprova.",
        "busy": "Un altro programma sta usando il disco: chiudilo e "
                "riprova.",
    }
    text = messages.get(code, "Qualcosa è andato storto.")
    if detail:
        text += f"\nDettaglio tecnico: {detail}"
    return text
