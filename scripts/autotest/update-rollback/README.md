# Test update + rollback (VM installata)

Validazione del percorso completo aggiornamento → snapshot → rollback su
sistema **installato** (Calamares, root Btrfs `@ @home @snapshots
@var_log`, utente `tester`). Contesto, audit e procedura con screenshot:
`docs/UPDATE-ROLLBACK.md`.

| File | Ruolo |
|---|---|
| `update-rollback-test.sh` | Test reale in VM, a fasi, **senza rete** (dummy locale 1.0→1.1, repo `file://`) |
| `mock-test.sh` | Test con mock di `tushios-update` (rollback `@`, attesa voci GRUB): gira ovunque, nessuna VM |

## In VM (dopo installazione e primo login)

Porta la cartella nella VM come per l'autotest (HTTP NAT `10.0.2.2` o
cartella condivisa), poi:

```sh
sudo bash update-rollback-test.sh run-all   # preflight+setup+update+rollback
sudo reboot                                  # foto al menu GRUB
sudo bash update-rollback-test.sh verify     # dummy tornato 1.0, sistema sano
sudo bash update-rollback-test.sh cleanup --yes
```

Stato e log in `~/tushios-ur-test/` (su `@home`, sopravvivono al
rollback). Ogni controllo stampa `[PASS|FAIL|WARN] UR-xx :: evidenza`;
exit ≠ 0 se c'è un FAIL. Le fasi sono rieseguibili: `setup`/`update`
rifiutano di ripetersi a test già avanzato senza `--yes`.

Note di sicurezza del test:

- Durante `update`, `/etc/pacman.conf` viene sostituito con uno che ha
  **solo** il repo locale dummy: `pacman -Syu` resta completo rispetto
  ai repo attivi, ma offline e senza aggiornare il sistema vero (in TCG
  un `-Syu` reale durerebbe ore). L'originale è salvato in
  `~/tushios-ur-test/pacman.conf.orig` e ripristinato a fine fase.
- Il rollback usa `tushios-update --rollback <pre>`: sostituisce `@`,
  conserva il vecchio sistema come `@.pre-rollback-<data>` (cancellato
  solo da `cleanup --yes`). `/home` non viene toccata.
- `gate-snapper` (prova che `snapper rollback` da solo non basta con
  `subvol=@` pinnato) va eseguita **solo su un clone** della VM:
  richiede `--i-understand-clone`, poi reboot e `gate-verify`.

## Senza VM

```sh
bash scripts/autotest/update-rollback/mock-test.sh        # 14 casi mock
bash scripts/autotest/update-rollback/update-rollback-test.sh --selftest
bash scripts/autotest/update-rollback/update-rollback-test.sh run-all --dry-run
```

Il dry-run fuori da TushiOS mostra FAIL di preflight attesi (niente
Btrfs/snapper/pacman sull'host): serve a ispezionare la sequenza delle
azioni mutanti, che vengono solo stampate.
