# TushiOS — Audit gap di release, hosting e gate

Audit del 2026-12-20 (sola lettura di repo/script, dry-run senza firma).
Complemento di [`RELEASE-PROCESS.md`](RELEASE-PROCESS.md) (cerimonia GPG,
script, checklist): qui stanno **cosa manca**, **dove ospitare gratis**,
**in che sequenza** accendere firma/repo e **quali gate oggettivi**
separano alpha locale → alpha pubblica minima → beta.

Stato di partenza verificato: nessun remote git, nessun tag, nessuna
chiave GPG vera, ISO locale 2.784.280.576 B (**2,59 GiB**), pacchetti
locali non firmati, `[tushios]` commentato nel sistema installato.

## 1. Realtà oggi: gli aggiornamenti `tushios-*` non esistono

Dichiarazione esplicita, da non addolcire in nessuna nota pubblica:

- Sul sistema installato aggiornano **solo** i repo Arch
  (`core`/`extra`/`multilib`, mirror via reflector) e Flatpak/Flathub.
  `tushios-updater` fa `pacman -Syu` + `flatpak update`: non ha nessun
  canale proprio per i pacchetti TushiOS.
- `tushios-branding`, `tushios-welcome`, `tushios-updater` restano alla
  versione della ISO per sempre (Calamares e
  `tushios-calamares-config` vengono rimossi a fine installazione,
  quindi per loro il problema non si pone). Una fix di sicurezza
  all'updater stesso **non arriverebbe mai** a chi ha installato.
- Il repo locale `repo/` è anche **indietro rispetto ai PKGBUILD**
  (delta ISO6 non ancora buildato): `tushios-calamares-config`
  0.1.0-10 in repo vs pkgrel 11, `tushios-updater` 0.1.2-1 vs 0.1.3-1,
  `tushios-welcome` 0.2.0-5 vs pkgrel 7; `tushios-branding` 0.1.0-6 e
  `calamares` 3.4.3-1 allineati. Prima di qualunque firma va rigenerato
  tutto con `scripts/repo.sh` e verificato l'allineamento
  PKGBUILD↔repo (gate G0.3 sotto).

Conseguenza: **un'alpha pubblica senza repo firmato ospitato è un'ISO
usa-e-getta** (per aggiornare i componenti TushiOS si reinstalla, o si
fa la migrazione manuale del §4.3). È una scelta legittima solo se
dichiarata in pagina di download e note; la raccomandazione di questo
audit è non pubblicare prima di aver acceso repo+keyring (§4), perché
il costo è basso e il canale serve proprio per correggere un'alpha.

## 2. Gap per gravità

### Bloccanti per alpha pubblica

| # | Gap | Evidenza |
|---|---|---|
| B1 | Nessuna chiave GPG vera, ISO/pacchetti/db non firmati | `RELEASE-PROCESS.md` §6; SEC-02 in `SECURITY-AUDIT.md` |
| B2 | Nessun hosting: ISO e repo pacman non hanno un URL HTTPS | nessun remote git; `[tushios]` commentato in `iso/airootfs/etc/pacman.conf` |
| B3 | **Scheletro pronto, chiave vera assente** (2026-12-20): `packages/tushios-keyring/` esiste (PKGBUILD con validazione fail-closed anti-chiave-segreta/coerenza trusted, `keyrings/tushios.{gpg,trusted,revoked}` **vuoti**, hook ALPM + scriptlet `pacman-key --populate tushios`, README con cerimonia di inserimento chiave); meccanismo verificato in `/tmp` con chiave usa-e-getta distrutta (populate + `SigLevel = Required`: firma valida accettata, invalida/assente/non fidata rifiutate). Resta bloccante: senza chiave vera l'installato non ha fiducia configurata, quindi il pacchetto **non è in `iso/packages.x86_64`** finché Mannadi non genera la chiave e non la inserisce (§4 passo 2) | `packages/tushios-keyring/README.md`; nessun `tushios-keyring` in iso/packages (voluto) |
| B4 | **Fixato** (2026-12-20): `scripts/release.sh` accetta `v0.1-alpha` e le forme coerenti (`vMAJOR.MINOR[.PATCH][-alpha\|-beta\|-rc[N\|.N]]`, es. `v0.1-alpha.1`, `v0.2-beta`, `v1.0`, `v0.1.0-rc1`; rifiuta suffissi liberi/zeri leading), default `v0.1-alpha`, template note allineato a `RELEASE-NOTES-v0.1.md` (nome file senza suffisso pre-release: `v0.1-alpha` → `RELEASE-NOTES-v0.1.md`, stesse sezioni). Verificato: `bash -n`, matrice 12 versioni valide / 21 invalide, `--dry-run` senza firma e run completo unsigned su ISO dummy in `/tmp` (checksum + note generati, `sha256sum -c` OK); avviso "bug noto B4" rimosso da `RELEASE-PROCESS.md` §3/§6 e `--dry-run --version v0.1-alpha` riverificato verde il 2026-12-20 | `scripts/release.sh` validazione versione + template note |
| B5 | Gate di test non ancora chiusi (install/update/LUKS in VM, criteri `TEST-PLAN.md` §8) | in corso su ISO5/ISO6, vedi TEST-REPORT (altro agente) |

