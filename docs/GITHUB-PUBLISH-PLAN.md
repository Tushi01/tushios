# TushiOS — Piano di pubblicazione GitHub

## Stato reale (aggiornato 2026-12-20 ~16:55 CET, prevale sul resto)

La repository **esiste**: https://github.com/Tushi01/tushios (creata da
Mannadi, l'app Muse non può creare repository). Il **primo snapshot è
già stato pushato e verificato**: commit `2106fea`, selezione **300
file, 1,91 MiB** (sorgenti/docs UTF-8; fuori binari, symlink, ISO,
build-env, segreti), directory sorgente snapshot
`~/workspace/tushios-github-snapshot`, record di sincronizzazione
`~/workspace/tushios-github-snapshot.muse-github-snapshot-sync.json`
(fuori repo, **da non modificare a mano**: lo aggiorna solo il push
riuscito) e lista path NUL `~/workspace/tushios-github-snapshot.paths`.

**Prossimo push: alla milestone ISO9 validata** (leva kwin
`glfinish,triple` PASS 2/2 su installato ISO8, build ISO9 RC lanciata,
validazione live pendente — `docs/STATUS.md`, `docs/TEST-REPORT.md`
Run 08 cont./Run 09). Nessun push prima del gate, su via libera del
coordinatore. Preparazione già fatta: README/STATUS/TEST-REPORT
allineati allo stato reale (RC ISO9, Wine fuori ISO9 dentro ISO10),
password di test VM **rimossa dai docs** (segnaposto
`<password-di-test>` in `INSTALL-TEST-PLAN.md` e
`ISO5-VM-CHECKLIST.md`; il valore storico resta nella storia GitHub
già pubblicata: password usa-e-getta da VM, considerata bruciata, mai
riusare), secret scan altrimenti pulito.

**Rigenerazione snapshot**: `scripts/github-snapshot.sh` (mai push,
mai tocca il record di sync). Parte dal manifest esistente, aggiunge
nuovi file secondo le regole di selezione (tracciati/non ignorati,
non symlink, UTF-8; `docs/test-evidence/` solo `*.md`), ricopia da
sorgente, rigenera manifest (`_PUSH-MANIFEST.txt` nello snapshot) e
paths NUL (fuori sorgente), verifica conteggio/dimensione/UTF-8/
assenza symlink e fa secret scan. `--dry-run` per la sola anteprima
delta. Checklist al gate ISO9: 1) validazione live ISO9 registrata;
2) `scripts/github-snapshot.sh --dry-run`, revisione delta;
3) `scripts/github-snapshot.sh`; 4) push snapshot via connettore
GitHub con la lista paths; 5) verifica post-push (README, conteggio,
ultimo commit) e aggiornamento record di sync da parte del push.

Il resto del documento è la preparazione originale delle ~14:10 CET
(inventario, opzioni, hosting ISO): dove contraddice questo stato
reale (es. «nessuna repo creata», «nessun push»), fa fede questa
sezione.

## 1. Connessione GitHub verificata (sola lettura)

Verifiche eseguite con il connettore Muse per GitHub
(`/opt/hatch/bin/github`, MCP ufficiale GitHub), senza alcuna scrittura:

- `github status`: `auth_status: connected`, autenticato.
- `github accounts`: un account, `display_name: Tushi01`, default,
  `needs_reauth: false`.
