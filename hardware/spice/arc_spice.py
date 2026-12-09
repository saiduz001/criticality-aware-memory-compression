#!/usr/bin/env python3
"""Temperature check of a critical path with SPICE (IHP SG13G2, PSP 103 via OSDI).

Reads the critical path that OpenROAD/OpenSTA reported at the slow corner
(1.08 V, 125 C), and simulates every cell arc on that path on its own in
ngspice: the real cell netlist, the input slew and the load capacitance that
STA reported, and side inputs set so that the arc is sensitised with the same
edge directions as in STA. Each arc is simulated at several temperatures.

Outputs: <out>.csv (one row per arc) and <out>.txt (summary):
  - SPICE at 125 C against STA at 125 C (checks the method),
  - path delay at each temperature, estimated as STA delay x SPICE ratio
    (T / 125 C) per arc, wires and setup scaled by the path's mean ratio,
  - the same path summed from SPICE alone.
"""
import argparse, itertools, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ap = argparse.ArgumentParser()
ap.add_argument('--rpt', required=True, help='OpenROAD log with report_checks -fields {input_pins ...}')
ap.add_argument('--lib', required=True, help='liberty file used by STA (slow 1.08 V 125 C)')
ap.add_argument('--cells', required=True, help='sg13g2_stdcell.spice')
ap.add_argument('--models', required=True, help='libs.tech/ngspice/models directory')
ap.add_argument('--osdi', default='', help='psp103.osdi (empty: models need no OSDI)')
ap.add_argument('--corner', default='mos_ss')
ap.add_argument('--vdd', type=float, default=1.08)
ap.add_argument('--temps', default='-40,25,125,150')
ap.add_argument('--ref', type=float, default=125.0, help='temperature of the STA library')
ap.add_argument('--ngspice', default='ngspice')
ap.add_argument('--jobs', type=int, default=6)
ap.add_argument('--out', required=True)
a = ap.parse_args()
TEMPS = [float(t) for t in a.temps.split(',')]
VDD = a.vdd

# ---------------- path report ----------------
def parse_report(path):
    txt = open(path).read()
    i = txt.find('Startpoint:')
    if i < 0: sys.exit('no path report (Startpoint) in ' + path)
    sec = txt[i:]
    end = sec.find('data arrival time')
    body, rest = sec[:end], sec[end:]
    pins = []
    for ln in body.splitlines():
        m = re.match(r'^\s*([\d.\s-]*?)\s*([\^v])\s+(\S+)/(\S+)\s+\((\S+)\)\s*$', ln)
        if not m: continue
        nums = [float(x) for x in m.group(1).split()]
        d = dict(edge=m.group(2), inst=m.group(3), pin=m.group(4), cell=m.group(5))
        if len(nums) >= 5: d.update(fanout=nums[-5], cap=nums[-4], slew=nums[-3], delay=nums[-2], time=nums[-1])
        elif len(nums) == 4: d.update(cap=nums[-4], slew=nums[-3], delay=nums[-2], time=nums[-1])
        elif len(nums) == 3: d.update(slew=nums[-3], delay=nums[-2], time=nums[-1])
        elif len(nums) == 2: d.update(slew=0.0, delay=nums[-2], time=nums[-1])
        else: continue
        pins.append(d)
    m = re.search(r'(-?[\d.]+)\s+(-?[\d.]+)\s+library setup time', rest)
    setup = -float(m.group(1)) if m else 0.0
    m = re.search(r'([\d.]+)\s+data arrival time', sec)
    arrival = float(m.group(1)) if m else pins[-1]['time']
    return pins, setup, arrival

pins, SETUP, ARRIVAL = parse_report(a.rpt)
arcs, wires = [], []
for p, q in zip(pins, pins[1:]):
    if p['inst'] == q['inst'] and p['pin'] != q['pin']:   # input pin -> output pin of one cell
        arcs.append(dict(inst=p['inst'], cell=p['cell'], ipin=p['pin'], opin=q['pin'],
                         iedge=p['edge'], oedge=q['edge'], slew=p['slew'],
                         load=q.get('cap', 0.0), sta=q['delay']))
    else:                                 # output pin -> next input pin: wire
        wires.append(q['delay'])
if not arcs: sys.exit('no cell arcs found; was report_checks run with -fields {input_pins ...}?')

