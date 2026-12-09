import json, csv, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, '..', 'results') + os.sep
F = os.path.join(HERE, 'figs') + os.sep
os.makedirs(F, exist_ok=True)
BLUE, ORANGE, AQUA, GRAY, INK, INK2 = '#257de0', '#f47230', '#00b894', '#8c8c8c', '#191919', '#666666'
plt.rcParams.update({'font.family': 'serif', 'font.size': 8, 'axes.edgecolor': '#999999',
    'axes.labelcolor': INK, 'xtick.color': INK2, 'ytick.color': INK2, 'axes.linewidth': 0.6,
    'xtick.major.width': 0.6, 'ytick.major.width': 0.6, 'legend.frameon': False,
    'axes.spines.top': False, 'axes.spines.right': False, 'savefig.dpi': 300})
def grid(ax): ax.yaxis.grid(True, color='#e6e6e6', lw=0.5); ax.set_axisbelow(True)

# ---------- Fig A: Scenario 1 v3 (memory composition, savings) ----------
s = json.load(open(R + 's1v3_results.json'))
lab = ['Snap. 1\n(tiny CNN)', 'Snap. 2\n(+YOLOv4)', 'Snap. 3\n(+YOLOv4, later)']
crit = [x['classes']['critical']['MB'] for x in s]; qm = [x['classes']['qm']['MB'] for x in s]
fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.3), gridspec_kw={'width_ratios': [1, 1.4]})
xs = range(3)
a.bar(xs, qm, 0.55, color=GRAY, edgecolor='white', lw=1, label='QM (infotainment, Linux)')
a.bar(xs, crit, 0.55, bottom=qm, color=BLUE, edgecolor='white', lw=1, label='Critical (control + CNN)')
for i in xs:
    a.text(i, qm[i] + crit[i] + 25, f"{crit[i]/(crit[i]+qm[i])*100:.0f}% crit.", ha='center', fontsize=7, color=INK)
a.set_xticks(list(xs)); a.set_xticklabels(lab, fontsize=7); a.set_ylabel('Memory in use (MB)'); a.set_ylim(0, 1550); grid(a)
a.legend(fontsize=6.5, loc='upper left')
w = 0.19
sets = [('LZ4, compress all', 'saving_used_lz4', 'compress_all_pct', ORANGE, None),
        ('LZ4, criticality-aware', 'saving_used_lz4', 'aware_pct', ORANGE, '////'),
        ('BDI, compress all', 'saving_used_bdi', 'compress_all_pct', AQUA, None),
        ('BDI, criticality-aware', 'saving_used_bdi', 'aware_pct', AQUA, '////')]
for k, (nm, g, f, col, h) in enumerate(sets):
    v = [x[g][f] for x in s]
    bars = b.bar([i + (k - 1.5) * w for i in xs], v, w * 0.92, color=col if h is None else 'white',
                 edgecolor=col, hatch=h, lw=0.8, label=nm)
    for i, val in enumerate(v):
        b.text(i + (k - 1.5) * w, val + 0.6, f"{val:.1f}", ha='center', fontsize=5.8, color=INK)
b.set_xticks(list(xs)); b.set_xticklabels(lab, fontsize=7); b.set_ylabel('Saving on memory in use (%)')
b.set_ylim(0, 44); grid(b); b.legend(fontsize=6.3, ncol=2, loc='upper right')
fig.tight_layout(); fig.savefig(F + 'fig_s1v3_snapshots.pdf'); fig.savefig(F + 'fig_s1v3_snapshots.png')

# ---------- Fig B: sensitivity of saving to critical share ----------
RQ = sum(1 / (x['classes']['qm']['zero_pct'] / 100 * 0.125 + (1 - x['classes']['qm']['zero_pct'] / 100) / x['classes']['qm']['lz4_ratio_nonzero_512Bchunks']) for x in s) / 3
cs = [i / 100 for i in range(0, 81)]
fig, ax = plt.subplots(figsize=(3.45, 2.35))
aw = [100 * (1 - (c + (1 - c) / RQ)) for c in cs]
ax.plot([c * 100 for c in cs], aw, color=INK, lw=2, label='Criticality-aware (any $R_C$)')
for RC, col, nm in ((1.32, AQUA, '$R_C$ = 1.32 (control tasks)'), (1.16, BLUE, '$R_C$ = 1.16 (YOLOv4-tiny)'), (1.04, ORANGE, '$R_C$ = 1.04 (YOLOv4)')):
    ax.plot([c * 100 for c in cs], [100 * (1 - (c / RC + (1 - c) / RQ)) for c in cs], color=col, lw=1.5, ls='--', label='Compress all, ' + nm)