### Alti

| # | Gap | Note |
|---|---|---|
| A1 | ISO 2,59 GiB > limite asset GitHub Releases (2 GiB/file): la strada "tutto su GitHub" non funziona senza spezzare o dimagrire l'ISO | §3 |
| A2 | **Verificato in `/tmp`** (2026-12-20): `SigLevel = Required` richiede db firmato; `repo.sh --sign` firma pacchetti+db/files, verifica ogni `.sig` con `gpg --verify` (fail-closed, inclusi pacchetti preesistenti con `--only`/`--no-build`) e crea i symlink `tushios.db.sig`/`tushios.files.sig` che `repo-add` non crea e che pacman scarica. Prova con chiave TEST usa-e-getta distrutta: populate + `-Sy`/`-S` Required OK, manomesso/senza firma db/chiave non fidata/senza `.sig` pacchetto rifiutati (20/20) | resta la build ISO con `Required` (G0.5) |
| A3 | Nessuna pagina di download, nessun canale feedback/supporto, nessun fingerprint pubblicato su canale indipendente | §5, §6 |
| A4 | Secure Boot non firmato (dichiarato, `SECURE-BOOT.md`): per il pubblico ex-Windows è il primo ostacolo pratico; shim Microsoft è fuori portata alpha | resta dichiarato, non bloccante se onesto |

### Medi / bassi

| # | Gap | Note |
|---|---|---|
| M1 | Dichiarazione privacy/telemetria assente come documento unico | §6: il materiale c'è (Firefox `DisableTelemetry`/Studies/Pocket in `iso/airootfs/etc/firefox/policies/policies.json`, nessun analytics/crash-report TushiOS trovato in iso/packages), manca la pagina che lo dichiara e elenca i contatti di rete (mirror Arch, Flathub, reflector, NTP) |
| M2 | Licenze/marchi: `LICENSE` GPL-3.0-or-later presente ma è il testo breve con rinvio, non il testo completo GPL; pacchetti `tushios-*` dichiarano `GPL-3.0-or-later` nei PKGBUILD; manca inventario licenze dei pacchetti inclusi nella ISO e pagina crediti/marchi unica | §6 |
| M3 | `LocalFileSigLevel = Optional` (SEC-19): `pacman -U` accetta file locali non firmati | valutare `Required` in beta; in alpha serve per la migrazione manuale §4.3 |
| M4 | Niente torrent, niente mirror secondario, niente statistiche download | opzionali, §3.3 |
| M5 | Nome ISO datato (`tushios-2026.12.19-x86_64.iso`) vs versione `v0.1-alpha`: decidere nome artefatto pubblico stabile (es. `tushios-v0.1-alpha-x86_64.iso`) e tenerlo uguale ovunque | coerenza con `RELEASE-PROCESS.md` §4 |

## 3. Hosting gratuito (nessuna spesa): opzioni e raccomandazione

Vincoli: ISO 2,59 GiB; repo pacman ~19 MB oggi (branding 14 MB) con
aggiornamenti frequenti in alpha; serve HTTPS statico con URL stabili;
fiducia = firma GPG, non l'host (l'host può essere sostituito se
checksum+fingerprint stanno anche altrove).

