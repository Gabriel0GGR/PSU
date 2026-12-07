#!/usr/bin/env python3
"""Ganho de malha das duas malhas de tensão (injeção de Middlebrook), segundos por ponto.

  python3 malha.py [--trocas REF=val ...] [--extra "linha spice" ...] [--v 0.5 5 20 38]

Injeta 1 V AC entre a saída e o resistor de cima do divisor de realimentação
(R23 no +, R25 no -) e mede T = -V(saída)/V(lado do divisor). Mostra, por ponto de operação:
cruzamento (|T| = 1), margem de fase e |T| em 120 Hz. Carga de 2,5 A, PWM pela média.
"""
import argparse, math, os, re, subprocess, tempfile
from psrr import base, ajusta
HERE = os.path.dirname(os.path.abspath(__file__))


def injeta(texto):
    out = []
    for l in texto.split('\n'):
        f = l.split()
        if f[:1] == ['RR23']:
            l = 'RR23 n00026 fbp ' + f[3]
        if f[:1] == ['RR25']:
            l = 'RR25 n00029 fbm ' + f[3]
        out.append(l)
    out += ['Vinjp fbp n00013 DC 0 AC {injp}', 'Vinjm fbm n00015 DC 0 AC {injm}']
    return '\n'.join(out)


def malha(texto, dp, dm, lado):
    injp, injm = (1, 0) if lado == 'p' else (0, 1)
    out_n, fb_n = ('n00013', 'fbp') if lado == 'p' else ('n00015', 'fbm')
    cir = f"""* malha
{texto}
.option rshunt=1e12
.param duty_p={dp} duty_m={dm} on_level=5 acp=0 acm=0 injp={injp} injm={injm}
.control
op
ac dec 40 1 1e6
let t = -v({out_n})/v({fb_n})
wrdata {{arq}} mag(t) ph(t)
.endc
.end
"""
    with tempfile.NamedTemporaryFile('w', suffix='.txt', dir=HERE, delete=False) as fd:
        dat = fd.name
    cir = cir.replace('{arq}', dat)
    with tempfile.NamedTemporaryFile('w', suffix='.cir', dir=HERE, delete=False) as fh:
        fh.write(cir)
        p = fh.name
    subprocess.run(['ngspice', '-b', p], cwd=HERE, capture_output=True, text=True)
    rows = [list(map(float, l.split())) for l in open(dat) if l.strip()]
    os.unlink(p); os.unlink(dat)
    f = [r[0] for r in rows]; mag = [r[1] for r in rows]; ph = [math.degrees(r[3]) for r in rows]
    # desenrola a fase
    for i in range(1, len(ph)):
        while ph[i] - ph[i - 1] > 180: ph[i] -= 360
        while ph[i] - ph[i - 1] < -180: ph[i] += 360
    t120 = next(20 * math.log10(m) for fr, m in zip(f, mag) if fr >= 120)
    fc = pm = None
    for i in range(1, len(f)):
        if mag[i - 1] >= 1 > mag[i]:
            fc = f[i]; pm = 180 + ph[i]
            while pm > 180: pm -= 360
            while pm < -180: pm += 360
            break
    return fc, pm, t120


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--trocas', nargs='*', default=[])
    ap.add_argument('--extra', nargs='*', default=[])
    ap.add_argument('--v', nargs='*', type=float, default=[0.5, 5, 20, 38])
    a = ap.parse_args()
    texto = base('psu_fix.cir', a.trocas) + '\n' + '\n'.join(a.extra)
    tm = injeta(texto)
    print('alvo   | +: cruz.(Hz) MF(°)  T120(dB) | -: cruz.(Hz) MF(°)  T120(dB)')
    for alvo in a.v:
        dp, dm, vp, vm = ajusta(texto, alvo)
        r = [malha(tm, dp, dm, l) for l in 'pm']
        fmt = lambda x: f'{x[0] or 0:9.0f}  {x[1] if x[1] is not None else float("nan"):5.0f}  {x[2]:7.1f}'
        print(f'{alvo:5.1f}  | {fmt(r[0])}  | {fmt(r[1])}')


if __name__ == '__main__':
    main()
