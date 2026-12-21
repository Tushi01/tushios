#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rilevamento hardware condiviso TushiOS: GPU, generazione NVIDIA, Vulkan.

Unica fonte di verità per Benvenuto (tushios-welcome) e Gaming
(tushios-gaming): prima ognuno aveva il suo parser lspci e i messaggi
potevano contraddirsi sulla stessa scheda (audit ISO13 area D §1.4:
welcome diceva «920MX, resta nouveau», gaming «installa il driver
opzionale», che su Maxwell non esiste).

Regole:
- solo lettura, niente shell, timeout su ogni comando esterno;
- Vulkan si giudica dai DEVICE enumerati da `vulkaninfo --summary`
  (vulkan-tools in ISO), non dalla presenza di file ICD: un ICD
  installato senza device (driver NVIDIA senza modulo kernel, ICD
  Mesa con probing fallito su ibrido) NON è «Vulkan pronto»;
- senza vulkaninfo si ripiega sui file ICD ma il livello si chiama
  «non-verificato» e il testo lo dice: mai spacciato per pronto;
- generazione NVIDIA incerta = «sconosciuta»: chi chiama NON deve
  proporre nvidia-open (solo Turing+) a una GPU non verificata.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

VERSION = "0.1.0"


def _run(argv, timeout=30):
    env = dict(os.environ, LC_ALL="C", LANG="C")
    return subprocess.run(argv, capture_output=True, text=True,
                          timeout=timeout, check=False, env=env)


def _safe(run, argv, timeout=30):
    try:
        return run(argv, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


# ------------------------------------------------------- generazione NVIDIA

def nvidia_generation(nome: str) -> str:
    """Generazione GPU NVIDIA dal nome lspci, per scegliere il driver.

    Ritorna "turing+" (nvidia-open supportato), "maxwell-pascal-volta"
    (legacy AUR 580xx), "kepler-o-prima" (legacy AUR 470xx, non più
    supportato) o "sconosciuta". Prima il codename del chip, che lspci
    stampa quasi sempre (GM108M, GP107, TU117, GA107M, AD106, GB202,
    GK107, GV100; anche la forma NV110/NV130/.../NV190): è il segnale
    affidabile. Senza codename si ripiega sul modello GeForce, e solo
    dove la serie è univoca (RTX e GTX 16xx = Turing+; GTX 10xx =
    Pascal; GeForce 8xx/9xx = Maxwell). Nel dubbio "sconosciuta":
    chi chiama NON deve proporre nvidia-open a una GPU non verificata
    Turing+, meglio nouveau che uno schermo nero.
    """
    up = (nome or "").upper()
    m = re.search(r"\b(G[BMPA]|TU|GV|GK|GF)\d{2,3}", up)
    if m:
        chip = m.group(1)
        if chip in ("TU", "GA", "AD", "GB"):
            return "turing+"
        if chip in ("GM", "GP", "GV"):
            return "maxwell-pascal-volta"
        return "kepler-o-prima"  # GK (Kepler), GF (Fermi)
    m = re.search(r"\bNV(1[1-9]\d|E0)\b", up)
    if m:
        nv = m.group(1)
        if nv == "E0":
            return "kepler-o-prima"
        # NV110 Maxwell, NV130 Pascal, NV140 Volta, NV160 Turing,
        # NV170 Ampere, NV190 Ada.
        return "turing+" if int(nv) >= 160 else "maxwell-pascal-volta"
    low = (nome or "").lower()
    if re.search(r"\brtx\s*\d", low) or re.search(r"\bgtx\s*16\d\d\b", low):
        return "turing+"
    if re.search(r"\b(gtx|gt)\s*10\d\d\b", low):
        return "maxwell-pascal-volta"  # Pascal (GTX 10xx, GT 1030)
    if re.search(r"\b(geforce|gtx|gt)\s*[89]\d\d", low):
        return "maxwell-pascal-volta"  # Maxwell (920MX, 940MX, GTX 9xx)
    return "sconosciuta"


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
    """Output di `lspci -nnk` -> schede grafiche.

    Ogni scheda: slot, vendor_id, vendor, model, driver, desc (testo
    lspci grezzo, serve per il codename chip) e generazione (solo
    NVIDIA, altrimenti None).
    """
    gpus, current = [], None
    for line in (text or "").splitlines():
        m = _LSPCI_RE.match(line)
        if m:
            slot, klass, desc, vendor_id, _dev = m.groups()
            current = None
            if klass in _GPU_CLASSES:
                vendor_id = vendor_id.lower()
                current = {
                    "slot": slot,
                    "vendor_id": vendor_id,
                    "vendor": VENDOR_NAMES.get(
                        vendor_id, "Produttore " + vendor_id),
                    "model": _clean_model(desc),
                    "driver": None,
                    "desc": desc,
                    "generazione": (nvidia_generation(desc)
                                    if vendor_id == "10de" else None),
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
            "vendor": VENDOR_NAMES.get(vendor_id,
                                       "Produttore " + vendor_id),
            "model": f"scheda {device_id}", "driver": driver,
            "desc": f"scheda {device_id}",
            # Senza nome/codename la generazione non è verificabile:
            # «sconosciuta» blocca la proposta nvidia-open, come deve.
            "generazione": ("sconosciuta" if vendor_id == "10de"
                            else None),
        })
    return gpus