| Opzione | ISO 2,59 GiB | Repo pacman | Pro | Contro |
|---|---|---|---|---|
| **GitHub Releases + Pages** | ❌ asset max **2 GiB/file** (nessun cap totale/banda) | ✅ Pages: sito ≤1 GB, ~100 GB/mese soft; repo da 19 MB ci sta largo | fiducia/visibilità, Issues per feedback, Pages per pagina download+fingerprint, URL prevedibili | ISO non ci sta intera; spezzarla in 2 parti = UX pessima per ex-Windows; dimagrirla sotto 2 GiB = tagliare app (LibreOffice ecc.) contro la promessa del prodotto |
| **SourceForge (FRS)** | ✅ mirror mondiali, file fino a 10 GB replicati sui mirror; upload rsync/scp riprendibile | ⚠️ possibile ma sconsigliato: redirect/mirror lag su db pacman = aggiornamenti incoerenti | nato per ISO di distro, banda gratis, statistiche | pagina con pubblicità, reputazione storica mista, account/progetto da creare, manutenzione doppia se il resto sta su GitHub |
| **Mirror proprio / VPS** | ✅ controllo totale | ✅ controllo totale | dominio proprio, niente limiti altrui | **costa** (escluso dal vincolo), manutenzione/TLS/abusi a carico nostro, banda a consumo |
| Codeberg/Forgejo, GitLab free | ⚠️ limiti asset variabili e quote storage strette per ISO da 2,6 GiB | ⚠️ idem | open source, niente ads | quote free pensate per codice, non per distribuzione ISO; rischio rimozione/quote |
| Torrent (+ webseed) | ✅ banda distribuita | ❌ non adatto a repo pacman | gratis, resiliente, checksum integrato nel protocollo | serve seed sempre attivo all'inizio (chi?), UX estranea al pubblico ex-Windows, non sostituisce HTTPS |

### 3.1 Raccomandazione per l'alpha (motivata, non imposta)

**Ibrido GitHub + SourceForge, ruoli separati:**

- **GitHub** (repo pubblico): codice, tag firmato `v0.1-alpha`, Issues
  come canale feedback, **GitHub Pages** per pagina di download,
  fingerprint, checksum firmati e **repo pacman `[tushios]`**
  (directory statica `x86_64/`; pubblicare copie reali di
  `tushios.db`/`tushios.files`, non symlink, con le `.sig`).
  Attenzione alla storia git: i `.pkg.tar.zst` binari a ogni pkgrel
  gonfiano il repo — pubblicare il repo pacman da branch orfano
  snapshot (force-push) o da artefatto Pages, non dal branch principale.
- **SourceForge FRS**: solo il file ISO (+ `.sig`/`SHA256SUMS` come
  copie), linkato dalla pagina Pages. È l'unico gratuito senza attriti
  per un file da 2,59 GiB con mirror veri.
- La fiducia non dipende da nessuno dei due: ISO e pacchetti firmati,
  fingerprint su Pages **e** nel repo git; se un host sparisce si
  ri-punta il link senza cambiare chiave.

Alternative oneste se Mannadi preferisce un solo host: tutto su
SourceForge (più semplice, meno fiducia/visibilità, repo pacman da
verificare sui mirror) oppure dimagrire l'ISO sotto 2 GiB e fare tutto
GitHub (rinuncia a parte del software preinstallato: sconsigliato,
contraddice il posizionamento). Il torrent si aggiunge in beta come
canale extra con webseed SourceForge, quando esisterà qualcuno che
seeda stabilmente.

### 3.2 Note operative hosting

- URL repo stabile fin dalla prima alpha pubblica: cambiarlo dopo
  significa aggiornare `pacman.conf` su macchine già installate — si
  fa con un pacchetto `tushios-*` che porta il nuovo file, ma solo se
  il vecchio URL risponde ancora. Scegliere una volta, bene.
- Pubblicazione repo pacman: caricare prima pacchetti+`.sig`, **poi**
  db+`.sig` (mai db che punta a file non ancora presenti); tenere la
  versione precedente dei pacchetti finché il db nuovo non è servito.
- Niente statistiche/telemetria nostre: contatori download dell'host
  sono dell'host; dichiararlo in pagina privacy (§6).

## 4. Sequenza sicura firma → repo → aggiornamenti

Ordine obbligato; ogni passo verificabile prima del successivo.
`TrustAll` resta confinato al `pacman.conf` di build finché il passo 3
non è completo, e non finisce mai in una ISO distribuita.

1. **Chiave** (Mannadi, offline, `RELEASE-PROCESS.md` §1): primaria
   cert offline, sottochiave sign sulla macchina di firma, backup x2,
   revoca. Nessuna chiave generata da swarm/CI.
