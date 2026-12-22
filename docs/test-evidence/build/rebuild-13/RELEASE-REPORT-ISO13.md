# TushiOS v0.1-alpha — Report di release

> Generato da `scripts/release-report.py` il 2026-12-20 dai dati dell'artefatto. Esiti: PASS/FAIL/WARN/SKIP/NOT TESTED/BLOCCATO (vocabolario unico, `docs/TEST-PLAN.md`). Un PASS di una ISO precedente non viene mai ereditato.

**Versione:** v0.1-alpha
**Build-id:** `2026.12.20-230205-0679632`
**Commit git:** `0679632`
**ISO:** `tushios-2026.12.20-230205-0679632-x86_64.iso`
**Dimensione:** 3246342144 byte (3.02 GiB)
**SHA256:** `3661f9b276ac4e86854a522cb95787b9039519c2756aae3ed57da994e33de644`
**Pacchetti:** 1188 (pkglist dentro la ISO (arch/pkglist.x86_64.txt))

## Pacchetti TushiOS e chiave

| Pacchetto | Versione |
|---|---|
| calamares | 3.4.3-1 |
| kwin | 6.8.4-3 |
| linux-lts | 6.18.68-2 |
| plasma-desktop | 6.8.4-1 |
| sddm | 0.21.0-7 |
| tushios-branding | 0.1.0-8 |
| tushios-calamares-config | 0.1.0-17 |
| tushios-emergency | 0.1.0-3 |
| tushios-gaming | 0.2.0-2 |
| tushios-hardware | 0.1.0-1 |
| tushios-recovery | 0.2.0-2 |
| tushios-updater | 0.3.0-2 |
| tushios-welcome | 0.4.0-2 |
| tushios-windows-apps | 0.3.0-2 |

## Test

Riepilogo: PASS: 3, WARN: 2, FAIL: 2, NOT TESTED: 36 (totale 43 casi). Aggiornato 2026-12-21 dopo run Calamares install-13-20/21/22.

