#!/usr/bin/env python3
"""Confere se um esquemático do Qucs-S tem as mesmas ligações de um circuito SPICE de referência.

Uso: python3 confere.py desenho.sch referencia.cir [--ignora R_on,V_pwm_p,...]

1. Exporta a netlist ngspice pelo próprio Qucs-S (qucs-s -n --ngspice, sem tela).
2. Lê os dois lados para o formato comum {componente: {papel do pino: rede}}.
3. Compara a partição: cada rede vira o conjunto de "componente.pino" ligados a ela.
   Os nomes das redes não importam; os nomes dos componentes têm de coincidir
   (R5 no desenho = RR5 ou R5 na referência).

Sai com código 1 se houver diferença.
"""
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict


def norm_name(n):
    n = n.upper()
    n = re.sub(r'^([RCDQ])\1', r'\1', n)      # RR5 -> R5 (convenção do sdf2spice)
    n = re.sub(r'^RRV', 'RV', n)
    n = re.sub(r'^X(U\d)', r'\1', n)          # XU2A -> U2A
    n = re.sub(r'^X(Q\d)', r'\1', n)          # XQ1 -> Q1
    n = re.sub(r'^X(RL\d)', r'\1', n)
    n = re.sub(r'^X(D\d)', r'\1', n)          # zener de biblioteca
    n = re.sub(r'^B_', '', n)                 # amp-op ideal do Qucs (fonte B)
    return n


def parse(path, qucs):
    comps = {}
    sub = 0
    for raw in open(path, encoding='utf-8', errors='replace'):
        line = raw.strip()
        if line.lower().startswith('.control'):
            sub += 100
            continue
        if line.lower().startswith('.endc'):
            sub -= 100
            continue
        if line.upper().startswith('.SUBCKT'):
            sub += 1
            continue
        if line.upper().startswith('.ENDS'):
            sub -= 1
            continue
        if sub or not line or line[0] in '*.+' or raw[0] in ' \t':
            continue
        f = line.split()
        name, typ = f[0].upper(), f[-1].upper()
        nodes = [n.lower() for n in f[1:]]
        key = norm_name(name)
        m = re.match(r'^(RV\d+)(A|B|_1|_2)$', key)
        if m and name.startswith('R'):                       # trimpot: B-M e M-T
            d = comps.setdefault(m.group(1), {})
            if m.group(2) in ('A', '_1'):
                d['B'], d['M'] = nodes[0], nodes[1]
            else:
                d['M'], d['T'] = nodes[0], nodes[1]
            continue
        if name.startswith('R') or name.startswith('C') or name.startswith('L'):
            if 'POT' in name and re.search(r'_[12]$', name):     # potenciômetro do Qucs
                base, part = key.rsplit('_', 1)
                d = comps.setdefault(base, {})
                if part == '1':
                    d['B'], d['M'] = nodes[0], nodes[1]
                else:
                    d['M'], d['T'] = nodes[0], nodes[1]
                continue
            comps[key] = {'~': tuple(sorted(nodes[:2]))}
        elif name.startswith('D'):
            comps[key] = {'A': nodes[0], 'K': nodes[1]}
        elif name.startswith('Q'):
            comps[key] = {'C': nodes[0], 'B': nodes[1], 'E': nodes[2]}
        elif name.startswith('V') or name.startswith('I'):
            comps[key] = {'+': nodes[0], '-': nodes[1]}
        elif name.startswith('B'):
            m = re.search(r'V\((\w+),(\w+)\)', line, re.I)
            comps[key] = {'O': nodes[0], '+': m.group(1).lower(), '-': m.group(2).lower()}
        elif name.startswith('X'):
            if qucs:
                if 'LM324' in typ:
                    comps[key] = dict(zip(['+', '-', 'V+', 'V-', 'O'], nodes[1:6]))
                elif 'TIP14' in typ:
                    comps[key] = dict(zip(['C', 'B', 'E'], nodes[1:4]))
                elif 'TL431' in typ:
                    comps[key] = dict(zip(['0', '1', '2'], nodes[1:4]))
                elif 'Z_DIODES' in typ:
                    comps[key] = {'K': nodes[1], 'A': nodes[2]}
                elif typ.startswith('SPDT') or 'VT=' in line.upper():
                    comps[key] = dict(zip(['COM', 'NO', 'NC', '+', '-'], nodes[:5]))
                else:
                    comps[key] = {str(i): n for i, n in enumerate(nodes[:-1])}
            else:
                if typ == 'LM324':
                    comps[key] = dict(zip(['+', '-', 'V+', 'V-', 'O'], nodes[:5]))
                elif typ.startswith('TIP14'):
                    comps[key] = dict(zip(['C', 'B', 'E'], nodes[:3]))
                elif typ == 'RELAY12V':
                    d = dict(zip(['-', '+', 'COM', 'NC', 'NO'], nodes[:5]))
                    comps[key] = d
                elif typ == 'OPAMP_IDEAL':
                    comps[key] = dict(zip(['+', '-', 'O'], nodes[:3]))
                else:
                    comps[key] = {str(i): n for i, n in enumerate(nodes[:-1])}
    return comps


def partition(comps, ignore):
    nets = defaultdict(set)
    for c, pins in comps.items():
        if c in ignore:
            continue
        for role, n in pins.items():
            if role == '~':
                for k, nn in enumerate(n):
                    nets[nn].add(f'{c}.~')
            else:
                nets[n].add(f'{c}.{role}')
    gnd = nets.pop('0', set()) | nets.pop('gnd', set())
    parts = {frozenset(v) for v in nets.values()}
    return parts, frozenset(gnd)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    sch, ref = sys.argv[1], sys.argv[2]
    ignore = set()
    if '--ignora' in sys.argv:
        ignore = {norm_name(x) for x in sys.argv[sys.argv.index('--ignora') + 1].split(',')}
    out = tempfile.NamedTemporaryFile(suffix='.cir', delete=False).name
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
    subprocess.run(['qucs-s', '-n', '-i', os.path.abspath(sch), '-o', out, '--ngspice'],
                   env=env, cwd='/tmp', capture_output=True)
    a, b = parse(ref, False), parse(out, True)
    names_a, names_b = set(a) - ignore, set(b) - ignore
    only_a, only_b = sorted(names_a - names_b), sorted(names_b - names_a)
    common = names_a & names_b
    pa, ga = partition({k: a[k] for k in common}, ignore)
    pb, gb = partition({k: b[k] for k in common}, ignore)
    problems = 0
    if only_a:
        problems += 1
        print('só na referência:', ', '.join(only_a))
    if only_b:
        problems += 1
        print('só no desenho:   ', ', '.join(only_b))
    if ga != gb:
        problems += 1
        print('GND difere: ref-só', sorted(ga - gb), ' desenho-só', sorted(gb - ga))
    for p in sorted(pa - pb, key=sorted):
        problems += 1
        print('rede da referência sem igual no desenho:', sorted(p))
    for p in sorted(pb - pa, key=sorted):
        print('   ... no desenho está:', sorted(p))
    print(f'{len(common)} componentes comparados, {problems} diferenças')
    os.unlink(out)
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