2. **Pacchetto `tushios-keyring`** (swarm, prima della chiave vera si
   può costruire e testare con chiave usa-e-getta in `/tmp`):
   - installa `/usr/share/pacman/keyrings/tushios.gpg` (pubblica),
     `tushios-trusted` (`<FPR>:4:`), `tushios-revoked` (vuoto);
   - hook ALPM post-transazione su install/upgrade di se stesso:
     `pacman-key --populate tushios` (modello `archlinux-keyring`);
   - incluso nella ISO; Calamares/postinstall o firstboot esegue
     `pacman-key --populate tushios` così l'installato nasce fidato
     senza dipendere dalla copia del keyring live.
3. **Firma e build di produzione**: `repo.sh --sign` su host Arch
   (pacchetti + db firmati) → in `iso/pacman.conf` `[tushios]` passa a
   `SigLevel = Required` con chiave importata nel keyring di build →
   in `iso/airootfs/etc/pacman.conf` blocco `[tushios]` decommentato,
   `SigLevel = Required`, `Server = https://…/$arch` → build ISO.
   Da qui in poi anche la build verifica le firme: un pacchetto non
   firmato rompe la build, ed è voluto.
4. **Pubblicazione repo prima dell'ISO**: repo pacman online e
   verificato da una macchina pulita (`pacman -Sy` + install di prova
   di un `tushios-*`), poi ISO+checksum+firme, poi tag firmato.
5. **Prova di aggiornamento end-to-end** (gate, §5): installare la ISO
   candidata in VM, pubblicare un pkgrel di prova di `tushios-welcome`
   nel repo, verificare che `tushios-update` lo proponga e lo installi;
   verificare anche il rifiuto: pacchetto con firma rimossa/alterata
   deve far fallire la transazione, non installarsi.

### 4.1 Rotazione/revoca in esercizio

Nuova sottochiave o nuova chiave si distribuisce **come aggiornamento
di `tushios-keyring` firmato con la chiave vecchia** prima della
scadenza; in caso di compromissione: revoca pubblicata, nuovo keyring
annunciato fuori banda (pagina download + Issues), vecchi pacchetti
ri-firmati. Dettagli in `RELEASE-PROCESS.md` §1.2.

### 4.2 Cosa NON fare mai

- Mai `TrustAll`/`Optional` per `[tushios]` su installato, neanche
  "temporaneamente per l'alpha": chi installa in quel periodo resta
  esposto e la transazione a `Required` dopo è più fragile.
- Mai sostituire in silenzio un file già pubblicato (ISO o pacchetto
  stesso nome/versione con contenuto diverso): nuovo pkgrel/versione.
- Mai chiave privata in git, in chroot di build o in CI.

### 4.3 Migrazione per installazioni pre-repo (se mai distribuite)

Chi ha installato un'alpha senza repo non si aggiorna da solo.
Procedura manuale documentata (unica accettabile): scaricare
`tushios-keyring-<ver>-any.pkg.tar.zst` + `.sig`, verificare firma e
fingerprint confrontato con la pagina ufficiale, `pacman -U`, aggiungere
il blocco `[tushios]` `Required` a `/etc/pacman.conf`, `pacman -Syu`.
Niente script `curl | bash`, niente `TrustAll` come scorciatoia.

## 5. Gate di release (criteri oggettivi)

Un gate è superato solo con evidenza registrata (report/log/link), non
a voce. Deroghe: scritte nelle note di rilascio, con motivo.

### Fase 0 — Alpha locale (ora)

Obiettivo: ISO che si installa e si aggiorna (Arch) in VM; nessun
utente esterno.

- [ ] G0.1 Matrice VM: live UEFI+BIOS, install UEFI/Btrfs, install
      BIOS, LUKS, update post-install — PASS registrati
      (`TEST-PLAN.md` §8 come riferimento).
- [ ] G0.2 Nessun bug bloccante aperto (boot/install/login/dati).
- [ ] G0.3 `repo/` rigenerato e allineato ai PKGBUILD (versioni §1);
      ISO contiene le versioni correnti (updater 0.1.3, welcome
      pkgrel 7, calamares-config pkgrel 11, firstboot/kup/cups.socket).
- [x] G0.4 Fix `release.sh` versione (B4): accetta `v0.1-alpha`,
      default coerente, nome note `RELEASE-NOTES-v0.1.md` coerente;
      `--dry-run` verde (evidenze B4 in §2, riverificato 2026-12-20).
