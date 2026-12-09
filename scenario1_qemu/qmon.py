#!/usr/bin/env python3
"""Send one command to the QEMU human monitor on /tmp/qmon.sock and wait
until it has finished (the monitor prompt comes back)."""
import socket, sys
s = socket.socket(socket.AF_UNIX)
s.connect('/tmp/qmon.sock')
s.settimeout(1800)
def until_prompt():
    buf = b''
    while not buf.rstrip().endswith(b'(qemu)'):
        d = s.recv(4096)
        if not d:
            break
        buf += d
    return buf
until_prompt()
s.sendall((sys.argv[1] + '\n').encode())
print(until_prompt().decode(errors='replace').replace('(qemu)', '').strip())
