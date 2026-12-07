#!/usr/bin/env python3
"""Pré-carga de 10k + capacitor em paralelo com o resistor de cima do divisor de realimentação
(Cff em R23 / R25). Critério: margem de fase >= 50 graus com 2,5 A e sem carga externa;
maior |T| em 120 Hz com 2,5 A. Grava tudo em ripple/grade3.txt (ordenado pela margem)."""
import itertools
from concurrent.futures import ProcessPoolExecutor
import malha, psrr

PONTOS = (0.5, 20, 38)
PRE = '\nRpre_p n00012 m50v 10k\nRpre_m p50v n00014 10k'


def textos(cfg, carga):
    cout, rf, cf, cff = cfg
    troc = [f'RR72={rf}', f'RR73={rf}', f'CC28={cf}', f'CC29={cf}', f'CC26={cout}', f'CC27={cout}']
    t = psrr.base('psu_fix.cir', troc, carga=carga) + PRE
    if cff != '0':
        t += f'\nCFFp n00026 n00013 {cff}\nCFFm n00029 n00015 {cff}'
    tm = malha.injeta(t)
    # o Cff faz parte da realimentação: fica do lado do divisor da injeção
    tm = tm.replace('CFFp n00026 n00013', 'CFFp n00026 fbp').replace('CFFm n00029 n00015', 'CFFm n00029 fbm')
    return t, tm


def avalia(cfg):
    res = {}
    for carga in (0, 2.5):
        t, tm = textos(cfg, carga)
        for v in PONTOS:
            dp, dm, _, _ = psrr.ajusta(t, v)
            for lado in 'pm':
                fc, pm, t120 = malha.malha(tm, dp, dm, lado)
                res[(carga, v, lado)] = (pm if pm is not None else -999, t120)
    pmin = min(r[0] for r in res.values())
    pm0 = min(r[0] for k, r in res.items() if k[0] == 0)
    tmin = min(r[1] for k, r in res.items() if k[0] == 2.5)
    return cfg, pmin, pm0, tmin


def main():
    grid = list(itertools.product(['680u', '1000u'], ['150k', '330k'], ['1n', '2.2n'],
                                  ['0', '1n', '4.7n', '10n', '22n', '47n', '100n']))
    with ProcessPoolExecutor(8) as ex:
        out = list(ex.map(avalia, grid))
    out.sort(key=lambda r: (-(r[1] >= 50), -r[3] if r[1] >= 50 else -r[1]))
    with open('ripple/grade3.txt', 'w') as fh:
        fh.write('ok  MFmin(°)  MF s/carga  T120min(dB)  Cout   Rf    Cf    Cff\n')
        for cfg, pmin, pm0, t in out:
            fh.write(f'{"*" if pmin >= 50 else " "}   {pmin:6.0f}   {pm0:8.0f}   {t:9.1f}    '
                     f'{cfg[0]:6s} {cfg[1]:5s} {cfg[2]:5s} {cfg[3]}\n')


if __name__ == '__main__':
    main()