- [ ] G0.5 Prova firma completa con chiave usa-e-getta in `/tmp`
      (`--no-passphrase`): `repo.sh --sign`, build con
      `SigLevel = Required`, `release.sh --sign`, verifica firme.
      La chiave di prova si distrugge; non firma nulla di pubblico.
      **Parziale (2026-12-20):** provati in `/tmp` con chiave ed25519
      TEST NON-PRODUCTION (scadenza 1 giorno, distrutta a fine test,
      20/20): `repo.sh --sign --key <FPR>` su copia del repo (dummy +
      `tushios-keyring` con pubblica di prova), populate in root
      pacman isolato, `-Sy`/`-S` con `SigLevel = Required`, negativi
      (pacchetto manomesso, db non firmato, chiave non fidata,
      pacchetto senza `.sig`, `--sign --no-build` con `.sig`
      mancante, chiave segreta assente) e build senza `--sign`
      invariata. **Non provati:** build ISO con `SigLevel = Required`
      e `release.sh --sign` end-to-end: gate resta aperto.

### Fase 1 — Alpha pubblica minima

Tutti i gate Fase 0, più:

- [ ] G1.1 Chiave vera generata offline dal custode, backup e revoca
      verificati (restore di prova su macchina pulita), fingerprint
      pronto da pubblicare.
- [ ] G1.2 `tushios-keyring` nella ISO; installato nasce con
      `[tushios]` `Required` attivo e chiave fidata (§4).
- [ ] G1.3 Hosting attivo: pagina download (requisiti, Secure Boot da
      disattivare o `sbctl`, checksum+firma+fingerprint, problemi
      noti, dichiarazione alpha/usa-e-getta se applicabile), ISO
      scaricabile, repo pacman HTTPS rispondente.
- [ ] G1.4 Prova aggiornamento `tushios-*` end-to-end + rifiuto firma
      invalida (§4 passo 5), su installazione fresca della ISO
      candidata esatta (stesso SHA256 pubblicato).
- [ ] G1.5 Almeno **1 PC reale** (non VM): installazione completa,
      boot, Wi-Fi/rete, audio, update; esito registrato con modello
      hardware. Senza questo gate l'alpha resta locale: la VM non
      prova firmware, Secure Boot, driver reali.
- [ ] G1.6 Download di prova dall'URL pubblico + `sha256sum -c` +
      `gpg --verify` sugli artefatti scaricati; tag `v0.1-alpha`
      firmato sul commit esatto della ISO.
- [ ] G1.7 Canale feedback aperto e linkato da pagina download e
      welcome (Issues GitHub se si sceglie GitHub), con template bug
      (`TEST-PLAN.md` §10) e avviso "alpha: backup prima di installare,
      niente supporto garantito".
- [ ] G1.8 Pagine licenze/marchi e privacy/telemetria pubblicate (§6).

### Fase 2 — Beta

Tutti i gate Fase 1 mantenuti a ogni release, più:

- [ ] G2.1 ≥3 PC reali di classi diverse (Intel/AMD, NVIDIA se
      possibile, laptop+desktop, dual-boot Windows provato su ferro).
- [ ] G2.2 Aggiornamento da alpha a beta via repo senza reinstallare,
      provato; rollback snapshot provato su installato aggiornato.
- [ ] G2.3 Cadenza e processo ripetibili: seconda release prodotta
      con la stessa checklist senza passi improvvisati; tempo di
      pubblicazione repo misurato.
- [ ] G2.4 Secure Boot: decisione esplicita (shim, chiavi proprie
      documentate meglio, o resta non supportato dichiarato).
- [ ] G2.5 Mirror secondario o torrent con seed stabile; pagina
      download con più canali e stessi checksum.
- [ ] G2.6 `LocalFileSigLevel` rivalutato (M3); inventario licenze
      automatizzato dalla lista pacchetti ISO.

## 6. Pagina download, privacy, licenze/marchi, supporto

Contenuto minimo pagina download (una pagina statica basta):
cos'è/non è TushiOS (alpha, basata su Arch, KDE Plasma, ispirata a
Windows 11, **non affiliata a Microsoft/Arch/KDE**), requisiti
(4 GB RAM, disco, UEFI/BIOS, Secure Boot), download ISO + SHA256 +
firme + fingerprint, verifica in 4 comandi (`RELEASE-PROCESS.md` §3),
problemi noti, link feedback, licenza.