# ---------------- liberty ----------------
def lib_cells(path, names):
    txt = open(path).read(); out = {}
    for name in names:
        m = re.search(r'\bcell\s*\(\s*"?' + re.escape(name) + r'"?\s*\)\s*\{', txt)
        if not m: sys.exit('cell not in liberty: ' + name)
        k, depth = m.end(), 1
        while depth:
            depth += {'{': 1, '}': -1}.get(txt[k], 0); k += 1
        block = txt[m.end():k]
        pins = {}
        for pm in re.finditer(r'\bpin\s*\(\s*"?(\w+)"?\s*\)\s*\{', block):
            j, dd = pm.end(), 1
            while dd:
                dd += {'{': 1, '}': -1}.get(block[j], 0); j += 1
            pb = block[pm.end():j]
            # keep only the pin's own attributes (outside nested groups)
            top, lvl = [], 0
            for ch in pb:
                if ch == '{': lvl += 1
                elif ch == '}': lvl -= 1
                elif lvl == 0: top.append(ch)
            top = ''.join(top)
            fm = re.search(r'function\s*:\s*"([^"]+)"', top)
            cm = re.search(r'\bcapacitance\s*:\s*([\d.eE+-]+)', top)
            dm = re.search(r'direction\s*:\s*"?(\w+)', top)
            pins[pm.group(1)] = dict(func=fm.group(1) if fm else None,
                                     cap=float(cm.group(1)) if cm else 0.0,
                                     dir=dm.group(1) if dm else '')
        out[name] = pins
    return out

LIB = lib_cells(a.lib, sorted({x['cell'] for x in arcs}))

def subckt_pins(path):
    d = {}
    for ln in open(path):
        if ln.lower().startswith('.subckt'):
            t = ln.split(); d[t[1]] = t[2:]
    return d
SUB = subckt_pins(a.cells)

def evalf(func, env):
    e = func.replace('!', ' not ').replace("'", '')
    e = e.replace('*', ' and ').replace('&', ' and ').replace('+', ' or ').replace('|', ' or ')
    e = e.replace('^', ' != ')
    for k in sorted(env, key=len, reverse=True):
        e = re.sub(r'\b' + k + r'\b', str(bool(env[k])), e)
    return bool(eval(e))

def sensitise(arc):
    """Side-input values that make the output follow the path input with the
    edge directions STA reported."""
    pins = LIB[arc['cell']]; func = pins[arc['opin']]['func']
    ins = [p for p, v in pins.items() if v['dir'] == 'input' and p != arc['ipin']]
    want_same = (arc['iedge'] == arc['oedge'])
    for vals in itertools.product([0, 1], repeat=len(ins)):
        env = dict(zip(ins, vals))
        lo = evalf(func, {**env, arc['ipin']: 0}); hi = evalf(func, {**env, arc['ipin']: 1})
        if lo != hi and ((hi and not lo) == want_same):
            return env
    return None

# ---------------- ngspice decks ----------------
HEAD = """.lib '{models}/cornerMOSlv.lib' {corner}
.include '{cells}'
.temp {T}
"""
OSDI = ".control\npre_osdi '{osdi}'\n.endc\n"

def deck_head(arc, T):
    # the first line of a SPICE deck is always its title, so the OSDI block comes after it
    s = '* ' + arc['inst'] + '\n'
    if a.osdi: s += OSDI.format(osdi=a.osdi)
    return s + HEAD.format(models=a.models, corner=a.corner, cells=a.cells, T=T)

def deck_comb(arc, T):
    env = sensitise(arc)
    if env is None: return None
    sp = SUB[arc['cell']]
    ramp = max(arc['slew'], 0.005) / 0.6          # 20-80 % slew -> 0-100 % ramp (ns)
    rise = arc['iedge'] == '^'
    v0, v1 = (0, VDD) if rise else (VDD, 0)
    t0 = 0.5
    nodes = []
    for p in sp:
        if p == 'VDD': nodes.append('vdd')
        elif p == 'VSS': nodes.append('0')
        elif p == arc['ipin']: nodes.append('in')
        elif p == arc['opin']: nodes.append('out')
        elif p in env: nodes.append('vdd' if env[p] else '0')
        else: nodes.append('n_' + p)              # other outputs left open
    cap = max(arc['load'], 1e-4)
    s = deck_head(arc, T)
    s += f"Vdd vdd 0 {VDD}\n"
    s += f"Vin in 0 PWL(0 {v0} {t0}n {v0} {t0 + ramp:.5f}n {v1})\n"
    s += f"X1 {' '.join(nodes)} {arc['cell']}\n"
    s += f"Cl out 0 {cap}p\n"
    s += f".tran 2p {t0 + ramp + 3:.3f}n\n"
    oe = 'rise' if arc['oedge'] == '^' else 'fall'
    ie = 'rise' if rise else 'fall'
    s += f".meas tran tin when v(in)={VDD/2} {ie}=1\n"
    s += f".meas tran tout when v(out)={VDD/2} {oe}=1\n"
    s += ".meas tran dly param='tout-tin'\n.end\n"
    return s

