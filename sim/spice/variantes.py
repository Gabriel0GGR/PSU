#!/usr/bin/env python3
"""Roda variantes de um circuito em paralelo, cada uma com trocas de valor e linhas extras.

Uso (de dentro de sim/spice):
  python3 variantes.py tran_fix.cir psu_fix.cir \\
      base \\
      "c5_10u:CC5=10u" \\
      "cf10n:+CCF n00031 n00026 10n" \\
      "misto:CC5=470n;+CCF n00031 n00026 10n"

Cada variante: nome:item;item  com item = REF=valor (troca o 4º campo da linha REF)
ou +linha (acrescenta). Os arquivos vão para var_<data-hora>/ e a tabela dos .meas sai no fim.
"""
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def make(circ_lines, spec):
    lines = list(circ_lines)
    for item in filter(None, spec.split(';')):
        if item.startswith('+'):
            lines.append(item[1:])
        else:
            ref, val = item.split('=', 1)
            for i, l in enumerate(lines):
                f = l.split()
                if f[:1] == [ref]:
                    f[3] = val
                    lines[i] = ' '.join(f)
                    break
            else:
                raise SystemExit(f'{ref} não encontrado')
    return '\n'.join(lines) + '\n'


def run(path):
    out = subprocess.run(['ngspice', '-b', path], cwd=HERE, capture_output=True, text=True).stdout
    return dict(re.findall(r'^(\w+)\s+=\s+([-+0-9.eE]+)', out, re.M))


def main():
    analysis, circuit, *variants = sys.argv[1:]
    folder = os.path.join(HERE, 'var_' + time.strftime('%Y%m%d_%H%M%S'))
    os.makedirs(folder)
    circ = open(os.path.join(HERE, circuit)).read().rstrip('\n').split('\n')
    ana = open(os.path.join(HERE, analysis)).read()
    jobs = []
    for v in variants:
        name, _, spec = v.partition(':')
        c = os.path.join(folder, f'{name}.cir')
        open(c, 'w').write(make(circ, spec))
        t = os.path.join(folder, f't_{name}.cir')
        open(t, 'w').write(re.sub(rf'^\.include\s+{re.escape(circuit)}', f'.include {c}', ana, flags=re.M))
        jobs.append((name, t))
    with ThreadPoolExecutor(len(jobs)) as pool:
        res = dict(zip([n for n, _ in jobs], pool.map(run, [t for _, t in jobs])))
    keys = sorted({k for m in res.values() for k in m})
    print('variante\t' + '\t'.join(keys))
    for n, m in res.items():
        print(n + '\t' + '\t'.join(f'{float(m[k]):.4g}' if k in m else '-' for k in keys))
    print(f'arquivos em {folder}')


if __name__ == '__main__':
    main()