def detect_gpus(run=_run, which=shutil.which,
                sys_root=Path("/sys/class/drm")):
    tool = which("lspci")
    if tool:
        proc = _safe(run, [tool, "-nnk"])
        if proc is not None and proc.returncode == 0:
            gpus = parse_lspci(proc.stdout)
            if gpus:
                return gpus
    return parse_sys_drm(sys_root)


# --------------------------------------------------------------- Vulkan

_GPU_TYPES = {"PHYSICAL_DEVICE_TYPE_DISCRETE_GPU",
              "PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU",
              "PHYSICAL_DEVICE_TYPE_VIRTUAL_GPU"}


def parse_vulkaninfo_summary(text: str) -> list:
    """`vulkaninfo --summary` -> device enumerati [{name, type}].

    Formato: blocchi «GPU0:» con righe deviceName/deviceType. Un
    device senza deviceType esplicito si classifica dal nome
    (llvmpipe = CPU)."""
    devices, current = [], None
    for raw in (text or "").splitlines():
        line = raw.strip()
        if re.match(r"^GPU\d+:$", line):
            current = {"name": None, "type": None}
            devices.append(current)
        elif current is not None and line.startswith("deviceName"):
            current["name"] = line.split("=", 1)[1].strip()
        elif current is not None and line.startswith("deviceType"):
            current["type"] = line.split("=", 1)[1].strip()
    out = []
    for dev in devices:
        if not dev["name"]:
            continue
        if not dev["type"]:
            low = dev["name"].lower()
            dev["type"] = ("PHYSICAL_DEVICE_TYPE_CPU"
                           if any(k in low for k in
                                  ("llvmpipe", "lavapipe", "swiftshader"))
                           else "PHYSICAL_DEVICE_TYPE_OTHER")
        out.append(dev)
    return out


def _icd_files(icd_dir):
    hardware, software = [], []
    try:
        icds = sorted(Path(icd_dir).glob("*.json"))
    except OSError:
        icds = []
    for icd in icds:
        library = ""
        try:
            data = json.loads(icd.read_text())
            library = str(data.get("ICD", {}).get(
                "library_path", "")).lower()
        except (OSError, ValueError):
            pass
        blob = icd.name.lower() + " " + library
        if any(k in blob for k in ("lvp", "lavapipe", "swrast",
                                   "swiftshader")):
            software.append(icd.name)
        else:
            hardware.append(icd.name)
    return hardware, software


def vulkan_status(icd_dir=Path("/usr/share/vulkan/icd.d"),
                  run=_run, which=shutil.which) -> dict:
    """Vulkan giudicato dai device enumerati, non dai file ICD.

    Livelli: hardware (almeno un device GPU enumerato), software
    (solo CPU/lavapipe), assente (nessun device, anche con ICD
    installati), non-verificato (vulkaninfo assente: si vedono solo
    i file ICD, dichiarato come tale).
    """
    hardware_icd, software_icd = _icd_files(icd_dir)
    tool = which("vulkaninfo")
    devices = None
    if tool:
        proc = _safe(run, [tool, "--summary"], timeout=20)
        if proc is not None and proc.returncode == 0:
            devices = parse_vulkaninfo_summary(proc.stdout)
    base = {"hardware_icd": hardware_icd, "software_icd": software_icd,
            "devices": [d["name"] for d in devices] if devices else [],
            "device_details": devices or []}
    if devices is None:
        if hardware_icd or software_icd:
            return {**base, "level": "non-verificato",
                    "source": "icd-files",
                    "text": "I driver Vulkan risultano installati, ma "
                            "non riesco a verificare che la scheda "
                            "grafica risponda davvero (strumento di "
                            "verifica assente): se un gioco non parte, "
                            "potrebbe essere questo il motivo."}
        return {**base, "level": "assente", "source": "icd-files",
                "text": "Vulkan non risulta disponibile: molti giochi "
                        "moderni non partiranno finché non c'è un "
                        "driver grafico completo."}
    gpu_devices = [d for d in devices if d["type"] in _GPU_TYPES]
    if gpu_devices:
        names = ", ".join(d["name"] for d in gpu_devices)
        return {**base, "level": "hardware", "source": "device",
                "text": f"Vulkan è pronto sulla scheda grafica "
                        f"({names})."}
    if devices:
        return {**base, "level": "software", "source": "device",
                "text": "Vulkan c'è solo in modalità software (CPU): "
                        "tipico di una macchina virtuale. I giochi "
                        "pesanti andranno lenti o non partiranno."}
    return {**base, "level": "assente", "source": "device",
            "text": "Vulkan non risulta disponibile sulla scheda "
                    "grafica (nessun device rilevato"
                    + (", anche se i driver risultano installati"
                       if hardware_icd else "")
                    + "): molti giochi moderni non partiranno finché "
                      "non c'è un driver grafico completo."}