def deck_ff(arc, T):
    """CLK -> Q arc of a flip-flop: capture the old value at 1 ns, the new one at 4 ns."""
    sp = SUB[arc['cell']]
    qrise = arc['oedge'] == '^'
    d0, d1 = (0, VDD) if qrise else (VDD, 0)
    ck = 0.02
    nodes = []
    for p in sp:
        if p == 'VDD': nodes.append('vdd')
        elif p == 'VSS': nodes.append('0')
        elif p == 'CLK': nodes.append('clk')
        elif p == 'D': nodes.append('d')
        elif p == arc['opin']: nodes.append('out')
        elif p in ('RESET_B', 'SET_B', 'RN', 'SN'): nodes.append('vdd')
        else: nodes.append('n_' + p)
    cap = max(arc['load'], 1e-4)
    s = deck_head(arc, T)
    s += f"Vdd vdd 0 {VDD}\n"
    s += f"Vd d 0 PWL(0 {d0} 2.5n {d0} 2.55n {d1})\n"
    s += (f"Vck clk 0 PWL(0 0 1n 0 {1+ck}n {VDD} 2n {VDD} {2+ck}n 0 4n 0 {4+ck}n {VDD})\n")
    s += f"X1 {' '.join(nodes)} {arc['cell']}\nCl out 0 {cap}p\n.tran 2p 7n\n"
    oe = 'rise' if qrise else 'fall'
    s += f".meas tran tin when v(clk)={VDD/2} rise=1 td=3n\n"
    s += f".meas tran tout when v(out)={VDD/2} {oe}=1 td=3n\n"
    s += ".meas tran dly param='tout-tin'\n.end\n"
    return s

def deck(i, T):
    arc = arcs[i]
    return deck_ff(arc, T) if arc['ipin'] == 'CLK' else deck_comb(arc, T)

def run(job):
    i, T = job; arc = arcs[i]
    is_ff = arc['ipin'] == 'CLK'
    s = deck_ff(arc, T) if is_ff else deck_comb(arc, T)
    if s is None: return i, T, None, 'not sensitisable'
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, 'arc.sp'); open(f, 'w').write(s)
        # one thread per ngspice: its OpenMP threads spin and stall when many runs share the CPU
        open(os.path.join(td, '.spiceinit'), 'w').write('set num_threads=1\n')
        try:
            r = subprocess.run([a.ngspice, '-b', f], capture_output=True, text=True, cwd=td, timeout=600, stdin=subprocess.DEVNULL,
                               env={**os.environ, 'OMP_NUM_THREADS': '1', 'OMP_WAIT_POLICY': 'PASSIVE', 'GOMP_SPINCOUNT': '0'})
        except subprocess.TimeoutExpired:
            return i, T, None, 'ngspice timed out'
    m = re.search(r'^\s*dly\s*=\s*([-\d.eE+]+)', r.stdout, re.M)
    if not m:
        err = (r.stdout + r.stderr).strip().splitlines()
        return i, T, None, ' | '.join(err[-3:])
    return i, T, float(m.group(1)) * 1e9, ''

import json, time
from concurrent.futures import as_completed
cache_f = a.out + '.cache.jsonl'
res, errs = {}, []
if os.path.exists(cache_f):
    for ln in open(cache_f):
        c = json.loads(ln)
        if c['inst'] == arcs[c['i']]['inst'] and c['d'] is not None:
            res[(c['i'], c['T'])] = c['d']
