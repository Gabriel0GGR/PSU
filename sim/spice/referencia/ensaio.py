#!/usr/bin/env python3
"""Ensaio da referência única (AREF + alimentação dos buffers do PWM): TL431 + NPN.

  python3 referencia/ensaio.py

Para cada variante mede: tensão DC, variação com a carga (0 -> 2 mA, o que os dois filtros do PWM
puxam no pior caso), com o +12 V (12 -> 11 V) e com o 5 V, margem de fase da malha do TL431
(injeção de Middlebrook entre a saída e o divisor) e a resposta a um degrau de carga.
Usa o TL431D (models.lib), que tem o polo interno do TL431; o TL431 do circuito é estático.
"""
import math, os, re, subprocess, sys, tempfile
AQUI = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(AQUI, '..', 'models.lib')

# saída "vref"; carga do ADC (AREF ~32k); "iload" é a carga dos buffers
NPN = """Vp12 p12 0 DC {v12} AC {ac12}
Vcc vcc 0 DC {v5}
Rb p12 k {rb}
XU k 0 ref TL431D
Q1 {col} k vref Q2N2222
R75 vfb ref 6.49k
R76 ref 0 10k
Vinj vfb vref DC 0 AC {inj}
C7 vref 0 100n
C32 vref nc 10u
Rc32 nc 0 5m
Raref vref 0 32k
"""
VARIANTES = {
    'NPN, Rb 3,3k do 12 V, sem compensação':   (NPN, dict(rb='3.3k', col='p12'), ''),
    'NPN, Rb 1k do 5 V (seu desenho)':         (NPN.replace('Rb p12 k', 'Rb vcc k'), dict(rb='1k', col='vcc'), ''),
    '+ 100n do REF ao GND':                    (NPN, dict(rb='3.3k', col='p12'), 'Cx ref 0 100n'),
    '+ 100n em paralelo com R75':              (NPN, dict(rb='3.3k', col='p12'), 'Cx vfb ref 100n'),
    'Cc 10n catodo->REF':                      (NPN, dict(rb='3.3k', col='p12'), 'Cc k ref 10n'),
    'Cc 47n catodo->REF':                      (NPN, dict(rb='3.3k', col='p12'), 'Cc k ref 47n'),
    'Cc 100n catodo->REF':                     (NPN, dict(rb='3.3k', col='p12'), 'Cc k ref 100n'),
    'Cc 100n + 1k catodo->REF':                (NPN, dict(rb='3.3k', col='p12'), 'Cc k nrc 100n\nRc nrc ref 1k'),
    'Cc 47n + 4,7k catodo->REF':               (NPN, dict(rb='3.3k', col='p12'), 'Cc k nrc 47n\nRc nrc ref 4.7k'),
    'Cc 47n+4,7k, 100u cerâmico':              (NPN.replace('C32 vref nc 10u', 'C32 vref nc 100u'), dict(rb='3.3k', col='p12'), 'Cc k nrc 47n\nRc nrc ref 4.7k'),
    'Cc 47n+4,7k, 10u + 100u eletrolítico':    (NPN, dict(rb='3.3k', col='p12'), 'Cc k nrc 47n\nRc nrc ref 4.7k\nC33 vref nd 100u\nRc33 nd 0 0.3'),
    'Cc 100n+4,7k, 100u cerâmico':             (NPN.replace('C32 vref nc 10u', 'C32 vref nc 100u'), dict(rb='3.3k', col='p12'), 'Cc k nrc 100n\nRc nrc ref 4.7k'),
    'Re 1k, 100u, sem Cc':                     (NPN.replace('C32 vref nc 10u', 'C32 vref nc 100u'), dict(rb='3.3k', col='p12'), 'Re vref 0 1k'),
    'Re 1k, 100u, Cc 10n':                     (NPN.replace('C32 vref nc 10u', 'C32 vref nc 100u'), dict(rb='3.3k', col='p12'), 'Re vref 0 1k\nCc k ref 10n'),
    'Re 1k, 100u, Cc 47n+4,7k':                (NPN.replace('C32 vref nc 10u', 'C32 vref nc 100u'), dict(rb='3.3k', col='p12'), 'Re vref 0 1k\nCc k nrc 47n\nRc nrc ref 4.7k'),
    'Re 1k, 100u, Cc 100n+10k':                (NPN.replace('C32 vref nc 10u', 'C32 vref nc 100u'), dict(rb='3.3k', col='p12'), 'Re vref 0 1k\nCc k nrc 100n\nRc nrc ref 10k'),
    'Re 1k, 100u, Cc 220n+4,7k':               (NPN.replace('C32 vref nc 10u', 'C32 vref nc 100u'), dict(rb='3.3k', col='p12'), 'Re vref 0 1k\nCc k nrc 220n\nRc nrc ref 4.7k'),
    'Re 1k, 100u eletr. 0,3R, sem Cc':         (NPN.replace('C32 vref nc 10u', 'C32 vref nc 100u').replace('Rc32 nc 0 5m', 'Rc32 nc 0 0.3'), dict(rb='3.3k', col='p12'), 'Re vref 0 1k'),
    'Re 1k, 100u eletr. 0,3R, Cc 10n':         (NPN.replace('C32 vref nc 10u', 'C32 vref nc 100u').replace('Rc32 nc 0 5m', 'Rc32 nc 0 0.3'), dict(rb='3.3k', col='p12'), 'Re vref 0 1k\nCc k ref 10n'),
    'Cc 47n+10k, 100u cerâmico':               (NPN.replace('C32 vref nc 10u', 'C32 vref nc 100u'), dict(rb='3.3k', col='p12'), 'Cc k nrc 47n\nRc nrc ref 10k'),
}
# hoje: TL431 em paralelo, 470 ohm do 5 V (sem NPN)
ATUAL = """Vp12 p12 0 DC {v12} AC {ac12}
Vcc vcc 0 DC {v5}
R74 vcc vref 470
XU vref 0 ref TL431D
R75 vfb ref 6.49k
R76 ref 0 10k
Vinj vfb vref DC 0 AC {inj}
C7 vref 0 100n
Raref vref 0 32k
"""
VARIANTES['hoje: TL431 + 470 ohm do 5 V'] = (ATUAL, {}, '')


