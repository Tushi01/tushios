#!/usr/bin/env python3
"""Misura l'initramfs dentro una ISO TushiOS (o un .img diretto).

Niente dipendenze: parser ISO9660+Rock Ridge e cpio "newc" in stdlib.
Il segmento principale compresso viene decompresso con lo strumento di
sistema se presente (zstd/gzip/xz); senza, viene riportato solo grezzo.

Uso:
  scripts/measure-initramfs.py [out/*.iso | initramfs.img] [--json]
  scripts/measure-initramfs.py --recompress-main      # zstd 1/3/9/19 sul segmento principale
  scripts/measure-initramfs.py --whatif-early         # upper bound MODULES_DECOMPRESS+compressione

I tempi USB sono aritmetica su throughput ipotetici dichiarati, non misure
su hardware: le misure vere sono byte, conteggi e composizioni.
Vedi docs/INITRAMFS.md.
"""
import argparse
import collections
import glob
import hashlib
import json
import os
import signal
import subprocess
import sys
import time

SECTOR = 2048
MIB = 1024 * 1024


def mib(n):
    return n / MIB


# ---------------------------------------------------------------- ISO9660
def _su_entries(rec):
    """System Use entries (Rock Ridge) di un directory record, con CE."""
    start = 33 + rec[32] + (0 if rec[32] % 2 else 1)
    return rec[start:]


def _nm_name(su, fh):
    name = b""
    j = 0
    while j + 4 <= len(su):
        sig, ln = su[j:j + 2], su[j + 2]
        if ln < 4:
            break
        if sig == b"NM" and ln >= 5:
            name += su[j + 5:j + ln]
        elif sig == b"CE" and ln >= 28:
            ext = int.from_bytes(su[j + 4:j + 8], "little")
            off = int.from_bytes(su[j + 12:j + 16], "little")
            clen = int.from_bytes(su[j + 20:j + 24], "little")
            fh.seek(ext * SECTOR + off)
            name += _nm_name(fh.read(clen), fh)
        j += ln
    return name