- `call-read-tool get_me`: login **Tushi01**
  (https://github.com/Tushi01), `public_repos: 0`.
- `call-read-tool search_repositories` con `user:Tushi01`: nessuna
  repository `tushios` esistente (le repository visibili sono private e
  non c'entrano con TushiOS).
- `github install-url` genera il link di selezione repository dell'app
  Muse: https://github.com/apps/meta-muse-ai/installations/new
  (link generico, nessun token: rigenerarlo al momento del push, non
  riusare copie vecchie).

### Come funzionano creazione e push tramite il connettore

- **Creazione repo**: tool MCP `create_repository` (scrittura, approvazione
  fresca a ogni chiamata): campi `name`, `description`, `private`
  (**default `true`**: per una repo pubblica va passato esplicitamente
  `private: false`), `autoInit` (README iniziale), `organization`
  (omesso = account personale Tushi01). Non esiste un tool per impostare
  topics/homepage: quelli si aggiungono dall'interfaccia web GitHub.
- **Push di file locali**: solo *snapshot* (`github push-files`), con
  limiti rigidi documentati in
  `/opt/hatch/connectors/github/references/snapshot-push.md`:
  - massimo **2.000 file** e **16 MiB** di contenuto **UTF-8**;
  - **niente binari, niente symlink, niente bit eseguibile, niente
    cancellazioni, niente storia git locale, tag o branch**: un singolo
    commit snapshot;
  - validazione all-or-nothing: un file non valido rifiuta tutto;
  - su repo vuota confermata, `push_files` può inizializzarla (possibile
    README generato + commit iniziale separato; il nostro `README.md`
    selezionato lo sostituisce);
  - dopo il successo va registrato il record di sincronizzazione
    `<source-dir>.muse-github-snapshot-sync.json` **fuori** dalla repo
    (ora anche in `.gitignore`, per sicurezza).
- **Vietato** aggirare il connettore con `gh auth login`, PAT o token in
  chat/comandi git (regola del connettore). Un push git "vero" con storia
  richiede che Mannadi lo faccia con le sue credenziali dalla sua
  macchina (vedi §5, opzione A) — non è un aggiramento, è la via normale
  del proprietario.
- **Selezione repository dell'app**: l'accesso è l'intersezione tra
  permessi di Mannadi, permessi dell'app Muse e repository selezionate
  nell'installazione. Se l'installazione è su "repository selezionate",
  la nuova `tushios` potrebbe **non** essere accessibile subito dopo la
  creazione: in quel caso Mannadi la aggiunge da
  https://github.com/apps/meta-muse-ai/installations/new (o dalle
  impostazioni dell'app) e poi si riprova. OAuth connesso ≠ accesso alla
  singola repo: va verificato con una lettura sulla repo stessa.

## 2. Inventario locale (2026-12-20)

Repository locale `~/workspace/tushios`, branch `main`, nessun remote,
**139 commit** al momento della rilevazione (HEAD `fe00c3e`), autori
locali di swarm (`dev@tushios.local` ecc.: GitHub non li collegherà al
profilo Tushi01 — vedi §5).

| Percorso | Dimensione su disco | File tracciati | Va su GitHub |
|---|---:|---:|---|
| `iso/` (profilo archiso) | 2,2 MB | 139 | ✅ sorgenti |
| `packages/` (PKGBUILD, branding) | 8,0 MB | 91 | ✅ sorgenti |
| `scripts/` | 312 KB | 24 | ✅ |
| `docs/` | 55 MB | 367 | ✅ (vedi evidenze) |
| `docs/test-evidence/` | 52 MB | 318 | ⚠️ vedi sotto |
| `docs/screenshots/` | 1,6 MB | 3 | ✅ |
| `README.md`, `LICENSE`, `.gitignore`, `.gitattributes` | ~55 KB | 4 | ✅ |
| `repo/.gitkeep` | 0 | 1 | ✅ (i `*.pkg.tar.zst` e i db in `repo/`, 19 MB, sono ignorati) |
| `out/` (ISO, backup ISO, run QEMU) | **135 GB** | 0 | ❌ mai |
| `.build-env/` (chroot Arch) | **15 GB** | 0 | ❌ mai |
| `.git/` | 66 MB | — | solo via push con storia |

Totale tracciato: **626 file, 62,25 MiB**, di cui:

- **404 file UTF-8, 4,39 MiB** — l'unica parte che lo snapshot del
  connettore può caricare (entro i limiti 2.000 file / 16 MiB);
- **203 file non-UTF-8, 57,86 MiB** — 177 screenshot di evidenza
  (47,60 MiB) + **26 binari sorgente essenziali** (10,25 MiB): wallpaper
  branding (`packages/tushios-branding/assets/wallpaper-3840x2160.png`
  5,8 MB è il file tracciato più grande, `wallpaper.png` 1,5 MB), sfondo
  e font GRUB (`iso/grub/themes/tushios/background.png` 1,4 MB, 4 file
  `.pf2`), splash syslinux, icone, screenshot `docs/screenshots/`;
- **29 symlink tracciati**, quasi tutti enablement systemd in
  `iso/airootfs/etc/systemd/system/**.wants/` (sddm, NetworkManager,
  ufw, snapper timer, ecc.) più `etc/localtime`: senza, un clone non
  produce la stessa ISO;
- **25 file con bit eseguibile** (script di build/test): lo snapshot li
  carica 644; i PKGBUILD installano con `install -Dm755` e
  `iso/profiledef.sh` fissa i permessi airootfs, quindi l'impatto è
  soprattutto `./scripts/build.sh` diretto (workaround: `bash
  scripts/build.sh`).

Evidenze (`docs/test-evidence/`, 52 MB, 318 file): sono la prova
pubblica dei test in VM e il README le linka. Con un push con storia ci
sono già dentro (rimuoverle dalla punta non alleggerisce la storia);
con lo snapshot ne arrivano solo i log/testi, non gli screenshot.
Raccomandazione: tenerle (trasparenza = credibilità per una distro
alpha), niente Git LFS retroattivo.

**Mai su GitHub**: ISO (2,6 GiB, oltre il limite asset release 2 GiB),
`out/`, `.build-env/`, workdir archiso, cache, pacchetti compilati e db
`repo/*`, chiavi/segreti, log enormi non tracciati. Già tutto coperto da
`.gitignore` (verificato con `git check-ignore`); in questa preparazione
sono state aggiunte solo `.cache/` e i pattern
`*.muse-github-snapshot-sync.json*`.

## 3. Secret scanning (2026-12-20)

Sul tree tracciato e sulla storia (139 commit):

- Nessun file tracciato con nomi da segreto (`*.key`, `*.pem`, `*.p12`,
  `*.env`, `credentials*`, `id_rsa*`, `secring*`): zero risultati, anche
  in tutta la storia (`git log --all --name-only`).
- Nessun pattern `BEGIN … PRIVATE KEY`, token GitHub (`ghp_`,
  `github_pat_`), chiavi AWS (`AKIA…`), Slack o `sk-…` nei file
  tracciati. L'unico hit storico di `git log -S 'PRIVATE KEY'` è la
  descrizione dello scan stesso in `docs/SECURITY-AUDIT.md`.
- Nessun blob anomalo in storia: il blob più grande è il wallpaper 4K
  (5,8 MB); nessuna ISO o immagine disco mai committata.
- `packages/tushios-keyring/keyrings/tushios.gpg` è **vuoto** (0 byte,
  placeholder; l'eccezione in `.gitignore` è per la futura chiave
  *pubblica* e il PKGBUILD rifiuta materiale segreto).
- Falsi positivi noti e documentati: password live vuota da spec
  (`iso/airootfs/etc/shadow`: root `!`, utente live senza password —
  scelta dichiarata della live, vedi `docs/SECURITY-AUDIT.md`), sudo
  NOPASSWD solo in live, esempi di password in documentazione.
- ✅ Ripulita il 2026-12-20: la password dell'utente di test VM, già
  pubblicata in chiaro nel primo snapshot, è stata sostituita dal
  segnaposto `<password-di-test>` in `docs/INSTALL-TEST-PLAN.md` e
  `docs/ISO5-VM-CHECKLIST.md` (verificato: nessuno script dipende dal
  valore nei docs). Il valore resta nella storia GitHub: è una
  password usa-e-getta da VM di test, da considerare bruciata e mai
  riusare altrove.
- Nessun percorso personale o email reale nei file tracciati (solo
  `/home/tushios`, `/home/builder`, `/home/tester` di sistema/test).

Esito: **nessun segreto reale nel tree o nella storia**; unico intervento
consigliato è la password di test sopra.

## 4. README e vetrina GitHub (proposta, da applicare a OS validato)

Il `README.md` attuale (366 righe) è già da prodotto: titolo e promessa
(«Linux con un desktop che riconosci già»), banner di stato onesto,
screenshot veri dichiarati ISO4, «Perché TushiOS», requisiti, prova live,
installazione, build da sorgente, struttura repo, stato, licenza e
crediti. Non riscriverlo ora: lo stato dell'OS cambia ancora (ISO7
crasha la sessione, ISO8 in arrivo). A gate superato, aggiornare:

1. **Hero**: screenshot desktop della ISO validata corrente (oggi gli
   screenshot validi sono ISO3 in `docs/screenshots/` — desktop, Start,
   installer — e ISO4 in `docs/test-evidence/boot-uefi-04/` —
   `shot-desktop.png`, `shot-start-preferiti.png`, `shot-calamares.png`,
   più `shot-desktop-welcome.png`; SDDM/greeter e welcome anche in
   `docs/test-evidence/boot-uefi-05/01-desktop-welcome.png` e
   install-hostside). Finché la ISO corrente non è validata, ogni
   screenshot resta **dichiarato con la sua ISO**, mai spacciato per
   corrente. `docs/test-evidence/branding/sddm-mock.png` è un mockup:
   non usarlo come screenshot.
2. **Feature** (già presenti, da riallineare allo stato reale): desktop
   KDE Plasma stile Windows 11, zero terminale per l'uso normale,
   snapshot Btrfs + rollback, aggiornamenti guidati, app pronte
   (Firefox, LibreOffice, VLC, GIMP, Flatpak/Flathub), zram/4 GB,
   firewall, italiano di serie.
3. **Programmi Windows (Wine)**: sezione nuova solo quando integrato e
   testato in ISO (oggi: implementazione canonica
   `packages/tushios-windows-apps/` testata fuori ISO, integrazione
   post-gate — `docs/WINDOWS-APPS.md`). Finché non è nella ISO validata,
   il README deve continuare a dire che i `.exe` non sono supportati
   (riga attuale «Cosa TushiOS non è»); dopo, promessa UX: doppio click
   su `.exe`/`.msi`, icona vera nel menu Start, disinstallazione GUI,
   niente prefix/winecfg visibili, con limiti onesti di compatibilità.
4. **Download/build**: link download solo quando esiste un hosting ISO
   deciso (§6) + checksum SHA256 e istruzioni di verifica; in assenza,
   solo istruzioni di build da sorgente (già presenti e oneste).
5. **Limiti onesti alpha**: banner di stato aggiornato (cosa è
   dimostrato in VM, cosa no: hardware fisico, LUKS, dual boot…),
   avviso backup. Non indebolirlo per la vetrina.
6. **Licenza e crediti**: GPL-3.0-or-later (`LICENSE` presente),
   pacchetti upstream sotto le rispettive licenze, crediti
   Arch Linux/KDE/Calamares, disclaimer marchi (già presenti).

**Descrizione repo proposta** (campo `description` alla creazione):
«Distribuzione Linux basata su Arch con desktop KDE Plasma in stile
Windows 11, pensata per chi passa da Windows — anche su PC con 4 GB di
RAM. v0.1-alpha.»

**Topics proposti** (da impostare via web UI, il connettore non li
supporta): `arch-linux`, `kde-plasma`, `linux-distro`, `linux-desktop`,
`archiso`, `calamares`, `btrfs`, `windows-11`, `italian`, `wine`.

**Visibilità**: da confermare con Mannadi al gate. Presumibilmente
pubblica (prodotto, download, feedback via Issues), ma
`create_repository` di default crea **privata**: la scelta va esplicita.

## 5. Opzioni di push a OS validato (decisione al gate)

Il vincolo tecnico è §1: tramite il solo connettore Muse si può caricare
uno snapshot UTF-8 senza storia, binari, symlink e bit eseguibili. Per
questo repo non è un dettaglio: mancherebbero wallpaper/branding/font
GRUB/screenshot, i 29 symlink systemd e 139 commit di storia.

- **Opzione A — push git completo di Mannadi (raccomandata).**
  Si prepara un `git bundle` (o zip del repo con `.git`) della storia
  completa; Mannadi crea la repo vuota `tushios` dal suo account (o la
  crea il connettore, §5 passo 1) e fa `git push` dalla sua macchina con
  le sue credenziali. Risultato: storia, binari, symlink e permessi
  intatti; clone = sorgente buildabile identica alla locale. Contro:
  richiede 10 minuti di Mannadi e il trasferimento del bundle (~66 MB).
  Gli autori storici restano `dev@tushios.local` ecc. (onesto, non
  riscrivere la storia per cosmetica).
- **Opzione B — solo snapshot via connettore.** Repo creata e popolata
  interamente da Muse: 404 file di testo, un commit. Contro decisivi:
  **non buildabile così com'è** (branding/font mancanti, servizi systemd
  non abilitati senza symlink, screenshot README rotti). Mitigazioni
  parziali: i 29 symlink si possono ricreare uno a uno con
  `create_or_update_file` + `allow_symlink_write: true` (29 scritture,
  ognuna con approvazione); i binari restano impossibili via MCP
  (contenuto stringa UTF-8). Pubblicare B come «sorgente completa»
  sarebbe scorretto; accettabile solo come backup privato temporaneo.
