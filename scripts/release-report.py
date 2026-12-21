#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Genera il report di release TushiOS dai dati, non a mano.

Campi (audit ISO13 area F, P0-5): versione, commit git, SHA256, byte
esatti + GiB, pacchetti (conteggio totale e versioni tushios-*/
calamares/kernel/Plasma dalla pkglist DENTRO la ISO), tabella test
PASS/FAIL/WARN/SKIP/NOT TESTED/BLOCCATO, hardware provato, problemi
noti. Nessun campo "(da completare)": cio' che non e' stato fornito
viene dichiarato NOT TESTED / non dichiarato, mai taciuto.

Esempi:
  scripts/release-report.py                      # ISO piu' recente in out/
  scripts/release-report.py --iso out/tushios-....iso --out report.md
  scripts/release-report.py --hardware "ASUS X541U|Intel+NVIDIA 920MX|NOT TESTED|fix greeter ISO12 da riprovare" \\
      --known-issue "Calamares end-to-end mai completata (TEST-PLAN T-INS-01)"

I test si leggono dalla matrice in docs/TEST-PLAN.md (righe
"| T-XXX | ESITO | nota |") oppure da --tests FILE.tsv
(id<TAB>esito<TAB>nota), che ha precedenza riga per riga.
Solo stdlib: la pkglist si estrae dall'ISO con un lettore ISO9660
minimale (archiso la mette in arch/pkglist.x86_64.txt).
"""
from __future__ import annotations

import argparse
import hashlib
import re
import struct
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ESITI = ("PASS", "FAIL", "WARN", "SKIP", "NOT TESTED", "BLOCCATO")
KEY_PKGS = ("linux-lts", "plasma-desktop", "kwin", "sddm", "calamares")


def die(msg: str) -> "SystemExit":
    print(f"errore: {msg}", file=sys.stderr)
    return SystemExit(2)


# ---------------------------------------------------------------- ISO9660
def _both32(b: bytes) -> int:
    return struct.unpack("<I", b[:4])[0]


def iso_read_file(iso: Path, wanted: str) -> bytes | None:
    """Legge un file dall'ISO9660 (nomi 8.3 maiuscoli, es. PKGLIST_X86_64.TXT;1)."""
    wanted_parts = [p.upper() for p in wanted.split("/")]
    with iso.open("rb") as f:
        f.seek(16 * 2048)
        pvd = f.read(2048)
        if len(pvd) < 190 or pvd[0] != 1:
            return None
        root = pvd[156:190]
        extent, size = _both32(root[2:10]), _both32(root[10:18])
        for depth, part in enumerate(wanted_parts):
            f.seek(extent * 2048)
            data = f.read(size)
            i, found = 0, None
            while i < len(data):
                ln = data[i]
                if ln == 0:  # padding fino al prossimo settore
                    i = (i // 2048 + 1) * 2048
                    continue
                rec = data[i:i + ln]
                name = rec[33:33 + rec[32]].decode("ascii", "replace")
                name = name.split(";")[0].rstrip(".")
                if name.upper() == part:
                    found = (_both32(rec[2:10]), _both32(rec[10:18]), bool(rec[25] & 2))
                    break
                i += ln
            if found is None:
                return None
            extent, size, is_dir = found
            if depth == len(wanted_parts) - 1:
                if is_dir:
                    return None
                f.seek(extent * 2048)
                return f.read(size)
            if not is_dir:
                return None
    return None


def parse_pkglist(text: str) -> dict[str, str]:
    pkgs = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            pkgs[parts[0]] = parts[1]
    return pkgs


def pkgbuild_versions() -> dict[str, str]:
    """Fallback senza pkglist: versioni dichiarate nei PKGBUILD locali."""
    pkgs = {}
    for pkgbuild in sorted((REPO / "packages").glob("*/PKGBUILD")):
        text = pkgbuild.read_text(errors="replace")
        name = re.search(r"^pkgname=(\S+)", text, re.M)
        ver = re.search(r"^pkgver=(\S+)", text, re.M)
        rel = re.search(r"^pkgrel=(\S+)", text, re.M)
        if name and ver:
            pkgs[name.group(1)] = ver.group(1) + (f"-{rel.group(1)}" if rel else "")
    return pkgs


# ------------------------------------------------------------------- input
def parse_test_plan(path: Path) -> list[tuple[str, str, str]]:
    """Righe matrice '| T-XXX | ESITO | nota |' da TEST-PLAN.md."""
    rows = []
    if not path.is_file():
        return rows
    for line in path.read_text(errors="replace").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and re.fullmatch(r"T-[A-Z]+-\d+", cells[0]):
            esito = cells[1].strip("* ").upper()
            if esito in ESITI:
                rows.append((cells[0], esito, cells[2]))
    return rows


def parse_tests_tsv(path: Path) -> list[tuple[str, str, str]]:
    rows = []
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            raise die(f"{path}:{n}: atteso id<TAB>esito[<TAB>nota]")
        esito = parts[1].strip().upper()
        if esito not in ESITI:
            raise die(f"{path}:{n}: esito '{parts[1]}' non in {ESITI}")
        rows.append((parts[0].strip(), esito, parts[2].strip() if len(parts) > 2 else ""))
    return rows


def git_head() -> tuple[str, bool]:
    try:
        head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=10)
        dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"],
                               capture_output=True, text=True, timeout=10)
        if head.returncode == 0:
            return head.stdout.strip(), bool(dirty.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "", False


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="Report di release TushiOS generato dai dati.")
    ap.add_argument("--iso", type=Path, help="ISO da riportare (default: piu' recente in out/)")
    ap.add_argument("--version", default="v0.1-alpha")
    ap.add_argument("--pkglist", type=Path, help="pkglist esterna (default: letta dentro la ISO)")
    ap.add_argument("--tests", type=Path, help="TSV id/esito/nota (precedenza su TEST-PLAN)")
    ap.add_argument("--test-plan", type=Path, default=REPO / "docs" / "TEST-PLAN.md")
    ap.add_argument("--no-test-plan", action="store_true", help="non leggere la matrice TEST-PLAN")
    ap.add_argument("--hardware", action="append", default=[],
                    help="'nome|GPU/firmware|esito|nota' (ripetibile)")
    ap.add_argument("--known-issue", action="append", default=[], help="problema noto (ripetibile)")
    ap.add_argument("--commit", help="commit della build (default: manifest ISO o HEAD git)")
    ap.add_argument("--out", type=Path, help="file di output (default: stdout)")
    args = ap.parse_args()

    iso = args.iso
    if iso is None:
        candidates = sorted((REPO / "out").glob("*.iso"), key=lambda p: p.stat().st_mtime)
        if not candidates:
            raise die("nessuna ISO in out/: indica --iso PATH")
        iso = candidates[-1]
    if not iso.is_file() or iso.stat().st_size == 0:
        raise die(f"ISO non trovata o vuota: {iso}")

    size = iso.stat().st_size
    sha = sha256_of(iso)

    # Manifest di build (scripts/build.sh): build_id/commit autorevoli.
    manifest = {}
    manifest_path = Path(str(iso) + ".manifest.txt")
    if manifest_path.is_file():
        for line in manifest_path.read_text().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                manifest[k.strip()] = v.strip()
    head, dirty = git_head()
    commit = args.commit or manifest.get("commit") or head or "sconosciuto"
    build_id = manifest.get("build_id", "")
    if not build_id:
        m = re.fullmatch(r"tushios-(.+)-x86_64\.iso", iso.name)
        build_id = m.group(1) if m else "sconosciuto (ISO pre-build-id)"

    # Pacchetti: pkglist ISO > --pkglist > PKGBUILD (dichiarato).
    pkgs: dict[str, str] = {}
    pkg_source = ""
    if args.pkglist:
        pkgs = parse_pkglist(args.pkglist.read_text())
        pkg_source = f"file {args.pkglist}"
    else:
        raw = iso_read_file(iso, "arch/pkglist_x86_64.txt")
        if raw:
            pkgs = parse_pkglist(raw.decode("utf-8", "replace"))
            pkg_source = "pkglist dentro la ISO (arch/pkglist.x86_64.txt)"
    if not pkgs:
        pkgs = pkgbuild_versions()
        pkg_source = "PKGBUILD locali (pkglist ISO non letta: NON e' il contenuto verificato)"
    local = {k: v for k, v in sorted(pkgs.items())
             if k.startswith("tushios-") or k in KEY_PKGS}

    # Test: matrice TEST-PLAN + override TSV.
    tests: dict[str, tuple[str, str]] = {}
    if not args.no_test_plan:
        for tid, esito, nota in parse_test_plan(args.test_plan):
            tests[tid] = (esito, nota)
    if args.tests:
        for tid, esito, nota in parse_tests_tsv(args.tests):
            tests[tid] = (esito, nota)
    counts = Counter(esito for esito, _ in tests.values())

    hardware = []
    for spec in args.hardware:
        parts = [p.strip() for p in spec.split("|")]
        if len(parts) != 4 or parts[2].upper() not in ESITI:
            raise die(f"--hardware '{spec}': atteso 'nome|GPU/firmware|ESITO|nota', ESITO in {ESITI}")
        hardware.append((parts[0], parts[1], parts[2].upper(), parts[3]))
    if not hardware:
        hardware = [
            ("VM QEMU UEFI", "firmware/RAM/accel da run", "NOT TESTED", "nessuna run dichiarata in generazione"),
            ("VM QEMU BIOS", "firmware/RAM/accel da run", "NOT TESTED", "nessuna run dichiarata in generazione"),
            ("PC reale", "modello/GPU da dichiarare", "NOT TESTED", "nessun hardware dichiarato in generazione"),
        ]

    lines = [
        f"# TushiOS {args.version} — Report di release",
        "",
        f"> Generato da `scripts/release-report.py` il {date.today().isoformat()} "
        "dai dati dell'artefatto. Esiti: PASS/FAIL/WARN/SKIP/NOT TESTED/BLOCCATO "
        "(vocabolario unico, `docs/TEST-PLAN.md`). Un PASS di una ISO precedente "
        "non viene mai ereditato.",
        "",
        f"**Versione:** {args.version}",
        f"**Build-id:** `{build_id}`",
        f"**Commit git:** `{commit}`" + (
            "" if args.commit or manifest.get("commit") else
            " (HEAD attuale: manca il manifest di build, NON necessariamente il commit che ha prodotto la ISO"
            + ("; working tree sporco" if dirty else "") + ")"),
        f"**ISO:** `{iso.name}`",
        f"**Dimensione:** {size} byte ({size / 1024**3:.2f} GiB)",
        f"**SHA256:** `{sha}`",
        f"**Pacchetti:** {len(pkgs)} ({pkg_source})",
        "",
        "## Pacchetti TushiOS e chiave",
        "",
        "| Pacchetto | Versione |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |" for k, v in local.items()] or ["| (nessuno) | — |"]
    lines += ["", "## Test", ""]
    if tests:
        summary = ", ".join(f"{e}: {counts[e]}" for e in ESITI if counts[e])
        lines += [f"Riepilogo: {summary} (totale {len(tests)} casi).", "",
                  "| ID | Esito | Evidenza/note |", "|---|---|---|"]
        lines += [f"| {tid} | {esito} | {nota} |" for tid, (esito, nota) in sorted(tests.items())]
    else:
        lines.append("**NOT TESTED**: nessuna matrice fornita (TEST-PLAN senza righe "
                     "esito e nessun --tests). Non promuovere questa ISO.")
    lines += ["", "## Hardware provato", "",
              "| Ambiente | GPU/firmware | Esito | Note |", "|---|---|---|---|"]
    lines += [f"| {n} | {g} | {e} | {nota} |" for n, g, e, nota in hardware]
    lines += ["", "## Problemi noti", ""]
    if args.known_issue:
        lines += [f"- {issue}" for issue in args.known_issue]
    else:
        lines.append("- Nessuno dichiarato in generazione: verificare "
                     "`docs/TEST-REPORT.md` e gate `docs/RELEASE-GATES.md` prima di pubblicare.")
    lines += ["",
              "Verifica: `sha256sum -c SHA256SUMS` sugli artefatti di "
              "`scripts/release.sh`; criteri di uscita in `docs/TEST-PLAN.md` §8, "
              "gate in `docs/RELEASE-GATES.md`.",
              ""]
    report = "\n".join(lines)
    if args.out:
        args.out.write_text(report)
        print(f"report scritto: {args.out}", file=sys.stderr)
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
