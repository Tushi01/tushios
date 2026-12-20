#!/usr/bin/env python3
"""Estrae i risultati dell'autotest TushiOS da un log (seriale o file).

Uso lato host, dopo un run QEMU:

    python3 scripts/autotest/parse-autotest-log.py <run>/serial.log
    python3 scripts/autotest/parse-autotest-log.py <run>/serial.log --json

Legge l'ultimo blocco TUSHIOS-AUTOTEST-BEGIN .. TUSHIOS-AUTOTEST-END
(il log seriale puo' contenere messaggi kernel interleaved e piu' run:
vince l'ultimo completo), stampa una tabella Markdown pronta da
incollare in docs/TEST-REPORT.md e un riepilogo.

Codici di uscita: 0 = result PASS, 1 = result FAIL, 2 = nessun blocco
autotest completo trovato (boot non arrivato all'autotest, seriale
non collegata, run ancora in corso...). Solo libreria standard.
"""

import argparse
import json
import re
import sys

BEGIN = "TUSHIOS-AUTOTEST-BEGIN"
END = "TUSHIOS-AUTOTEST-END"
SUMMARY = "TUSHIOS-AUTOTEST-SUMMARY"
CHECK_RE = re.compile(r"^\[(PASS|FAIL|WARN|SKIP)\]\s+(\S+)\s+(.*?)\s+::\s+(.*)$")
KV_RE = re.compile(r"(\w+)=([^\s]+)")


def extract_block(lines):
    """Ultimo blocco BEGIN..END completo, come lista di righe pulite."""
    block = None
    current = None
    for raw in lines:
        line = raw.rstrip("\r\n")
        # La seriale puo' prefissare timestamp kernel: cerca i marcatori
        # ovunque nella riga, ma i controlli devono iniziare la riga
        # (dopo eventuale prefisso) per non confonderli con l'evidenza.
        if BEGIN in line:
            current = [line[line.index(BEGIN):]]
        elif current is not None:
            current.append(line)
            if END in line:
                block = current
                current = None
    return block


def parse(block):
    header = dict(KV_RE.findall(block[0]))
    summary = {}
    checks = []
    for line in block[1:]:
        if SUMMARY in line:
            summary = dict(KV_RE.findall(line[line.index(SUMMARY):]))
            continue
        m = CHECK_RE.match(line.strip())
        if m:
            status, check_id, desc, evidence = m.groups()
            checks.append({
                "id": check_id,
                "status": status,
                "description": desc,
                "evidence": evidence,
            })
    return header, summary, checks


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log", help="file di log (serial.log QEMU o log autotest); '-' = stdin")
    ap.add_argument("--json", action="store_true", help="output JSON invece di Markdown")
    args = ap.parse_args()

    if args.log == "-":
        lines = sys.stdin.readlines()
    else:
        with open(args.log, encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()

    block = extract_block(lines)
    if block is None:
        print("nessun blocco autotest completo (BEGIN..END) nel log: "
              "boot non arrivato all'autotest o seriale non collegata?",
              file=sys.stderr)
        return 2

    header, summary, checks = parse(block)
    result = summary.get("result", "SCONOSCIUTO")

    if args.json:
        print(json.dumps({"header": header, "summary": summary,
                          "checks": checks}, indent=2, ensure_ascii=False))
    else:
        print(f"Autotest TushiOS — modo {header.get('mode', '?')}, "
              f"utente {header.get('user', '?')}, kernel {header.get('kernel', '?')}, "
              f"{header.get('date', '?')}")
        print()
        print("| ID | Esito | Controllo | Evidenza |")
        print("|---|---|---|---|")
        for c in checks:
            evidence = c["evidence"].replace("|", "\\|")
            print(f"| {c['id']} | {c['status']} | {c['description']} | {evidence} |")
        print()
        print(f"**Risultato: {result}** — PASS {summary.get('pass', '?')}, "
              f"FAIL {summary.get('fail', '?')}, WARN {summary.get('warn', '?')}, "
              f"SKIP {summary.get('skip', '?')}, durata autotest {summary.get('duration', '?')}")

    return 0 if result == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