| ID | Esito | Evidenza/note |
|---|---|---|
| T-BACKUP-01 | NOT TESTED | Backup kup mai eseguito |
| T-BUILD-01 | PASS | ISO13 contenuto 59 PASS/0 FAIL (greeter Wayland, voci boot, ICD lib32, temi, versioni tushios-*); pkglist 1188 pkg; check-pkglist ok, nvidia-utils assente |
| T-EMERG-01 | NOT TESTED | Emergency da live mai provata su target vero |
| T-GAME-01 | NOT TESTED | Gaming GUI e2e mai provata in VM/hardware |
| T-GREET-01 | NOT TESTED | Fix greeter Wayland in ISO12/13 (statico PASS), riprova X541U in attesa (ISO10: FAIL core dump Xorg) |
| T-GREET-02 | NOT TESTED | Fallback `tushios.greeter=x11`/nomodeset solo test host-side |
| T-INS-01 | FAIL | Run22 2026-12-21: exec finale postinstall mkinitcpio "/proc must be mounted" (mount.conf senza extraMounts), bootloader saltato, disco non avviabile; evidenze test-evidence/install-13-22/ |
| T-INS-02 | NOT TESTED | Installazione ext4 mai eseguita |
| T-INS-03 | NOT TESTED | Installazione BIOS mai completata |
| T-INS-04 | FAIL | Installazione fallita in postinstall: ESP vuota, niente initramfs/GRUB/snapper, account live e launcher residui nel target parziale |
| T-INS-05 | NOT TESTED | Dual-boot Windows (anche simulato) mai eseguito |
| T-INS-06 | NOT TESTED | Partizionamento manuale mai eseguito |
| T-INS-07 | WARN | Posizione Europe/Rome + Tastiera Italian PASS, target locale it_IT.UTF-8 KEYMAP=it, ma installazione fallita dopo (postinstall) |
| T-INS-08 | NOT TESTED | Installazione offline mai eseguita |
| T-INS-09 | NOT TESTED | Errori utente Calamares mai provati |
| T-LIVE-01 | WARN | ISO13 QEMU UEFI TCG: Plymouth a schermo ~45 s, poi nero (limite llvmpipe noto ISO9-11); desktop non raggiunto in TCG |
| T-LIVE-02 | NOT TESTED | Desktop ISO13 mai raggiunto (TCG); serve KVM/hardware |
| T-LIVE-03 | NOT TESTED | Audio mai udibile in VM (nessun device) |
| T-LIVE-04 | NOT TESTED | Rete/Wi-Fi ISO12 mai provati |
| T-LIVE-05 | NOT TESTED | Discover/Flathub: installazione app reale mai registrata |
| T-LIVE-06 | NOT TESTED | ufw ISO12 non verificato a runtime |
| T-LIVE-07 | NOT TESTED | zram ISO12 non verificato a runtime |
| T-LIVE-08 | NOT TESTED | App principali mai aperte su ISO12 |
| T-LIVE-09 | NOT TESTED | Logout/greeter ISO12 mai provati (vedi T-GREET-01) |
| T-LIVE-10 | NOT TESTED | Utente live ISO12 non verificato a runtime |
| T-LIVE-11 | NOT TESTED | Spegnimento/riavvio live ISO12 mai provati |
| T-PERF-01 | NOT TESTED | Tempo boot ISO12 mai misurato in condizioni valide |
| T-PERF-02 | NOT TESTED | RAM a riposo ISO12 mai misurata |
| T-PERF-03 | NOT TESTED | Carico tipico 4 GB mai provato su ISO12 |
| T-PERF-04 | NOT TESTED | Effetti KDE sotto carico mai provati |
| T-PERF-05 | NOT TESTED | Baloo su 4 GB mai verificato |
| T-PERF-06 | PASS | ISO13 3.246.342.144 byte = 3,02 GiB, dentro target 2,5–3,5 GB (zstd squashfs + niente nvidia-utils) |
| T-REC-01 | NOT TESTED | Recovery GUI e2e mai provata (unit verdi) |
| T-UNIT-01 | PASS | Sorgenti 2026-12-20: `scripts/run-unit-tests.sh` 271 test, 20 skipped (GUI, PyQt6 assente sull'host), 0 FAIL. Non è runtime ISO |
| T-UPD-01 | NOT TESTED | Update su installato da Calamares mai eseguito (host-side ISO5/6 non conta) |
| T-UPD-02 | NOT TESTED | Snapshot pre/post su installato vero mai verificati |
| T-UPD-03 | NOT TESTED | Rollback da GRUB su installato vero mai completato |
| T-UPD-04 | NOT TESTED | Aggiornamento interrotto mai provato |
| T-UPD-05 | NOT TESTED | Notifica aggiornamenti mai registrata |
| T-UPD-06 | NOT TESTED | Kernel post-installazione ISO12 non verificato (pkglist: linux-lts 6.18.68-2) |
| T-WIN-01 | NOT TESTED | Installer .exe veri mai provati (solo `wine cmd` in chroot ISO10) |
| T-WIN-02 | NOT TESTED | umu/GE-Proton mai provati a runtime |
| T-XXX-00 | NOT TESTED | (esempio: mai lasciare vuoto) |

## Hardware provato

| Ambiente | GPU/firmware | Esito | Note |
|---|---|---|---|
| ASUS X541U | Intel+NVIDIA 920MX | NOT TESTED | greeter Wayland statico PASS in ISO13, riprova hardware gate Tushi |
| QEMU UEFI TCG | vga std llvmpipe | FAIL | Desktop live nero/instabile; Calamares via rescue+Xorg fino a postinstall FAIL /proc (run22); boot da disco NOT TESTED |

## Problemi noti

- Calamares E2E FAIL ISO13: postinstall mkinitcpio senza /proc nel chroot (mount.conf senza extraMounts), fix + riverifica richiesti
- Desktop live in VM TCG non raggiunto (llvmpipe), serve KVM/hardware

Verifica: `sha256sum -c SHA256SUMS` sugli artefatti di `scripts/release.sh`; criteri di uscita in `docs/TEST-PLAN.md` §8, gate in `docs/RELEASE-GATES.md`.
