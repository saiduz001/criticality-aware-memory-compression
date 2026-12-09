#!/usr/bin/env python3
"""Scenario 1 v3: page-level compressibility of one consistent guest snapshot.

For each snapshot N it reads
  ~/s1v3/snapN.elf             full guest RAM (QEMU dump-guest-memory, ELF)
  ~/s1v3/snapN/kpageflags.bin  /proc/kpageflags  (8 bytes per physical page)
  ~/s1v3/snapN/kpagecount.bin  /proc/kpagecount
  ~/s1v3/snapN/pfn_<pid>.txt   physical pages of each frozen critical process
  ~/s1v3/snapN/crit_pids.txt   pid, name, RSS and command line

Every 4 KB physical page is put in one class:
  critical : owned by a critical process (from its pagemap)
  free     : head page of a free buddy block, or a page with no flags that is
             not mapped (free tail pages; a few kernel pages also look like this)
  qm       : every other page (infotainment, Linux services, page cache, kernel)
Then, per class: zero pages, BDI size (64 B lines, eight encodings) and LZ4
size (4 KB pages), plus the per-page ratio distribution used for provisioning.

usage: python3 analyze_s1v3.py 1 2 3
"""
import os, re, sys, glob, json, struct
import numpy as np
import lz4.block

K = os.path.expanduser('~/s1v3')
PAGE = 4096
KPF_BUDDY = 1 << 10
CHUNK = 512                       # allocation granularity for provisioning (bytes)


# ---------------------------------------------------------------- BDI -----
# (base bytes, delta bytes) and the compressed size of a 64 B line
BDI_ENC = [(8, 1), (8, 2), (8, 4), (4, 1), (4, 2), (2, 1)]
SDT = {8: '<i8', 4: '<i4', 2: '<i2'}


