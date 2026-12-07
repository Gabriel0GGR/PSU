#!/usr/bin/env python3
"""Medida de corrente sem trimpot: pior caso do descasamento do divisor do shunt.

  python3 corrente_pior_caso.py [--desc 0.0005]

Muda R8 (lado +) e R16 (lado -) em +-desc (descasamento de razão da rede) e mede a tensão nas
entradas C+ / C- do ADC sem carga e com 3 A, em várias tensões de saída. Precisa ficar acima de 0 V
(o ADC não lê negativo) e abaixo do AREF com 3 A em 45 V.
"""
import argparse, os, re, subprocess, tempfile
import psrr
AQUI = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument('--desc', type=float, default=0.0005)
a = ap.parse_args()


def mede(trocas, carga, alvo):
    texto = psrr.base('psu_fix.cir', trocas, carga=carga)
    dp, dm, vp, vm = psrr.ajusta(texto, alvo)
    cir = f"""* corrente
{texto}
.option rshunt=1e12
.param duty_p={dp} duty_m={dm} on_level=5 acp=0 acm=0
.control
op
print v(n00013) v(n00015) v(c_p) v(c_m) v(n00086)
.endc
.end
"""
    with tempfile.NamedTemporaryFile('w', suffix='.cir', dir=AQUI, delete=False) as fh:
        fh.write(cir); p = fh.name
    out = subprocess.run(['ngspice', '-b', p], capture_output=True, text=True, cwd=AQUI).stdout
    os.unlink(p)
    v = dict(re.findall(r'^v\((\w+)\)\s*=\s*([-+0-9.eE]+)', out, re.M))
    return {k: float(x) for k, x in v.items()}


print(f'descasamento de razão: +-{100*a.desc:.3f} %   (AREF ~4,10 V)')
print('caso          carga   alvo    Vout+    C+ (V)    Vout-     C- (V)')
for nome, s in (('nominal', 0), ('+desc', +1), ('-desc', -1)):
    tr = [f'RR8={47e3*(1+s*a.desc):.2f}', f'RR16={47e3*(1+s*a.desc):.2f}']
    for carga in (0, 3.0):
        for alvo in (0.5, 20, 45):
            v = mede(tr, carga, alvo)
            print(f'{nome:12s} {carga:4.1f} A {alvo:5.1f}  {v["n00013"]:7.3f}  {v["c_p"]:7.4f}  {v["n00015"]:8.3f}  {v["c_m"]:8.4f}')
