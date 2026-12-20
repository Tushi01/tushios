# TushiOS — Processo di rilascio (release process)

Come si prepara, firma e pubblica una release TushiOS. Regola di fondo:
**nessuna pubblicazione online automatica**. Gli script preparano e
verificano gli artefatti in locale; upload, tag git e annuncio sono
azioni manuali e consapevoli di chi rilascia.

Script coinvolti:

| Script | Ruolo |
|---|---|
| `scripts/gen-gpg-key.sh` | Genera la chiave di firma (una tantum, fuori dal repo) |
| `scripts/repo.sh --sign` | Compila e firma pacchetti + database del repo `[tushios]` |
| `scripts/build.sh` | Costruisce la ISO dal profilo archiso |
| `scripts/release.sh` | Checksum `SHA256SUMS`, firma ISO, audit firme repo, note, checklist |

## 1. Chiave GPG di firma

Una sola chiave per pacchetti e ISO, struttura:

- **primaria** Ed25519 di sola certificazione (`cert`): resta **offline**;
- **sottochiave** Ed25519 di firma (`sign`): è quella che firma davvero.
  `makepkg --sign`, `repo-add --sign` e `gpg --detach-sign` la scelgono
  da soli indicando il fingerprint della primaria
  (`TUSHIOS_GPG_KEY=<fingerprint>`).

### 1.1 Generazione offline (chiave vera)

La chiave vera si genera **una volta, offline**, da chi la custodisce —
mai da CI, mai da uno script lanciato in automatico:

1. Macchina scollegata dalla rete (o live USB), disco cifrato.
2. `scripts/gen-gpg-key.sh --email <indirizzo che controlli davvero>`
   (il default `tushios@progetto` è un placeholder). Passphrase forte,
   conservata separatamente dalla chiave. Scadenza default 2 anni: si
   proroga con la primaria, non serve una chiave eterna.
3. Backup offline su supporto cifrato scollegato, in **due copie in
   luoghi diversi**:
   - primaria completa: `gpg --export-secret-keys --armor <FPR>`;
   - certificato di revoca: `~/.gnupg/openpgp-revocs.d/<FPR>.rev`
     (generato da GPG; serve a dichiarare la chiave compromessa).
4. Sulla macchina di firma quotidiana si importa **solo la sottochiave**:
   `gpg --export-secret-subkeys --armor <FPR>` dal backup, poi import.
   Se quella macchina viene compromessa si revoca/ruota la sottochiave
   con la primaria offline, senza cambiare fingerprint pubblico.
5. La chiave **pubblica** si distribuisce (sito, pagina di download,
   artefatti di release come `tushios-signing-key.asc`) insieme al
   **fingerprint completo**, così gli utenti possono confrontarlo da un
   canale indipendente.

### 1.2 Regole non negoziabili