def roda(corpo, extra, analise, **p):
    par = dict(v12=12, v5=5, ac12=0, inj=0, iload='DC 0')
    par.update(p)
    txt = corpo.format(**par)
    cir = f"""* ensaio da referência
.include {MODELS}
{txt}
{extra}
Iload vref 0 {par['iload']}
.option rshunt=1e12
.control
{analise}
.endc
.end
"""
    with tempfile.NamedTemporaryFile('w', suffix='.cir', dir=AQUI, delete=False) as fh:
        fh.write(cir)
        nome = fh.name
    out = subprocess.run(['ngspice', '-b', nome], capture_output=True, text=True, cwd=AQUI).stdout
    os.unlink(nome)
    return out


def vdc(corpo, extra, **p):
    out = roda(corpo, extra, 'op\nprint v(vref)', **p)
    m = re.search(r'v\(vref\)\s*=\s*([-+0-9.eE]+)', out)
    return float(m.group(1)) if m else float('nan')


def margem(corpo, extra, opts):
    arq = os.path.join(AQUI, '_malha.txt')
    roda(corpo, extra, f'op\nac dec 50 10 100meg\nlet t = -v(vref)/v(vfb)\nwrdata {arq} mag(t) ph(t)', inj=1, **opts)
    pts = []
    for l in open(arq):
        f = l.split()
        if len(f) >= 4:
            pts.append((float(f[0]), float(f[1]), float(f[3])))
    os.unlink(arq)
    for (f0, m0, p0), (f1, m1, p1) in zip(pts, pts[1:]):
        if m0 >= 1 > m1:
            fase = p0 * 180 / math.pi
            return f1, 180 + ((fase + 180) % 360 - 180), 20 * math.log10(pts[0][1])
    return float('nan'), float('nan'), 20 * math.log10(pts[0][1])


def degrau(corpo, extra, opts):
    arq = os.path.join(AQUI, '_degrau.txt')
    roda(corpo, extra, f'tran 0.2u 2m\nwrdata {arq} v(vref)', iload='PULSE(0 2m 1m 1u 1u 1 2)', **opts)
    t, v = [], []
    for l in open(arq):
        f = l.split()
        if len(f) >= 2:
            t.append(float(f[0])); v.append(float(f[1]))
    os.unlink(arq)
    antes = [x for tt, x in zip(t, v) if 0.8e-3 < tt < 1e-3]
    depois = [x for tt, x in zip(t, v) if tt > 1e-3]
    v0 = sum(antes) / len(antes)
    vf = sum(depois[-50:]) / 50
    pico = min(depois) - v0
    # oscila? conta cruzamentos do valor final depois do degrau
    cruz = sum(1 for a, b in zip(depois, depois[1:]) if (a - vf) * (b - vf) < 0)
    return pico, vf - v0, cruz


print(f'{"variante":38s} {"Vref":>7s} {"carga 2mA":>10s} {"12V-1V":>9s} {"5V-0.25V":>9s} '
      f'{"cruza":>8s} {"margem":>7s} {"T(DC)":>6s} {"pico degrau":>11s} {"cruz.":>5s}')
for nome, (corpo, opts, extra) in VARIANTES.items():
    if len(sys.argv) > 1 and not any(k in nome for k in sys.argv[1:]):
        continue
    v0 = vdc(corpo, extra, **opts)
    vl = vdc(corpo, extra, iload='DC 2m', **opts)
    v12 = vdc(corpo, extra, v12=11, **opts)
    v5 = vdc(corpo, extra, v5=4.75, **opts)
    fc, pm, t0 = margem(corpo, extra, opts)
    pico, deriva, cruz = degrau(corpo, extra, opts)
    print(f'{nome:38s} {v0:7.4f} {1e6*(vl-v0):8.0f}uV {1e6*(v12-v0):7.0f}uV {1e6*(v5-v0):7.0f}uV '
          f'{fc/1e3:6.1f}k {pm:6.0f}° {t0:5.0f}dB {1e3*pico:9.2f}mV {cruz:5d}')
