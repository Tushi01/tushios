# Leva KWin condizionale al renderer software

Stato 2026-12-20: **meccanismo implementato e attivo, leva non
ancora scelta (gate A/B chiuso)**. Pronto da attivare con una riga
appena l'A/B VM dichiara la leva vincente
(`docs/test-evidence/boot-uefi-08/HYPOTHESIS-MESA-KWIN-ENV.md`:
PASS = >=3 login consecutivi >=10 min, stesso pid kwin, zero
coredump; baseline crash intermittente kwin/llvmpipe in VM senza
GPU, live e installato, con `LP_NUM_THREADS=1` gia' attivo).

## Perche' condizionale

Le leve candidate non possono stare in `environment.d` o in un
drop-in incondizionato: su GPU vera `GALLIUM_DRIVER=softpipe`
forzerebbe il rasterizzatore software (catastrofico),
`KWIN_DRM_FORCE_GL_FINISH_PRESENT=1` stallerebbe ogni frame,
`KWIN_DRM_DISABLE_TRIPLE_BUFFERING=1` costerebbe latenza/fps.
Solo `LP_*` e' incondizionato sicuro (letto unicamente da
llvmpipe) ed e' gia' applicato. Tutto il resto va applicato solo
quando il renderer e' davvero software, e rimosso se l'hardware
cambia (driver installato dopo, GPU aggiunta, VM con virgl).

## Meccanismo