- La chiave privata **non entra mai nel repository git** e non entra nel
  chroot di build (`.build-env/archroot`): per questo `repo.sh --sign`
  richiede un host Arch con `makepkg`/`repo-add`. `.gitignore` blocca
  `*.key`, `*.asc`, `*.gpg`, `gnupg/` ecc., ma è una rete di sicurezza,
  non una garanzia: `git status` va guardato prima di ogni commit.
  (Effetto collaterale: anche la chiave *pubblica* `.asc` è ignorata;
  per committarla serve `git add -f` o un'eccezione mirata.)
- `gen-gpg-key.sh` rifiuta un `--gnupg-home` dentro il repo (anche via
  symlink) e `--no-passphrase` fuori da `/tmp`: quel flag esiste solo
  per test usa-e-getta.
- In `TUSHIOS_GPG_KEY` va il **fingerprint completo** (40 hex), mai un
  key-id corto (spoofabile).
- Rotazione: alla scadenza si proroga o si genera una nuova sottochiave
  con la primaria offline e si ripubblica la chiave pubblica aggiornata
  **prima** che la vecchia scada. In caso di compromissione: revoca con
  il certificato, nuova sottochiave (o nuova chiave), annuncio esplicito
  agli utenti. Mai riusare una chiave compromessa "perché tanto".

## 2. SigLevel: build locale vs produzione

| Contesto | File | `[tushios]` SigLevel | Perché |
|---|---|---|---|
| Build ISO locale | `iso/pacman.conf` (solo mkarchiso, mai nella live) | `Optional TrustAll`, `Server = file:///mnt/tushios/repo` | Pacchetti locali non ancora firmati devono entrare nella ISO durante lo sviluppo |
| Sistema live/installato, oggi | `iso/airootfs/etc/pacman.conf` | blocco `[tushios]` **commentato** | Non esiste ancora un repo pubblico firmato: meglio nessun repo che un repo non fidato |
| Produzione | `iso/airootfs/etc/pacman.conf` | `Required`, `Server = https://…/$arch` | Pacchetti e database firmati obbligatori, chiave pubblica nel keyring pacman |

Regole:

- **Mai distribuire una ISO o un sistema installato con `TrustAll`** o
  con `Server = file://` locale. `TrustAll` è tollerato solo nel
  `pacman.conf` di build, che non lascia la macchina di build.
- I repo ufficiali Arch sono già `SigLevel = Required DatabaseOptional`
  in entrambi i file: non abbassarli.
- Passaggio a produzione (quando esisterà hosting HTTPS del repo):
  1. firmare pacchetti e database (`scripts/repo.sh --sign`);
  2. in `iso/pacman.conf` sostituire `Optional TrustAll` con `Required`
     e importare la chiave pubblica nel keyring di build
     (`pacman-key --add` + `--lsign-key <FPR>`);
  3. in `iso/airootfs/etc/pacman.conf` decommentare `[tushios]` con
     `SigLevel = Required` e Server HTTPS pubblico;
  4. distribuire la chiave pubblica nel sistema installato con un
     pacchetto **`tushios-keyring`** (modello `archlinux-keyring`:
     `/usr/share/pacman/keyrings/tushios.{gpg,trusted,revoked}`, hook
     ALPM che esegue `pacman-key --populate tushios` a install/upgrade,
     populate anche in postinstall/firstboot) — **da fare: oggi questo
     pacchetto non esiste**, ed è il motivo per cui il blocco
     `[tushios]` installato resta commentato e i pacchetti `tushios-*`
     non ricevono aggiornamenti via pacman. Sequenza completa,
     migrazione per installazioni pre-repo e gate di verifica:
     `docs/RELEASE-GATES.md` §4–§5.

## 3. Preparare una release

> `release.sh` accetta `--version v0.1-alpha` (default, decisione §4;
> bug B4 fixato 2026-12-20, gate G0.4 in `RELEASE-GATES.md`): il
> template note prodotto è `RELEASE-NOTES-v0.1.md`, allineato al file
> esistente. `repo.sh --sign` accetta `--key <fingerprint completo>`
> o `TUSHIOS_GPG_KEY`, firma pacchetti+database e verifica tutte le
> `.sig` (fail-closed); meccanismo provato in `/tmp` con chiave
> usa-e-getta distrutta (gate G0.5 parziale, build ISO con
> `SigLevel = Required` ancora da provare).

Ordine obbligato (la firma dei pacchetti precede la build, così la ISO
contiene già pacchetti firmati):

```bash
export TUSHIOS_GPG_KEY=<fingerprint completo>

# 1. Pacchetti firmati + database firmato (host Arch, chiave fuori dal chroot)
scripts/repo.sh --sign

# 2. ISO
scripts/build.sh --clean

# 3. Matrice di test QEMU (UEFI/BIOS, 4/8 GiB, disco 20/60 GiB) — docs/TEST-PLAN.md
scripts/test-vm.sh

# 4. Artefatti di rilascio: SHA256SUMS, firme, chiave pubblica, note
scripts/release.sh --sign --version v0.1-alpha
# anteprima senza scrivere nulla:
scripts/release.sh --sign --version v0.1-alpha --dry-run
```

`release.sh --sign` **blocca** il rilascio se:

- `TUSHIOS_GPG_KEY` manca o la chiave segreta non è nel keyring;
- `GNUPGHOME` punta dentro il repository;
- il repo pacchetti ha pacchetti senza `.sig` o database non firmato
  (`--allow-unsigned-repo` scavalca con avviso: solo per prove interne,
  mai per una release pubblica);
- il tag git della versione esiste già (senza `--force`).

E avvisa se il working tree git è sporco: il tag deve puntare a un
commit pulito e riproducibile.

### Artefatti prodotti (in `out/` o `--out-dir`)

| File | Contenuto |
|---|---|
| `tushios-*.iso` | Immagine di installazione |
| `SHA256SUMS` | Checksum SHA256 della ISO (`sha256sum -c SHA256SUMS`) |
| `tushios-*.iso.sha256` | Stesso checksum, file singolo |
| `tushios-*.iso.sig` | Firma GPG detached della ISO |
| `SHA256SUMS.sig` | Firma GPG detached di `SHA256SUMS` |
| `tushios-signing-key.asc` | Chiave pubblica di firma |
| `RELEASE-NOTES-v0.1.md` | Note di rilascio (template da completare) |

Lo script auto-verifica checksum e firme appena scritti
(`sha256sum -c`, `gpg --verify`): una firma che non verifica in locale
non deve mai arrivare agli utenti.

### Verifica lato utente (da riportare nelle note/sul sito)

```bash
sha256sum -c SHA256SUMS
gpg --import tushios-signing-key.asc
gpg --fingerprint <FPR>   # confrontare col fingerprint pubblicato sul sito
gpg --verify tushios-*.iso.sig tushios-*.iso
gpg --verify SHA256SUMS.sig SHA256SUMS
```

Il checksum da solo prova l'integrità del download, non l'origine: la
fiducia viene dalla firma e dal confronto del fingerprint su un canale
indipendente dalla pagina di download.

## 4. Tag git

Il tag si crea **a mano, dopo** upload e verifica degli artefatti
(`release.sh` stampa solo i comandi suggeriti):

```bash
git tag -s v0.1-alpha -m "TushiOS v0.1-alpha"   # firmato con la stessa chiave
git push origin v0.1-alpha
```

Schema versioni: `vMAJOR.MINOR` con eventuale suffisso di pre-release.
**Decisione 2026-12-20 (vedi `docs/STATUS.md`): la prima release si
chiama ovunque `v0.1-alpha`** — è il nome già in `os-release`, nel
branding Calamares e nei criteri di uscita di `TEST-PLAN.md` §8 — e il
tag di rilascio sarà quindi **`v0.1-alpha`** (`--version v0.1-alpha`),
non `v0.1.0` come indicato in una bozza precedente di questo documento.
Una sola versione, uguale ovunque: tag, note, sito, nome artefatti.
Nessun tag è stato ancora creato e nessuna ISO è stata pubblicata.

## 5. Checklist di pubblicazione (manuale)

Nessun passo è automatizzato: niente upload, push o annunci da script o
CI finché non viene deciso esplicitamente il contrario.

- [ ] Gate di fase superati con evidenza (`docs/RELEASE-GATES.md` §5:
      per l'alpha pubblica anche PC reale, repo firmato ospitato,
      `tushios-keyring` e prova aggiornamento `tushios-*`)
- [ ] Matrice test QEMU superata e registrata (`docs/TEST-REPORT.md`);
      criteri di uscita `docs/TEST-PLAN.md` §8 soddisfatti
- [ ] `scripts/repo.sh --sign` eseguito: pacchetti e database firmati
- [ ] Nessun `TrustAll` / `file://` nella ISO distribuita (§2)
- [ ] `scripts/release.sh --sign --version v0.1-alpha` senza blocchi/avvisi
      irrisolti; working tree pulito
- [ ] Note di rilascio completate (novità, problemi noti, test spuntati)
- [ ] Upload **manuale** di ISO, `SHA256SUMS`, `.sig`,
      `tushios-signing-key.asc` e note sull'hosting scelto
- [ ] Fingerprint completo pubblicato sul sito (canale indipendente)
- [ ] Download di prova dall'URL pubblico + `sha256sum -c` +
      `gpg --verify` sugli artefatti scaricati (non su quelli locali)
- [ ] Tag `v0.1-alpha` creato (`git tag -s`) e pushato a mano
- [ ] README/STATUS/note aggiornati con link e versione reali
- [ ] Annuncio pubblicato a mano

### Se qualcosa va storto dopo la pubblicazione

- Artefatto corrotto o sbagliato: ritirare il file, pubblicare una
  versione corretta con **nuovo** numero (mai sostituire in silenzio un
  file già scaricato: checksum e firme in circolazione non tornerebbero
  più), annunciare la sostituzione.
- Chiave compromessa: revoca (§1.2), nuova chiave, avviso prominente,
  ri-firma di repo e artefatti. Le vecchie firme restano verificabili ma
  non più fidate.

## 6. Limiti noti oggi (2026-12-20)

Audit completo, opzioni hosting gratuite, sequenza di accensione
firma/repo e gate alpha locale → alpha pubblica → beta:
**`docs/RELEASE-GATES.md`**. In sintesi:

- Nessun hosting pubblico per ISO e repo pacchetti, nessun remote
  git, nessun tag: `[tushios]` nel sistema installato è commentato,
  niente aggiornamenti `tushios-*` via pacman (solo Arch + Flathub)
  finché repo HTTPS firmato + pacchetto `tushios-keyring` (§2) non
  esistono. Un'alpha pubblica senza quel canale è un'ISO usa-e-getta
  e va dichiarata tale.
- La chiave di firma vera non è ancora stata generata: finora solo
  build locali non firmate (`TrustAll` confinato al build).
- ISO locale 2,59 GiB: supera il limite di 2 GiB/file degli asset
  GitHub Releases; raccomandazione hosting in `RELEASE-GATES.md` §3.1
  (GitHub Pages per pagina/repo pacman + SourceForge per il file ISO).
- `repo/` è indietro rispetto ai PKGBUILD correnti (updater 0.1.2 in
  repo vs 0.1.3, welcome pkgrel 5 vs 7, calamares-config pkgrel 10
  vs 11): rigenerare e allineare prima di firmare alcunché.
- Secure Boot non supportato in v0.1-alpha: la firma GPG di ISO/pacchetti non
  c'entra con la firma UEFI dei binari di avvio.
