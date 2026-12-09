#!/usr/bin/env python3
"""Generate BDI test vectors: compress lines with a reference BDI encoder and
write (encoding, mask, payload, expected line) for the Verilog testbench."""
import random, struct, sys
random.seed(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
ENCS = [(8, 1, 2, 16), (8, 2, 3, 24), (8, 4, 4, 40), (4, 1, 5, 20), (4, 2, 6, 36), (2, 1, 7, 34)]

def elems(line, k):
    fmt = {8: '<8q', 4: '<16i', 2: '<32h'}[k]
    return list(struct.unpack(fmt, line))

def encode(line):
    v8 = elems(line, 8)
    if all(x == 0 for x in v8):
        return 0, 0, b'', 1
    if all(x == v8[0] for x in v8):
        return 1, 0, line[:8], 8
    best = None
    for k, d, enc, size in ENCS:
        v = elems(line, k); lim = 1 << (8 * d - 1)
        imm = [-lim <= x < lim for x in v]
        first = imm.index(False) if False in imm else 0
        base = v[first]
        ok = all(imm[i] or -lim <= v[i] - base < lim for i in range(len(v)))
        if ok and (best is None or size < best[3]):
            mask = 0; deltas = b''
            for i, x in enumerate(v):
                if imm[i]:
                    dl = x
                else:
                    dl = x - base; mask |= 1 << i
                deltas += (dl & ((1 << (8 * d)) - 1)).to_bytes(d, 'little')
            pay = (base & ((1 << (8 * k)) - 1)).to_bytes(k, 'little') + deltas
            best = (enc, mask, pay, size)
    if best:
        return best
    return 15, 0, line, 64

def gen_line():
    t = random.randrange(9)
    if t == 0: return bytes(64)
    if t == 1: return struct.pack('<q', random.getrandbits(63)) * 8
    if t == 2:   # pointers: big base + small offsets, some zeros
        b = random.getrandbits(47) << 3
        return struct.pack('<8q', *[0 if random.random() < .2 else b + random.randrange(-100, 100) for _ in range(8)])
    if t == 3:
        b = random.getrandbits(40)
        return struct.pack('<8q', *[b + random.randrange(-30000, 30000) for _ in range(8)])
    if t == 4:
        b = random.getrandbits(40)
        return struct.pack('<8q', *[b + random.randrange(-2**30, 2**30) for _ in range(8)])
    if t == 5:   # 32-bit ints
        b = random.getrandbits(30)
        return struct.pack('<16i', *[b + random.randrange(-120, 120) if random.random() > .2 else random.randrange(-100, 100) for _ in range(16)])
    if t == 6:
        b = random.getrandbits(30)
        return struct.pack('<16i', *[b + random.randrange(-30000, 30000) for _ in range(16)])
    if t == 7:   # 16-bit samples
        b = random.randrange(-30000, 30000)
        return struct.pack('<32h', *[max(-32768, min(32767, b + random.randrange(-120, 120))) for _ in range(32)])
    return bytes(random.getrandbits(8) for _ in range(64))   # random -> uncompressed

def hx(b, nbytes):   # little-endian bytes -> Verilog hex (MSB first)
    return (b + bytes(nbytes - len(b)))[::-1].hex()

count = {}
with open('vec_enc.hex', 'w') as fe, open('vec_mask.hex', 'w') as fm, \
     open('vec_pay.hex', 'w') as fp, open('vec_exp.hex', 'w') as fx:
    for _ in range(N):
        line = gen_line()
        enc, mask, pay, size = encode(line)
        count[enc] = count.get(enc, 0) + 1
        fe.write(f'{enc:x}\n'); fm.write(f'{mask:08x}\n')
        fp.write(hx(pay, 64) + '\n'); fx.write(hx(line, 64) + '\n')
print('vectors per encoding:', dict(sorted(count.items())))