**Privacy/telemetria** — dichiarazione da pubblicare (verificata sul
repo, da ri-verificare a ogni release): TushiOS non raccoglie
telemetria, non ha account, non invia crash report; Firefox con
telemetria/studi/Pocket disattivati da policy; contatti di rete di
default da elencare onestamente: mirror Arch (aggiornamenti),
Flathub (app), reflector (mirrorlist), NTP, KDE Connect solo LAN se
usato; contatori download degli host di hosting sono degli host.

**Licenze/marchi**:

- Codice e asset TushiOS: GPL-3.0-or-later; pubblicare il **testo
  completo** GPL-3.0 nel repo/ISO (oggi `LICENSE` è la forma breve con
  rinvio a gnu.org) e mantenere `license=` coerente nei PKGBUILD
  (già così per i 5 pacchetti locali, Calamares incluso).
- Pacchetti inclusi: restano sotto le rispettive licenze upstream;
  in beta, inventario generato dalla lista pacchetti (G2.6). La ISO
  ridistribuisce binari GPL/LGPL ecc.: sorgenti corrispondenti =
  PKGBUILD nostri nel repo pubblico + upstream Arch per il resto,
  da dichiarare in pagina licenze.
- Marchi: "Arch Linux" e logo Arch sono marchi Arch (uso nominativo
  "basata su Arch Linux" ok, niente logo Arch come nostro, niente
  nome che suggerisca approvazione); KDE/Plasma marchi KDE e.V. (uso
  nominativo); Firefox marchio Mozilla — distribuire Firefox
  modificato da policy è la prassi delle distro, ma nome/logo restano
  Mozilla e le policy non devono snaturarlo; Windows/Microsoft solo
  nominativo comparativo, nessun asset Microsoft (già così: font
  Carlito/Caladea/Inter, icone libere, aspetto ispirato non copiato).
  Il nome pubblico "TushiOS" va controllato per collisioni prima
  dell'annuncio (decisione Mannadi, §7).

**Supporto/feedback**: un solo canale ufficiale per alpha (Issues),
template bug con ISO+SHA256+hardware+log, aspettative scritte
(best effort, alpha, backup obbligatorio). Niente forum/Discord finché
non c'è chi li modera: un canale vuoto o non presidiato fa più danno
di uno solo presidiato.

## 7. Decisioni: Mannadi vs swarm

### Spettano a Mannadi (nessuno può farle al posto suo)

1. **Custode e generazione della chiave GPG vera** (offline,
   passphrase, backup): chi la tiene, dove stanno le copie.
2. **Hosting**: raccomandazione §3.1 (GitHub+SourceForge) o
   alternativa; creazione account/organizzazione e nome pubblico
   del progetto (collisione "TushiOS", username/org GitHub e
   SourceForge coerenti).
3. **Pubblicazione**: il via a rendere pubblico repo/ISO e l'annuncio;
   finché non lo dice, tutto resta locale.
4. **PC reale per G1.5**: quale macchina, e accettare il rischio
   alpha su hardware vero (backup).
5. Eventuale spesa futura (dominio/VPS/mirror proprio): oggi zero,
   ogni cambio è suo.

### Lo swarm può fare da solo (senza chiedere)

- Fix `release.sh` versione/note (B4) e test con chiave usa-e-getta
  in `/tmp` (G0.5), mai chiave vera.
- Pacchetto `tushios-keyring` + hook + populate, testato con chiave
  di prova; sequenza §4 preparata in branch/patch pronta da accendere.
- Rigenerare `repo/` allineato, build ISO6, matrice VM, evidenze.
- Bozze pagina download/privacy/licenze/feedback template, pronte da
  pubblicare ma non pubblicate.
- Checklist gate aggiornata con evidenze a ogni passo.

## 8. Versionamento

Una sola versione ovunque (`RELEASE-PROCESS.md` §4): tag, os-release,
branding Calamares, note, nome artefatto. Schema: `v0.1-alpha` →
eventuali `v0.1-alpha.1`/`v0.2-alpha` per ISO corrette (mai sostituire
file pubblicati) → `v0.2-beta` → `v1.0`. I pacchetti `tushios-*`
hanno versioni proprie indipendenti (updater 0.1.3, welcome 0.2.0):
il pkgrel sale a ogni rebuild pubblicato nel repo, anche senza cambio
di pkgver.
