#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""TushiOS Emergenza: riparare un'installazione che non si avvia.

Pensato per la live USB: il computer installato non parte (aggiornamento
andato male, menu di avvio rotto, desktop KDE incasinato) e l'utente,
che arriva da Windows, non deve aprire un terminale. La finestra:

1. cerca le installazioni TushiOS sui dischi (partizioni Btrfs/ext4,
   riconosciute da /etc/os-release; volumi LUKS da sbloccare a parte);
2. per l'installazione scelta offre, con conferma chiara e pulsante
   predefinito «Annulla»:
   - tornare a una copia di sicurezza (snapshot Btrfs, delegato a
     tushios-update --rollback in chroot: logica esistente);
   - riparare l'avvio GRUB (grub-install + grub-mkconfig in chroot);
   - reimpostare il desktop KDE di un utente (backup prima, mai
     cancellazioni).

Architettura e sicurezza:
- la GUI gira SEMPRE come utente normale (da root si rifiuta);
- tutto ciò che richiede privilegi passa da pkexec verso l'helper
  dedicato /usr/lib/tushios-emergency/tushios-emergency-helper
  (policy org.tushios.emergency, auth_admin_keep: una password per
  tutto il flusso). Nessuna shell viene mai invocata;
- la stessa interfaccia esiste da riga di comando (sottocomandi
  scan/snapshots/rollback/grub-repair/kde-reset/unlock), con
  conferma digitata obbligatoria e --dry-run per vedere il piano.

Modalità --demo: installazioni finte, nessun pkexec, nessuna modifica.
La logica pura sta in emergency_core.py ed è testata senza display.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import shutil
import subprocess
import sys

for _candidate in (os.path.dirname(os.path.abspath(__file__)),
                   "/usr/lib/tushios-emergency"):
    if os.path.isfile(os.path.join(_candidate, "emergency_core.py")):
        sys.path.insert(0, _candidate)
        break

import emergency_core as core  # noqa: E402

VERSION = core.VERSION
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


APP_NAME = core.APP_NAME
HELPER = "/usr/lib/tushios-emergency/tushios-emergency-helper"

# Palette ufficiale TushiOS (stessa di welcome/recovery).
NAVY = "#0B1533"
BLUE_DARK = "#1D4ED8"
LIGHT = "#F4F7FF"
TEXT_DARK = "#111827"
TEXT_MUTED = "#52607A"
BORDER = "#DCE4F5"


def helper_path() -> str:
    """Percorso helper; override solo nei test automatici su host."""
    if os.environ.get("TUSHIOS_EMERGENCY_TEST") == "1":
        return os.environ.get("TUSHIOS_EMERGENCY_HELPER", HELPER)
    return HELPER


def helper_argv(args: list[str]) -> list[str]:
    """pkexec se utente normale; diretto se già root (CLI da live)."""
    if os.geteuid() == 0:
        return [helper_path(), *args]
    return ["pkexec", helper_path(), *args]


def run_helper(args: list[str], *, input_text: str | None = None,
               stream: bool = False) -> tuple[int, str, str]:
    """Esegue l'helper. Ritorna (rc, stdout, stderr).

    rc 126/127 di pkexec = password annullata / non autorizzato:
    tradotti in italiano umano dal chiamante.
    """
    try:
        if stream:
            proc = subprocess.run(helper_argv(args), input=input_text,
                                  text=True)
            return proc.returncode, "", ""
        proc = subprocess.run(helper_argv(args), input=input_text,
                              capture_output=True, text=True,
                              timeout=1800)
        return proc.returncode, proc.stdout, proc.stderr
    except FileNotFoundError:
        return 127, "", ("Componente di emergenza non trovato "
                         f"({helper_path()} o pkexec mancanti).")
    except subprocess.TimeoutExpired:
        return 1, "", "Operazione troppo lunga: interrotta."


def helper_json(args: list[str],
                input_text: str | None = None) -> tuple[int, dict]:
    rc, out, err = run_helper(args, input_text=input_text)
    if rc in (126, 127) and os.geteuid() != 0:
        return rc, {"error": "pkexec-cancelled",
                    "message": core.human_error("pkexec-cancelled")}
    try:
        data = json.loads(out) if out.strip() else {}
    except ValueError:
        data = {}
    if rc != 0 and "message" not in data:
        data = {"error": "helper-failed",
                "message": (err or out).strip()
                or "Operazione non riuscita."}
    return rc, data


