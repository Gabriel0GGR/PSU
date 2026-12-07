#!/usr/bin/env python3
"""Busca em grade da compensação (ganho de malha + rejeição), em paralelo.
Critério: margem de fase >= 45 graus em todos os pontos, maior |T| em 120 Hz."""
import itertools, sys
from concurrent.futures import ProcessPoolExecutor
import malha, psrr

PONTOS = (0.5, 20, 38)


def avalia(cfg):
    cout, c5, rf, cf = cfg
    trocas = ['RR67=3.0k', 'RR72=1e12', 'RR73=1e12', f'CC5={c5}', f'CC11={c5}']
    extra = [f'Cout_p n00013 ncop {cout}', 'Rcop ncop 0 0.05', f'Cout_m nconm n00015 {cout}', 'Rcom nconm 0 0.05',
             f'RZ72 n00031 nz72 {rf}', f'CZ72 nz72 n00026 {cf}', f'RZ73 n00033 nz73 {rf}', f'CZ73 nz73 n00029 {cf}']
    texto = psrr.base('psu_fix.cir', trocas) + '\n' + '\n'.join(extra)
    tm = malha.injeta(texto)
    res = []
    for v in PONTOS:
        dp, dm, _, _ = psrr.ajusta(texto, v)
        for lado in 'pm':
            fc, pm, t120 = malha.malha(tm, dp, dm, lado)
            res.append((v, lado, fc or 0, pm if pm is not None else -999, t120))
    return cfg, res


GRADES = {
    'larga': (['470u', '1000u'], ['220p', '2.2n'], ['100k', '330k', '1meg'], ['1n', '10n']),
    'fina': (['330u', '470u', '680u'], ['100p', '220p', '470p'], ['68k', '100k', '150k', '220k'], ['470p', '1n', '2.2n']),
}


def main():
    nome = sys.argv[1] if len(sys.argv) > 1 else 'larga'
    corte = 50 if nome == 'fina' else 45
    grid = list(itertools.product(*GRADES[nome]))
    with ProcessPoolExecutor(8) as ex:
        out = list(ex.map(avalia, grid))
    rows = []
    for cfg, res in out:
        pmin = min(r[3] for r in res)
        tmin = min(r[4] for r in res)
        fcmax = max(r[2] for r in res)
        rows.append((pmin >= corte, tmin, pmin, fcmax, cfg))
    rows.sort(key=lambda r: (not r[0], -r[1]))
    print('ok  T120min(dB)  MFmin(°)  cruz.max(Hz)  Cout   C5/C11  Rf     Cf')
    for ok, t, p, fc, (a, b, c, d) in rows[:15]:
        print(f'{"*" if ok else " "}   {t:8.1f}    {p:7.0f}    {fc:9.0f}   {a:6s} {b:6s} {c:6s} {d}')


if __name__ == '__main__':
    main()

