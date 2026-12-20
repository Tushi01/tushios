# Rebuild 5 — checklist pre-build e procedura (inventario 2026-12-20)

Inventario statico fatto a HEAD **`b4c8491`** (working tree pulito),
delta rispetto a ISO4 (buildata fino a circa `5a70d5e`, SHA256
`9dcc5f7fb790791b89801a97349c9be1b4aa1989f3ac05749ecab99f52ac3e19`,
1059 pacchetti, evidenze in `../rebuild-4/`).
**Se HEAD si è mosso dopo `b4c8491`** (altri agenti in parallelo:
installazione ISO4, audit Calamares/welcome), prima di buildare
ri-eseguire `git log --oneline b4c8491..HEAD` e integrare il delta in
questa checklist: pacchetti locali toccati, `iso/packages.x86_64`,
airootfs. Non buildare su un inventario stantio.

## Delta ISO4 → HEAD inventariato

| Commit | Classe | Contenuto |
|---|---|---|
| `7205ed1` visual polish | (a) ISO | branding pkgrel 5→6, welcome pkgrel 3→4; skel (accento `#2563EB`, via showdesktop, avatar `.face.icon`, icona autostart), GRUB theme+background 1920×1080, syslinux colori |
| `e8d37bd` VISUAL-QA | (b) docs | `docs/VISUAL-QA.md` |
| `8cb5dde` docs ISO4 | (b) docs | README/STATUS/RELEASE-NOTES/FAQ/QUICKSTART ecc. |
| `d28c905` perf audit | (a) ISO + docs | rimosso symlink `iso/airootfs/etc/systemd/system/multi-user.target.wants/flatpak-system-helper.service`; `docs/PERF-AUDIT.md` (proposte gated NON applicate: kms/nvidia, gufw, cups socket nell'installato) |
| `eeead91` updater 0.1.2 | (a) ISO | `tushios-updater` 0.1.1→**0.1.2-1**, `--rollback` vero (sostituzione `@`), nuova `depends` `btrfs-progs` |
| `b4c8491` test update/rollback | (b) test/docs | `scripts/autotest/update-rollback/*`, `docs/UPDATE-ROLLBACK.md`, fix `tushios-autotest.sh` |

Nessun commit di classe (c). `iso/packages.x86_64` **invariato**
(`git diff 5a70d5e..HEAD -- iso/packages.x86_64` vuoto).

### Pacchetti locali da rebuildare (3)

| Pacchetto | ISO4 (in `repo/` ora) | ISO5 |
|---|---|---|
| tushios-branding | 0.1.0-5 | **0.1.0-6** |
| tushios-welcome | 0.2.0-3 | **0.2.0-4** |
| tushios-updater | 0.1.1-1 | **0.1.2-1** |
| calamares | 3.4.3-1 | riuso, non ricompilare |
| tushios-calamares-config | 0.1.0-9 | riuso (sorgenti invariati) |

### File airootfs/profilo che cambiano in ISO5

- `etc/skel/.config/kdeglobals` — accento/selezione `37,99,235`
  (`#2563EB`), titoli `244,247,255`, inattivo `82,96,122`.
- `etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc` — via
  applet `org.kde.plasma.showdesktop` (AppletOrder senza `9`).
- `etc/skel/.face.icon` — nuovo, PNG 256×256 (avatar Start).
- `etc/skel/.config/autostart/tushios-welcome.desktop` — `Icon=tushios`.
- `etc/systemd/system/multi-user.target.wants/flatpak-system-helper.service`
  — **rimosso** (D-Bus-activated, niente avvio a ogni boot).
- `iso/grub/themes/tushios/{theme.txt,background.png}` — palette bloom,
  background 1920×1080. `iso/syslinux/archiso_head.cfg` — colori bloom.

### Prefetch host-side: nessuno nuovo

Nessun pacchetto nuovo in `packages.x86_64`; la nuova `depends`
`btrfs-progs` dell'updater è già in lista (riga 46) e in cache.
Riusare i sync DB della ISO4 (come in rebuild-4) per non spostare le
versioni upstream: **non** ri-sincronizzare i DB. Solo se la cache
`.build-env/archroot/var/cache/pacman/pkg/` fosse stata potata:
`.build-env/prefetch-packages.sh -f iso/packages.x86_64` (host-side;
i binari Arch nel chroot non fanno rete, vedi `docs/BUILD-ENV.md`).

### Verifiche statiche già fatte in inventario (a `b4c8491`)

- sha256sums PKGBUILD locali: **65/65 OK** (branding 27, calamares-
  config 26, updater 8, welcome 4). Calamares: tarball remoto assente
  in locale per design (1 sorgente non verificabile, non serve:
  pacchetto riusato). Nessuna sha stantia, nessuna correzione fatta.
- pkgrel/pkgver bumpati ovunque i sorgenti sono cambiati (tabella sopra).
- `bash -n` OK: `tushios-update`, `tushios-autotest.sh`,
  `mock-test.sh`, `update-rollback-test.sh`. `py_compile` OK welcome.
  `palette.json` parse OK. Nessun YAML toccato nel delta.
  QML SDDM (`Main.qml`) non validato sintatticamente (niente qmllint
  sull'host): solo cambio colori, verificare a vista nel boot test.
- Working tree pulito a inventario; `.gitignore` copre `out/`,
  `workdir/`, `.build-env/`, `*.iso/*.img/*.qcow2/*.vdi/*.vmdk`,
  `repo/*.pkg.tar.*`, `.vm/`.
- Già a posto e da non regredire: hook `plymouth` dopo `udev` in
  `iso/airootfs/etc/mkinitcpio.conf.d/tushios.conf`, `Theme=tushios`,
  `cups.socket` presente in `sockets.target.wants/` (live; il fix
  "cups socket nell'installato" di PERF-AUDIT è gated, NON in ISO5).

## Procedura rebuild ISO5 (in ordine)

```sh
cd ~/workspace/tushios
git status --short            # deve essere pulito (o solo roba nota)
git log --oneline b4c8491..HEAD   # delta post-inventario: integrare sopra

# 1. Preservare ISO4 come .bak con hash nel nome (come ISO3 9e205338)
sha256sum out/tushios-2026.12.19-x86_64.iso   # atteso 9dcc5f7f…3e19
mv out/tushios-2026.12.19-x86_64.iso \
   out/tushios-2026.12.19-x86_64.iso.9dcc5f7f.bak
#    (se il nome ISO5 differisce per data, adattare; SHA256SUMS verrà
#     rigenerato dalla build: non lasciare quello di ISO4 a far fede)

# 2. Prefetch: nessuno nuovo (vedi sopra). Solo se cache potata:
# .build-env/prefetch-packages.sh -f iso/packages.x86_64

# 3. Rebuild dei 3 pacchetti locali (repo.sh rimuove le versioni vecchie
#    da repo/ e rigenera il DB con repo-add; calamares e
#    calamares-config restano quelli di ISO4)
./scripts/repo.sh --only tushios-branding,tushios-welcome,tushios-updater
ls repo/   # attesi ESATTAMENTE 5 pacchetti:
#   calamares-3.4.3-1, tushios-branding-0.1.0-6,
#   tushios-calamares-config-0.1.0-9, tushios-updater-0.1.2-1,
#   tushios-welcome-0.2.0-4 (+ tushios.db/.files)

# 4. ISO pulita (CLEAN_WORK obbligatorio: i marker _run_once di
#    mkarchiso salterebbero passi con profilo cambiato)
FORCE=1 CLEAN_WORK=1 .build-env/build-iso.sh
```

Log da salvare in questa directory: `repo-build.log`, `mkarchiso.log`
(come `../rebuild-4/`), più `pkglist.x86_64.txt` e `summary.md` finale.

## Verifica contenuto ISO5 (workdir mkarchiso, prima del boot test)

Target: `.build-env/archroot/root/work/x86_64/airootfs` (+ `arch/pkglist.x86_64.txt`
nell'ISO/workdir). Tutti devono passare:

- [ ] pkglist: 1059 pacchetti (chiusura invariata; se cambia, capire
      perché prima di procedere); versioni locali come tabella sopra,
      in particolare **tushios-updater 0.1.2-1**, branding 0.1.0-6,
      welcome 0.2.0-4.
- [ ] `usr/bin/tushios-update`: `VERSION="0.1.2"` e `--rollback`
      presente (`grep -c -- --rollback` > 0, logica sostituzione `@`).
- [ ] initramfs: `lsinitcpio` contiene `hooks/plymouth`,
      `etc/plymouth/plymouthd.conf` (`Theme=tushios`), tema
      `usr/share/plymouth/themes/tushios/` completo.
- [ ] HOOKS live con `plymouth` dopo `udev`
      (`etc/mkinitcpio.conf.d/tushios.conf`).
- [ ] Accento: `etc/skel/.config/kdeglobals` contiene
      `AccentColor=37,99,235` (`#2563EB`), nessun `0,103,192` residuo.
- [ ] Avatar: `etc/skel/.face.icon` presente (PNG 256×256).
- [ ] Pannello: nessun `showdesktop` in
      `etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc`.
- [ ] Niente symlink `flatpak-system-helper.service` in
      `etc/systemd/system/multi-user.target.wants/`.
- [ ] `cups.socket` presente in `etc/systemd/system/sockets.target.wants/`
      (comportamento live invariato da ISO4).
- [ ] GRUB: background tema 1920×1080, colori bloom in `theme.txt`;
      syslinux `archiso_head.cfg` senza slate `#e2e8f0/#cbd5e1/#94a3b8`.
- [ ] `sha256sum -c out/SHA256SUMS` OK; `airootfs.sha512` OK;
      dimensione ~2,6 GiB; ISO4 `.9dcc5f7f.bak` ancora presente.
- [ ] Nessun errore in `mkarchiso.log` (warning `.pacnew` attesi ok).

## Criteri "ISO5 pronta al test installazione + update/rollback"

1. Tutte le verifiche contenuto sopra PASS e `summary.md` scritto in
   questa directory (commit di build, versioni, dimensione, SHA256).
2. Boot test live (UEFI + BIOS) con checklist `docs/VISUAL-QA.md`:
   GRUB/syslinux/Plymouth/SDDM/desktop/Start/welcome — in particolare
   accento bloom, avatar, niente blocco showdesktop, SDDM `Main.qml`
   renderizza (non validato staticamente).
3. Installazione completa (incluso percorso LUKS se in scope) e primo
   login con skel nuovo (accento/avatar/pannello ereditati).
4. Update+rollback sull'installato con
   `scripts/autotest/update-rollback/update-rollback-test.sh`
   (fasi preflight→verify; gate `subvol=@`): dummy 1.0→1.1 offline,
   snapshot pre/post, voci GRUB, `--rollback` vero e verify
   post-reboot. `tushios-update --version` deve dire **0.1.2**.
5. Solo dopo 1–4: allineare docs di stato (vedi incoerenze sotto) e
   dichiarare ISO5 la build corrente.

## Incoerenze docs-vs-codice note (da allineare DOPO il test, non ora)

Riferimenti a updater **0.1.1** / branding **0.1.0-5** / welcome
**0.2.0-3** corretti per ISO4 ma stantii per ISO5:
`docs/STATUS.md:46` (tabella componenti), `README.md:14,283`,
`docs/RELEASE-NOTES-v0.1.md:95,113-115,141`,
`docs/ROADMAP-CHECKLIST.md:47`, `docs/STATUS.md:17,29,92,107`.
Storici e da NON toccare: `docs/UPDATE-ROLLBACK.md:182,212` (audit
0.1.0→0.1.1), `../rebuild-4/summary.md`.
`docs/UPDATE-ROLLBACK.md:292` registra già il FAIL atteso sulla
stringa `--version` 0.1.1→0.1.2.

## Rischi per il rebuild

- **HEAD mobile**: fix di altri agenti possono atterrare tra inventario
  e build (audit Calamares/welcome, esiti installazione ISO4). Il
  controllo `git log b4c8491..HEAD` al passo 0 è obbligatorio; un fix
  a calamares-config/welcome/branding/updater cambia la lista `--only`.
- **Sync DB**: ri-sincronizzare core/extra sposterebbe versioni
  upstream e richiederebbe prefetch nuovo (rete solo host-side);
  riusare i DB ISO4 finché non si decide un refresh esplicito.
- **repo/ con versioni miste**: se `repo.sh --only` fallisce a metà,
  verificare `ls repo/` prima di buildare: una vecchia versione
  residua (es. updater 0.1.1-1 accanto a 0.1.2-1) renderebbe il DB
  ambiguo. repo.sh rimuove le precedenti dello stesso pacchetto, ma
  il controllo visivo al passo 3 resta obbligatorio.
- **Nome ISO per data**: ISO4 e ISO5 possono condividere il nome
  `tushios-2026.12.19-x86_64.iso` (data UTC nel chroot): il `.bak` al
  passo 1 va fatto PRIMA della build, mai dopo.
- **QML SDDM** modificato senza validazione sintattica: se SDDM non
  renderizza, il sospetto n.1 è `packages/tushios-branding/sddm/Main.qml`.

## Esito rebuild ISO5 (2026-12-20, agente REBUILD ISO5)

Build da HEAD `336bcba` (delta post-inventario integrato: i18n `f49909b`,
Calamares pkgrel10 `4388686`, default-apps `5063525` con 4 pacchetti
nuovi, welcome pkgrel5 `4606908`, sicurezza rete `336bcba`).
ISO5 `out/tushios-2026.12.19-x86_64.iso`, 2 784 280 576 byte, SHA256
`c97b456a20e6429810bac104821f95eb5aceb8a668b642bad57034341c105613`,
pkglist 1069. Dettaglio completo in `summary.md` (stessa directory);
tutte le verifiche contenuto della sezione sopra PASS (con pkglist
1069 invece di 1059 per i 4 pacchetti nuovi + dipendenze, welcome
0.2.0-5 e calamares-config 0.1.0-10 invece delle versioni inventariate).
Resta da fare: boot test + installazione (agente VM).
