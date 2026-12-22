# TushiOS — Indice della documentazione

> **Stato: vivo · Aggiornato: 2026-12-20 (ISO12)**
> 57 file in `docs/` senza indice = nessuno li legge tutti e tutti ne
> citano uno vecchio (audit ISO13 area F). Qui ogni documento ha una
> classe: **vivo** (da tenere allineato a ogni ISO), **storico**
> (fotografia corretta alla sua data: non cancellare, è l'evidenza
> delle decisioni; non citarlo come stato corrente), **evidenza**
> (output di run). Se due documenti si contraddicono, vince il vivo
> più recente; lo stato corrente sta in `STATUS.md`, gli esiti in
> `TEST-REPORT.md` + matrice `TEST-PLAN.md` §8.1.
>
> ⚠️ Sintesi note disallineate al 2026-12-20 (da riallineare, non
> fidarsi dei numeri): `PACKAGES.md` (stima peso pre-Wine/umu),
> `ROADMAP-CHECKLIST.md` (ferma a ISO4), `RELEASE-NOTES-v0.1.md`
> (due «ultime ISO»), coda di `STATUS.md`/`TEST-REPORT.md` (sezioni
> vecchie sotto intestazioni nuove).

## Vivi — stato, test, release

| Documento | A chi serve |
|---|---|
| [STATUS.md](STATUS.md) | Punto unico di verità sullo stato corrente |
| [TEST-PLAN.md](TEST-PLAN.md) | Piano, livelli, matrice di validazione ISO corrente (§8.1), criteri di uscita |
| [TEST-REPORT.md](TEST-REPORT.md) | Diario delle run ed evidenze per ISO |
| [RELEASE-GATES.md](RELEASE-GATES.md) | Gate alpha locale → pubblica → beta |
| [RELEASE-PROCESS.md](RELEASE-PROCESS.md) | Processo di rilascio, firma, hosting |
| [RELEASE-NOTES-v0.1.md](RELEASE-NOTES-v0.1.md) | Note v0.1-alpha (in preparazione, non pubblicata) |
| [PACKAGES.md](PACKAGES.md) | Pacchetti ISO (stime peso da rigenerare dai dati) |
| [AUDIT-ISO13.md](AUDIT-ISO13.md) + [audit-iso13-parts/](audit-iso13-parts/) | Audit pre-ISO13 in 6 aree (F = test/release/pacchetti) |
| [ROADMAP-ISO13.md](ROADMAP-ISO13.md) | Roadmap ISO13 prioritizzata |
| [INSTALL-TEST-PLAN.md](INSTALL-TEST-PLAN.md) | Piano eseguibile test installazione su questo host |
| [QEMU-HOST.md](QEMU-HOST.md) | QEMU sull'host: limiti TCG/KVM, comandi |
| [FAST-TEST-ISO.md](FAST-TEST-ISO.md) | ISO fast-test (evidenza non vale per la ISO release) |
| [BUILD-ENV.md](BUILD-ENV.md) | Chroot Arch di build su host non-Arch |
| [HARDWARE-ASUS-X541U.md](HARDWARE-ASUS-X541U.md) | Unico hardware reale provato: greeter Xorg core, fix Wayland |

## Vivi — prodotto e utente

| Documento | A chi serve |
|---|---|
| [QUICKSTART.md](QUICKSTART.md) | Guida rapida per chi arriva da Windows |
| [FAQ.md](FAQ.md) | Domande frequenti |
| [PRIVACY.md](PRIVACY.md) | Dichiarazione privacy tecnica |
| [LICENSES.md](LICENSES.md) · [TRADEMARKS.md](TRADEMARKS.md) | Licenze e marchi |
| [WINDOWS-APPS.md](WINDOWS-APPS.md) | Programmi Windows via Wine (doppio clic .exe) |
| [GAMING.md](GAMING.md) | Gaming opt-in (Steam/Heroic/Lutris) |
| [EMERGENCY-MODE.md](EMERGENCY-MODE.md) | Riparazione da live USB |
| [KDE-RESET.md](KDE-RESET.md) | Reset configurazione KDE |
| [BACKUP.md](BACKUP.md) | Backup file utente (kup) |
| [DUAL-BOOT.md](DUAL-BOOT.md) | TushiOS e Windows sullo stesso PC |
| [LUKS.md](LUKS.md) | Cifratura disco |
| [SECURE-BOOT.md](SECURE-BOOT.md) | Secure Boot (documentazione sbctl) |
| [UPDATE-ROLLBACK.md](UPDATE-ROLLBACK.md) · [SMART-UPDATE.md](SMART-UPDATE.md) | Aggiornamenti, snapshot, rollback |
| [ASSISTANT.md](ASSISTANT.md) | Assistant «Configura il tuo PC» in welcome |