# ------------------------------------------------------------------- CLI
def _print_installs(data: dict) -> None:
    installs = data.get("installs") or []
    if not installs:
        print(core.human_error("no-install"))
    for install in installs:
        print(f"- {core.describe_install(install)}")
        users = ", ".join(u["name"] for u in install.get("users") or [])
        if users:
            print(f"  utenti: {users}")
        if install.get("already_mounted"):
            print("  attenzione: disco già in uso, chiudi chi lo sta "
                  "usando prima di ripararlo")
    for locked in data.get("locked") or []:
        print(f"- Disco cifrato da sbloccare: {locked['device']} "
              f"({locked.get('size', '')}) — "
              f"tushios-emergency unlock {locked['device']}")
    for error in data.get("errors") or []:
        print(f"- {error['device']}: {error['message']}")


def _find_install(device: str) -> dict | None:
    rc, data = helper_json(["scan"])
    if rc != 0:
        return None
    for install in data.get("installs") or []:
        if install["device"] == device:
            return install
    return None


def _confirm_or_ask(action: str, install: dict | None, extra: str,
                    given: str | None) -> str | None:
    """Testo di conferma + parola digitata. None = annullato."""
    token = core.CONFIRM_TOKENS[action]
    if install is not None:
        print(core.confirm_text(action, install, extra))
    if given is not None:
        return given if given == token else None
    try:
        answer = input(f"Scrivi {token} per confermare, "
                       "oppure premi Invio per annullare: ").strip()
    except EOFError:
        return None
    return answer if answer == token else None


