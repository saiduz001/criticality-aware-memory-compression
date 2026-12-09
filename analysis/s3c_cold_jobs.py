#!/usr/bin/env python3
"""Scenario 3C (paper): summary table and response-time figure.

Reads results/s3d_results.csv (written by scenario3/collect_s3d.py) and writes
results/s3c_cold_jobs_summary.csv and analysis/figs/fig_s3c_response.pdf.
Response time of a job = release lateness + task-body time + frame-read time;
a deadline is missed when it exceeds the period.
"""
import os
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, '..', 'results')
FIGS = os.path.join(HERE, 'figs'); os.makedirs(FIGS, exist_ok=True)
PER = {'statemate': 4.0, 'powerwindow': 5.0}       # period = implicit deadline (ms)
ORDER = ['alone', 'nocomp', 'all250', 'aware250', 'aware250eng', 'aware250prio']

d = pd.read_csv(os.path.join(RES, 's3d_results.csv'))
arr = lambda s: np.array([int(x) for x in s.split()], dtype=float)
rows, series = [], {}
for _, r in d.iterrows():
    b, l, f = arr(r.body_ns) / 1e3, arr(r.late_ns) / 1e6, arr(r.frame_ns) / 1e6   # us, ms, ms
    resp = l + b / 1e3 + f
    series[(r.task, r.setup)] = resp
    rows.append(dict(task=r.task, setup=r.setup, body_job0_us=b[0], body_p50_us=np.median(b[1:]),
                     body_max_after0_us=b[1:].max(), frame_mean_ms=f.mean(), frame_max_ms=f.max(),
                     late_max_ms=l.max(), resp_p50_ms=np.median(resp), resp_max_ms=resp.max(),
                     misses=int((resp > PER[r.task]).sum()), crit_mean_ns=r.crit_lat_mean,
                     crit_max_ns=r.crit_lat_max, nc_max_ns=r.nc_lat_max,
                     meta=r.meta, reloc_w=r.reloc_w, dropped=r.dropped, sim_ms=r.sim_ms))
t = pd.DataFrame(rows)
t['o'] = t.setup.map(ORDER.index)
t = t.sort_values(['task', 'o']).drop(columns='o')
t.round(4).to_csv(os.path.join(RES, 's3c_cold_jobs_summary.csv'), index=False)
print(t.round(3).to_string(index=False))

plt.rcParams.update({'font.family': 'serif', 'font.size': 9, 'axes.titlesize': 9, 'axes.labelsize': 9,
                     'xtick.labelsize': 7, 'ytick.labelsize': 7, 'legend.fontsize': 7,
                     'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False,
                     'savefig.bbox': 'tight', 'pdf.fonttype': 42})
BLUE, ORANGE, GRAY = '#257de0', '#f47230', '#8c8c8c'
fig, axes = plt.subplots(2, 1, figsize=(3.5, 3.7), sharex=True, sharey=True)
for ax, task, letter in zip(axes, ['statemate', 'powerwindow'], 'ab'):
    j = np.arange(100)
    h1, = ax.plot(j, series[(task, 'all250')], color=ORANGE, lw=1.2, label='Compress all, 250 ns')
    h2, = ax.plot(j, series[(task, 'nocomp')], color=GRAY, lw=3.0, alpha=0.55, label='No compression')
    h3, = ax.plot(j, series[(task, 'aware250prio')], color=BLUE, lw=1.0, label='Aware, engine + priority')
    ax.axhline(PER[task], color='black', lw=0.8, ls=(0, (4, 2)))
    ax.text(99, PER[task] * 1.12, f'deadline {PER[task]:.0f} ms', ha='right', va='bottom', fontsize=7)
    ax.set_yscale('log'); ax.set_ylim(1, 400)
    ax.yaxis.set_major_locator(FixedLocator([1, 10, 100])); ax.yaxis.set_major_formatter(FixedFormatter(['1', '10', '100']))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_title(f'{task} (period {PER[task]:.0f} ms)', loc='left')
    ax.margins(x=0.02)
    ax.text(-0.13, 1.02, letter, transform=ax.transAxes, fontweight='bold', fontsize=10, va='bottom')
axes[1].set_xlabel('Job')
fig.supylabel('Response time from release (ms)', fontsize=9, x=0.0)
fig.legend(handles=[h1, h2, h3], loc='upper center', ncol=2, handlelength=1.6, bbox_to_anchor=(0.55, 1.0), columnspacing=1.0)
fig.tight_layout(rect=(0.02, 0, 1, 0.9), h_pad=0.6)
fig.savefig(os.path.join(FIGS, 'fig_s3c_response.pdf'))
print('saved', os.path.join(FIGS, 'fig_s3c_response.pdf'))
