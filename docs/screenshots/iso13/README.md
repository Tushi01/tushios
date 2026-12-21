# Screenshot identità visiva ISO13 (punto 13, I9)

Generati su host con `packages/tushios-branding/tools/screenshot-iso13.py`
(Qt offscreen per le app, composizioni PIL dagli asset veri per
boot/lock/desktop). **Non sono screenshot VM**: provano layout, palette,
icone e coerenza chiaro/scuro, non il boot reale. Il gate visivo
completo (audit E §2.5) resta da chiudere in VM sulla ISO13 buildata:
sequenza GRUB installato → Plymouth → SDDM → ksplash → desktop →
lockscreen, pagine Calamares, Start/tray, 1366×768 e 1920×1080.

## Checklist per superficie

| Superficie | File | Stato host | Da verificare in VM |
|---|---|---|---|
| Icone famiglia (128/32px) | `iso13-icone-famiglia-1280x360.png` | PASS: squircle+glifo leggibili a 32px | Start con Preferiti, ricerca "TushiOS" |
| GRUB installato | `iso13-grub-installato-host-1280x720.png` | PASS rendering: tema/sottotitolo/scrollbar | Menu reale dual-boot, voci snapshot/soccorso, countdown |
| Ksplash | `iso13-ksplash-host-1280x720.png` | PASS rendering: logo/barra gradiente | Transizione SDDM→desktop senza lampo, stage reali |
| Lockscreen | `iso13-lockscreen-host-1280x720.png` | PASS rendering: wallpaper lock scurito | Greeter Plasma reale, avatar, password errata, rientro |
| Desktop chiaro | `iso13-desktop-light-host-1280x720.png` | PASS rendering wallpaper chiaro+pannello | Pannello/Start/tray reali, schema TushiOSLight |
| Desktop scuro | `iso13-desktop-dark-host-1280x720.png` | PASS rendering wallpaper bloom+pannello | Commutazione automatica sera, Papirus-Dark |
| Gaming chiaro/scuro | `iso13-gaming-{light,dark}-1280x800.png` | PASS Qt reale: header/card/chip/log in Dettagli | Dati GPU reali, conferma installazione |
| Welcome chiaro/scuro | `iso13-welcome-{light,dark}-1280x800.png` | PASS Qt reale: niente isola chiara in scuro | Live vs installato, schede azioni |
| Calamares | — | Solo config: via `example.invalid`, logo=branding (test) | Ogni pagina + slideshow in installazione vera |
| SDDM/Plymouth | — | Invariati, già brandizzati | Greeter installato reale, prompt LUKS |

Criteri (audit E §2.5): logo corrente non deformato; palette
navy/light/blu `#2563EB`/gradiente, niente grigio stock o `#0067C0`;
Inter ovunque tranne bootloader (limite dichiarato); italiano senza
gergo né placeholder; raggi card 24/controlli 12, primario gradiente,
focus visibile; nessun elemento stock riconoscibile; live e installato
sembrano lo stesso prodotto.

Contact sheet: `iso13-contact-sheet.png`.
