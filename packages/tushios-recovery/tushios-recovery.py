#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ripristina TushiOS: tornare a una copia di sicurezza, senza terminale.

Pensata per chi arriva da Windows (come «Ripristino configurazione di
sistema»): elenco delle copie automatiche con data e descrizione in
italiano semplice, pulsante Ripristina, conferma chiara, fatto.

Architettura e sicurezza:
- questa finestra gira SEMPRE come utente normale, mai come root
  (se avviata da root si rifiuta: una GUI root è un rischio inutile);
- le azioni privilegiate passano da pkexec verso l'helper dedicato
  /usr/lib/tushios-recovery/tushios-recovery-helper (policy polkit
  org.tushios.recovery, auth_admin_keep: una password per elenco +
  ripristino). Nessuna shell viene mai esposta o invocata;
- il ripristino vero lo fa tushios-update --rollback (meccanismo
  esistente e testato: snapshot di sicurezza pre-ripristino,
  sostituzione del subvolume @, vecchio sistema conservato come
  @.pre-rollback-*, /home intatta). Qui non si duplica nulla.

La logica pura (parsing, descrizioni umane, testi di conferma/errori)
sta in cima al file senza import Qt: è testata da tests/ anche senza
display. PyQt6 viene importato solo per la GUI, come nella welcome.

Secondo flusso, «Ripristina il desktop»: se barra/menu/tema sono
incasinati, backup delle config KDE dell'utente + reset del layout
stile Windows 11 da /etc/skel, con recupero del backup. Logica
separata e testabile in tushios_kde_reset.py; gira tutto da utente
normale, MAI root e senza pkexec (sono file dell'utente).

Modalità --demo: copie finte, nessun pkexec, per provare la finestra
(e fare screenshot) su qualunque macchina. Non ripristina nulla.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Modulo del reset desktop: accanto a questo file nel repo, in
# /usr/lib/tushios-recovery da installato (la GUI è in /usr/bin).
for _dir in (Path(__file__).resolve().parent,
             Path("/usr/lib/tushios-recovery")):
    if (_dir / "tushios_kde_reset.py").is_file() \
            and str(_dir) not in sys.path:
        sys.path.insert(0, str(_dir))
import tushios_kde_reset as kde_reset  # noqa: E402

VERSION = "0.2.0"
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


APP_NAME = "Ripristina TushiOS"
HELPER = "/usr/lib/tushios-recovery/tushios-recovery-helper"
# Percorsi assoluti, mai ricerca nel PATH: un pkexec finto in una
# cartella utente nel PATH potrebbe chiedere la password di
# amministratore al posto di quello vero.
PKEXEC = "/usr/bin/pkexec"
SYSTEMCTL = "/usr/bin/systemctl"

# Palette ufficiale TushiOS (stessa della welcome).
NAVY = "#0B1533"
BLUE_DARK = "#1D4ED8"
TEAL = "#0E7490"
LIGHT = "#F4F7FF"
TEXT_DARK = "#111827"
TEXT_MUTED = "#52607A"
BORDER = "#DCE4F5"
WARN_BG = "#FEF3C7"
WARN_TEXT = "#92400E"

MESI = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno",
        "luglio", "agosto", "settembre", "ottobre", "novembre",
        "dicembre")


# ---------------------------------------------------------------- logica
def parse_date(value: object) -> datetime | None:
    """Data snapper -> datetime. Accetta i formati noti e l'epoch."""
    if isinstance(value, (int, float)) and value > 0:
        try:
            return datetime.fromtimestamp(value)
        except (OSError, OverflowError, ValueError):
            return None
    text = str(value or "").strip()
    if not text:
        return None
    if text.isdigit():
        return parse_date(int(text))
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d", "%a %d %b %Y %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:  # ISO con fuso, es. 2026-12-20T10:00:00+01:00
        return datetime.fromisoformat(text).replace(tzinfo=None)
    except ValueError:
        return None


def human_date(dt: datetime | None, now: datetime | None = None) -> str:
    """«20 dicembre 2026, ore 10:30» / «oggi, ore 10:30» / «ieri, ...»."""
    if dt is None:
        return "data non nota"
    now = now or datetime.now()
    ora = f"ore {dt:%H:%M}"
    if dt.date() == now.date():
        return f"oggi, {ora}"
    if dt.date() == (now - timedelta(days=1)).date():
        return f"ieri, {ora}"
    anno = "" if dt.year == now.year else f" {dt.year}"
    return f"{dt.day} {MESI[dt.month - 1]}{anno}, {ora}"


def human_day(dt: datetime | None, now: datetime | None = None) -> str:
    """Solo il giorno, per i titoli: «del 20 dicembre» / «di oggi»."""
    if dt is None:
        return ""
    now = now or datetime.now()
    if dt.date() == now.date():
        return "di oggi"
    if dt.date() == (now - timedelta(days=1)).date():
        return "di ieri"
    anno = "" if dt.year == now.year else f" {dt.year}"
    return f"del {dt.day} {MESI[dt.month - 1]}{anno}"