meas = [(x['saving_used_lz4']['critical_share_pct'], x['saving_used_lz4']['aware_pct']) for x in s]
ax.plot([m[0] for m in meas], [m[1] for m in meas], 'o', ms=4.5, color=INK, mfc='white', mew=1.2, label='Measured snapshots (aware)')
ax.set_xlabel('Critical share of memory in use, $c$ (%)'); ax.set_ylabel('LZ4 saving (%)')
ax.set_xlim(0, 80); ax.set_ylim(0, 45); grid(ax); ax.legend(fontsize=5.8, loc='lower left')
fig.tight_layout(); fig.savefig(F + 'fig_sensitivity.pdf'); fig.savefig(F + 'fig_sensitivity.png')
print('RQ pooled', RQ)

# ---------- Fig C: Scenario 2B ROI slowdown ----------
r = list(csv.DictReader(open(R + 's2b_results.csv')))
base = {x['task']: float(x['job0_us']) for x in r if x['x_ns'] == '0'}
fig, ax = plt.subplots(figsize=(3.45, 2.35))
order = [('statemate', BLUE, '-'), ('qsort', ORANGE, '-'), ('powerwindow', AQUA, '-'),
         ('susan', GRAY, ':'), ('bitcount', GRAY, '--'), ('basicmath', GRAY, '-.')]
for t, col, ls in order:
    pts = sorted([(int(x['x_ns']), 100 * (float(x['job0_us']) / base[t] - 1)) for x in r if x['task'] == t])
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, ls=ls, lw=1.6 if col != GRAY else 1.1, marker='o', ms=2.8)
    yl = pts[-1][1]
    if col != GRAY:
        ax.text(254, yl + (2.2 if t == 'statemate' else -2.5 if t == 'qsort' else 0), t, fontsize=6.5, va='center', color=INK)
ax.text(254, 4.2, 'susan, bitcount,\nbasicmath (< 2%)', fontsize=6.2, va='center', color=INK2)
ax.set_xlabel('Added latency per DRAM read, $X$ (ns)'); ax.set_ylabel('Slowdown of first job (%)')
ax.set_xlim(0, 300); ax.set_xticks([0, 50, 100, 150, 200, 250]); ax.set_ylim(-2, 55); grid(ax)
fig.tight_layout(); fig.savefig(F + 'fig_s2b_roi.pdf'); fig.savefig(F + 'fig_s2b_roi.png')

# ---------- Fig D: Scenario 3B, constant co-runner intensity (100 MB/s) ----------
r = list(csv.DictReader(open(R + 's3b_results.csv')))
setups = [('nocomp', 'No compression'), ('all50', 'Compress all, 50 ns'), ('all250', 'Compress all, 250 ns'),
          ('aware50', 'Aware, 50 ns'), ('aware250', 'Aware, 250 ns'), ('aware250eng', 'Aware, 250 ns + engine traffic'),
          ('aware250prio', 'Aware, 250 ns + engine + priority')]
fig, ax = plt.subplots(figsize=(3.6, 2.5))
n = len(setups)
for k, (t, col) in enumerate((('statemate', BLUE), ('powerwindow', ORANGE))):
    d = {x['setup']: float(x['job0_us']) for x in r if x['task'] == t and x['rate'] == '100'}
    v = [100 * (d[sx] / d['nocomp'] - 1) for sx, _ in setups]
    ys = [n - 1 - i + (0.5 - k) * 0.38 for i in range(n)]
    ax.barh(ys, v, 0.34, color=col, edgecolor='white', lw=0.8, label=t)
    for y, val in zip(ys, v):
        vv = round(val, 1) + 0.0
        ax.text(max(val, 0) + 0.8, y, "0.0" if vv == 0 else f"{vv:+.1f}", va='center', fontsize=5.8, color=INK)
ax.axvline(0, color='#999999', lw=0.6)
ax.set_yticks(range(n)); ax.set_yticklabels([l for _, l in setups][::-1], fontsize=6.3)
ax.set_xlabel('First-job time vs. no compression (%)', fontsize=7); ax.set_xlim(-2, 60)
ax.xaxis.grid(True, color='#e6e6e6', lw=0.5); ax.set_axisbelow(True); ax.legend(fontsize=6.5, loc='lower right')
fig.tight_layout(); fig.savefig(F + 'fig_s3b_corunner100.pdf'); fig.savefig(F + 'fig_s3b_corunner100.png')
print('done')