jobs = [(i, T) for i in range(len(arcs)) for T in TEMPS if (i, T) not in res]
print(f'{len(res)} results from an earlier run, {len(jobs)} simulations to do', flush=True)
def timed(job):
    t = time.time(); r = run(job); return r + (time.time() - t,)
with ThreadPoolExecutor(a.jobs) as ex, open(cache_f, 'a') as cf:
    futs = [ex.submit(timed, j) for j in jobs]
    for k, f in enumerate(as_completed(futs), 1):
        i, T, d, e, dt = f.result()
        res[(i, T)] = d
        cf.write(json.dumps(dict(i=i, inst=arcs[i]['inst'], T=T, d=d)) + '\n'); cf.flush()
        if e: errs.append(f"{arcs[i]['inst']} ({arcs[i]['cell']}) T={T}: {e}")
        print(f"[{k}/{len(jobs)}] {arcs[i]['inst']} {arcs[i]['cell']} T={T:g}: "
              f"{'%.4f ns' % d if d is not None else 'FAILED (' + e[:60] + ')'}  ({dt:.0f} s)", flush=True)
for i in range(len(arcs)):
    for T in TEMPS:
        res.setdefault((i, T), None)

ok = [i for i in range(len(arcs)) if all(res[(i, T)] for T in TEMPS)]
with open(a.out + '.csv', 'w') as f:
    f.write('inst,cell,in,out,in_edge,out_edge,slew_ns,load_pF,sta_ns,' +
            ','.join(f'spice_{T:g}C_ns' for T in TEMPS) + '\n')
    for i, x in enumerate(arcs):
        f.write(f"{x['inst']},{x['cell']},{x['ipin']},{x['opin']},{x['iedge']},{x['oedge']},"
                f"{x['slew']},{x['load']},{x['sta']}," +
                ','.join('' if res[(i, T)] is None else f'{res[(i, T)]:.5f}' for T in TEMPS) + '\n')

L = []
L.append(f'path report: {a.rpt}')
L.append(f'corner: {a.corner}, VDD = {VDD} V, STA library at {a.ref:g} C')
L.append(f'cell arcs on path: {len(arcs)}, simulated at all temperatures: {len(ok)}, wires: {len(wires)}')
sta_cells = sum(x['sta'] for x in arcs); sta_wires = sum(wires)
L.append(f'STA at {a.ref:g} C: cells {sta_cells:.3f} ns + wires {sta_wires:.3f} ns = arrival {ARRIVAL:.3f} ns; setup {SETUP:.3f} ns; '
         f'minimum period {ARRIVAL + SETUP:.3f} ns')
if a.ref in TEMPS and ok:
    s_ref = sum(res[(i, a.ref)] for i in ok); t_ref = sum(arcs[i]['sta'] for i in ok)
    dev = [abs(res[(i, a.ref)] / arcs[i]['sta'] - 1) for i in ok if arcs[i]['sta'] > 0]
    L.append(f'check at {a.ref:g} C: SPICE {s_ref:.3f} ns vs STA {t_ref:.3f} ns for the same arcs '
             f'({100 * (s_ref / t_ref - 1):+.1f} %), median per-arc difference {100 * sorted(dev)[len(dev)//2]:.1f} %')
    L.append('')
    L.append(f"{'T (C)':>6} {'mean ratio':>10} {'arrival (ns)':>13} {'setup (ns)':>10} {'min period (ns)':>15} {'SPICE-only arrival (ns)':>23}")
    for T in TEMPS:
        r = {i: res[(i, T)] / res[(i, a.ref)] for i in ok}
        mean_r = sum(res[(i, T)] for i in ok) / sum(res[(i, a.ref)] for i in ok)
        arr = sum(arcs[i]['sta'] * (r[i] if i in r else mean_r) for i in range(len(arcs))) + sta_wires * mean_r
        su = SETUP * mean_r
        spice_only = sum(res[(i, T)] for i in ok) + sum(arcs[i]['sta'] * mean_r for i in range(len(arcs)) if i not in r) + sta_wires * mean_r
        L.append(f'{T:>6g} {mean_r:>10.4f} {arr:>13.3f} {su:>10.3f} {arr + su:>15.3f} {spice_only:>23.3f}')
if errs:
    L.append(''); L.append(f'{len(errs)} failed simulations (first 10):'); L += errs[:10]
open(a.out + '.txt', 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))