def human_title(snap: dict, now: datetime | None = None) -> str:
    """Titolo in italiano semplice da descrizione snapper + tipo.

    Le descrizioni reali in gioco: quelle di tushios-update
    («TushiOS: prima aggiornamento ...», «... dopo aggiornamento
    riuscito/fallito/interrotto ...», «... prima del rollback ...»),
    quelle di snap-pac (la riga di comando pacman) e le timeline.
    Tutto il resto degrada a un titolo generico onesto, mai gergo.
    """
    desc = str(snap.get("description", "")).strip()
    low = desc.lower()
    giorno = human_day(parse_date(snap.get("date")), now)
    suffisso = f" {giorno}" if giorno else ""

    if "prima aggiornamento" in low or "prima dell'aggiornamento" in low:
        return f"Prima dell'aggiornamento{suffisso}"
    if "dopo aggiornamento" in low or "dopo l'aggiornamento" in low:
        if "fallito" in low or "interrotto" in low:
            return f"Dopo un aggiornamento non riuscito{suffisso}"
        return f"Dopo l'aggiornamento riuscito{suffisso}"
    if "prima del rollback" in low or "prima del ripristino" in low:
        return f"Prima di un ripristino precedente{suffisso}"
    if low == "timeline" or snap.get("cleanup") == "timeline":
        return f"Copia automatica giornaliera{suffisso}"
    if "pacman" in low:
        # snap-pac salva il comando: traduciamolo in cosa stava per
        # succedere, che è ciò che l'utente deve riconoscere.
        if "-syu" in low or "-syyu" in low:
            return f"Prima di un aggiornamento{suffisso}"
        if re.search(r"pacman\s+-\w*r", low):
            return f"Prima di rimuovere un programma{suffisso}"
        if re.search(r"pacman\s+-\w*s", low):
            return f"Prima di installare un programma{suffisso}"
        return f"Prima di una modifica ai programmi{suffisso}"
    if desc and not desc.startswith("TushiOS:"):
        # Descrizione libera (es. creata a mano): mostrala com'è.
        return desc
    if snap.get("type") == "pre":
        return f"Prima di una modifica{suffisso}"
    return f"Copia di sicurezza del sistema{suffisso}"


def is_recommended(snap: dict, snapshots: list[dict]) -> bool:
    """Consigliata = la copia «prima dell'aggiornamento» più recente.

    È quella che risolve il caso tipico («dopo l'aggiornamento non
    funziona più»). Le copie «dopo aggiornamento fallito» non sono mai
    consigliate.
    """
    candidates = [
        s for s in snapshots
        if s.get("type") == "pre"
        and "fallito" not in str(s.get("description", "")).lower()
    ]
    if not candidates:
        return False
    newest = max(candidates, key=lambda s: s.get("number", 0))
    return snap.get("number") == newest.get("number")


def restorable(snapshots: list[dict]) -> list[dict]:
    """Copie ripristinabili, dalla più recente. La n. 0 è il sistema
    attuale (snapper la elenca sempre): non è una copia, fuori.
    Solo numeri che l'helper accetta davvero (1..999999, niente bool:
    True è un int in Python ma non è una copia)."""
    out = [s for s in snapshots
           if isinstance(s.get("number"), int)
           and not isinstance(s.get("number"), bool)
           and 1 <= s["number"] <= 999999]
    return sorted(out, key=lambda s: s["number"], reverse=True)


def parse_helper_list(stdout: str) -> tuple[list[dict], dict | None]:
    """Output JSON dell'helper -> (snapshot, errore|None)."""
    try:
        data = json.loads(stdout)
    except (ValueError, TypeError):
        return [], {"error": "bad-output",
                    "message": "Risposta non valida dal componente di "
                               "sistema."}
    if isinstance(data, dict) and data.get("error"):
        return [], data
    snaps = data.get("snapshots") if isinstance(data, dict) else None
    if not isinstance(snaps, list):
        return [], {"error": "bad-output",
                    "message": "Elenco delle copie non leggibile."}
    return [s for s in snaps if isinstance(s, dict)], None