- **Opzione C — ibrida.** Il connettore crea subito la repo (privata) e
  carica lo snapshot come segnaposto/backup; al gate Mannadi fa il push
  completo (A) sopra, sostituendo lo snapshot. Utile se si vuole la repo
  esistente prima, senza spacciare lo snapshot per il prodotto.

Raccomandazione: **A** (con C solo se serve la repo prima del gate).
In ogni caso, prima del push: ripulire la password di test (§3),
aggiornare README/stato alla ISO validata (§4), confermare visibilità.

### Passi esatti (al via libera del coordinatore, OS validato)

1. Riverificare connessione: `github status`, `github accounts`,
   `get_me` (Tushi01); ricontrollare che `Tushi01/tushios` non esista.
2. Creare la repo: `call-tool create_repository` con
   `{"name":"tushios","description":"<§4>","private":<decisione>,
   "autoInit":false}` (niente README generato: il nostro è quello vero;
   se si usa lo snapshot su repo vuota, seguire la procedura di
   `snapshot-push.md` per l'inizializzazione).
3. Verificare accesso app alla nuova repo con una lettura
   (`list_commits`/`get_file_contents`): se negato/404, Mannadi aggiunge
   `tushios` alla selezione dell'app da
   https://github.com/apps/meta-muse-ai/installations/new e si riprova.
   Non rifare OAuth per una repo mancante.
4. Push secondo l'opzione scelta (A: bundle + push di Mannadi;
   B/C: manifest `git ls-files --cached --others --exclude-standard -z`
   fuori dalla repo, esclusi i record snapshot, selezione ristretta ai
   soli UTF-8 senza symlink, `github push-files --owner Tushi01 --repo
   tushios --branch main …`, poi record di sincronizzazione adiacente).
