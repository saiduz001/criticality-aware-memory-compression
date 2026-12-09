#!/usr/bin/env python3
"""Critical-read latency bound of Section III (Eq. 1) from the gem5 DRAM parameters.

Reads results/dram_params.txt (written by scenario3/collect_v3.py from a gem5
config.ini) and prints the terms of Table II: a row-hit estimate and the
worst-case bound in which every interfering access is a row conflict in the
bank of the critical read. Also prints the bound with bank partitioning.
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
p = {}
for ln in open(os.path.join(HERE, '..', 'results', 'dram_params.txt')):
    k, v = ln.strip().split('=', 1)
    try:
        p[k] = float(v) / 1000.0 if (k.startswith('t') or 'latency' in k) else float(v)  # ps -> ns
    except ValueError:
        p[k] = v
M = 8                                  # outstanding misses per core: 4 L1I + 4 L1D miss registers
W = int(p['min_writes_per_switch'])    # writes per drain
t_st = p['static_frontend_latency'] + p['static_backend_latency']
t_acc = p['tRP'] + p['tRCD'] + p['tCL'] + p['tBURST']
t_rc = max(p['tRAS'], p['tRCD'] + p['tRTP']) + p['tRP']
t_wc = p['tRCD_WR'] + p['tCWL'] + p['tBURST'] + p['tWR'] + p['tRP']
t_pre = max(p['tRAS'], p['tRCD_WR'] + p['tCWL'] + p['tBURST'] + p['tWR'])
rows = [
    ('static front-end + back-end', t_st, t_st, t_st),
    ('own access', t_acc, t_acc, t_acc),
    ('one all-bank refresh', p['tRP'] + p['tRFC'], t_pre + p['tRP'] + p['tRFC'], t_pre + p['tRP'] + p['tRFC']),
    ('one write drain of %d writes' % W,
     p['tRP'] + p['tRCD'] + p['tCWL'] + W * p['tBURST'] + p['tWR'] + p['tWTR_L'],
     W * t_wc + p['tRTW'] + p['tWTR_L'],
     p['tRTW'] + p['tCWL'] + W * max(p['tBURST'], p['tCCD_L_WR']) + p['tWTR_L']),
    ('one non-critical read already issued', t_acc, max(t_acc, t_rc), max(p['tBURST'], p['tCCD_L'])),
    ('%d earlier critical reads' % (M - 1), (M - 1) * p['tBURST'], (M - 1) * t_rc, (M - 1) * t_rc),
]
print(f"{'term':40s} {'row hits':>10s} {'worst case':>11s} {'bank-part.':>11s}   (ns)")
for name, a, b, c in rows:
    print(f'{name:40s} {a:10.2f} {b:11.2f} {c:11.2f}')
print(f"{'total':40s} {sum(r[1] for r in rows):10.2f} {sum(r[2] for r in rows):11.2f} {sum(r[3] for r in rows):11.2f}")
whi = p['write_buffer_size'] * p['write_high_thresh_perc'] / 100
print(f't_rc = {t_rc} ns, t_wc = {t_wc} ns, t_pre = {t_pre} ns, tREFI = {p["tREFI"]} ns')
print(f'write queue refill to {whi:.0f} entries at 150 MB/s: {whi * 64 / 150e6 * 1e6:.1f} us')
