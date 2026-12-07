#!/usr/bin/env python3
"""Roda uma análise ngspice várias vezes em paralelo, variando parâmetros.

Uso:
  python3 sweep.py tran_basic.cir duty_p=0.1,0.5,0.9 [duty_m=...] [-j 8]

- Cada combinação de parâmetros vira uma cópia da análise com `.param` no fim
  (vale sobre os `.param` de psu.cir) e roda num processo ngspice separado.
- Uma simulação sozinha não fica mais rápida com mais núcleos (o ngspice só
  paraleliza modelos MOS/BSIM, e o solucionador KLU foi 3x mais lento aqui);
  o ganho vem de rodar várias ao mesmo tempo.
- Imprime uma tabela com os resultados dos `meas` de cada execução.
"""
import argparse
import itertools
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def run(job):
    params, text = job
    lines = [f'.param {k}={v}' for k, v in params]
    body = text.replace('.control', '\n'.join(lines) + '\n.control', 1)
    with tempfile.NamedTemporaryFile('w', suffix='.cir', dir=HERE, delete=False) as f:
        f.write(body)
        path = f.name
    try:
        out = subprocess.run(['ngspice', '-b', path], cwd=HERE, capture_output=True, text=True).stdout
    finally:
        os.unlink(path)
    meas = dict(re.findall(r'^(\w+)\s+=\s+([-+0-9.eE]+)', out, re.M))
    errors = [l for l in out.splitlines() if l.lower().startswith('error')]
    return params, meas, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('analysis')
    ap.add_argument('params', nargs='*', help='nome=v1,v2,...')
    ap.add_argument('-j', type=int, default=os.cpu_count())
    a = ap.parse_args()

    text = open(os.path.join(HERE, a.analysis)).read()
    grid = [[(k, v) for v in vs.split(',')] for k, vs in (p.split('=', 1) for p in a.params)]
    jobs = [(combo, text) for combo in itertools.product(*grid)] or [((), text)]

    with ThreadPoolExecutor(a.j) as pool:
        results = list(pool.map(run, jobs))

    keys = sorted({k for _, m, _ in results for k in m})
    head = [k for k, _ in results[0][0]] + keys
    print('\t'.join(head))
    for params, meas, errors in results:
        row = [v for _, v in params] + [f'{float(meas[k]):.4g}' if k in meas else '-' for k in keys]
        print('\t'.join(row) + ('\tERRO: ' + errors[0] if errors else ''))


if __name__ == '__main__':
    sys.exit(main())
