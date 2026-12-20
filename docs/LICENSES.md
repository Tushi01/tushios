# Licenze di TushiOS e dei componenti inclusi

Ultima verifica sul repository: 2026-12-20. Da ri-verificare a ogni
release (gate G1.8 in [`RELEASE-GATES.md`](RELEASE-GATES.md); inventario
automatizzato previsto in beta, gate G2.6).

> Questo documento è un inventario tecnico, non una consulenza legale.
> In caso di dubbio fa fede il testo di licenza di ciascun pacchetto,
> installato sul sistema in `/usr/share/licenses/<pacchetto>/`.

## Licenza del progetto TushiOS

La licenza del progetto **è già dichiarata nel repository**: codice e
asset TushiOS sono **GPL-3.0-or-later** (GNU General Public License,
versione 3 o successiva).

- Dichiarazione: file [`../LICENSE`](../LICENSE) alla radice del repo
  (avviso breve + **testo completo GPL-3.0**, integrato il 2026-12-20;
  prima conteneva solo la forma breve con rinvio a gnu.org).
- Coerenza nei pacchetti: tutti i PKGBUILD locali dichiarano
  `license=('GPL-3.0-or-later')` — `tushios-branding`,
  `tushios-welcome`, `tushios-updater`, `tushios-calamares-config`,
  `tushios-keyring` e il pacchetto locale `calamares` (che impacchetta
  il progetto upstream Calamares, a sua volta GPL-3.0-or-later).
- La specifica di progetto (`NOTION-SPEC.md`) non dichiara una licenza
  diversa: la scelta GPL-3.0-or-later presente nel repo è quindi quella
  applicata. Cambiarla in futuro è una decisione del titolare del
  progetto (Mannadi) e richiederebbe il consenso dei contributori per il
  codice già pubblicato sotto GPL.

## Componenti principali inclusi nella ISO

TushiOS ridistribuisce pacchetti di terzi, ciascuno sotto la propria
licenza upstream. La tabella elenca i componenti principali (presenza
verificata in `iso/packages.x86_64`); le versioni tra parentesi sono
quelle presenti nella cache di build il 2026-12-20 e **non** sono una
garanzia sulla ISO candidata: la versione esatta installata si legge con
`pacman -Qi <pacchetto>` e la licenza esatta in
`/usr/share/licenses/<pacchetto>/`.

| Componente | Licenza (famiglia upstream) | Note |
|---|---|---|
| Kernel Linux (`linux-lts`, in cache 6.18.68-2) | GPL-2.0-only, con eccezioni (es. syscall) e file con licenze compatibili | Sorgenti: kernel.org / pacchetti Arch |
| `linux-firmware`, microcode Intel/AMD | Licenze varie dei produttori (ridistribuibili, non libere in senso stretto) | Necessari per l'hardware; testi in `/usr/share/licenses/linux-firmware/` |
| KDE Plasma / Frameworks (`plasma-desktop`, `kwin`, `discover`, `drkonqi`, `kdeconnect`…; Plasma 6.8.4 in cache) | Prevalentemente LGPL-2.0-or-later / LGPL-2.1-or-later, parti GPL e licenze permissive | Il singolo pacchetto può combinare più licenze: fa fede `/usr/share/licenses/` |
| Qt 6 | LGPL-3.0 / GPL-3.0 (doppia licenza upstream) | Via pacchetti Arch |
| Firefox (in cache 162.0.1-2) | MPL-2.0 (con parti sotto altre licenze libere) | Nome e logo sono marchi Mozilla: vedi [`TRADEMARKS.md`](TRADEMARKS.md) |
| LibreOffice (`libreoffice-fresh`, in cache 26.8.3-2) | MPL-2.0 (con componenti di terzi) | |
| Calamares (installer, 3.4.3) | GPL-3.0-or-later | Impacchettato localmente; rimosso dal sistema installato a fine installazione |
| Componenti TushiOS (`tushios-branding`, `tushios-welcome`, `tushios-updater`, `tushios-calamares-config`) | GPL-3.0-or-later | Sorgenti in `packages/` nel repo |
| systemd, NetworkManager, PipeWire, Mesa, GRUB, SDDM, fwupd, Flatpak | Rispettivamente LGPL-2.1-or-later, GPL-2.0-or-later/LGPL, MIT/LGPL, MIT e simili, GPL-3.0-or-later, GPL-2.0-or-later, LGPL-2.1-or-later, LGPL-2.1-or-later | Famiglie indicative: per il dettaglio vale il pacchetto installato |
| VLC, GIMP | GPL-2.0-or-later (VLC, con librerie LGPL); GPL-3.0-or-later (GIMP) | Codec e plugin possono avere licenze proprie |
| Tema e icone (Breeze, Papirus, Kvantum) | GPL/LGPL (Breeze), GPL-3.0 (Papirus), GPL-3.0-or-later (Kvantum) | Nessun asset Microsoft: vedi [`TRADEMARKS.md`](TRADEMARKS.md) |
| Font (Inter, Noto, Liberation, Carlito, Caladea, DejaVu, JetBrains Mono) | SIL Open Font License 1.1 (prevalente), DejaVu permissiva | Niente Segoe UI/Calibri/Cambria: Carlito/Caladea sono sostituti liberi metrico-compatibili |

## Sorgenti corrispondenti

Per i componenti sotto copyleft (GPL/LGPL/MPL) ridistribuiti in forma
binaria nella ISO, le sorgenti corrispondenti sono:

- **Componenti TushiOS e Calamares locale**: i PKGBUILD e i sorgenti in
  `packages/` in questo repository.
- **Tutto il resto**: i pacchetti ufficiali Arch Linux; sorgenti e
  PKGBUILD sono pubblici sui canali Arch (gitlab.archlinux.org) e i
  sorgenti upstream dei rispettivi progetti.

Quando la ISO verrà pubblicata, la pagina di download dovrà linkare
repository e sorgenti in modo esplicito, così che l'offerta di sorgente
richiesta dalle licenze copyleft sia evidente e non solo implicita.

## Cosa manca ancora (dichiarato)

- **Inventario completo per-pacchetto** generato automaticamente dalla
  lista pacchetti della ISO (nome, versione, licenza SPDX): previsto in
  beta (gate G2.6). Fino ad allora questo documento copre i componenti
  principali e rimanda a `/usr/share/licenses/` sul sistema installato.
- Verifica in VM che il testo completo GPL-3.0 e i testi di licenza dei
  pacchetti siano presenti nella ISO candidata (da registrare nel
  report di test della release).
- Eventuali componenti con licenze restrittive da ricontrollare prima
  della pubblicazione: firmware/microcode (ridistribuzione consentita
  dai produttori, ma da dichiarare), codec multimediali, `unrar`
  (licenza non libera, ridistribuibile) — da confermare pacchetto per
  pacchetto nell'inventario automatizzato.
