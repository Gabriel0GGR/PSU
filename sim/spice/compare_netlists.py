#!/usr/bin/env python3
"""Compara as ligações do .sch (netlist exportada pelo Qucs-S) com psu.cir (Proteus)."""
import re, sys
sys.path.insert(0, '.')
from sdf2qucs import RENAME

def elements(path, mine):
    out = {}
    for line in open(path):
        if not line.strip() or line[0] in '*.+' or line.startswith(' '):
            continue
        f = line.split()
        name = f[0].upper()
        if mine:
            name = re.sub(r'^([RCDQ])\1', r'\1', name)          # RR5 -> R5
            if name.startswith('RRV'): name = name[1:]
            nodes = [RENAME.get(n, n) for n in f[1:]]
        else:
            nodes = f[1:]
        if name.startswith('R') or name.startswith('C'):
            out[name] = sorted(nodes[:2])
        elif name.startswith('D') or name.startswith('Q'):
            out[name] = nodes[:3] if name.startswith('Q') else nodes[:2]
        elif name.startswith('XU') or name.startswith('XQ'):
            out[name] = nodes[1:6] if not mine and name.startswith('XU') else (nodes[1:4] if not mine else nodes[:5] if name.startswith('XU') else nodes[:3])
        elif name.startswith('B_U6') or name.startswith('XU6'):
            pass
    return out

a = elements(sys.argv[1], True)    # psu.cir
b = elements(sys.argv[2], False)   # export do Qucs-S
diff = 0
for k in sorted(set(a) | set(b)):
    if k.startswith('XRL') or k.startswith('XU6'):
        continue
    if a.get(k) != b.get(k):
        diff += 1
        print(f'{k}: proteus={a.get(k)} qucs={b.get(k)}')
print(f'{len(a)} elementos comparados, {diff} diferenças')
