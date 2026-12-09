#!/usr/bin/env python3
"""gem5 patch v2.1 (apply on top of v2): record the largest critical and
non-critical DRAM read latency as plain scalars (critReadMax, ncReadMax),
because gem5 histograms do not print their maximum value."""
import os, sys
root = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else '~/gem5/src')

def edit(rel, pairs):
    p = os.path.join(root, rel); s = open(p).read()
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) >= 1, (rel, old[:60], s.count(old))
        s = s.replace(old, new)
    open(p, 'w').write(s); print('patched', rel)

edit('mem/mem_ctrl.hh', [(
'''        statistics::Histogram ncReadLat;
''',
'''        statistics::Histogram ncReadLat;
        statistics::Scalar critReadMax;
        statistics::Scalar ncReadMax;
''')])

edit('mem/mem_ctrl.cc', [
('''    if (isCritical(pkt))
        stats.critReadLat.sample(lat_ns);
    else
        stats.ncReadLat.sample(lat_ns);
''',
'''    if (isCritical(pkt)) {
        stats.critReadLat.sample(lat_ns);
        if (lat_ns > stats.critReadMax.value())
            stats.critReadMax = lat_ns;
    } else {
        stats.ncReadLat.sample(lat_ns);
        if (lat_ns > stats.ncReadMax.value())
            stats.ncReadMax = lat_ns;
    }
'''),
('''    ADD_STAT(ncReadLat, statistics::units::Count::get(),
             "Latency of non-critical DRAM reads at the controller (ns)"),
''',
'''    ADD_STAT(ncReadLat, statistics::units::Count::get(),
             "Latency of non-critical DRAM reads at the controller (ns)"),
    ADD_STAT(critReadMax, statistics::units::Count::get(),
             "Largest critical DRAM read latency at the controller (ns)"),
    ADD_STAT(ncReadMax, statistics::units::Count::get(),
             "Largest non-critical DRAM read latency at the controller (ns)"),
''')])
print('patch v2.1 done')