## Storici — fotografie datate (non stato corrente)

| Documento | Fotografia di |
|---|---|
| [NOTION-SPEC.md](NOTION-SPEC.md) | Spec originale di progetto |
| [ROADMAP-CHECKLIST.md](ROADMAP-CHECKLIST.md) | Fasi 0–5, ferma a ISO4 |
| [AUDIT-A1.md](AUDIT-A1.md) · [AUDIT-A2.md](AUDIT-A2.md) · [AUDIT-A3.md](AUDIT-A3.md) · [AUDIT-A4.md](AUDIT-A4.md) | Audit iniziali profilo/pacchetti/script/skel |
| [BOOT-CHAIN-AUDIT.md](BOOT-CHAIN-AUDIT.md) | Catena di boot, schermo nero |
| [CALAMARES-AUDIT.md](CALAMARES-AUDIT.md) · [CALAMARES-PACKAGE.md](CALAMARES-PACKAGE.md) | Config e pacchetto Calamares |
| [CRASH-CASCADE-AUDIT.md](CRASH-CASCADE-AUDIT.md) | Cascata crash kwin/drkonqi |
| [FIRSTBOOT-AUDIT.md](FIRSTBOOT-AUDIT.md) | Primo avvio |
| [SECURITY-AUDIT.md](SECURITY-AUDIT.md) | Sicurezza |
| [PERF-AUDIT.md](PERF-AUDIT.md) · [PERF-4GB.md](PERF-4GB.md) | Peso/prestazioni ISO4 e target 4 GB |
| [VULKAN-ICD-AUDIT.md](VULKAN-ICD-AUDIT.md) | Vulkan ICD per ISO8 |
| [KWIN-SOFTWARE-RENDERER.md](KWIN-SOFTWARE-RENDERER.md) | Leva renderer software llvmpipe |
| [INITRAMFS.md](INITRAMFS.md) | Analisi initramfs 222 MB |
| [I18N-A11Y.md](I18N-A11Y.md) | Italiano e accessibilità |
| [APP-DEFAULTS.md](APP-DEFAULTS.md) · [DEFAULT-APPS.md](DEFAULT-APPS.md) | App predefinite (doppione noto: due audit stesso tema) |
| [POLISH-BRANDING.md](POLISH-BRANDING.md) · [POLISH-WELCOME.md](POLISH-WELCOME.md) · [POLISH-REVIEW.md](POLISH-REVIEW.md) | Polish visivo |
| [VISUAL-QA.md](VISUAL-QA.md) | Checklist verifica visiva ISO4+ |
| [GUI-REVAMP.md](GUI-REVAMP.md) | Proposta revamp GUI/DE post-ISO13: mockup prima/dopo in screenshots/revamp/, design system, piano implementazione |
| [QA-NOTES.md](QA-NOTES.md) | Rischi residui e domande aperte iniziali |
| [ISO5-VM-CHECKLIST.md](ISO5-VM-CHECKLIST.md) | Checklist VM ISO5 |
| [GITHUB-PUBLISH-PLAN.md](GITHUB-PUBLISH-PLAN.md) | Piano pubblicazione sorgenti (eseguito) |

## Evidenze

| Percorso | Contenuto |
|---|---|
| [test-evidence/](test-evidence/) | Output per run (boot/install/build): una cartella senza riga in TEST-REPORT è lavoro perso |
| [screenshots/](screenshots/) | Screenshot vetrina (verificare ISO di provenienza prima di citarli) |

## Regole

- Nuovo documento vivo: intestazione `Stato: vivo · Aggiornato: <data>
  · Vale per: ISO<n>/vX` e riga in questo indice.
- Documento superato: non cancellarlo; spostarlo tra gli storici qui
  e scrivere in testa `Superato da: <link>`.
- A ogni ISO: aggiornare matrice TEST-PLAN §8.1 e intestazione
  STATUS; le sintesi non devono accumulare sezioni nuove sopra code
  vecchie senza riscriverle.