def confirm_text(snap: dict, now: datetime | None = None) -> str:
    """Testo di conferma: cosa succede, in parole semplici, tutto."""
    titolo = human_title(snap, now)
    quando = human_date(parse_date(snap.get("date")), now)
    desc = str(snap.get("description", "")).lower()
    avviso = (
        "\nAttenzione: questa copia è stata salvata dopo un "
        "aggiornamento non riuscito, quindi potrebbe contenere già "
        "il problema. Di solito conviene scegliere la copia di "
        "prima dell'aggiornamento.\n"
        if "fallito" in desc or "interrotto" in desc else "")
    return (
        f"Vuoi riportare il computer a com'era in questa copia?\n\n"
        f"«{titolo}» ({quando})\n{avviso}\n"
        "Cosa succede:\n"
        "• Programmi, aggiornamenti e impostazioni di sistema tornano "
        "a com'erano in quel momento. Quello che hai installato dopo "
        "potrebbe non esserci più.\n"
        "• I tuoi file personali (documenti, foto, musica nella tua "
        "cartella) NON vengono toccati.\n"
        "• Prima di iniziare salvo automaticamente una copia di com'è "
        "il computer adesso, e il sistema attuale resta comunque "
        "conservato: se cambi idea, puoi tornare indietro anche da "
        "questo ripristino.\n"
        "• Alla fine dovrai riavviare il computer per usare il sistema "
        "ripristinato.\n\n"
        "Salva il lavoro aperto prima di continuare."
    )


def error_text(code: str, message: str = "") -> tuple[str, str]:
    """(titolo, testo) umani per ogni errore noto. Mai codici nudi."""
    known = {
        "no-config": (
            "Copie automatiche non attive",
            "Su questo computer le copie di sicurezza automatiche non "
            "sono attive, quindi non c'è nulla da ripristinare da qui.\n\n"
            "Succede di solito se TushiOS è stato installato su un "
            "disco con un formato diverso da Btrfs. I tuoi file non "
            "sono a rischio: manca solo questa rete di sicurezza."),
        "no-snapper": (
            "Componente mancante",
            "Il programma delle copie di sicurezza (snapper) non è "
            "installato. Senza di lui il ripristino guidato non è "
            "possibile."),
        "snapper-failed": (
            "Non riesco a leggere le copie",
            "L'elenco delle copie di sicurezza non si riesce a "
            "leggere. Riavvia il computer e riprova; se succede "
            "ancora, il sistema potrebbe avere un problema più serio."),
        "not-root": (
            "Password non accettata",
            "Il ripristino ha bisogno della password di amministratore. "
            "Nessuna modifica è stata fatta."),
        "auth-cancelled": (
            "Password annullata",
            "Hai annullato la richiesta di password (o non è stata "
            "accettata): nessuna modifica è stata fatta. Quando vuoi, "
            "riprova."),
        "no-pkexec": (
            "Componente mancante",
            "Manca il componente che chiede la password di "
            "amministratore (polkit/pkexec). Il ripristino guidato non "
            "è possibile da qui."),
        "not-btrfs": (
            "Copie automatiche non disponibili",
            "Su questo computer le copie di sicurezza automatiche non "
            "sono disponibili, perché il disco di sistema non è "
            "Btrfs (per esempio è ext4). Non c'è nulla da "
            "ripristinare da qui.\n\n"
            "I tuoi file non sono a rischio: manca solo questa rete "
            "di sicurezza."),
        "home-not-separate": (
            "Ripristino fermato per proteggere i tuoi file",
            "Su questo computer la tua cartella personale sta dentro "
            "il sistema da sostituire, quindi il ripristino "
            "toccherebbe anche documenti e foto. Per sicurezza mi "
            "sono fermato prima di modificare qualunque cosa.\n\n"
            "Nessuna modifica è stata fatta."),
        "restore-failed": (
            "Ripristino non riuscito",
            "Qualcosa è andato storto e il ripristino non è stato "
            "completato.\n\n"
            "Leggi i dettagli tecnici nella finestra prima di "
            "riavviare: di solito il sistema è rimasto com'era e "
            "puoi riprovare o scegliere una copia diversa, ma se "
            "nei dettagli c'è scritto di NON riavviare, segui "
            "quella indicazione e chiedi aiuto."),
        "restore-locked": (
            "Un'altra operazione è in corso",
            "Sembra che un aggiornamento o un altro ripristino sia "
            "già in corso. Aspetta che finisca e riprova."),
        "restore-unsupported": (
            "Ripristino non possibile qui",
            "Su questo computer il ripristino guidato non è "
            "disponibile (copie automatiche non attive o disco non "
            "Btrfs). Nessuna modifica è stata fatta."),
    }
    titolo, testo = known.get(code, (
        "Qualcosa non ha funzionato",
        "Si è verificato un problema imprevisto. Nessuna modifica "
        "dovrebbe essere stata fatta: riprova tra qualche istante."))
    if message and code in ("snapper-failed", "bad-output"):
        testo += f"\n\nDettaglio tecnico: {message}"
    return titolo, testo


def restore_error_code(rc: int) -> str:
    """Codice di uscita helper/tushios-update -> errore umano."""
    return {126: "auth-cancelled", 127: "auth-cancelled",
            3: "restore-locked", 4: "restore-unsupported",
            5: "home-not-separate",
            6: "not-root"}.get(rc, "restore-failed")


