#!/usr/bin/env python3
"""Margem de fase e rejeição de 120 Hz para várias cargas (AC no ponto de operação)."""
import malha, psrr

def texto_carga(tipo):
    if tipo.endswith('A'):
        return psrr.base('psu_fix.cir', [], carga=float(tipo[:-1]))
    t = psrr.base('psu_fix.cir', [], carga=0)
    if tipo.startswith('R'):          # resistor de carga
        r = tipo[1:]
        t += f'\nRLp n00112 0 {r}\nRLm 0 n00113 {r}'
    if tipo.startswith('C'):          # carga capacitiva (eletrolítico) + 1 A
        c = tipo[1:]
        t = psrr.base('psu_fix.cir', [], carga=1.0)
        t += f'\nCLp n00112 nclp {c}\nRclp nclp 0 0.05\nCLm nclm n00113 {c}\nRclm nclm 0 0.05'
    return t

print('carga        alvo | + cruz(Hz) MF(°) | - cruz(Hz) MF(°) | ripple120 +   -')
for tipo in ('0A', '0.01A', '1A', '2.5A', '3A', 'R16', 'C2200u', 'C10000u'):
    texto = texto_carga(tipo)
    tm = malha.injeta(texto)
    for alvo in (5, 20):
        dp, dm, _, _ = psrr.ajusta(texto, alvo)
        a, b = (malha.malha(tm, dp, dm, l) for l in 'pm')
        rp = float(psrr.roda(texto, dp, dm, 1, 0)['vdb(n00013)']); rm = float(psrr.roda(texto, dp, dm, 0, 1)['vdb(n00015)'])
        f = lambda x: f'{x[0] or 0:8.0f} {x[1] if x[1] is not None else float("nan"):5.0f}'
        print(f'{tipo:10s} {alvo:5.1f} | {f(a)} | {f(b)} | {700*10**(rp/20):6.3f} {700*10**(rm/20):6.3f} mV')