# Parole chiave per abbinare un device Vulkan enumerato alla scheda PCI.
_VENDOR_DEVICE_KEYS = {
    "10de": ("nvidia", "geforce", "quadro", "rtx", "gtx"),
    "8086": ("intel", "iris", "uhd graphics", "hd graphics", "arc"),
    "1002": ("amd", "radeon"),
}


def _match_device(gpu, device_details):
    keys = _VENDOR_DEVICE_KEYS.get(gpu["vendor_id"], ())
    for dev in device_details:
        if dev["type"] not in _GPU_TYPES:
            continue
        if any(k in dev["name"].lower() for k in keys):
            return dev["name"]
    return None


def gpu_report(run=_run, which=shutil.which,
               sys_root=Path("/sys/class/drm"),
               icd_dir=Path("/usr/share/vulkan/icd.d")) -> dict:
    """Schede + Vulkan per-scheda, con messaggi coerenti ovunque.

    In particolare la 920MX (Maxwell) e le altre pre-Turing NON
    vengono mai indirizzate al driver NVIDIA opzionale (nvidia-open
    non le supporta): resta nouveau/NVK incluso. E su un ibrido
    Intel+NVIDIA l'avviso sulla dGPU scatta anche se l'iGPU ha già
    Vulkan hardware (prima era mascherato dal livello globale).
    """
    gpus = detect_gpus(run, which, sys_root)
    vulkan = vulkan_status(icd_dir, run, which)
    notes = []
    if not gpus:
        notes.append("Nessuna scheda grafica rilevata: su questo PC "
                     "i giochi potrebbero non partire.")
    verified = vulkan["source"] == "device"
    for gpu in gpus:
        gpu["vulkan_device"] = (_match_device(gpu,
                                              vulkan["device_details"])
                                if verified else None)
        if gpu["vendor_id"] != "10de":
            if verified and gpu["vendor_id"] in _VENDOR_DEVICE_KEYS \
                    and not gpu["vulkan_device"]:
                notes.append(
                    f"La scheda {gpu['vendor']} {gpu['model']} non "
                    "risulta tra i device Vulkan: i giochi potrebbero "
                    "usare un'altra scheda o la modalità software.")
            continue
        generazione = gpu.get("generazione") or "sconosciuta"
        if generazione in ("maxwell-pascal-volta", "kepler-o-prima"):
            legacy = ("nvidia-580xx-dkms"
                      if generazione == "maxwell-pascal-volta"
                      else "nvidia-470xx-dkms")
            notes.append(
                f"Scheda NVIDIA {gpu['model']}: è di generazione "
                "precedente a Turing, quindi il driver NVIDIA attuale "
                "(nvidia-open) non la supporta e non va installato. "
                "Resta il driver libero incluso (nouveau, con Vulkan "
                "NVK dove disponibile): è la scelta consigliata. "
                f"Esiste un driver legacy ({legacy}, solo in AUR, non "
                "ufficiale e non supportato da TushiOS): solo per "
                "esperti, con snapshot prima.")
        elif generazione == "turing+":
            if verified and not gpu["vulkan_device"]:
                notes.append(
                    f"Scheda NVIDIA {gpu['model']} senza Vulkan "
                    "completo: per giocare serve il driver NVIDIA "
                    "opzionale (scheda «Driver NVIDIA» in Benvenuto "
                    "in TushiOS).")
        else:
            notes.append(
                f"Scheda NVIDIA {gpu['model']}: non riesco a "
                "verificarne la generazione, quindi non propongo il "
                "driver NVIDIA attuale (nvidia-open, solo da Turing "
                "in poi): su schede più vecchie lascerebbe il PC "
                "senza grafica. Resta il driver libero incluso "
                "(nouveau).")
    if len(gpus) > 1:
        notes.append("Due schede grafiche (tipico dei portatili): i "
                     "giochi pesanti dovrebbero usare quella dedicata; "
                     "se un gioco va lento, controlla nelle sue "
                     "impostazioni quale scheda sta usando.")
    return {"gpus": gpus, "vulkan": vulkan, "notes": notes}