def bdi_line_sizes(lines):
    """lines: (n, 64) uint8 -> compressed size of each line in bytes.
    Encodings: zeros 1 B, repeated 8-byte value 8 B, base+delta with two
    bases (zero and the first element that does not fit the zero base),
    otherwise 64 B (uncompressed)."""
    n = lines.shape[0]
    size = np.full(n, 64, dtype=np.int32)
    w8 = lines.view('<u8').reshape(n, 8)
    zero = ~lines.any(axis=1)
    rep = (w8 == w8[:, :1]).all(axis=1)
    for k, d in BDI_ENC:
        v = lines.view(SDT[k]).reshape(n, 64 // k)
        lo, hi = -(1 << (8 * d - 1)), (1 << (8 * d - 1))
        fit0 = (v >= lo) & (v < hi)
        first = np.argmax(~fit0, axis=1)                  # first element not fitting zero base
        base = v[np.arange(n), first][:, None]
        delta = v - base                                  # wraps like the hardware subtractor
        fitb = (delta >= lo) & (delta < hi)
        ok = (fit0 | fitb).all(axis=1)
        enc = k + (64 // k) * d
        size = np.where(ok & (enc < size), enc, size)
    size = np.where(rep, np.minimum(size, 8), size)
    size = np.where(zero, 1, size)
    return size


def self_test():
    z = np.zeros((1, 64), np.uint8)
    r = np.frombuffer(struct.pack('<8Q', *([0x1234567890] * 8)), np.uint8).reshape(1, 64).copy()
    b = np.frombuffer(struct.pack('<8q', *[0x7f0000001000 + i for i in range(8)]), np.uint8).reshape(1, 64).copy()
    p = np.frombuffer(struct.pack('<16i', *[1000 + 3 * i for i in range(16)]), np.uint8).reshape(1, 64).copy()
    rnd = np.random.default_rng(1).integers(0, 256, (1, 64), dtype=np.uint8)
    got = bdi_line_sizes(np.vstack([z, r, b, p, rnd]))
    assert list(got) == [1, 8, 16, 20, 64], got
    assert len(lz4.block.compress(bytes(PAGE), store_size=False)) < 64


# ---------------------------------------------------------------- input ---
def elf_ram_pages(path):
    """Return a memmap of the ELF file and a list of (pfn, file offset) per page."""
    mm = np.memmap(path, dtype=np.uint8, mode='r')
    hdr = bytes(mm[:64])
    assert hdr[:4] == b'\x7fELF' and hdr[4] == 2, 'need a 64-bit ELF dump'
    phoff, = struct.unpack_from('<Q', hdr, 32)
    phentsize, phnum = struct.unpack_from('<HH', hdr, 54)
    pfn, off = [], []
    for i in range(phnum):
        ph = bytes(mm[phoff + i * phentsize: phoff + (i + 1) * phentsize])
        p_type, _, p_offset, _, p_paddr, p_filesz, _, _ = struct.unpack('<IIQQQQQQ', ph)
        if p_type != 1 or p_filesz == 0:
            continue
        n = p_filesz // PAGE
        pfn.append((p_paddr >> 12) + np.arange(n, dtype=np.int64))
        off.append(p_offset + PAGE * np.arange(n, dtype=np.int64))
    return mm, np.concatenate(pfn), np.concatenate(off)


def read_critical(d):
    owner = {}                                            # pfn -> process name
    procs = {}
    for line in open(os.path.join(d, 'crit_pids.txt')):
        f = line.split()
        pid, name, rss_kb = f[0], f[1], int(f[2])
        cmd = ' '.join(f[3:])
        label = name
        if name == 'darknet':
            label = 'yolov4' if 'yolov4.weights' in cmd else 'yolov4-tiny'
        procs[pid] = dict(name=label, rss_mb=rss_kb / 1024)
        for l in open(os.path.join(d, f'pfn_{pid}.txt')):
            owner.setdefault(int(l.split()[0]), label)
    return owner, procs


# ---------------------------------------------------------------- analysis
def analyse(n):
    d = os.path.join(K, f'snap{n}')
    mm, pfn, off = elf_ram_pages(os.path.join(K, f'snap{n}.elf'))
    flags = np.fromfile(os.path.join(d, 'kpageflags.bin'), '<u8')
    count = np.fromfile(os.path.join(d, 'kpagecount.bin'), '<u8')
    owner, procs = read_critical(d)

    fl = np.where(pfn < len(flags), flags[np.minimum(pfn, len(flags) - 1)], 0)
    ct = np.where(pfn < len(count), count[np.minimum(pfn, len(count) - 1)], 0)
    cls = np.full(len(pfn), 'qm', dtype='<U8')
    cls[((fl & KPF_BUDDY) != 0) | ((fl == 0) & (ct == 0))] = 'free'
    crit_label = np.array([owner.get(int(p), '') for p in pfn])
    cls[crit_label != ''] = 'critical'

    zero = np.zeros(len(pfn), bool)
    bdi = np.zeros(len(pfn), np.int32)
    lz = np.zeros(len(pfn), np.int32)
    step = 4096                                           # pages per batch (16 MB)
    for s in range(0, len(pfn), step):
        o = off[s:s + step]
        pages = np.stack([mm[x:x + PAGE] for x in o])     # (m, 4096)
        z = ~pages.any(axis=1)
        zero[s:s + step] = z
        nz = np.where(~z)[0]
        if len(nz):
            ls = bdi_line_sizes(pages[nz].reshape(-1, 64)).reshape(len(nz), 64).sum(axis=1)
            bdi[s + nz] = np.minimum(ls, PAGE)
            lz[s + nz] = [min(len(lz4.block.compress(pages[i].tobytes(), store_size=False)), PAGE) for i in nz]
        bdi[s + np.where(z)[0]] = 64                      # 64 zero lines of 1 B
        lz[s + np.where(z)[0]] = 0
        print(f'\r  snap{n}: {min(s + step, len(pfn))}/{len(pfn)} pages', end='', flush=True)
    print()

    def summary(mask):
        m = int(mask.sum()); nzm = mask & ~zero
        nzc = int(nzm.sum())
        r = dict(pages=m, MB=round(m * PAGE / 2**20, 1), zero_pct=round(100 * (m - nzc) / max(m, 1), 1),
                 nonzero_MB=round(nzc * PAGE / 2**20, 1))
        if nzc:
            raw = nzc * PAGE
            r['bdi_ratio_nonzero'] = round(raw / bdi[nzm].sum(), 3)
            r['lz4_ratio_nonzero'] = round(raw / max(lz[nzm].sum(), 1), 3)
            ch = np.ceil(np.maximum(lz[nzm], 1) / CHUNK) * CHUNK
            r['lz4_ratio_nonzero_512Bchunks'] = round(raw / ch.sum(), 3)
            pr = PAGE / np.maximum(lz[nzm], 1)
            r['lz4_page_ratio_p5_p25_p50'] = [round(float(np.percentile(pr, q)), 2) for q in (5, 25, 50)]
            r['incompressible_pages_pct'] = round(100 * float((lz[nzm] >= PAGE * 0.9).mean()), 1)
        return r

    res = dict(snapshot=n, ram_MB=round(len(pfn) * PAGE / 2**20, 1),
               classes={c: summary(cls == c) for c in ('critical', 'qm', 'free')},
               processes={})
    for lab in sorted(set(owner.values())):
        res['processes'][lab] = summary(crit_label == lab)
    for p in procs.values():
        res['processes'].setdefault(p['name'], {})['rss_MB'] = round(p['rss_mb'], 1)

    # saving estimates over used memory (critical + qm); critical stays raw when aware
    used = cls != 'free'
    raw_used = used.sum() * PAGE
    crit = cls == 'critical'
    ch = lambda x: np.ceil(np.maximum(x, 1) / CHUNK) * CHUNK
    for name, arr in (('lz4', lz), ('bdi', bdi)):
        c_all = ch(arr[used]).sum()
        c_aware = crit.sum() * PAGE + ch(arr[used & ~crit]).sum()
        res[f'saving_used_{name}'] = dict(compress_all_pct=round(100 * (1 - c_all / raw_used), 1),
                                          aware_pct=round(100 * (1 - c_aware / raw_used), 1),
                                          critical_share_pct=round(100 * crit.sum() / used.sum(), 1))
    np.savez_compressed(os.path.join(K, f'snap{n}_pages.npz'), cls=cls, zero=zero, bdi=bdi, lz4=lz,
                        crit=crit_label)
    return res


if __name__ == '__main__':
    self_test()
    out = [analyse(int(a)) for a in sys.argv[1:]]
    for r in out:
        print(json.dumps(r, indent=1))
    json.dump(out, open(os.path.join(K, 's1v3_results.json'), 'w'), indent=1)
    print('saved', os.path.join(K, 's1v3_results.json'))
