# tushios-keyring — chiave pubblica TushiOS per pacman

Pacchetto modello `archlinux-keyring`: installa la chiave **pubblica**
di firma TushiOS in `/usr/share/pacman/keyrings/` e la importa nel
keyring pacman (`/etc/pacman.d/gnupg`) con
`pacman-key --populate tushios`, sia da hook ALPM
(`/usr/share/libalpm/hooks/tushios-keyring.hook`, post-transazione su
install/upgrade di se stesso) sia da scriptlet `.install`.
È il pezzo che permette al sistema installato di fidarsi del repo
`[tushios]` con `SigLevel = Required` e quindi di ricevere
aggiornamenti dei pacchetti `tushios-*` (oggi inesistenti:
`docs/RELEASE-GATES.md` §1, B3).

## Stato: SCHELETRO VUOTO — nessuna chiave, non distribuire

Al 2026-12-20 la chiave GPG vera **non esiste ancora** (la genera e
custodisce Mannadi, offline: `docs/RELEASE-PROCESS.md` §1). Perciò:

- `keyrings/tushios.gpg`, `keyrings/tushios-trusted` e
  `keyrings/tushios-revoked` sono file **vuoti** (0 byte): struttura
  pronta, nessuna chiave di prova o placeholder nel repo;
- il pacchetto **non è in `iso/packages.x86_64`** e non deve entrarci
  finché la chiave vera non è inserita (decisione gate B3): una ISO
  con keyring vuoto darebbe solo l'illusione della fiducia;
- lo scriptlet, con `tushios.gpg` vuoto, non chiama `pacman-key` e
  stampa un avviso esplicito;
- `scripts/repo.sh` lo builda comunque (è in `packages/*/`): finisce
  nel repo locale di build, non nella ISO. Non pubblicarlo così.

Il meccanismo (populate + `SigLevel = Required` che accetta firme
valide e rifiuta invalide/assenti) è stato verificato in `/tmp` con
una chiave usa-e-getta distrutta a fine test; la chiave di prova non
è mai entrata in questo repo.

## Cerimonia: inserire la chiave vera (Mannadi)

Prerequisito: chiave generata offline secondo
`docs/RELEASE-PROCESS.md` §1 (`scripts/gen-gpg-key.sh`: primaria
Ed25519 `cert` offline + sottochiave `sign`, backup x2, certificato
di revoca). La chiave **privata non entra mai** in questo repo, nel
chroot di build o in CI. Qui entra solo la pubblica.

1. Esporta la chiave **pubblica** in formato binario (non armored:
   è il formato che `pacman-key --populate` importa, come
   `archlinux.gpg`):

   ```bash
   gpg --export <FINGERPRINT_COMPLETO> \
       > packages/tushios-keyring/keyrings/tushios.gpg
   ```

2. Dichiara la fiducia nel file `trusted` (formato ownertrust GPG,
   livello 4 = fiducia piena, come `archlinux-trusted`):

   ```bash
   printf '%s:4:\n' <FINGERPRINT_COMPLETO> \
       > packages/tushios-keyring/keyrings/tushios-trusted
   ```

   `keyrings/tushios-revoked` resta vuoto finché non si revoca una
   chiave (in quel caso: un fingerprint per riga).

3. Verifica prima di committare — deve mostrare **solo** la chiave
   pubblica attesa, nessun pacchetto segreto:

   ```bash
   gpg --show-keys packages/tushios-keyring/keyrings/tushios.gpg
   gpg --list-packets packages/tushios-keyring/keyrings/tushios.gpg \
       | grep -i 'secret'   # deve NON stampare nulla
   cat packages/tushios-keyring/keyrings/tushios-trusted
   ```

   Il `PKGBUILD` ripete questi controlli in `package()` e fallisce
   se trova pacchetti segreti, formati `trusted`/`revoked` invalidi o
   combinazioni incoerenti (chiave senza trusted o viceversa).
   Confronta il fingerprint con quello pubblicato su un canale
   indipendente (pagina di download + repo git): è quello il momento
   in cui un errore diventa fiducia sbagliata per tutti.

4. Alza la versione (`pkgver`/`pkgrel` nel `PKGBUILD`: mai riusare la
   stessa versione con materiale chiave diverso) e aggiorna
   `sha256sums` (`updpkgsums`, o `sha256sum` sui file in `source=()`).

   Nota `.gitignore`: `*.gpg` è ignorato in tutto il repo, con una
   sola eccezione mirata per
   `packages/tushios-keyring/keyrings/tushios.gpg` (pubblica). Se
   `git status` non la mostra, l'eccezione è stata persa: non usare
   `git add -f` alla cieca, ripristina l'eccezione.

5. Solo ora, nella sequenza di `docs/RELEASE-GATES.md` §4: aggiungi
   `tushios-keyring` a `iso/packages.x86_64`, firma pacchetti e
   database (`scripts/repo.sh --sign` su host Arch), passa
   `[tushios]` a `SigLevel = Required` in build e decommentalo con
   Server HTTPS nel sistema installato, fai in modo che
   postinstall/firstboot esegua `pacman-key --populate tushios`
   (l'installato via Calamares/unpackfs non esegue scriptlet né hook:
   senza populate esplicito nasce senza chiave fidata), poi prova di
   aggiornamento end-to-end + rifiuto firma invalida (gate G1.4).

## Rotazione e revoca

- Nuova sottochiave/chiave: si distribuisce come aggiornamento di
  `tushios-keyring` **firmato con la chiave vecchia**, prima della
  scadenza (`docs/RELEASE-GATES.md` §4.1). Aggiorna `tushios.gpg` e
  `tushios-trusted`, alza la versione, aggiorna `sha256sums`.
- Compromissione: fingerprint della chiave compromessa in
  `tushios-revoked`, nuova chiave in `tushios.gpg`/`-trusted`,
  revoca pubblicata e annuncio fuori banda (pagina download +
  canale feedback), pacchetti ri-firmati. Dettagli in
  `docs/RELEASE-PROCESS.md` §1.2.

## Contenuto installato

| File | Destinazione |
|---|---|
| `keyrings/tushios.gpg` | `/usr/share/pacman/keyrings/tushios.gpg` |
| `keyrings/tushios-trusted` | `/usr/share/pacman/keyrings/tushios-trusted` |
| `keyrings/tushios-revoked` | `/usr/share/pacman/keyrings/tushios-revoked` |
| `hooks/tushios-keyring.hook` | `/usr/share/libalpm/hooks/tushios-keyring.hook` |
| `README.md` | `/usr/share/doc/tushios-keyring/README.md` |
| `tushios-keyring.install` | scriptlet pacman (populate o avviso scheletro) |