A ogni login (live e installato, l'airootfs viene copiato nel
sistema installato) l'oneshot utente
`tushios-kwin-renderer.service` gira `Before=plasma-kwin_wayland.service`
(tirato da `plasma-workspace.target.wants/`, timeout 15 s, exit
sempre 0, log nel journal, nessuna domanda all'utente):

1. **Classifica** le schede `/sys/class/drm/card*` da sysfs
   (`device/driver`, `device/vendor`), senza avviare GL.
2. Se **software** e una leva e' configurata, scrive:
   - `%t/tushios/kwin-software-renderer.env` (runtime), referenziato
     dal drop-in statico
     `etc/systemd/user/plasma-kwin_wayland.service.d/15-tushios-kwin-envfile.conf`
     (`EnvironmentFile=-%t/...`): vale gia' per il kwin di **questo**
     login, senza `daemon-reload` in mezzo alla transazione di
     avvio sessione (il punto fragile del disegno originale);
   - drop-in utente persistente
     `~/.config/systemd/user/plasma-kwin_wayland.service.d/20-tushios-software-renderer.conf`
     con le stesse `Environment=`: ispezionabile con
     `systemctl --user cat plasma-kwin_wayland.service`, vale dai
     login successivi anche se l'oneshot un giorno non girasse.
3. Se **hardware** (o leva `none`), rimuove entrambi i file.
   Idempotente: scrive solo se il contenuto cambia;
   `daemon-reload` solo se `TUSHIOs_KWIN_DAEMON_RELOAD=1` in
   configurazione (default 0: non serve, vedi sopra).

Con gate chiuso (`TUSHIOs_KWIN_LEVER=none`, default) il
meccanismo gira ma non imposta nessuna variabile e pulisce
eventuali residui: ininfluente su qualunque hardware, per questo
puo' stare attivo prima dell'esito A/B.

## Rilevamento (sysfs, niente probe GL)

| Classe | Rilevamento |
|---|---|
| hardware | driver `amdgpu radeon i915 xe nouveau nvidia nvidia-drm msm panfrost lima etnaviv tegra vc4 v3d ...`, oppure `virtio-pci` **con virgl** (bit 0 `VIRTIO_GPU_F_VIRGL` in `device/virtio*/features`: accelerazione vera, renderer virgl) |
| software | `virtio-pci` senza virgl, `bochs-drm simpledrm vkms qxl vmwgfx ast cirrus mgag200 hibmc-drm gma500 udl evdi`; vendor VM noti (`0x1234 0x15ad 0x1b36 0x1af4`) anche senza driver bound |
| unknown / none | driver sconosciuto, GPU vera senza driver (nomodeset), nessuna scheda DRM: **nessuna leva** (mai degradare hardware non riconosciuto) |

Precedenza: una scheda hardware vince su tutto (ibrido
virtio + GPU passthrough incluso), poi software, poi ignoto.

Limiti noti, accettati: `vmwgfx` con 3D VMware attivo verrebbe
trattato da software (con leva softpipe perderebbe accelerazione;
con glfinish/triple il costo e' minimo); il parsing delle feature
virgl e' best-effort (bitmap hex sysfs); una GPU vera senza driver
(nomodeset) non riceve la leva, ma in quel caso di solito c'e'
`simpledrm` a fare da scheda software. Il probe EGL
(`GL_RENDERER` prima di kwin) e' stato scartato: avvia lo stesso
percorso Mesa/llvmpipe sospetto del crash, costa tempo a ogni
login su CPU lenta/TCG e un suo crash/hang andrebbe isolato con
timeout; sysfs risponde in millisecondi senza rischi. Se un
giorno servisse distinguere casi che sysfs non distingue
(es. vmwgfx 3D on/off), il probe va aggiunto come raffinamento
solo per quei driver, in processo separato con timeout.

## Leve applicabili

Configurazione in `/etc/tushios/kwin-software-renderer.conf`
(override per utente in
`~/.config/tushios/kwin-software-renderer.conf`, stessa chiave):

```ini
TUSHIOs_KWIN_LEVER=none            # default: gate A/B chiuso
# softpipe      -> GALLIUM_DRIVER=softpipe
# draw-no-llvm  -> DRAW_USE_LLVM=0 (con softpipe: zero JIT LLVM)
# glfinish      -> KWIN_DRM_FORCE_GL_FINISH_PRESENT=1
# triple        -> KWIN_DRM_DISABLE_TRIPLE_BUFFERING=1
# combinabili:  TUSHIOs_KWIN_LEVER=glfinish,triple
```

Attivazione post-A/B: cambiare quella riga nella leva vincente
(nel repo + rebuild ISO; in guest per la verifica immediata basta
editarla e rifare login). Nessun altro file da toccare.

## Disattivare

- Per utente: `TUSHIOs_KWIN_LEVER=none` in
  `~/.config/tushios/kwin-software-renderer.conf`, nuovo login
  (l'oneshot rimuove drop-in ed envfile).
- Per sistema: stessa riga in `/etc/tushios/...`, oppure
  `systemctl --user mask tushios-kwin-renderer.service` +
  rimozione manuale di drop-in utente ed envfile runtime
  (con l'oneshot mascherato nessuno li pulisce; l'envfile sparisce
  comunque a fine sessione/manager).

## Verifica VM attesa (agente VM, dopo attivazione leva)

1. Login freddo live e installato: desktop raggiunge, kwin stesso
   pid >=10 min x3 login, zero coredump kwin (criterio A/B).
2. `journalctl --user -u tushios-kwin-renderer.service`:
   `renderer software (card0 virtio-pci senza virgl...): leva '...'
   applicata a kwin: ...`.
3. `tr '\0' '\n' < /proc/$(pgrep -x kwin_wayland)/environ` contiene
   la variabile della leva; journal kwin "KWIN environment
   variables" la elenca (per le leve KWIN_*).
4. Con softpipe: nessun thread `llvmpipe-0` (`ps -T -p <pid kwin>`),
   desktop visibile anche se lento.
5. Controllo negativo: con leva attiva ma hardware/virgl (se
   disponibile una VM con virgl), nessuna variabile nell'environ
   kwin e log `nessuna leva kwin: class=hardware`.

## File

- `iso/airootfs/usr/local/bin/tushios-kwin-renderer` (script,
  `apply`/`detect`; permessi in `iso/profiledef.sh`)
- `iso/airootfs/etc/systemd/user/tushios-kwin-renderer.service`
  + symlink `plasma-workspace.target.wants/` + preset
  `etc/systemd/user-preset/10-tushios.preset`
- `iso/airootfs/etc/systemd/user/plasma-kwin_wayland.service.d/15-tushios-kwin-envfile.conf`
- `iso/airootfs/etc/tushios/kwin-software-renderer.conf` (gate)
- `scripts/tests/test-tushios-kwin-renderer.sh` — 44 test con
  sysfs finto (virtio/virgl, bochs, vmwgfx, simpledrm, qxl,
  amdgpu, i915, xe, nouveau, nvidia, ibrido, sconosciuto, nessun
  DRM, gate, combo, override utente, idempotenza, daemon-reload),
  tutti PASS 2026-12-20. `systemd-analyze verify` sull'unit:
  solo segnalazione attesa ExecStart assente sull'host (path
  airootfs). Verifica in VM vera: non ancora fatta (QEMU occupato
  dall'A/B), e' il passo 1-5 qui sopra.
