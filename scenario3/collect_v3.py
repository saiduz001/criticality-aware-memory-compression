#!/usr/bin/env python3
"""Collect Scenario 2B, 3B and 3C results (finished runs only) into CSV files,
with per-run job statistics. Also saves the DRAM timing parameters used."""
import re, glob, os, csv
H = os.path.expanduser('~/gem5/m5out')
def stat(st, k):
    m = re.search(r'^' + re.escape(k) + r'\s+(\S+)', st, re.M)
    return m.group(1) if m else ''
def jobs_of(log):
    return [int(v) for v in re.findall(r'^job \d+ (\d+)', log, re.M)]
def finished(d):
    p = d + 'stats.txt'
    return os.path.exists(p) and 'simSeconds' in open(p).read()
def pct(v, q):
    v = sorted(v); return v[min(len(v) - 1, int(round(q / 100 * (len(v) - 1))))]
P = 'system.mem_ctrl.'
def s3_rows(sub):
    rows = []
    for d in glob.glob(f'{H}/{sub}/*/'):
        if not finished(d): continue
        parts = os.path.basename(d.rstrip('/')).split('_')
        t, s = parts[0], parts[-1]; r = parts[1] if len(parts) == 3 else '150'
        if sub == 's3c' and s == 'alone': r = '0'
        log = open(d.rstrip('/') + '.log').read(); st = open(d + 'stats.txt').read()
        j = jobs_of(log); m = re.search(r'= ([\d.]+) MB/s', log)
        us = [x / 1e3 for x in j]
        rows.append(dict(set=sub, task=t, rate=int(r), setup=s, njobs=len(j),
            job0_us=round(us[0], 3) if us else '',
            mean_us=round(sum(us) / len(us), 3) if us else '',
            p50_us=round(pct(us, 50), 3) if us else '', p99_us=round(pct(us, 99), 3) if us else '',
            max_us=round(max(us), 3) if us else '',
            max_after0_us=round(max(us[1:]), 3) if len(us) > 1 else '',
            corun_MBps=m.group(1) if m else '',
            crit_lat_mean=stat(st, P + 'critReadLat::mean'), crit_lat_max=stat(st, P + 'critReadMax'),
            nc_lat_mean=stat(st, P + 'ncReadLat::mean'), nc_lat_max=stat(st, P + 'ncReadMax'),
            crit_reads=stat(st, P + 'critBypassReads'), compressed=stat(st, P + 'compressedReads'),
            meta=stat(st, P + 'engineMetaReads'), reloc_r=stat(st, P + 'engineRelocReads'),
            reloc_w=stat(st, P + 'engineRelocWrites'), dropped=stat(st, P + 'engineDropped'),
            sim_ms=round(float(stat(st, 'simSeconds') or 0) * 1e3, 2),
            jobs_ns=' '.join(map(str, j))))
    order = ['alone', 'nocomp', 'all50', 'all250', 'aware50', 'aware250', 'all250eng', 'aware250eng', 'aware250prio']
    rows.sort(key=lambda x: (x['task'], x['rate'], order.index(x['setup'])))
    return rows
for sub in ('s3b', 's3c'):
    rows = s3_rows(sub)
    if not rows: continue
    with open(os.path.expanduser(f'~/{sub}_results.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    print(f'\n{sub.upper()} ({len(rows)} finished runs)')
    cols = ['task', 'rate', 'setup', 'njobs', 'job0_us', 'p50_us', 'p99_us', 'max_us', 'corun_MBps', 'crit_lat_mean', 'crit_lat_max', 'meta']
    print(' '.join(f'{c[:11]:>11}' for c in cols))
    for r in rows: print(' '.join(f'{str(r[c])[:11]:>11}' for c in cols))
# DRAM timing parameters (for the analytical latency bound)
ini = glob.glob(f'{H}/s3b/statemate_100_aware250prio/config.ini')
if ini:
    keys = r'(tCK|tBURST|tBURST_MIN|tBURST_MAX|tRCD|tRCD_WR|tCL|tCWL|tRP|tRAS|tRFC|tREFI|tWR|tWTR|tWTR_L|tRTW|tRTP|tCS|tCCD_L|tCCD_L_WR|tRRD|tRRD_L|tXAW|activation_limit|tPPD|tAAD|write_buffer_size|read_buffer_size|write_high_thresh_perc|write_low_thresh_perc|min_writes_per_switch|static_frontend_latency|static_backend_latency|page_policy|ranks_per_channel|banks_per_rank|bank_groups_per_rank|burst_length|device_rowbuffer_size|devices_per_rank|device_bus_width|addr_mapping|mem_sched_policy|enable_dram_powerdown|two_cycle_activate|data_clock_sync|wck_ratio|qos_priorities|qos_turnaround_policy)'
    out = [l.strip() for l in open(ini[0]) if re.match(keys + '=', l)]
    open(os.path.expanduser('~/dram_params.txt'), 'w').write('\n'.join(out) + '\n')
    print('\nDRAM parameters:'); print('  '.join(out))
print('\nsaved ~/s3b_results.csv ~/s3c_results.csv ~/dram_params.txt')
