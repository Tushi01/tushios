# Firma GPG pacchetti e ISO — stato e piano

Aggiornato 2026-12-21 (ISO13). **Nessuna chiave vera esiste ancora**:
pacchetti e ISO non sono firmati. La generazione della chiave privata
è una decisione di custodia di Tushi e non va fatta da un agente.

## Stato verificato

- `packages/tushios-keyring/` è uno scheletro vuoto fail-closed
  (keyring a 0 byte, rifiuta pacchetti segreti/incoerenze), hook ALPM
  `pacman-key --populate tushios`, **non** incluso nella ISO.
- Meccanismo provato con chiave usa-e-getta distrutta: populate +
  `SigLevel = Required` accetta firme valide, rifiuta invalide,
  assenti o non fidate; `scripts/repo.sh --sign` firma pacchetti e
  database e verifica le `.sig`.
- Script pronti: `scripts/gen-gpg-key.sh` (rifiuta GNUPGHOME nel repo
  e `--no-passphrase` fuori da `/tmp`), `repo.sh --sign`,
  `release.sh --sign` (blocca senza chiave o con repo non firmato).
- `TrustAll` è confinato al `pacman.conf` di build; mai in una ISO
  distribuita o su sistema installato.
- **NOT TESTED**: build ISO con `SigLevel = Required` e
  `release.sh --sign` end-to-end.

## Opzioni di custodia (decisione Tushi)

- **A — Raccomandata**: primaria Ed25519 `cert` offline su supporto
  cifrato scollegato (backup x2 in luoghi diversi + certificato di
  revoca), sola sottochiave `sign` (scadenza 2 anni) sulla macchina
  di firma. Compromissione sottochiave = revoca sottochiave,
  fingerprint invariato.
- **B — Token hardware OpenPGP** (es. YubiKey) per la sottochiave:
  più sicuro contro furto della macchina; costo, smarrimento e PIN
  da gestire; primaria comunque offline.
- **C — Chiave singola** su laptop/USB cifrata: più semplice, ma
  compromissione = revoca totale e nuovo fingerprint per tutti.
- **D — Segreto in CI/cloud**: sconsigliata per l'alpha.

## Cosa serve per attivarla

1. Macchina offline o live USB, disco cifrato, passphrase forte
   conservata separatamente dalla chiave, due supporti di backup.
2. Generare primaria+sottochiave (opzione A/B/C), certificato di
   revoca, backup offline verificato.
3. Inserire **solo la pubblica** in `tushios-keyring` (cerimonia nel
   suo README) e includerlo nella ISO.
4. `repo.sh --sign`, `SigLevel = Required` in build e installato con
   Server HTTPS, populate in postinstall/firstboot.
5. Pubblicare il fingerprint completo fuori banda (pagina download
   **e** repo, non solo dove sta il download).
6. Provare: aggiornamento firmato accettato, firma invalida
   rifiutata; poi `release.sh --sign` per ISO e SHA256SUMS.

## Rischi

Perdita di primaria+backup (impossibile ruotare/revocare pulito);
passphrase debole o conservata con la chiave; fingerprint pubblicato
solo accanto al download (fiducia circolare); scadenza dimenticata;
chiave di prova finita in produzione; `TrustAll` trapelato in una ISO
distribuita. Rotazione/revoca: vedi `docs/RELEASE-GATES.md`.
