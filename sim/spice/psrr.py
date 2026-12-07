#!/usr/bin/env python3
"""Rejeição do ripple do trilho (análise AC no ponto de operação, segundos por ponto).

  python3 psrr.py [psu_fix.cir] [--trocas REF=val ...] [--v 5 20 35]

Monta o circuito com: PWM trocado pela média (5 V x duty, válido em 120 Hz: o filtro do PWM
corta bem antes), carga de corrente constante de 2,5 A, relés fechados, e uma fonte AC de 1 V
em série com cada trilho de potência (+50 e -50, uma de cada vez). Mede quanto da variação do
trilho aparece na saída do mesmo canal em 120 Hz: |Vout/Vtrilho| em dB (mais negativo = melhor).
O duty de cada canal é ajustado por bisseção na tensão DC alvo (canal + e - separados).
"""
import argparse, math, os, re, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))


def base(circ, trocas, carga=2.5):
    novos = dict(t.split('=', 1) for t in trocas)
    novos.update({'RR52': '1e9', 'RR53': '1e9'})
    out = []
    for l in open(os.path.join(HERE, circ)).read().split('\n'):
        f = l.split()
        if f and f[0] in novos:
            f[3] = novos[f[0]]
            l = ' '.join(f)
        if f[:1] == ['Vpwm_p']:
            l = 'Vpwm_p pwm_p_src 0 DC {5*duty_p}'
        if f[:1] == ['Vpwm_m']:
            l = 'Vpwm_m pwm_m_src 0 DC {5*duty_m}'
        if f[:1] == ['Vp50v']:
            l = 'Vp50v p50v 0 DC 42 AC {acp}'
        if f[:1] == ['Vm50v']:
            l = 'Vm50v m50v 0 DC -42 AC {acm}'
        if f[:1] in (['XRL1'], ['XRL2']):
            # relé fechado como resistores: a chave do ngspice (SW) não fica no estado do ponto
            # de operação na análise AC (o contato NF aparecia fechado e punha ~0,2 ohm de AC na saída)
            c1, c2, com, nc, no = f[1:6]
            l = f'R{f[0]}_bob {c1} {c2} 240\nR{f[0]}_na {com} {no} 0.1'
        out.append(l)
    out.append(f'Bload_p n00112 0 I = {carga}*tanh(max(V(n00112),0)/0.05)')
    out.append(f'Bload_m 0 n00113 I = {carga}*tanh(max(-V(n00113),0)/0.05)')
    return '\n'.join(out)


def roda(texto, dp, dm, acp, acm):
    cir = f"""* psrr
{texto}
.option rshunt=1e12
.param duty_p={dp} duty_m={dm} on_level=5 acp={acp} acm={acm}
.control
op
print v(n00013) v(n00015)
ac lin 1 120 120
print vdb(n00013) vdb(n00015)
.endc
.end
"""
    with tempfile.NamedTemporaryFile('w', suffix='.cir', dir=HERE, delete=False) as fh:
        fh.write(cir)
        p = fh.name
    out = subprocess.run(['ngspice', '-b', p], cwd=HERE, capture_output=True, text=True).stdout
    os.unlink(p)
    v = dict(re.findall(r'^(v\(n000\d\d\)|vdb\(n000\d\d\))\s*=\s*([-+0-9.eE]+)', out, re.M))
    return v


def ajusta(texto, alvo):
    """Bisseção do duty de cada canal até a saída DC bater com o alvo."""
    lo_p = lo_m = 0.0
    hi_p = hi_m = 1.0
    for _ in range(14):
        dp, dm = (lo_p + hi_p) / 2, (lo_m + hi_m) / 2
        v = roda(texto, dp, dm, 0, 0)
        vp, vm = float(v['v(n00013)']), -float(v['v(n00015)'])
        lo_p, hi_p = (dp, hi_p) if vp < alvo else (lo_p, dp)
        lo_m, hi_m = (dm, hi_m) if vm < alvo else (lo_m, dm)
    return dp, dm, vp, -vm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('circ', nargs='?', default='psu_fix.cir')
    ap.add_argument('--trocas', nargs='*', default=[])
    ap.add_argument('--v', nargs='*', type=float, default=[1, 5, 10, 20, 30, 35, 38])
    a = ap.parse_args()
    texto = base(a.circ, a.trocas)
    print('alvo   duty+   V+       PSRR+(dB)  ripple+ p/0,7Vpp   duty-   V-        PSRR-(dB)  ripple- p/0,7Vpp')
    for alvo in a.v:
        dp, dm, vp, vm = ajusta(texto, alvo)
        rp = float(roda(texto, dp, dm, 1, 0)['vdb(n00013)'])
        rm = float(roda(texto, dp, dm, 0, 1)['vdb(n00015)'])
        mv = lambda db: 700 * 10 ** (db / 20)
        print(f'{alvo:5.1f}  {dp:.4f}  {vp:7.3f}  {rp:8.1f}   {mv(rp):8.2f} mV        {dm:.4f}  {vm:8.3f}  {rm:8.1f}   {mv(rm):8.2f} mV')


if __name__ == '__main__':
    main()