def process_rc(rc: int, crashed: bool) -> int:
    """Codice di uscita effettivo di QProcess.

    Se il processo è morto per un segnale (crash), QProcess non ha
    un codice di uscita valido e può riportare 0: senza questo
    controllo un helper morto a metà sembrerebbe un ripristino
    riuscito. Un crash è sempre un fallimento."""
    if crashed and rc == 0:
        return 1
    return rc


DEMO_SNAPSHOTS = [
    {"number": 43, "type": "post", "pre_number": 42,
     "date": "2026-12-20 18:42:00", "cleanup": "number",
     "description": "TushiOS: dopo aggiornamento riuscito "
                    "2026-12-20 18:42"},
    {"number": 42, "type": "pre", "pre_number": 0,
     "date": "2026-12-20 18:30:00", "cleanup": "number",
     "description": "TushiOS: prima aggiornamento 2026-12-20 18:30"},
    {"number": 41, "type": "single", "pre_number": 0,
     "date": "2026-12-19 09:15:00", "cleanup": "timeline",
     "description": "timeline"},
    {"number": 38, "type": "pre", "pre_number": 0,
     "date": "2026-12-15 21:03:00", "cleanup": "number",
     "description": "pacman -Syu"},
    {"number": 0, "type": "single", "pre_number": 0, "date": "",
     "cleanup": "", "description": "current"},
]