5. Verifica post-push: rileggere da GitHub `README.md`, `LICENSE`,
   conteggio file e ultimo commit; controllare che gli screenshot del
   README si vedano (solo opzione A/C completata) e che nessun file
   escluso (§2) sia presente. Riportare URL e SHA a Mannadi.
6. Via web UI (Mannadi o browser assistito): topics (§4), homepage
   eventuale, Issues attive, descrizione se non impostata alla creazione.

Blocchi possibili: repo non nella selezione dell'app (passo 3);
approvazioni di scrittura rifiutate/scadute (riprovare la singola
chiamata); nome `tushios` già preso sotto Tushi01 (oggi libero);
validazione snapshot all-or-nothing se nella selezione finisce un
binario/symlink (opzione B/C).

## 6. Release ISO: opzioni (hosting non ancora deciso)

GitHub è deciso per il **codice**; l'hosting della ISO (2,6 GiB) resta da
decidere — `docs/RELEASE-GATES.md` §3 raccomanda già l'ibrido
GitHub + SourceForge, ma Mannadi non lo ha ancora approvato.

- **Solo sorgenti + build + checksum su GitHub**: zero costi, massima
  trasparenza; contro: l'utente target (ex-Windows, niente terminale)
  non compilerà mai una ISO — senza download non c'è prodotto provabile.
- **Asset GitHub Releases spezzato in parti < 2 GiB** (limite per file):
  tutto in un posto, checksum firmabile; contro: ricomposizione manuale
  (`.part1/.part2` + istruzioni) è UX pessima proprio per il pubblico di
  TushiOS e fonte di errori/supporto.
- **SourceForge per la sola ISO** (+ `SHA256SUMS`/firma su GitHub):
  file fino a 10 GB, mirror mondiali, nato per le ISO; contro: account/
  progetto da creare, pagina con pubblicità, doppia manutenzione.
- **Dimagrire la ISO sotto 2 GiB**: contro la promessa del prodotto
  (tagliare LibreOffice/app preinstallate) — sconsigliato in
  `RELEASE-GATES.md`, confermato qui.

Raccomandazione invariata: **codice/tag/Issues/Pages su GitHub, ISO su
SourceForge**, decisione a Mannadi prima della prima release pubblica.
Nessuna azione presa ora: niente account SourceForge, niente release,
niente upload ISO in nessuna forma.
