#!/usr/bin/env python3
"""Circuito inteiro (psu_fix.cir) com o PWM chaveando de verdade nos buffers U8 e a referência
TL431 + NPN (modelo TL431D, com o polo interno), carga de 2,5 A nas duas saídas.

  python3 referencia/completo_pwm.py [-j 6]

Casos: ponto base (~30 V), duty do OUTRO canal mudado (diafonia pela referência), 5 V (7805) 5 %
abaixo e +12 V 1 V abaixo. Mede nos últimos 20 ms: média e ripple pico a pico das saídas, e média
e ripple da VREF (= AREF). Resultados em referencia/completo_pwm.txt.
"""
import argparse, os, re, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
AQUI = os.path.dirname(os.path.abspath(__file__))
SPICE = os.path.dirname(AQUI)

DP, DM = 30 / 46.7, 30 / 47.3          # ~30 V nas duas saídas (fundos de escala do PWM)
CASOS = {
    'base (~30 V, 2,5 A)':          dict(dp=DP, dm=DM),
    'duty- 63 -> 20 %':             dict(dp=DP, dm=0.20),
    'duty+ 64 -> 20 %':             dict(dp=0.20, dm=DM),
    '5 V do 7805 em 4,75 V':        dict(dp=DP, dm=DM, v5=4.75),
    '+12 V em 11 V':                dict(dp=DP, dm=DM, v12=11),
}


def texto(p):
    out = []
    for l in open(os.path.join(SPICE, 'psu_fix.cir')).read().split('\n'):
        f = l.split()
        if f[:1] in (['XRL1'], ['XRL2']):
            c1, c2, com, nc, no = f[1:6]
            l = f'R{f[0]}_bob {c1} {c2} 240\nR{f[0]}_na {com} {no} 0.1'
        elif f[:1] in (['RR52'], ['RR53']):
            f[3] = '1e9'
            l = ' '.join(f)
        elif f[:1] == ['XU7']:
            l = l.replace(' TL431', ' TL431D')
        elif f[:1] == ['Vvcc']:
            l = f'Vvcc vcc 0 DC {p.get("v5", 5)}'
        elif f[:1] == ['Vp12v']:
            l = f'Vp12v p12v 0 DC {p.get("v12", 12)}'
        elif f[:1] == ['.param']:
            l = f'.param duty_p={p["dp"]} duty_m={p["dm"]} fpwm=4882.8 on_level=5'
        out.append(l)
    out.append('Bload_p n00112 0 I = 2.5*tanh(max(V(n00112),0)/0.05)')
    out.append('Bload_m 0 n00113 I = 2.5*tanh(max(-V(n00113),0)/0.05)')
    return '\n'.join(out)


def roda(nome, p):
    cir = f"""* completo com PWM real: {nome}
{texto(p)}
.option rshunt=1e12 reltol=1e-4
.control
tran 1u 260m 200m
meas tran vp avg v(n00013) from=240m to=260m
meas tran vm avg v(n00015) from=240m to=260m
meas tran ppp pp v(n00013) from=240m to=260m
meas tran ppm pp v(n00015) from=240m to=260m
meas tran vr avg v(n00086) from=240m to=260m
meas tran ppr pp v(n00086) from=240m to=260m
.endc
.end
"""
    with tempfile.NamedTemporaryFile('w', suffix='.cir', dir=SPICE, delete=False) as fh:
        fh.write(cir)
        arq = fh.name
    out = subprocess.run(['ngspice', '-b', arq], capture_output=True, text=True, cwd=SPICE).stdout
    os.unlink(arq)
    g = lambda k: float(re.search(rf'^{k}\s*=\s*([-+0-9.eE]+)', out, re.M).group(1))
    return {k: g(k) for k in ('vp', 'vm', 'ppp', 'ppm', 'vr', 'ppr')}


ap = argparse.ArgumentParser()
ap.add_argument('-j', type=int, default=len(CASOS))
a = ap.parse_args()
with ThreadPoolExecutor(a.j) as ex:
    res = dict(zip(CASOS, ex.map(lambda kv: roda(*kv), CASOS.items())))
b = res['base (~30 V, 2,5 A)']
linhas = ['caso                        Vout+ (V)  ripple+   Vout- (V)  ripple-   VREF (V)  ripple VREF   dV+ / dV- / dVREF vs base']
for nome, r in res.items():
    linhas.append(f'{nome:26s} {r["vp"]:9.4f} {1e3*r["ppp"]:6.3f}mV {r["vm"]:9.4f} {1e3*r["ppm"]:6.3f}mV '
                  f'{r["vr"]:8.5f} {1e3*r["ppr"]:7.3f}mV   '
                  f'{1e3*(r["vp"]-b["vp"]):+7.2f} / {1e3*(r["vm"]-b["vm"]):+7.2f} mV / {1e6*(r["vr"]-b["vr"]):+5.0f} uV')
txt = '\n'.join(linhas)
open(os.path.join(AQUI, 'completo_pwm.txt'), 'w').write(txt + '\n')
print(txt)
