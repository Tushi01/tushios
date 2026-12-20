# Evidenze test app Windows (Wine) — PENDENTE

Stato al 2026-12-20: **test VM NON eseguito**. Motivo: QEMU occupato
dalla bisezione crash kwin (percorso critico release); un secondo QEMU
in TCG su host ~1,5 CPU rallenterebbe entrambi e falserebbe i tempi.
Nessuno screenshot in questa cartella finche' il test non gira davvero.

Implementazione sotto test (unica canonica): pacchetto
`tushios-windows-apps`, comando `tushios-windows`
(`install`/`launch`/`list`/`remove`), ambienti in
`~/.local/share/tushios-windows/prefixes/<slug>/`, registro
`~/.local/share/tushios-windows/registry.json`. Il prototipo logico
`scripts/windows-apps/tushios-windows` non esiste piu' (rimosso
2026-12-20, logica portata nel pacchetto): se una checklist vecchia
cita `open`/`run` o `tushios-windows/<slug>/prefix`, e' sbagliata.

## Come eseguire (quando QEMU e' libero e Wine e' in ISO o installato in VM)

1. Avvia la VM dal sistema **installato** (non live: gli ambienti
   devono sopravvivere al riavvio), rete attiva. Prerequisiti in VM:
   `wine --version` e `tushios-windows --check` devono rispondere
   "pronto".
2. Copia in VM `scripts/windows-apps/vm-test-windows-apps.sh` ed esegui:
   `TEST_MSI=1 bash vm-test-windows-apps.sh ~/windows-apps-test`
   Scarica 7-Zip (.exe e .msi) e Notepad++ solo dagli repo ufficiali
   GitHub (ip7z/7zip, notepad-plus-plus/notepad-plus-plus), registra
   URL, SHA256 e dimensione in `report.txt`, verifica l'handler MIME
   (4 tipi -> `tushios-windows-handler.desktop`), installa con
   `tushios-windows install --yes` (l'installer Windows vero va
   completato a mano quando compare: Avanti/Installa/Fine), verifica
   voce menu Start + azione Disinstalla + icona desktop + nessuna voce
   in `applications/wine`, avvia con `launch`, disinstalla con
   `remove --yes`, verifica rimozione di ambiente
   (`prefixes/<slug>`), icone e voce di registro. Registra anche
   tempi di installazione e disco per ambiente.
3. Checklist GUI manuale (screenshot host a ogni passo, nomi sotto):
   - [ ] `01-doppio-click.png` doppio click su .exe in Dolphin ->
         avviso di fiducia (prima volta) e dialogo italiano di
         preparazione, nessuna domanda tecnica
   - [ ] `02-installer.png` installer Windows vero in corso
   - [ ] `03-menu-start.png` icona vera dell'app nel menu Start
         (e sul desktop), clic destro -> azione "Disinstalla"
   - [ ] `04-app-avviata.png` app aperta dalla voce di menu
   - [ ] `05-disinstalla.png` disinstallazione GUI (lista Programmi
         Windows o azione Disinstalla), conferma in italiano
   - [ ] `06-rimossa.png` voce menu e icona desktop sparite, spazio
         liberato, `tushios-windows list` senza l'app
   - [ ] `07-msi.png` stesso giro con un .msi (7-Zip MSI ufficiale,
         coperto anche dal kit con `TEST_MSI=1`)
   - [ ] `08-riavvio.png` dopo riavvio VM l'app installata si riapre
         dalla voce di menu
4. Copia qui `report.txt` e gli screenshot, aggiorna
   `docs/WINDOWS-APPS.md` sezione "Testato davvero" con esiti, date,
   tempi/disco/RAM misurati e delta peso ISO reale.

## Note di onesta'

- In TCG + llvmpipe/lavapipe le prestazioni NON rappresentano
  hardware reale: 7-Zip/Notepad++ sono il test giusto (app leggere,
  CPU), niente giochi 3D/DXVK in VM senza GPU.
- Un PASS qui prova: handler MIME, ambiente per-app, installazione,
  menu/desktop, avvio, disinstallazione. Non prova compatibilita'
  generale né prestazioni.
