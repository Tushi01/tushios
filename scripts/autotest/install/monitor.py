#!/usr/bin/env python3
"""monitor.py — interazione host con la VM del test installazione via
monitor HMP di QEMU (socket unix): screenshot, tasti, digitazione, click.

Esempi (run-dir = quella passata a run-install.sh / run-disk.sh):
  monitor.py --run-dir out/qemu-runs/install-20 shot 01-desktop
  monitor.py --run-dir out/qemu-runs/install-20 key ctrl-alt-t
  monitor.py --run-dir out/qemu-runs/install-20 type tester
  monitor.py --run-dir out/qemu-runs/install-20 key tab tab ret
  monitor.py --run-dir out/qemu-runs/install-20 click 1010 645
  monitor.py --run-dir out/qemu-runs/install-20 info
  monitor.py --run-dir out/qemu-runs/install-20 quit

Note di campo (docs/INSTALL-TEST-PLAN.md §2, §5):
- Tastiera prima del mouse: i click via tablet nelle run boot-uefi-01/02
  sono risultati inaffidabili. Qui `click` converte i pixel schermo
  (default 1280x800) nella scala assoluta 0..32767 che mouse_move si
  aspetta con usb-tablet; calibrare comunque con uno shot prima/dopo.
- `type` accetta solo caratteri sicuri rispetto al layout guest italiano:
  lettere, cifre, spazio. sendkey invia scancode posizione-US: i simboli
  cambiano col layout IT, quindi utente/password di test sono senza
  simboli apposta (piano §3). Altri caratteri = errore esplicito.
- In TCG ogni azione va seguita da attesa + shot di verifica: mai
  sequenze cieche lunghe.
"""
import argparse
import os
import socket
import subprocess
import sys
import time

# Carattere -> nome tasto HMP sendkey. Solo layout-safe (vedi docstring).
KEYMAP = {c: c for c in "abcdefghijklmnopqrstuvwxyz0123456789"}
KEYMAP.update({c: "shift-" + c.lower() for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"})
KEYMAP[" "] = "spc"


class Monitor:
    def __init__(self, sock_path, dry_run=False):
        self.sock_path = sock_path
        self.dry_run = dry_run

    def cmd(self, command, wait=0.6):
        """Invia un comando HMP e restituisce la risposta testuale."""
        if self.dry_run:
            print(f"[dry-run] HMP: {command}")
            return ""
        s = socket.socket(socket.AF_UNIX)
        s.settimeout(15)
        try:
            s.connect(self.sock_path)
        except OSError as e:
            sys.exit(f"monitor non raggiungibile ({self.sock_path}): {e}\n"
                     "La VM e' viva? Controlla qemu.pid nella run-dir.")
        time.sleep(0.2)
        try:
            s.recv(65536)  # banner/prompt HMP
        except OSError:
            pass
        s.sendall((command + "\n").encode())
        time.sleep(wait)
        out = b""
        try:
            while True:
                chunk = s.recv(65536)
                if not chunk:
                    break
                out += chunk
                if len(chunk) < 65536:
                    break
        except OSError:
            pass
        s.close()
        return out.decode(errors="replace")

    def shot(self, run_dir, name):
        shots = os.path.join(run_dir, "shots")
        os.makedirs(shots, exist_ok=True)
        ppm = os.path.join(shots, name + ".ppm")
        png = os.path.join(shots, name + ".png")
        self.cmd(f"screendump {ppm}", wait=1.0)
        if self.dry_run:
            print(f"[dry-run] convertirei {ppm} -> {png}")
            return
        for _ in range(20):
            if os.path.isfile(ppm) and os.path.getsize(ppm) > 0:
                break
            time.sleep(0.5)
        if not (os.path.isfile(ppm) and os.path.getsize(ppm) > 0):
            sys.exit(f"screendump fallito: nessun {ppm} (VM viva? info)")
        try:
            from PIL import Image
            Image.open(ppm).save(png)
        except Exception:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                            "-i", ppm, png], check=True)
        os.remove(ppm)  # i PPM 1280x800 pesano ~3 MB l'uno
        print(f"screenshot: {png} ({os.path.getsize(png)} byte)")

    def key(self, keys, hold_ms=50, gap=0.35):
        for k in keys:
            self.cmd(f"sendkey {k} {hold_ms}", wait=gap)
            print(f"tasto: {k}")

    def type_text(self, text, gap=0.18):
        bad = [c for c in text if c not in KEYMAP]
        if bad:
            sys.exit(f"caratteri non layout-safe per sendkey: {bad!r}. "
                     "Usa solo lettere/cifre/spazio (piano §3) o key espliciti.")
        for c in text:
            self.cmd(f"sendkey {KEYMAP[c]} 50", wait=gap)
        print(f"digitati {len(text)} caratteri")

    def click(self, x, y, width, height):
        # mouse_move con device assoluto (usb-tablet) vuole 0..32767,
        # NON pixel: passare pixel grezzi parcheggia il cursore in alto
        # a sinistra (probabile causa dei click falliti nelle run 01/02).
        ax = round(x * 32767 / max(width - 1, 1))
        ay = round(y * 32767 / max(height - 1, 1))
        self.cmd(f"mouse_move {ax} {ay}", wait=0.8)
        self.cmd("mouse_button 1", wait=0.4)
        self.cmd("mouse_button 0", wait=0.6)
        print(f"click pixel ({x},{y}) su {width}x{height} -> assoluto ({ax},{ay})")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run-dir", required=True,
                   help="run-dir di run-install.sh/run-disk.sh (contiene monitor.sock e shots/)")
    p.add_argument("--dry-run", action="store_true",
                   help="stampa i comandi HMP senza contattare QEMU")
    sub = p.add_subparsers(dest="action", required=True)
    sp = sub.add_parser("shot", help="screendump -> shots/<nome>.png")
    sp.add_argument("name")
    kp = sub.add_parser("key", help="sendkey uno o piu' tasti (es. tab ret, ctrl-alt-t, alt-f4)")
    kp.add_argument("keys", nargs="+")
    tp = sub.add_parser("type", help="digita testo layout-safe (lettere/cifre/spazio)")
    tp.add_argument("text")
    cp = sub.add_parser("click", help="click sinistro a coordinate pixel schermo")
    cp.add_argument("x", type=int)
    cp.add_argument("y", type=int)
    cp.add_argument("--width", type=int, default=1280)
    cp.add_argument("--height", type=int, default=800)
    sub.add_parser("info", help="info status del monitor")
    sub.add_parser("quit", help="chiude QEMU (fine fase; poi rm guest-ram.bin)")
    sub.add_parser("powerdown", help="ACPI powerdown al guest (spegnimento pulito)")
    args = p.parse_args()

    run_dir = os.path.abspath(args.run_dir)
    mon = Monitor(os.path.join(run_dir, "monitor.sock"), dry_run=args.dry_run)
    if args.action == "shot":
        mon.shot(run_dir, args.name)
    elif args.action == "key":
        mon.key(args.keys)
    elif args.action == "type":
        mon.type_text(args.text)
    elif args.action == "click":
        mon.click(args.x, args.y, args.width, args.height)
    elif args.action == "info":
        print(mon.cmd("info status"))
    elif args.action == "quit":
        mon.cmd("quit")
        print("quit inviato: verifica che il pid in qemu.pid sia uscito, poi rm guest-ram.bin")
    elif args.action == "powerdown":
        mon.cmd("system_powerdown")
        print("system_powerdown inviato: attendi lo spegnimento guest (shot/info)")


if __name__ == "__main__":
    main()