# ---------------------------------------------------------------- GUI
def run_gui(demo: bool = False) -> int:
    try:
        from PyQt6.QtCore import QEvent, QObject, QProcess, Qt
        from PyQt6.QtGui import QFont, QFontDatabase, QIcon
        from PyQt6.QtWidgets import (
            QApplication, QDialog, QFrame, QHBoxLayout, QLabel,
            QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
            QPushButton, QVBoxLayout, QWidget,
        )
    except Exception as exc:  # Qt assente: messaggio chiaro, niente crash
        print(f"Impossibile avviare l'interfaccia grafica (PyQt6): {exc}",
              file=sys.stderr)
        print("Installa il pacchetto python-pyqt6.", file=sys.stderr)
        return 2

    app = QApplication(sys.argv)
    app.setApplicationName("tushios-recovery")
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("TushiOS")
    app.setDesktopFileName("tushios-recovery")
    if ui is not None:
        ui.apply_app(app, "tushios-recovery", APP_NAME, icon_name="tushios-recovery")
    user_pt = app.font().pointSizeF()
    base_pt = max(11.0, user_pt) if user_pt > 0 else 11.0
    families = QFontDatabase.families()
    for preferred in ("Inter", "Noto Sans", "DejaVu Sans"):
        if preferred in families:
            app.setFont(QFont(preferred, round(base_pt)))
            break
    icon = QIcon.fromTheme("tushios-recovery")
    if not icon.isNull():
        app.setWindowIcon(icon)

    win = QWidget()
    win.setWindowTitle(APP_NAME)
    win.resize(680, 640)
    win.setMinimumSize(560, 520)
    win.setObjectName("tushiosBody")
    # Revamp: niente stylesheet locale, componenti tushios_ui condivisi
    # (superfici calme chiaro/scuro dai token, focus ciano).
    layout = QVBoxLayout(win)
    layout.setContentsMargins(24, 20, 24, 20)
    layout.setSpacing(12)
    if ui is not None:
        layout.addWidget(ui.header(
            "Torna a una copia di sicurezza",
            "Se dopo un aggiornamento qualcosa non funziona più, qui "
            "puoi riportare il computer a com'era prima.",
            icon_name="tushios-recovery",
            pills=[("✓ I tuoi file non vengono toccati", "ok")]))
    else:
        titolo = QLabel("Torna a una copia di sicurezza")
        titolo.setObjectName("titolo")
        layout.addWidget(titolo)

    stato = QLabel(
        "Premi il pulsante per vedere le copie disponibili. "
        "Ti verrà chiesta la password di amministratore.")
    stato.setWordWrap(True)
    layout.addWidget(stato)

    # Timeline revamp: copie in ordine, consigliata con bordo ciano e
    # badge; la scelta avviene dal pulsante della riga (stato esplicito).
    from PyQt6.QtWidgets import QScrollArea
    timeline_scroll = QScrollArea()
    timeline_scroll.setWidgetResizable(True)
    timeline_scroll.setVisible(False)
    timeline_scroll.setAccessibleName("Copie di sicurezza disponibili")
    layout.addWidget(timeline_scroll, 1)
    scelta = {"number": None}

    dettagli = QPlainTextEdit()
    dettagli.setReadOnly(True)
    dettagli.setVisible(False)
    dettagli.setMaximumHeight(130)
    layout.addWidget(dettagli)

    riga = QHBoxLayout()
    btn_mostra = QPushButton("Mostra le copie di sicurezza")
    btn_mostra.setObjectName("primario")
    btn_ripristina = QPushButton("Ripristina questa copia")
    btn_ripristina.setObjectName("primario")
    btn_ripristina.setEnabled(False)
    btn_ripristina.setVisible(False)
    btn_chiudi = QPushButton("Chiudi")
    riga.addWidget(btn_mostra)
    riga.addWidget(btn_ripristina)
    riga.addStretch(1)
    riga.addWidget(btn_chiudi)
    layout.addLayout(riga)

    # --- Secondo flusso: ripristino del solo desktop (utente, no root)
    separatore = QFrame()
    separatore.setFrameShape(QFrame.Shape.HLine)
    separatore.setStyleSheet(f"color: {BORDER};")
    layout.addWidget(separatore)
    titolo_desktop = QLabel("Desktop incasinato?")
    titolo_desktop.setObjectName("titolo")
    layout.addWidget(titolo_desktop)
    sotto_desktop = QLabel(
        "Se barra, menu Start o tema sono andati a posto sbagliato, "
        "qui li riporti com'erano all'inizio. Non serve la password "
        "e i tuoi file non vengono toccati: prima salvo una copia "
        "del desktop attuale, così puoi tornare indietro.")
    sotto_desktop.setObjectName("sotto")
    sotto_desktop.setWordWrap(True)
    layout.addWidget(sotto_desktop)
    riga_desktop = QHBoxLayout()
    btn_desktop = QPushButton("Ripristina il desktop")
    btn_desktop.setObjectName("primario")
    btn_desktop_recupera = QPushButton("Recupera il desktop precedente")
    riga_desktop.addWidget(btn_desktop)
    riga_desktop.addWidget(btn_desktop_recupera)
    riga_desktop.addStretch(1)
    layout.addLayout(riga_desktop)

    snapshots: list[dict] = []
    proc: QProcess | None = None
    # Mentre il ripristino gira la finestra NON si deve poter
    # chiudere: chiuderla ucciderebbe il processo helper/updater
    # anche a metà sostituzione del sistema. Il pulsante Chiudi e
    # i pulsanti desktop si disabilitano, e la X viene ignorata.
    ripristino_in_corso = {"attivo": False}

    class _CloseGuard(QObject):
        def eventFilter(self, _obj, event):
            if (ripristino_in_corso["attivo"]
                    and event.type() == QEvent.Type.Close):
                event.ignore()
                return True
            return False

    close_guard = _CloseGuard(win)
    win.installEventFilter(close_guard)

    def mostra_errore(code: str, message: str = "") -> None:
        t, testo = error_text(code, message)
        QMessageBox.warning(win, t, testo)

    def popola(snaps: list[dict]) -> None:
        nonlocal snapshots
        snapshots = restorable(snaps)
        # Preseleziona la consigliata, non la più recente in assoluto.
        consigliata = next(
            (snap for snap in snapshots
             if is_recommended(snap, snapshots)), None)
        scelta["number"] = (consigliata["number"] if consigliata
                            else snapshots[0]["number"] if snapshots
                            else None)

        def scegli(number):
            scelta["number"] = number
            on_selection()
            popola_timeline()

        def popola_timeline() -> None:
            if ui is None:
                return
            items = []
            for snap in snapshots:
                rec = is_recommended(snap, snapshots)
                when = human_date(parse_date(snap.get("date")))
                items.append({
                    "title": human_title(snap),
                    "subtitle": f"{when}  ·  copia n. {snap['number']}",
                    "badge": "★ Consigliata" if rec else None,
                    "badge_kind": "info",
                    "recommended": rec,
                    "action": ("✓ Scelta" if scelta["number"]
                               == snap["number"] else "Scegli"),
                    "on_click": (lambda n=snap["number"]: scegli(n)),
                })
            timeline_scroll.setWidget(ui.timeline(items))

        popola_timeline()
        timeline_scroll.setVisible(bool(snapshots))
        btn_ripristina.setVisible(True)
        btn_mostra.setText("Aggiorna l'elenco")
        if snapshots:
            stato.setText(
                "Scegli la copia a cui vuoi tornare, poi premi "
                "«Ripristina questa copia». La ★ è quella da provare "
                "per prima se il problema è iniziato dopo un "
                "aggiornamento.")
        else:
            stato.setText(
                "Non ci sono ancora copie di sicurezza su questo "
                "computer. Vengono create automaticamente prima di "
                "ogni aggiornamento.")
            btn_ripristina.setEnabled(False)
        on_selection()

    def selezionata() -> dict | None:
        return next((snap for snap in snapshots
                     if snap["number"] == scelta["number"]), None)

    def on_selection() -> None:
        btn_ripristina.setEnabled(selezionata() is not None)

    def avvia_helper(args: list[str], on_done, on_chunk=None) -> bool:
        """True se l'helper è partito (on_done verrà chiamato).
        False se non è nemmeno partito: il chiamante deve rimettere
        a posto pulsanti/stato, altrimenti la finestra resta bloccata
        su «in corso» per sempre."""
        nonlocal proc
        if demo:
            on_done(0, json.dumps({"snapshots": DEMO_SNAPSHOTS}), "")
            return True
        if not os.access(PKEXEC, os.X_OK):
            mostra_errore("no-pkexec")
            return False
        proc = QProcess(win)
        proc.setProcessChannelMode(
            QProcess.ProcessChannelMode.SeparateChannels)
        out_chunks: list[bytes] = []
        err_chunks: list[bytes] = []
        concluso = {"fatto": False}

        def leggi(stream, chunks):
            data = bytes(stream())
            chunks.append(data)
            if on_chunk:
                on_chunk(data.decode("utf-8", "replace"))

        proc.readyReadStandardOutput.connect(
            lambda: leggi(proc.readAllStandardOutput, out_chunks))
        proc.readyReadStandardError.connect(
            lambda: leggi(proc.readAllStandardError, err_chunks))

        def concludi(rc: int) -> None:
            if concluso["fatto"]:
                return
            concluso["fatto"] = True
            # Ultimi byte rimasti nei buffer prima di chiudere.
            leggi(proc.readAllStandardOutput, out_chunks)
            leggi(proc.readAllStandardError, err_chunks)
            on_done(rc,
                    b"".join(out_chunks).decode("utf-8", "replace"),
                    b"".join(err_chunks).decode("utf-8", "replace"))

        def finished(rc: int, status) -> None:
            concludi(process_rc(
                rc, status != QProcess.ExitStatus.NormalExit))

        def error_occurred(error) -> None:
            # FailedToStart: finished non verrà mai emesso. Gli altri
            # errori (crash) passano da finished con stato CrashExit.
            if error == QProcess.ProcessError.FailedToStart:
                concludi(127)

        proc.finished.connect(finished)
        proc.errorOccurred.connect(error_occurred)
        # pkexec + helper: la GUI resta utente, solo l'helper è root.
        proc.start(PKEXEC, [HELPER, *args])
        return True

    def carica() -> None:
        btn_mostra.setEnabled(False)
        # Niente ripristino mentre l'elenco si ricarica: due helper
        # in parallelo si sovrascriverebbero processo e output.
        btn_ripristina.setEnabled(False)
        stato.setText("Sto cercando le copie di sicurezza…")

        def done(rc: int, out: str, err: str) -> None:
            btn_mostra.setEnabled(True)
            on_selection()
            if rc in (126, 127):
                stato.setText("Password annullata: nessuna modifica "
                              "fatta. Riprova quando vuoi.")
                mostra_errore("auth-cancelled")
                return
            snaps, errore = parse_helper_list(out)
            if errore:
                stato.setText("Non riesco a mostrare le copie di "
                              "sicurezza.")
                mostra_errore(errore.get("error", ""),
                              errore.get("message", ""))
                return
            if rc != 0:
                stato.setText("Non riesco a mostrare le copie di "
                              "sicurezza.")
                mostra_errore("snapper-failed", err.strip())
                return
            popola(snaps)

        if not avvia_helper(["list"], done):
            btn_mostra.setEnabled(True)
            on_selection()
            stato.setText("Non riesco a mostrare le copie di "
                          "sicurezza.")

    def ripristina() -> None:
        snap = selezionata()
        if snap is None:
            return
        box = QMessageBox(win)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Confermi il ripristino?")
        box.setText(confirm_text(snap))
        btn_si = box.addButton("Sì, ripristina",
                               QMessageBox.ButtonRole.AcceptRole)
        btn_no = box.addButton("Annulla",
                               QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_no)  # mai un Invio distratto
        box.exec()
        if box.clickedButton() is not btn_si:
            return
        if demo:
            QMessageBox.information(
                win, "Modalità demo",
                "Questa è una prova: nessuna copia è stata ripristinata.")
            return
        btn_ripristina.setEnabled(False)
        btn_mostra.setEnabled(False)
        btn_chiudi.setEnabled(False)
        btn_desktop.setEnabled(False)
        btn_desktop_recupera.setEnabled(False)
        ripristino_in_corso["attivo"] = True
        dettagli.setVisible(True)
        dettagli.setPlainText("")
        stato.setText(
            "Ripristino in corso: non spegnere il computer e non "
            "chiudere questa finestra…")

        def sblocca() -> None:
            ripristino_in_corso["attivo"] = False
            btn_mostra.setEnabled(True)
            btn_ripristina.setEnabled(True)
            btn_chiudi.setEnabled(True)
            btn_desktop.setEnabled(True)
            aggiorna_btn_recupera()

        def done(rc: int, out: str, err: str) -> None:
            sblocca()
            dettagli.setPlainText((out + err).strip())
            if rc == 0:
                stato.setText("Ripristino preparato. Riavvia il "
                              "computer per usarlo.")
                box2 = QMessageBox(win)
                box2.setIcon(QMessageBox.Icon.Information)
                box2.setWindowTitle("Fatto!")
                box2.setText(
                    "Il ripristino è pronto. Riavvia il computer: "
                    "partirà com'era nella copia scelta.\n\n"
                    "I tuoi file personali sono rimasti dove erano "
                    "e il sistema di prima resta conservato: se il "
                    "risultato non ti convince, dopo il riavvio "
                    "riapri questa finestra per tornare indietro.")
                btn_ora = box2.addButton(
                    "Riavvia ora", QMessageBox.ButtonRole.AcceptRole)
                box2.addButton("Riavvia più tardi",
                               QMessageBox.ButtonRole.RejectRole)
                box2.exec()
                if box2.clickedButton() is btn_ora:
                    # Riavvio da sessione utente (logind): niente
                    # root. Se non parte, dillo: niente finto
                    # riavvio in corso, e niente ricarica elenco
                    # (potrebbe chiedere la password) durante lo
                    # spegnimento.
                    if QProcess.startDetached(SYSTEMCTL, ["reboot"]):
                        stato.setText("Riavvio in corso…")
                        return
                    QMessageBox.warning(
                        win, "Riavvio non partito",
                        "Non sono riuscito a riavviare il computer "
                        "da qui. Riavvialo tu dal menu: il "
                        "ripristino è già pronto e partirà al "
                        "prossimo avvio.")
                carica()
            else:
                stato.setText("Ripristino non riuscito: leggi i "
                              "dettagli qui sotto prima di riavviare.")
                mostra_errore(restore_error_code(rc))

        # Output dell'helper in diretta nel riquadro dettagli (è già
        # in italiano); lo stato sopra spiega in parole semplici.
        if not avvia_helper(
                ["restore", str(snap["number"])], done,
                on_chunk=lambda testo: dettagli.insertPlainText(testo)):
            sblocca()
            stato.setText("Ripristino non avviato: nessuna modifica "
                          "è stata fatta.")

    # --- handler desktop: tutto da utente normale, mai pkexec/root
    def aggiorna_btn_recupera() -> None:
        btn_desktop_recupera.setEnabled(
            not demo and bool(kde_reset.list_desktop_backups(Path.home())))

    def conferma_desktop(titolo: str, testo: str, si: str) -> bool:
        box = QMessageBox(win)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(titolo)
        box.setText(testo)
        btn_si = box.addButton(si, QMessageBox.ButtonRole.AcceptRole)
        btn_no = box.addButton("Annulla",
                               QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_no)
        box.exec()
        return box.clickedButton() is btn_si

    def esegui_desktop(azione, fatto: str) -> None:
        """Chiudi plasmashell -> cambia i file -> riavviala. Se la
        shell non si chiude non si tocca nulla (riscriverebbe la
        vecchia configurazione all'uscita, annullando il reset)."""
        if demo:
            QMessageBox.information(
                win, "Modalità demo",
                "Questa è una prova: il desktop non è stato toccato.")
            return
        btn_desktop.setEnabled(False)
        btn_desktop_recupera.setEnabled(False)
        stato.setText("Sto ripristinando il desktop: sparirà per "
                      "qualche secondo, è normale…")
        app.processEvents()
        try:
            if not kde_reset.stop_plasmashell():
                t, testo = kde_reset.desktop_error_text("shell-stuck")
                QMessageBox.warning(win, t, testo)
                stato.setText("Desktop non toccato.")
                return
            try:
                risultato = azione()
            except kde_reset.DesktopResetError as exc:
                kde_reset.start_plasmashell()
                t, testo = kde_reset.desktop_error_text(
                    exc.code, exc.detail)
                QMessageBox.warning(win, t, testo)
                stato.setText("Desktop non ripristinato.")
                return
            if not kde_reset.start_plasmashell():
                t, testo = kde_reset.desktop_error_text(
                    "shell-restart-failed")
                QMessageBox.warning(win, t, testo)
                stato.setText("Impostazioni ripristinate: esci e "
                              "rientra nella sessione.")
                return
            stato.setText(fatto)
            QMessageBox.information(
                win, "Fatto!",
                fatto + "\n\nLa copia del desktop di prima è salvata: "
                "se cambi idea, usa «Recupera il desktop precedente» "
                "in questa finestra.\n"
                f"({risultato.backup.path})")
        finally:
            btn_desktop.setEnabled(True)
            aggiorna_btn_recupera()

    def ripristina_desktop() -> None:
        if not conferma_desktop("Confermi il ripristino del desktop?",
                                kde_reset.confirm_reset_text(),
                                "Sì, ripristina il desktop"):
            return
        esegui_desktop(
            lambda: kde_reset.reset_desktop(Path.home()),
            "Desktop ripristinato com'era all'inizio. Se qualcosa "
            "non si è aggiornato, esci e rientra nella sessione.")

    def recupera_desktop() -> None:
        backups = kde_reset.list_desktop_backups(Path.home())
        if not backups:
            QMessageBox.information(
                win, "Nessuna copia salvata",
                "Non ci sono copie del desktop da recuperare. "
                "Vengono create quando usi «Ripristina il desktop».")
            return
        dialogo = QDialog(win)
        dialogo.setWindowTitle("Recupera il desktop precedente")
        dlg_layout = QVBoxLayout(dialogo)
        dlg_layout.addWidget(QLabel(
            "Scegli la copia del desktop da rimettere:"))
        elenco = QListWidget()
        for b in backups:
            quando = human_date(b.created)
            nota = (" (salvata prima di un recupero)"
                    if b.kind == "pre-restore" else "")
            item = QListWidgetItem(f"Desktop del {quando}{nota}")
            item.setData(Qt.ItemDataRole.UserRole, str(b.path))
            elenco.addItem(item)
        elenco.setCurrentRow(0)
        dlg_layout.addWidget(elenco)
        dlg_riga = QHBoxLayout()
        btn_ok = QPushButton("Recupera questa copia")
        btn_ok.setObjectName("primario")
        btn_annulla = QPushButton("Annulla")
        dlg_riga.addStretch(1)
        dlg_riga.addWidget(btn_annulla)
        dlg_riga.addWidget(btn_ok)
        dlg_layout.addLayout(dlg_riga)
        btn_ok.clicked.connect(dialogo.accept)
        btn_annulla.clicked.connect(dialogo.reject)
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return
        scelto = elenco.currentItem()
        if scelto is None:
            return
        percorso = Path(scelto.data(Qt.ItemDataRole.UserRole))
        backup = next((b for b in backups if b.path == percorso), None)
        if backup is None or not conferma_desktop(
                "Confermi il recupero?",
                kde_reset.confirm_restore_text(backup,
                                               human_date=human_date),
                "Sì, recupera"):
            return
        esegui_desktop(
            lambda: kde_reset.restore_desktop_backup(Path.home(),
                                                     percorso),
            "Desktop precedente recuperato. Se qualcosa non si è "
            "aggiornato, esci e rientra nella sessione.")

    btn_mostra.clicked.connect(carica)
    btn_ripristina.clicked.connect(ripristina)
    btn_desktop.clicked.connect(ripristina_desktop)
    btn_desktop_recupera.clicked.connect(recupera_desktop)
    btn_chiudi.clicked.connect(win.close)
    aggiorna_btn_recupera()

    if demo:
        popola(DEMO_SNAPSHOTS)
        stato.setText("Modalità demo: copie di esempio, nessuna "
                      "modifica possibile.")
    win.show()
    return app.exec()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tushios-recovery",
        description="Ripristina TushiOS da una copia di sicurezza, "
                    "senza terminale.")
    parser.add_argument("--version", action="version",
                        version=f"tushios-recovery {VERSION}")
    parser.add_argument("--demo", action="store_true",
                        help="copie di esempio, nessuna modifica")
    parser.add_argument("--check", action="store_true",
                        help="verifica installazione senza GUI")
    args = parser.parse_args(argv)
    if args.check:
        helper_ok = os.path.isfile(HELPER)
        pkexec_ok = os.access(PKEXEC, os.X_OK)
        print(f"tushios-recovery {VERSION}")
        print(f"helper: {HELPER} "
              f"({'presente' if helper_ok else 'MANCANTE'})")
        print(f"pkexec: {PKEXEC} "
              f"({'presente' if pkexec_ok else 'MANCANTE'})")
        print(f"desktop skel: {kde_reset.SKEL_CONFIG} "
              f"({'presente' if kde_reset.SKEL_CONFIG.is_dir() else 'MANCANTE'})")
        print(f"copie desktop salvate: "
              f"{len(kde_reset.list_desktop_backups(Path.home()))}")
        # Senza helper/pkexec il ripristino guidato non può partire:
        # il controllo deve dirlo anche nel codice di uscita.
        return 0 if helper_ok and pkexec_ok else 1
    if os.geteuid() == 0 and not args.demo:
        # Mai GUI come root: la password la chiede pkexec all'helper.
        print("Non avviare Ripristina TushiOS come amministratore: "
              "aprilo dal menu come utente normale, la password verrà "
              "chiesta quando serve.", file=sys.stderr)
        return 6
    return run_gui(demo=args.demo)


if __name__ == "__main__":
    raise SystemExit(main())
