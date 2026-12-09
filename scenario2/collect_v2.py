#!/usr/bin/env python3
"""Collect revised Scenario 2 and 3 results into CSV files."""
import re, glob, os, csv
def stat(st, k):
    m = re.search(r'^' + re.escape(k) + r'\s+(\S+)', st, re.M)
    return m.group(1) if m else ''
def jobs_of(log):
    return [int(v) for v in re.findall(r'^job \d+ (\d+)', log, re.M)]
H = os.path.expanduser('~/gem5/m5out')
# ---- Scenario 2B ----
rows = []
for d in glob.glob(H + '/s2b/*/'):
    if 'simSeconds' not in (open(d + 'stats.txt').read() if os.path.exists(d + 'stats.txt') else ''): continue
    n, x = os.path.basename(d.rstrip('/')).rsplit('_', 1)
    log = open(d.rstrip('/') + '.log').read(); st = open(d + 'stats.txt').read()
    j = jobs_of(log)
    rows.append(dict(task=n, x_ns=int(x), njobs=len(j),
        job0_us=round(j[0] / 1e3, 3) if j else '',
        later_mean_us=round(sum(j[1:]) / len(j[1:]) / 1e3, 3) if len(j) > 1 else '',
        dram_reads=stat(st, 'system.mem_ctrl.readBursts')))
rows.sort(key=lambda r: (r['task'], r['x_ns']))
if rows:
    with open(os.path.expanduser('~/s2b_results.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    print('SCENARIO 2B'); [print(r) for r in rows]
# ---- Scenario 3B ----
rows = []
for d in glob.glob(H + '/s3b/*/'):
    if 'simSeconds' not in (open(d + 'stats.txt').read() if os.path.exists(d + 'stats.txt') else ''): continue
    t, r, s = os.path.basename(d.rstrip('/')).split('_')
    log = open(d.rstrip('/') + '.log').read(); st = open(d + 'stats.txt').read()
    j = jobs_of(log); m = re.search(r'= ([\d.]+) MB/s', log)
    p = 'system.mem_ctrl.'
    rows.append(dict(task=t, rate=int(r), setup=s, njobs=len(j),
        job0_us=round(j[0] / 1e3, 3) if j else '',
        mean_us=round(sum(j) / len(j) / 1e3, 3) if j else '',
        max_us=round(max(j) / 1e3, 3) if j else '',
        max_after0_us=round(max(j[1:]) / 1e3, 3) if len(j) > 1 else '',
        corun_MBps=m.group(1) if m else '',
        crit_lat_mean=stat(st, p + 'critReadLat::mean'),
        crit_lat_max=stat(st, p + 'critReadMax'),
        nc_lat_mean=stat(st, p + 'ncReadLat::mean'),
        nc_lat_max=stat(st, p + 'ncReadMax'),
        bypass=stat(st, p + 'critBypassReads'), compressed=stat(st, p + 'compressedReads'),
        meta=stat(st, p + 'engineMetaReads'), reloc_r=stat(st, p + 'engineRelocReads'),
        reloc_w=stat(st, p + 'engineRelocWrites'), dropped=stat(st, p + 'engineDropped'),
        jobs_ns=' '.join(map(str, j))))
order = ['nocomp', 'all50', 'all250', 'aware50', 'aware250', 'all250eng', 'aware250eng', 'aware250prio']
rows.sort(key=lambda r: (r['task'], r['rate'], order.index(r['setup'])))
if rows:
    with open(os.path.expanduser('~/s3b_results.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    print('\nSCENARIO 3B')
    cols = ['task', 'rate', 'setup', 'njobs', 'job0_us', 'mean_us', 'max_us', 'corun_MBps', 'crit_lat_mean', 'crit_lat_max', 'meta', 'dropped']
    print(' '.join(f'{c:>12}' for c in cols))
    for r in rows: print(' '.join(f'{str(r[c])[:12]:>12}' for c in cols))
print('\nsaved ~/s2b_results.csv and ~/s3b_results.csv')
