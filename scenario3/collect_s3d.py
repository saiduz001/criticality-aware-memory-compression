#!/usr/bin/env python3
"""Collect Scenario 3D (finished runs only) into ~/s3d_results.csv.
Per job: body, release lateness and frame-read time (ns)."""
import re, glob, os, csv
H = os.path.expanduser('~/gem5/m5out/s3d')
P = 'system.mem_ctrl.'
def stat(st, k):
    m = re.search(r'^' + re.escape(k) + r'\s+(\S+)', st, re.M)
    return m.group(1) if m else ''
rows = []
for d in sorted(glob.glob(H + '/*/')):
    st_p = d + 'stats.txt'
    if not (os.path.exists(st_p) and 'simSeconds' in open(st_p).read()):
        continue
    t, s = os.path.basename(d.rstrip('/')).split('_')
    log = open(d.rstrip('/') + '.log').read(); st = open(st_p).read()
    jobs = re.findall(r'^job (\d+) (\d+) (\d+) (\d+)', log, re.M)
    m = re.search(r'= ([\d.]+) MB/s', log)
    rows.append(dict(task=t, setup=s, njobs=len(jobs),
        corun_MBps=m.group(1) if m else '',
        crit_lat_mean=stat(st, P + 'critReadLat::mean'), crit_lat_max=stat(st, P + 'critReadMax'),
        nc_lat_mean=stat(st, P + 'ncReadLat::mean'), nc_lat_max=stat(st, P + 'ncReadMax'),
        compressed=stat(st, P + 'compressedReads'), meta=stat(st, P + 'engineMetaReads'),
        reloc_w=stat(st, P + 'engineRelocWrites'), dropped=stat(st, P + 'engineDropped'),
        sim_ms=round(float(stat(st, 'simSeconds') or 0) * 1e3, 2),
        body_ns=' '.join(j[1] for j in jobs), late_ns=' '.join(j[2] for j in jobs),
        frame_ns=' '.join(j[3] for j in jobs)))
if rows:
    with open(os.path.expanduser('~/s3d_results.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    print(f'S3D: {len(rows)} finished runs')
    for r in rows:
        b = [int(x) for x in r['body_ns'].split()]; l = [int(x) for x in r['late_ns'].split()]
        fr = [int(x) for x in r['frame_ns'].split()]
        per = 4e6 if r['task'] == 'statemate' else 5e6
        resp = [x + y + z for x, y, z in zip(b, l, fr)]
        miss = sum(v > per for v in resp)
        print(f"{r['task']:>12} {r['setup']:>13} jobs={r['njobs']:>3} body_max={max(b)/1e3:9.3f}us "
              f"late_max={max(l)/1e6:7.3f}ms frame_mean={sum(fr)/len(fr)/1e6:6.3f}ms "
              f"resp_max={max(resp)/1e6:7.3f}ms misses={miss:>3} crit_max={r['crit_lat_max']}")
print('saved ~/s3d_results.csv')