def iso_list(fh):
    """{path: (extent, size)} per tutti i file della ISO (PVD + Rock Ridge)."""
    fh.seek(16 * SECTOR)
    pvd = fh.read(SECTOR)
    if pvd[0] != 1 or pvd[1:6] != b"CD001":
        raise ValueError("nessun Primary Volume Descriptor a settore 16: non e' una ISO9660")
    files = {}

    def walk(ext, size, prefix):
        fh.seek(ext * SECTOR)
        data = fh.read(size)
        i = 0
        while i < size:
            ln = data[i]
            if ln == 0:  # padding fino al settore successivo
                i = (i // SECTOR + 1) * SECTOR
                continue
            rec = data[i:i + ln]
            e = int.from_bytes(rec[2:6], "little")
            s = int.from_bytes(rec[10:14], "little")
            flags, nlen = rec[25], rec[32]
            raw = rec[33:33 + nlen]
            if raw not in (b"\x00", b"\x01"):
                name = (_nm_name(_su_entries(rec), fh) or raw).decode(errors="replace")
                path = prefix + "/" + name
                if flags & 2:
                    walk(e, s, path)
                else:
                    files[path] = (e, s)
            i += ln

    root = pvd[156:190]
    walk(int.from_bytes(root[2:6], "little"), int.from_bytes(root[10:14], "little"), "")
    return files


def iso_read(fh, extent, size):
    fh.seek(extent * SECTOR)
    return fh.read(size)


# ---------------------------------------------------------------- cpio newc
def parse_cpio(data, offset=0):
    """Ritorna (entries, end_offset). entries: [(name, size, mode, data_offset)]."""
    entries = []
    i = offset
    while i + 110 <= len(data) and data[i:i + 6] in (b"070701", b"070702"):
        hdr = data[i:i + 110]
        fields = [int(hdr[6 + 8 * k:14 + 8 * k], 16) for k in range(13)]
        mode, fsize, namesize = fields[1], fields[6], fields[11]
        name = data[i + 110:i + 110 + namesize - 1].decode(errors="replace")
        data_off = i + 110 + namesize
        data_off += (-data_off) % 4
        if name == "TRAILER!!!":
            i = data_off
            break
        entries.append((name, fsize, mode, data_off))
        i = data_off + fsize
        i += (-i) % 4
    return entries, i


MAGICS = [(b"\x28\xb5\x2f\xfd", "zstd", ["zstd", "-dcq"]),
          (b"\x1f\x8b", "gzip", ["gzip", "-dc"]),
          (b"\xfd7zXZ\x00", "xz", ["xz", "-dcq"]),
          (b"\x04\x22\x4d\x18", "lz4", ["lz4", "-dcq"])]


def decompress(blob):
    for magic, name, cmd in MAGICS:
        if blob.startswith(magic):
            try:
                out = subprocess.run(cmd, input=blob, capture_output=True, check=True).stdout
                return name, out
            except (FileNotFoundError, subprocess.CalledProcessError):
                return name, None
    return None, None


def segments(img):
    """[(kind, comp_name, start, end, entries, raw_len)] early cpio + main."""
    segs = []
    off = 0
    while off < len(img):
        if img[off:off + 6] in (b"070701", b"070702"):
            entries, end = parse_cpio(img, off)
            # padding di zeri tra segmenti (early cpio: mkinitcpio allinea,
            # osservato a 4096 byte); il segmento successivo inizia al primo
            # byte non zero, se li' c'e' un magic noto o un altro cpio
            nxt = end
            while nxt < len(img) and img[nxt] == 0:
                nxt += 1
            if nxt < len(img) and (img[nxt:nxt + 6] in (b"070701", b"070702")
                                   or any(img.startswith(mg, nxt) for mg, _, _ in MAGICS)):
                end = nxt
            segs.append(("cpio-non-compresso", None, off, end, entries, end - off))
            off = end
        else:
            comp, raw = decompress(img[off:])
            if comp is None:
                segs.append(("sconosciuto", None, off, len(img), [], 0))
                break
            entries, _ = parse_cpio(raw) if raw else ([], 0)
            segs.append(("cpio-compresso", comp, off, len(img), entries,
                         len(raw) if raw else 0))
            off = len(img)
    return segs


# ---------------------------------------------------------------- categorie
def norm(name):
    return name[2:] if name.startswith("./") else name.lstrip("/")


def category(name):
    n = norm(name)
    if n.startswith("kernel/x86/microcode/"):
        return "microcode " + n.rsplit("/", 1)[-1]
    for pref in ("usr/lib/firmware/", "lib/firmware/"):
        if n.startswith(pref):
            rest = n[len(pref):]
            return "firmware/" + (rest.split("/")[0] if "/" in rest else "(root)")
    if "/kernel/" in n and (n.endswith(".ko") or n.endswith(".ko.zst")
                            or n.endswith(".ko.xz") or n.endswith(".ko.gz")):
        sub = n.split("/kernel/", 1)[1]
        if sub.startswith("drivers/gpu/") or sub.startswith("drivers/char/agp/"):
            return "moduli GPU (kms)"
        return "moduli altri"
    if "plymouth" in n:
        return "plymouth"
    if "hwdb" in n:
        return "hwdb"
    return "altro (busybox/udev/lib/hook/...)"


def gpu_family(name):
    n = norm(name)
    sub = n.split("/kernel/", 1)[1] if "/kernel/" in n else n
    parts = sub.split("/")
    if parts[:2] == ["drivers", "char"]:
        return "agp"
    if parts[:3] == ["drivers", "gpu", "drm"] and len(parts) > 4:
        return "drm/" + parts[3]
    if parts[:3] == ["drivers", "gpu", "drm"]:
        return "drm core"
    return "/".join(parts[:3])


def agg(entries, keyfn):
    tot = collections.Counter()
    cnt = collections.Counter()
    for name, size, mode, _ in entries:
        if (mode & 0o170000) != 0o100000:  # solo file regolari, niente dir/symlink
            continue
        k = keyfn(name)
        tot[k] += size
        cnt[k] += 1
    return tot, cnt


def is_gpu_fw(name):
    return category(name).startswith("firmware/") and \
        category(name).split("/")[1] in ("nvidia", "amdgpu", "radeon", "i915", "xe")


# ---------------------------------------------------------------- what-if
def recompress_main(img, segs):
    for kind, comp, start, end, entries, raw_len in segs:
        if kind != "cpio-compresso" or comp != "zstd":
            continue
        _, raw = decompress(img[start:end])
        if not raw:
            print("  zstd non disponibile: salto")
            return
        print(f"  segmento principale grezzo: {len(raw)} byte ({mib(len(raw)):.2f} MiB), "
              f"compresso attuale {end - start} byte")
        for lvl in (1, 3, 9, 19):
            t0 = time.monotonic()
            out = subprocess.run(["zstd", "-cq", f"-{lvl}"], input=raw,
                                 capture_output=True, check=True).stdout
            tc = time.monotonic() - t0
            t0 = time.monotonic()
            subprocess.run(["zstd", "-dcq"], input=out, capture_output=True, check=True)
            td = time.monotonic() - t0
            print(f"  zstd -{lvl}: {len(out)} byte ({mib(len(out)):.2f} MiB)  "
                  f"compressione host {tc:.2f}s, decompressione host {td:.3f}s")


def whatif_early(img, segs):
    """Upper bound: decomprimi moduli/firmware .zst dell'early cpio (microcode
    escluso: deve restare non compresso) e ricomprimi tutto in un flusso zstd.
    E' cio' che MODULES_DECOMPRESS+COMPRESSION potrebbe al massimo ottenere,
    al prezzo dei byte grezzi in RAM a inizio boot."""
    early = next((s for s in segs if s[0] == "cpio-non-compresso"), None)
    if not early:
        print("  nessun early cpio")
        return
    entries = [e for e in early[4] if not norm(e[0]).startswith("kernel/x86/microcode/")]
    for lvl in (9,):  # -19: minuti a ogni rigenerazione, non realistico
        # stdout su file temporaneo: leggere la pipe solo a fine stdin
        # deadlocka appena l'output supera il buffer della pipe
        import tempfile
        with tempfile.TemporaryFile() as sink:
            proc = subprocess.Popen(["zstd", "-cq", f"-{lvl}"], stdin=subprocess.PIPE,
                                    stdout=sink)
            raw_total = 0
            t0 = time.monotonic()
            for name, size, mode, doff in entries:
                blob = img[doff:doff + size]
                if name.endswith(".zst") and size:
                    blob = subprocess.run(["zstd", "-dcq"], input=blob,
                                          capture_output=True, check=True).stdout
                raw_total += len(blob)
                proc.stdin.write(blob)
            proc.stdin.close()
            proc.wait()
            out_len = sink.tell()
        print(f"  early senza microcode, payload decompresso: {raw_total} byte "
              f"({mib(raw_total):.1f} MiB grezzi in RAM)")
        print(f"  ricompresso zstd -{lvl} (solo payload, senza header cpio): "
              f"{out_len} byte ({mib(out_len):.1f} MiB), host {time.monotonic() - t0:.1f}s")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("target", nargs="?", help="ISO o initramfs .img (default: out/*.iso piu' recente)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--recompress-main", action="store_true")
    ap.add_argument("--whatif-early", action="store_true")
    args = ap.parse_args()

    target = args.target
    if not target:
        isos = sorted(glob.glob("out/*.iso"), key=os.path.getmtime)
        if not isos:
            sys.exit("nessuna out/*.iso: passa un percorso esplicito")
        target = isos[-1]

    kernel_size = None
    iso_files = {}
    with open(target, "rb") as fh:
        head = fh.read(20)
        fh.seek(0)
        if head[16 * 0:6] in (b"070701", b"070702") or any(head.startswith(m) for m, _, _ in MAGICS):
            img = fh.read()
            img_name = target
        else:
            iso_files = iso_list(fh)
            cands = {p: v for p, v in iso_files.items()
                     if os.path.basename(p).startswith("initramfs") and p.endswith(".img")}
            if not cands:
                sys.exit(f"nessun initramfs*.img in {target}: {sorted(iso_files)}")
            img_name, (ext, size) = sorted(cands.items())[0]
            img = iso_read(fh, ext, size)
            for p, (e, s) in iso_files.items():
                if os.path.basename(p).startswith("vmlinuz"):
                    kernel_size = s
    segs = segments(img)
    all_entries = [e for s in segs for e in s[4]]
    cat_tot, cat_cnt = agg(all_entries, category)
    gpu_mod = [e for e in all_entries if category(e[0]) == "moduli GPU (kms)"]
    fam_tot, fam_cnt = agg(gpu_mod, gpu_family)
    fw_tot = {k: v for k, v in cat_tot.items() if k.startswith("firmware/")}
    nvidia_fw = cat_tot.get("firmware/nvidia", 0)
    gpu_fw = sum(v for k, v in fw_tot.items()
                 if k.split("/")[1] in ("nvidia", "amdgpu", "radeon", "i915", "xe"))
    kms_total = gpu_fw + cat_tot.get("moduli GPU (kms)", 0)
    top = sorted(all_entries, key=lambda e: -e[1])[:20]
    nv_sub, _ = agg([e for e in all_entries if norm(e[0]).startswith("usr/lib/firmware/nvidia/")],
                    lambda n: "nvidia/" + norm(n).split("/")[4] if len(norm(n).split("/")) > 4 else "nvidia")
    x541u = [(norm(n), s) for n, s, m, _ in all_entries
             if "/firmware/i915/skl" in norm(n) or "/firmware/nvidia/gm108/" in norm(n)
             or norm(n).endswith(("/i915.ko.zst", "/nouveau.ko.zst"))]
    gsp = [(norm(n), s) for n, s, m, _ in all_entries
           if "/gsp/gsp-" in norm(n) and (m & 0o170000) == 0o100000]
    gsp_old = sum(s for n, s in gsp if "535" in n)
    gsp_all = sum(s for _, s in gsp)
    mainstream = ("drm/amd", "drm/i915", "drm/xe", "drm/nouveau", "drm/radeon",
                  "drm core", "drm/ttm", "drm/display", "drm/scheduler", "agp")
    exotic = sum(v for k, v in fam_tot.items() if k not in mainstream)

    report = {
        "target": target, "initramfs_path": img_name, "initramfs_bytes": len(img),
        "initramfs_sha256": hashlib.sha256(img).hexdigest(),
        "kernel_bytes": kernel_size,
        "segments": [{"kind": k, "compression": c, "bytes": e - s, "raw_bytes": r,
                      "entries": len(en)} for k, c, s, e, en, r in segs],
        "categories_bytes": dict(cat_tot.most_common()),
        "categories_count": dict(cat_cnt),
        "gpu_module_families_bytes": dict(fam_tot.most_common()),
        "gpu_module_families_count": dict(fam_cnt),
        "nvidia_firmware_subdirs_bytes": dict(nv_sub.most_common()),
        "kms_attributable_bytes": kms_total,
        "gsp_blobs": gsp, "exotic_gpu_module_bytes": exotic,
        "top20": [[norm(n), s] for n, s, m, _ in top],
        "x541u_relevant": x541u,
    }
    if args.json:
        print(json.dumps(report, indent=2))
        return

    print(f"Target: {target}")
    if iso_files:
        for p in sorted(iso_files):
            if any(x in p for x in ("initramfs", "vmlinuz", "airootfs.sfs")):
                print(f"  ISO {p}: {iso_files[p][1]} byte ({mib(iso_files[p][1]):.1f} MiB)")
    print(f"Initramfs: {len(img)} byte = {mib(len(img)):.2f} MiB = {len(img) / 1e6:.1f} MB")
    print(f"  sha256 {report['initramfs_sha256']}")
    if kernel_size:
        print(f"Kernel:    {kernel_size} byte = {mib(kernel_size):.2f} MiB; "
              f"kernel+initramfs = {kernel_size + len(img)} byte "
              f"({(kernel_size + len(img)) / 1e6:.1f} MB)")
    for k, c, s, e, en, r in segs:
        print(f"  segmento {k}{'/' + c if c else ''}: {e - s} byte ({mib(e - s):.2f} MiB), "
              f"grezzo {r} byte ({mib(r):.2f} MiB), {len(en)} voci cpio")
    print("\nComposizione (payload, entrambi i segmenti):")
    for k, v in cat_tot.most_common():
        print(f"  {k:42s} {v:>12d} byte  {mib(v):7.2f} MiB  {cat_cnt[k]:5d} file")
    print("\nModuli GPU per famiglia:")
    for k, v in fam_tot.most_common():
        print(f"  {k:42s} {v:>12d} byte  {mib(v):7.2f} MiB  {fam_cnt[k]:5d} file")
    print("\nFirmware nvidia/ per sottocartella:")
    for k, v in nv_sub.most_common():
        print(f"  {k:42s} {v:>12d} byte  {mib(v):7.2f} MiB")
    print("\nFile piu' grandi:")
    for n, s, m, _ in top:
        print(f"  {s:>12d} byte  {mib(s):7.2f} MiB  {norm(n)}")
    print("\nRilevanti ASUS X541U (i915 Skylake + nouveau gm108/920MX):")
    for n, s in sorted(x541u):
        print(f"  {s:>12d} byte  {norm(n)}")
    if not any("gm108" in n for n, _ in x541u):
        print("  NOTA: nessun firmware nvidia/gm108/ nell'initramfs")
    print(f"  totale rilevante X541U: {sum(s for _, s in x541u)} byte "
          f"({mib(sum(s for _, s in x541u)):.2f} MiB)")
    print("\nWhat-if (sottrazioni esatte sui byte misurati, header cpio esclusi):")
    print(f"  via GSP vecchi (535.*):      -{gsp_old} byte -> {mib(len(img) - gsp_old):.1f} MiB")
    print(f"  via tutti i blob GSP:        -{gsp_all} byte -> {mib(len(img) - gsp_all):.1f} MiB")
    print(f"  via moduli GPU esotici:      -{exotic} byte -> {mib(len(img) - exotic):.1f} MiB")
    print(f"  via firmware nvidia/:        -{nvidia_fw} byte -> {mib(len(img) - nvidia_fw):.1f} MiB")
    print(f"  via tutto il firmware GPU:   -{gpu_fw} byte -> {mib(len(img) - gpu_fw):.1f} MiB")
    print(f"  via kms (moduli+fw GPU):     -{kms_total} byte -> {mib(len(img) - kms_total):.1f} MiB "
          f"(limite superiore: qualche modulo drm potrebbe restare per altri hook)")
    total = len(img) + (kernel_size or 0)
    print("\nTempi di lettura kernel+initramfs (aritmetica, throughput ipotetici):")
    for rate in (10, 20, 30, 40, 60, 100, 200, 400, 625):
        label = {60: "  <- tetto teorico USB2 480 Mbit/s",
                 625: "  <- tetto teorico USB3 5 Gbit/s"}.get(rate, "")
        print(f"  {rate:4d} MB/s: {total / 1e6 / rate:6.2f} s{label}")
    print(f"  se i ~25 s blu X541U fossero solo lettura: "
          f"{total / 1e6 / 25:.1f} MB/s effettivi")
    if args.recompress_main:
        print("\nRicompressione segmento principale (host):")
        recompress_main(img, segs)
    if args.whatif_early:
        print("\nWhat-if early cpio decompresso+ricompresso (host, lento):")
        whatif_early(img, segs)


if __name__ == "__main__":
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    main()
