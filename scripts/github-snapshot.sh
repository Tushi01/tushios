#!/usr/bin/env bash
# Rigenera la directory snapshot per il push GitHub (connettore Muse,
# snapshot UTF-8: niente binari/symlink/storia). NON fa push e NON tocca
# il record di sincronizzazione *.muse-github-snapshot-sync.json.
#
# Selezione: path del manifest esistente (se ancora presenti) + nuovi
# file secondo le regole: tracciati o non ignorati, non symlink, UTF-8
# valido; docs/test-evidence/ solo *.md (log/screenshot restano fuori).
# Output: copia in <snapshot>/, manifest <snapshot>/_PUSH-MANIFEST.txt,
# lista path NUL-terminata in <snapshot>.paths (fuori dalla sorgente).
#
# Uso: scripts/github-snapshot.sh [--dry-run] [--source DIR] [--snapshot DIR]
set -euo pipefail

DRY_RUN=0
SOURCE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SNAPSHOT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --source) SOURCE="$2"; shift 2 ;;
    --snapshot) SNAPSHOT="$2"; shift 2 ;;
    *) echo "opzione sconosciuta: $1" >&2; exit 2 ;;
  esac
done
SOURCE="$(cd "$SOURCE" && pwd)"
[ -n "$SNAPSHOT" ] || SNAPSHOT="${SOURCE}-github-snapshot"
MANIFEST="$SNAPSHOT/_PUSH-MANIFEST.txt"
PATHS_FILE="${SNAPSHOT}.paths"

python3 - "$SOURCE" "$SNAPSHOT" "$MANIFEST" "$PATHS_FILE" "$DRY_RUN" <<'PY'
import os, shutil, subprocess, sys
from pathlib import Path

source, snapshot, manifest, paths_file = map(Path, sys.argv[1:5])
dry = sys.argv[5] == "1"

# Selezione precedente dal manifest (base da preservare).
old = []
if manifest.is_file():
    old = [l for l in manifest.read_text(encoding="utf-8").splitlines() if l]
old_set = set(old)

# Candidati: tracciati + non tracciati non ignorati, senza symlink.
out = subprocess.check_output(
    ["git", "-C", str(source), "ls-files", "-s",
     "--cached", "--others", "--exclude-standard", "-z"])
selected = []
for entry in out.split(b"\0"):
    if not entry:
        continue
    meta, tab, raw = entry.partition(b"\t")
    if tab:  # tracciato: "<mode> <sha> <stage>\t<path>"
        mode = meta.split()[0].decode()
        rel = raw.decode("utf-8", "surrogateescape")
    else:  # non tracciato non ignorato: solo path
        mode = "100644"
        rel = meta.decode("utf-8", "surrogateescape")
    if mode == "120000" or rel == "_PUSH-MANIFEST.txt":
        continue
    if rel.endswith(".muse-github-snapshot-sync.json"):
        continue
    if rel.startswith("docs/test-evidence/") and not rel.endswith(".md"):
        continue
    path = source / rel
    if path.is_symlink() or not path.is_file():
        continue
    try:
        path.read_bytes().decode("utf-8")
    except (UnicodeDecodeError, OSError):
        continue  # binario: lo snapshot del connettore lo rifiuterebbe
    selected.append(rel)

# Manifest precedente prima (ordine stabile), poi i nuovi ordinati.
selected_set = set(selected)
ordered = [p for p in old if p in selected_set]
ordered += sorted(selected_set - old_set)
added = sorted(selected_set - old_set)
removed = sorted(old_set - selected_set)
total = sum((source / p).stat().st_size for p in ordered)

print(f"selezione: {len(ordered)} file, {total} byte "
      f"({total / 1048576:.2f} MiB), limiti connettore 2000 file / 16 MiB")
print(f"delta vs manifest precedente ({len(old)} file): "
      f"+{len(added)} -{len(removed)}")
for p in added:
    print(f"  + {p}")
for p in removed:
    print(f"  - {p}")
if len(ordered) > 2000 or total > 16 * 1048576:
    sys.exit("ERRORE: selezione oltre i limiti snapshot")

# Secret scan sulla selezione (pattern noti; falsi positivi da rivedere).
import re
patterns = [r"BEGIN [A-Z ]*PRIVATE KEY", r"ghp_[A-Za-z0-9]{20,}",
            r"github_pat_[A-Za-z0-9_]{20,}", r"AKIA[0-9A-Z]{16}",
            r"sk-[A-Za-z0-9]{20,}"]
hits = []
for rel in ordered:
    text = (source / rel).read_text(encoding="utf-8", errors="strict")
    for pat in patterns:
        # La descrizione dello scan stesso non e' un segreto.
        if pat.startswith("BEGIN") and "secret" in text.lower() \
                and rel.endswith(("SECURITY-AUDIT.md", "GITHUB-PUBLISH-PLAN.md",
                                  "github-snapshot.sh")):
            continue
        if re.search(pat, text):
            hits.append(f"{rel}: /{pat}/")
if hits:
    print("SECRET SCAN: HIT", *hits, sep="\n  ")
    sys.exit(1)
print("secret scan: pulito (pattern chiave privata/token GitHub/AWS/sk-)")

if dry:
    print("dry-run: nessuna scrittura (snapshot, manifest, paths intatti)")
    sys.exit(0)

# Rigenerazione: svuota lo snapshot e ricopia dalla sorgente.
if snapshot.exists():
    shutil.rmtree(snapshot)
snapshot.mkdir(parents=True)
for rel in ordered:
    dest = snapshot / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / rel, dest)
manifest.write_text("\n".join(ordered) + "\n", encoding="utf-8")
paths_file.write_bytes(b"".join(p.encode() + b"\0" for p in ordered))

# Verifica finale: conteggio, nessun symlink, UTF-8, paths NUL.
copied = [p for p in snapshot.rglob("*") if p.is_file()]
assert len(copied) == len(ordered) + 1, "conteggio snapshot incoerente"
assert not any(p.is_symlink() for p in snapshot.rglob("*")), "symlink presente"
for rel in ordered:
    (snapshot / rel).read_bytes().decode("utf-8")
assert paths_file.read_bytes().count(b"\0") == len(ordered)
print(f"snapshot rigenerato: {snapshot} ({len(ordered)} file + manifest)")
print(f"manifest: {manifest}\npaths NUL: {paths_file}")
print("nessun push eseguito; record di sincronizzazione non toccato")
PY
