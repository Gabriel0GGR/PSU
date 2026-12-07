#!/usr/bin/env python3
"""Compensação robusta: margem de fase >= 50 graus sem carga (só pré-carga de 10k ao trilho
oposto) e com 2,5 A; maximiza |T| em 120 Hz com 2,5 A."""
import itertools, sys
from concurrent.futures import ProcessPoolExecutor
import malha, psrr

PONTOS = (0.5, 20, 38)
PRE = '\nRpre_p n00012 m50v 10k\nRpre_m p50v n00014 10k'


def texto(cfg, carga):
    cout, c5, rf, cf = cfg
    troc = [f'CC5={c5}', f'CC11={c5}', f'RR72={rf}', f'RR73={rf}', f'CC28={cf}', f'CC29={cf}',
            f'CC26={cout}', f'CC27={cout}']
    return psrr.base('psu_fix.cir', troc, carga=carga) + PRE


def avalia(cfg):
    res = {}
    for carga in (0, 2.5):
        t = texto(cfg, carga)
        tm = malha.injeta(t)
        for v in PONTOS:
            dp, dm, _, _ = psrr.ajusta(t, v)
            for lado in 'pm':
                fc, pm, t120 = malha.malha(tm, dp, dm, lado)
                res[(carga, v, lado)] = (pm if pm is not None else -999, t120)
    pmin = min(r[0] for r in res.values())
    tmin = min(r[1] for k, r in res.items() if k[0] == 2.5)
    pm0 = min(r[0] for k, r in res.items() if k[0] == 0)
    return cfg, pmin, pm0, tmin


def main():
    grid = list(itertools.product(['330u', '680u', '1000u', '2200u'], ['100p', '1n', '10n'],
                                  ['47k', '100k', '150k', '330k'], ['1n', '2.2n', '4.7n', '10n']))
    with ProcessPoolExecutor(8) as ex:
        out = list(ex.map(avalia, grid))
    out.sort(key=lambda r: (-r[1], -r[3]))
    print('ok  MFmin(°)  MF s/carga  T120min(dB)  Cout   C5/C11  Rf    Cf')
    for cfg, pmin, pm0, t in out:
        print(f'{"*" if pmin >= 50 else " "}   {pmin:6.0f}   {pm0:8.0f}   {t:9.1f}    {cfg[0]:6s} {cfg[1]:6s} {cfg[2]:5s} {cfg[3]}')


if __name__ == '__main__':
    main()
