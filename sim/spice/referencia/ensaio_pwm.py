#!/usr/bin/env python3
"""Referência única com a carga real: dois buffers (BUF125) chaveando a 4,88 kHz nos filtros do PWM.

  python3 referencia/ensaio_pwm.py

Lado +: filtro R1 1k / C3 4,7u / R57 1k / C8 4,7u sem carga DC (entrada + do amp. de erro).
Lado -: o mesmo filtro + R79 1,5k / C30 4,7u / R67 1,5k até o terra virtual do U2:D.
Mede, depois de acomodar: média e pico a pico da referência para combinações de duty, e a
mudança da média quando só o duty do OUTRO canal muda (o que apareceria no AREF / na saída).
"""
import os, re, subprocess, tempfile, sys
AQUI = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(AQUI, '..', 'models.lib')

BASE = """Rb p12 k 3.3k
XU k 0 ref TL431D
Q1 p12 k vref Q2N2222
Re vref 0 1k
R75 vref ref 6.49k
R76 ref 0 10k
Cc k nrc 100n
Rc nrc ref 10k
C7 vref 0 100n
C32 vref nc 100u
Rc32 nc 0 5m
"""
REF = {
    'escolhida: Re 1k, Cc 100n+10k, 100u cerâmico': BASE,
    'idem com 47u (100u cerâmico perde capacitância em 4 V)': BASE.replace('C32 vref nc 100u', 'C32 vref nc 47u'),
    'hoje: TL431 + 470 ohm do 5 V': """R74 vcc vref 470
XU vref 0 ref TL431D
R75 vref ref 6.49k
R76 ref 0 10k
C7 vref 0 100n
""",
}
CARGA = """Vp12 p12 0 DC 12
Vcc vcc 0 DC 5
Raref vref 0 32k
Vpp pp 0 PULSE(0 5 0 20n 20n {tp} 204.8u)
Vpm pm 0 PULSE(0 5 0 20n 20n {tm} 204.8u)
XBp pp bp vref BUF125
XBm pm bm vref BUF125
R1 bp f1 1k
C3 f1 0 4.7u
R57 f1 cvp 1k
C8 cvp 0 4.7u
R2 bm f2 1k
C4 f2 0 4.7u
R60 f2 cvm 1k
C10 cvm 0 4.7u
R79 cvm f3 1.5k
C30 f3 0 4.7u
R67 f3 0 1.5k
"""


def roda(ref, dp, dm):
    T = 204.8e-6
    cir = f"""* referência com os buffers do PWM
.include {MODELS}
{ref}
{CARGA.format(tp=max(dp*T, 1e-9), tm=max(dm*T, 1e-9))}
.option rshunt=1e12
.ic v(vref)=4.11 v(k)=4.8
.control
tran 1u 120m 80m
meas tran vmed avg v(vref) from=100m to=120m
meas tran vpp pp v(vref) from=100m to=120m
meas tran cvp avg v(cvp) from=100m to=120m
.endc
.end
"""
    with tempfile.NamedTemporaryFile('w', suffix='.cir', dir=AQUI, delete=False) as fh:
        fh.write(cir)
        nome = fh.name
    out = subprocess.run(['ngspice', '-b', nome], capture_output=True, text=True, cwd=AQUI).stdout
    os.unlink(nome)
    g = lambda k: float(re.search(rf'^{k}\s*=\s*([-+0-9.eE]+)', out, re.M).group(1))
    return g('vmed'), g('vpp'), g('cvp')


DUTIES = ((0.5, 0.1), (0.5, 0.5), (0.5, 0.9), (0.1, 0.5), (0.9, 0.5))
for nome, ref in REF.items():
    print(f'\n{nome}')
    print('  duty+  duty-   Vref média   ripple pp   CV+ (ideal = duty x Vref)')
    res = {}
    for dp, dm in DUTIES:
        v, pp, cvp = roda(ref, dp, dm)
        res[(dp, dm)] = (v, cvp)
        print(f'  {dp:4.1f}   {dm:4.1f}   {v:9.5f} V  {1e3*pp:7.3f} mV  {cvp:8.5f} V  '
              f'(erro {1e6*(cvp/(dp*v)-1):+6.0f} ppm)')
    a, b = res[(0.5, 0.1)], res[(0.5, 0.9)]
    print(f'  duty- de 10 para 90 % muda a Vref em {1e6*(b[0]-a[0]):+.0f} uV e o CV+ em {1e6*(b[1]-a[1]):+.0f} uV '
          f'({1e6*(b[1]/a[1]-1):+.0f} ppm)')
