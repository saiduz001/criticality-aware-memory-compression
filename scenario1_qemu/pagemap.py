#!/usr/bin/env python3
"""Print the physical pages (PFNs) a process has in memory, from
/proc/<pid>/maps and /proc/<pid>/pagemap. Needs root.
Output lines: pfn exclusive vaddr mapping"""
import struct, sys
pid = sys.argv[1]
out = sys.stdout
with open(f'/proc/{pid}/maps') as maps, open(f'/proc/{pid}/pagemap', 'rb') as pm:
    for line in maps:
        f = line.split()
        a, b = (int(x, 16) for x in f[0].split('-'))
        name = f[5] if len(f) > 5 else '[anon]'
        if name == '[vsyscall]':
            continue
        pm.seek((a >> 12) * 8)
        data = pm.read(((b - a) >> 12) * 8)
        for i in range(len(data) // 8):
            e = struct.unpack_from('<Q', data, i * 8)[0]
            if (e >> 63) & 1 and not (e >> 62) & 1:        # present, not swapped
                out.write(f"{e & ((1 << 55) - 1)} {(e >> 56) & 1} {a + (i << 12):x} {name}\n")