def cli(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="tushios-emergency",
        description="TushiOS Emergenza: ripara un'installazione che "
                    "non si avvia, dalla live USB.")
    parser.add_argument("--version", action="store_true",
                        help="mostra la versione")
    parser.add_argument("--check", action="store_true",
                        help="verifica helper/pkexec senza GUI")
    parser.add_argument("--demo", action="store_true",
                        help="finestra con dati di esempio, "
                             "nessuna modifica")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("scan", help="cerca le installazioni TushiOS")
    p_snap = sub.add_parser("snapshots",
                            help="elenca le copie di sicurezza")
    p_snap.add_argument("device")
    for name, help_text in (
            ("rollback", "torna a una copia di sicurezza"),
            ("grub-repair", "ripara l'avvio GRUB"),
            ("kde-reset", "reimposta il desktop KDE di un utente"),
            ("unlock", "sblocca un disco cifrato LUKS")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("device")
        if name == "rollback":
            p.add_argument("number")
        if name == "kde-reset":
            p.add_argument("username")
        if name != "unlock":
            p.add_argument("--dry-run", action="store_true",
                           help="mostra il piano, non modifica nulla")
            p.add_argument("--confirm", metavar="PAROLA",
                           help="parola di conferma esplicita "
                                "(RIPRISTINA/RIPARA/REIMPOSTA)")
    args = parser.parse_args(argv)

    if args.version:
        print(f"tushios-emergency {VERSION}")
        return 0
    if args.check:
        ok = os.path.isfile(helper_path()) and bool(
            shutil.which("pkexec"))
        print("Helper:", helper_path(),
              "presente" if os.path.isfile(helper_path()) else "MANCANTE")
        print("pkexec:", shutil.which("pkexec") or "MANCANTE")
        print("Core:", core.VERSION)
        return 0 if ok else 1
    if args.demo or args.command is None:
        return run_gui(demo=args.demo)

    if args.command == "scan":
        rc, data = helper_json(["scan"])
        if rc != 0:
            print(data.get("message", "Ricerca non riuscita."),
                  file=sys.stderr)
            return rc
        _print_installs(data)
        return 0
    if args.command == "snapshots":
        rc, data = helper_json(["snapshots", args.device])
        if rc != 0:
            print(data.get("message", "Elenco non riuscito."),
                  file=sys.stderr)
            return rc
        snaps = data.get("snapshots") or []
        if not snaps:
            print(core.human_error("no-snapshots"))
        for snap in snaps:
            print(f"- copia {snap['number']} · {snap.get('date', '')} "
                  f"· {snap.get('description', '')}")
        return 0
    if args.command == "unlock":
        passphrase = getpass.getpass(
            "Passphrase del disco cifrato (non verrà mostrata): ")
        rc, data = helper_json(["unlock", args.device],
                               input_text=passphrase + "\n")
        passphrase = ""
        if rc != 0:
            print(data.get("message", "Sblocco non riuscito."),
                  file=sys.stderr)
            return rc
        print("Disco sbloccato. Ora ripeti: tushios-emergency scan")
        return 0

    # Azioni che modificano: dry-run libero, altrimenti conferma.
    action = args.command
    helper_args = [action, args.device]
    extra = ""
    if action == "rollback":
        helper_args.append(args.number)
        extra = f"numero {args.number}"
    if action == "kde-reset":
        helper_args.append(args.username)
        extra = f"«{args.username}»"
    if args.dry_run:
        rc, data = helper_json([*helper_args, "--dry-run"])
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return rc
    install = _find_install(args.device)
    if install is None:
        print(core.human_error("not-tushios"), file=sys.stderr)
        return 4
    token = _confirm_or_ask(action, install, extra, args.confirm)
    if token is None:
        print("Annullato: nessuna modifica è stata fatta.")
        return 0
    rc, _out, err = run_helper([*helper_args, "--confirm", token],
                               stream=True)
    if rc in (126, 127) and os.geteuid() != 0:
        print(core.human_error("pkexec-cancelled"), file=sys.stderr)
    elif err:
        print(err, file=sys.stderr)
    return rc


# ------------------------------------------------------------------- GUI
DEMO_INSTALLS = [{
    "device": "/dev/nvme0n1p2", "fstype": "btrfs", "label": "",
    "uuid": "demo", "size": "238G", "pretty_name": "TushiOS 0.1-alpha",
    "version_id": "0.1-alpha", "hostname": "pc-di-tushi",
    "users": [{"name": "tushi", "uid": 1000, "gid": 1000,
               "home": "/home/tushi"}],
    "has_snapshots": True, "already_mounted": [],
}]
DEMO_SNAPSHOTS = [
    {"number": 42, "type": "pre", "date": "2026-12-20 18:30:00",
     "description": "TushiOS: prima aggiornamento 2026-12-20 18:30"},
    {"number": 41, "type": "single", "date": "2026-12-19 09:15:00",
     "description": "timeline"},
]


def run_gui(demo: bool = False) -> int:
    if os.geteuid() == 0 and not demo:
        print("TushiOS Emergenza va avviata come utente normale: la "
              "password di amministratore verrà chiesta solo per le "
              "riparazioni.", file=sys.stderr)
        return 6
    try:
        from PyQt6.QtCore import QProcess, Qt
        from PyQt6.QtWidgets import (
            QApplication, QComboBox, QInputDialog, QLabel, QListWidget,
            QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton,
            QHBoxLayout, QVBoxLayout, QWidget,
        )
    except Exception as exc:  # Qt assente: messaggio chiaro
        print(f"Impossibile avviare l'interfaccia grafica (PyQt6): "
              f"{exc}", file=sys.stderr)
        print("Puoi usare la riga di comando: "
              "tushios-emergency scan", file=sys.stderr)
        return 2

    app = QApplication(sys.argv)
    app.setApplicationName("tushios-emergency")
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("TushiOS")
    app.setDesktopFileName("tushios-emergency")
    if ui is not None:
        ui.apply_app(app, "tushios-emergency", APP_NAME, icon_name="tushios-emergency")

    win = QWidget()
    win.setWindowTitle(APP_NAME)
    win.resize(720, 680)
    win.setMinimumSize(580, 540)
    win.setStyleSheet(f"""
        QWidget {{ background: {LIGHT}; color: {TEXT_DARK}; }}
        QLabel#titolo {{ font-size: 20px; font-weight: 700;
                         color: {NAVY}; }}
        QLabel#sotto {{ color: {TEXT_MUTED}; }}
        QListWidget {{ background: white; border: 1px solid {BORDER};
                       border-radius: 10px; padding: 6px; }}
        QListWidget::item {{ padding: 10px; border-radius: 8px; }}
        QListWidget::item:selected {{ background: #DBEAFE;
                                      color: {NAVY}; }}
        QPushButton {{ padding: 10px 16px; border-radius: 8px;
                       border: 1px solid {BORDER}; background: white; }}
        QPushButton#primario {{ background: {BLUE_DARK}; color: white;
                                font-weight: 700; border: none; }}
        QPushButton:disabled {{ color: #94A3B8; }}
        QPlainTextEdit {{ background: white;
                          border: 1px solid {BORDER};
                          border-radius: 8px; font-size: 11px; }}
    """)

    if ui is not None and ui.is_dark(app):
        # Niente isola chiara su desktop scuro (ISO13 I3).
        win.setStyleSheet(win.styleSheet() + f"""
            QWidget {{ background: {ui.C['navy']};
                       color: {ui.C['textLight']}; }}
            QLabel#titolo {{ color: {ui.C['textLight']}; }}
            QLabel#sotto {{ color: {ui.C['textMutedOnDark']}; }}
            QListWidget, QPlainTextEdit {{
                background: {ui.C['surfaceDark']};
                border-color: {ui.C['borderDark']};
                color: {ui.C['textLight']}; }}
            QListWidget::item:selected {{
                background: {ui.C['blue']}; color: {ui.C['white']}; }}
            QPushButton {{ background: {ui.C['surfaceDark']};
                border-color: {ui.C['borderDark']};
                color: {ui.C['textLight']}; }}
        """)

    layout = QVBoxLayout(win)
    layout.setContentsMargins(24, 20, 24, 20)
    layout.setSpacing(10)
    titolo = QLabel("Il computer non si avvia? Ripariamolo da qui")
    titolo.setObjectName("titolo")
    layout.addWidget(titolo)
    sotto = QLabel(
        "Stai usando la chiavetta USB di TushiOS. Da qui posso cercare "
        "l'installazione sul disco e ripararla: tornare a una copia di "
        "sicurezza, sistemare l'avvio o reimpostare il desktop. "
        "Niente viene modificato senza la tua conferma.")
    sotto.setObjectName("sotto")
    sotto.setWordWrap(True)
    layout.addWidget(sotto)

    stato = QLabel("Premi «Cerca installazioni» per iniziare. "
                   "Ti verrà chiesta la password di amministratore.")
    stato.setWordWrap(True)
    layout.addWidget(stato)

    lista = QListWidget()
    layout.addWidget(lista, 1)
    lista_snap = QListWidget()
    lista_snap.setVisible(False)
    layout.addWidget(lista_snap, 1)

    riga_utente = QHBoxLayout()
    riga_utente.addWidget(QLabel("Utente per il reset del desktop:"))
    combo_utente = QComboBox()
    riga_utente.addWidget(combo_utente, 1)
    layout.addLayout(riga_utente)

    log = QPlainTextEdit()
    log.setReadOnly(True)
    log.setMaximumHeight(140)
    log.setVisible(False)
    layout.addWidget(log)

    btn_cerca = QPushButton("Cerca installazioni")
    btn_cerca.setObjectName("primario")
    btn_sblocca = QPushButton("Sblocca disco cifrato…")
    btn_sblocca.setVisible(False)
    btn_copie = QPushButton("Mostra copie di sicurezza")
    btn_rollback = QPushButton("Ripristina questa copia")
    btn_grub = QPushButton("Ripara l'avvio (GRUB)")
    btn_kde = QPushButton("Reimposta desktop KDE")
    btn_chiudi = QPushButton("Chiudi")
    for btn in (btn_copie, btn_rollback, btn_grub, btn_kde):
        btn.setEnabled(False)
    btn_rollback.setVisible(False)
    riga1 = QHBoxLayout()
    riga1.addWidget(btn_cerca)
    riga1.addWidget(btn_sblocca)
    riga1.addStretch(1)
    riga1.addWidget(btn_chiudi)
    layout.addLayout(riga1)
    riga2 = QHBoxLayout()
    riga2.addWidget(btn_copie)
    riga2.addWidget(btn_rollback)
    riga2.addWidget(btn_grub)
    riga2.addWidget(btn_kde)
    layout.addLayout(riga2)

    state: dict = {"installs": [], "locked": [], "snapshots": [],
                   "proc": None, "buffer": "", "on_done": None}

    def selected_install() -> dict | None:
        row = lista.currentRow()
        if 0 <= row < len(state["installs"]):
            return state["installs"][row]
        return None

    def refresh_buttons() -> None:
        install = selected_install()
        busy = state["proc"] is not None
        btn_cerca.setEnabled(not busy)
        btn_sblocca.setVisible(bool(state["locked"]))
        btn_sblocca.setEnabled(not busy)
        for btn in (btn_grub, btn_kde):
            btn.setEnabled(bool(install) and not busy)
        btn_copie.setEnabled(
            bool(install and install.get("has_snapshots")) and not busy)
        snap_row = lista_snap.currentRow()
        btn_rollback.setEnabled(
            bool(install) and 0 <= snap_row < len(state["snapshots"])
            and not busy)

    def show_installs(data: dict) -> None:
        state["installs"] = data.get("installs") or []
        state["locked"] = data.get("locked") or []
        lista.clear()
        for install in state["installs"]:
            item = QListWidgetItem(core.describe_install(install))
            lista.addItem(item)
        if state["installs"]:
            lista.setCurrentRow(0)
            stato.setText(
                "Ho trovato l'installazione qui sotto. Scegli cosa "
                "riparare: ogni azione chiede conferma prima di "
                "modificare qualcosa.")
        else:
            stato.setText(core.human_error("no-install"))
        for error in data.get("errors") or []:
            log.setVisible(True)
            log.appendPlainText(f"{error['device']}: "
                                f"{error['message']}")
        on_install_changed()
        refresh_buttons()

    def on_install_changed() -> None:
        install = selected_install()
        combo_utente.clear()
        if install:
            for user in install.get("users") or []:
                combo_utente.addItem(user["name"])
        lista_snap.setVisible(False)
        btn_rollback.setVisible(False)
        state["snapshots"] = []
        refresh_buttons()

    def start_helper(args: list[str], on_done,
                     input_text: str | None = None,
                     stream_log: bool = False) -> None:
        if demo:
            QMessageBox.information(
                win, APP_NAME,
                "Modalità demo: nessuna modifica viene fatta.")
            return
        proc = QProcess(win)
        state["proc"] = proc
        state["buffer"] = ""
        state["on_done"] = on_done
        proc.setProcessChannelMode(
            QProcess.ProcessChannelMode.MergedChannels)

        def on_output() -> None:
            text = bytes(proc.readAllStandardOutput()).decode(
                "utf-8", "replace")
            if stream_log:
                log.setVisible(True)
                log.appendPlainText(text.rstrip("\n"))
            else:
                state["buffer"] += text

        def on_finished(rc: int, _status) -> None:
            state["proc"] = None
            callback = state["on_done"]
            state["on_done"] = None
            refresh_buttons()
            if callback:
                callback(rc, state["buffer"])

        proc.readyReadStandardOutput.connect(on_output)
        proc.finished.connect(on_finished)
        refresh_buttons()
        argv = helper_argv(args)
        proc.start(argv[0], argv[1:])
        if input_text is not None:
            proc.write(input_text.encode())
            proc.closeWriteChannel()

    def json_callback(rc: int, text: str) -> dict | None:
        if rc in (126, 127):
            stato.setText(core.human_error("pkexec-cancelled"))
            return None
        try:
            data = json.loads(text) if text.strip() else {}
        except ValueError:
            data = {}
        if rc != 0:
            stato.setText(data.get("message")
                          or "Operazione non riuscita.")
            return None
        return data

    def do_scan() -> None:
        if demo:
            show_installs({"installs": DEMO_INSTALLS, "locked": [],
                           "errors": []})
            return
        stato.setText("Cerco le installazioni sui dischi…")
        start_helper(["scan"],
                     lambda rc, text: (data := json_callback(rc, text))
                     and show_installs(data))

    def do_unlock() -> None:
        locked = state["locked"]
        if not locked:
            return
        device = locked[0]["device"]
        passphrase, ok = QInputDialog.getText(
            win, APP_NAME,
            f"Passphrase del disco cifrato {device}:",
            echo=QInputDialog.EchoMode.Password)
        if not ok or not passphrase:
            return
        stato.setText("Sblocco il disco cifrato…")
        start_helper(
            ["unlock", device],
            lambda rc, text: json_callback(rc, text) and do_scan(),
            input_text=passphrase + "\n")

    def do_snapshots() -> None:
        install = selected_install()
        if not install:
            return
        if demo:
            show_snapshots(DEMO_SNAPSHOTS)
            return
        stato.setText("Leggo le copie di sicurezza…")
        start_helper(
            ["snapshots", install["device"]],
            lambda rc, text: (data := json_callback(rc, text))
            and show_snapshots(data.get("snapshots") or []))

    def show_snapshots(snaps: list[dict]) -> None:
        state["snapshots"] = snaps
        lista_snap.clear()
        for snap in snaps:
            lista_snap.addItem(QListWidgetItem(
                f"Copia {snap['number']} · {snap.get('date', '')} · "
                f"{snap.get('description', '')}"))
        lista_snap.setVisible(bool(snaps))
        btn_rollback.setVisible(bool(snaps))
        if snaps:
            lista_snap.setCurrentRow(0)
            stato.setText("Scegli la copia a cui tornare, poi premi "
                          "«Ripristina questa copia».")
        else:
            stato.setText(core.human_error("no-snapshots"))
        refresh_buttons()

    def confirm(action: str, extra: str) -> bool:
        install = selected_install()
        if not install:
            return False
        box = QMessageBox(win)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(core.confirm_text(action, install, extra))
        btn_si = box.addButton("Sì, procedi",
                               QMessageBox.ButtonRole.AcceptRole)
        btn_no = box.addButton("Annulla",
                               QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_no)  # predefinito: non fare nulla
        box.exec()
        return box.clickedButton() is btn_si

    def action_done(rc: int, _text: str) -> None:
        if rc in (126, 127):
            stato.setText(core.human_error("pkexec-cancelled"))
        elif rc == 0:
            stato.setText("Fatto. Togli la chiavetta USB e riavvia il "
                          "computer per verificare.")
        else:
            stato.setText("Operazione non riuscita: leggi i dettagli "
                          "qui sotto. Nessuna modifica a metà in "
                          "silenzio: o è riuscita tutta, o non è "
                          "stata applicata.")

    def do_rollback() -> None:
        install = selected_install()
        row = lista_snap.currentRow()
        if not install or not (0 <= row < len(state["snapshots"])):
            return
        snap = state["snapshots"][row]
        if not confirm("rollback", f"numero {snap['number']}"):
            return
        stato.setText("Ripristino in corso: non spegnere il "
                      "computer…")
        start_helper(
            ["rollback", install["device"], str(snap["number"]),
             "--confirm", core.CONFIRM_TOKENS["rollback"]],
            action_done, stream_log=True)

    def do_grub() -> None:
        if not confirm("grub-repair", ""):
            return
        install = selected_install()
        stato.setText("Riparazione dell'avvio in corso…")
        start_helper(
            ["grub-repair", install["device"], "--confirm",
             core.CONFIRM_TOKENS["grub-repair"]],
            action_done, stream_log=True)

    def do_kde() -> None:
        install = selected_install()
        username = combo_utente.currentText()
        if not install or not username:
            stato.setText("Scegli prima un utente dell'installazione.")
            return
        if not confirm("kde-reset", f"«{username}»"):
            return
        stato.setText("Reimposto il desktop…")
        start_helper(
            ["kde-reset", install["device"], username, "--confirm",
             core.CONFIRM_TOKENS["kde-reset"]],
            action_done, stream_log=True)

    btn_cerca.clicked.connect(do_scan)
    btn_sblocca.clicked.connect(do_unlock)
    btn_copie.clicked.connect(do_snapshots)
    btn_rollback.clicked.connect(do_rollback)
    btn_grub.clicked.connect(do_grub)
    btn_kde.clicked.connect(do_kde)
    btn_chiudi.clicked.connect(win.close)
    lista.currentRowChanged.connect(lambda _row: on_install_changed())
    lista_snap.currentRowChanged.connect(lambda _row: refresh_buttons())
    refresh_buttons()
    if demo:
        show_installs({"installs": DEMO_INSTALLS, "locked": [],
                       "errors": []})
    win.show()
    return app.exec()


def main(argv: list[str] | None = None) -> int:
    return cli(list(sys.argv[1:] if argv is None else argv))


if __name__ == "__main__":
    raise SystemExit(main())
