#!/usr/bin/env python3
"""Ripple da saída em toda a faixa (método em METODO_RIPPLE.md).

  python3 ripple.py rodar [--de 0.5] [--ate 47] [--passo 0.5] [--carga 2.5] [--tempo 0.3] [-j N]
  python3 ripple.py resumo

Resultados vão para ripple/resultados.csv (uma linha por ponto, gravada ao terminar;
pontos já feitos são pulados ao rodar de novo).
"""
import argparse
import csv
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'ripple')
CSV = os.path.join(OUT, 'resultados.csv')   # trocado por --nome
FIELDS = ['alvo', 'duty', 'carga', 'v_p', 'pp_p_mV', 'deriva_p_mV', 'i_p', 'eamp_p',
          'v_m', 'pp_m_mV', 'deriva_m_mV', 'i_m', 'eamp_m', 'segundos',
          'trilho_p_min', 'trilho_m_max', 'p12', 'vcc_pp_mV']
REAIS = ('Vp12v', 'Vm12v', 'Vp50v', 'Vm50v', 'Vvcc')


def circuito(carga, trocas=(), nome='base', fonte=None, extra=()):
    """psu_fix.cir com as cargas de 16 ohm trocadas por carga de corrente constante
    e as trocas de valor pedidas (REF=valor)."""
    src = os.path.join(HERE, 'psu_fix.cir')
    novos = dict(t.split('=', 1) for t in trocas)
    novos.update({'RR52': '1e9', 'RR53': '1e9'})
    lines = []
    for l in open(src).read().split('\n'):
        f = l.split()
        if fonte and f and f[0] in REAIS:
            continue                      # fontes ideais saem; entra o módulo de entrada
        if f and f[0] in novos:
            f[3] = novos[f[0]]
            l = ' '.join(f)
        lines.append(l)
    # carga: + tira corrente do nó COM do RL1; - injeta no COM do RL2
    lines.append(f'Bload_p n00112 0 I = {carga}*tanh(max(V(n00112),0)/0.05)')
    lines.append(f'Bload_m 0 n00113 I = {carga}*tanh(max(-V(n00113),0)/0.05)')
    lines += list(extra)
    if fonte:
        lines.append(f'.include {os.path.join(HERE, "fonte_entrada.lib")}')
        lines.append(f'Xpot p50v m50v 0 FONTE_POTENCIA {fonte["pot"]}')
        lines.append(f'Xctl p12v m12v vcc 0 FONTE_CONTROLE {fonte["ctl"]}')
        lines.append(f'Ivcc vcc 0 {fonte["ivcc"]}')   # ATmega + LCD (luz de fundo)
    dst = os.path.join(OUT, f'psu_{nome}_carga_{carga}.cir')
    open(dst, 'w').write('\n'.join(lines) + '\n')
    return dst


def duty_para(v):
    return min(max((v + 0.23) / 48.6, 0.001), 0.999)


def um_ponto(alvo, carga, circ, tempo, janela=0.02, real=False):
    d = duty_para(alvo)
    t1, t2, t3 = tempo - 2 * janela, tempo - janela, tempo
    # com o módulo de entrada a partida a frio (trilhos em 0 V) não converge no LM324:
    # começa com os filtros carregados perto do regime
    salvar = 'v(p50v) v(m50v) v(p12v) v(vcc)' if real else ''
    # e com os filtros do PWM na média (5 V x duty): o ponto de operação já sai perto do
    # regime e bastam ~0,15 s simulados em vez de 0,6 s
    vc = 5 * d
    ic = ('.ic v(p50v)=42 v(m50v)=-42 v(xctl.in_p)=14 v(xctl.in_m)=-14 '
          f'v(p12v)=12 v(m12v)=-12 v(vcc)=5 v(ctrl_p)={vc:.4f} v(n00141)={vc:.4f} '
          f'v(ctrl_m)={vc:.4f} v(n00151)={vc:.4f}\n') if real else ''
    extra = '''meas tran trp MIN v(p50v) from={t2} to={t3}
meas tran trm MAX v(m50v) from={t2} to={t3}
meas tran p12 AVG v(p12v) from={t2} to={t3}
meas tran vccpp PP v(vcc) from={t2} to={t3}
'''.format(t2=t2, t3=t3) if real else ''
    texto = f"""* ripple: alvo {alvo} V, duty {d:.5f}, carga {carga} A
.include {circ}
.option rshunt=1e12 reltol=1e-3
{ic}.param duty_p={d} duty_m={d} on_level=5
.tran 2u {tempo} 0 5u
* só os sinais medidos (guardar todos os nós passa de 4 GB por simulação)
.save v(n00013) v(n00015) v(n00112) v(n00031) v(n00033) {salvar}
.control
run
meas tran v_p AVG v(n00013) from={t2} to={t3}
meas tran pp_p PP v(n00013) from={t2} to={t3}
meas tran a_p AVG v(n00013) from={t1} to={t2}
meas tran i_p AVG v(n00112) from={t2} to={t3}
meas tran eamp_p AVG v(n00031) from={t2} to={t3}
meas tran v_m AVG v(n00015) from={t2} to={t3}
meas tran pp_m PP v(n00015) from={t2} to={t3}
meas tran a_m AVG v(n00015) from={t1} to={t2}
meas tran eamp_m AVG v(n00033) from={t2} to={t3}
{extra}.endc
.end
"""
    path = os.path.join(OUT, f'p_{os.path.basename(circ)}_{alvo:g}.cir')
    open(path, 'w').write(texto)
    t0 = time.time()
    out = subprocess.run(['ngspice', '-b', path], cwd=HERE, capture_output=True, text=True).stdout
    m = {k: float(v) for k, v in re.findall(r'^(\w+)\s+=\s+([-+0-9.eE]+)', out, re.M)}
    os.unlink(path)
    if 'v_p' not in m:
        return None
    return {
        'alvo': alvo, 'duty': round(d, 5), 'carga': carga,
        'v_p': round(m['v_p'], 4), 'pp_p_mV': round(m['pp_p'] * 1e3, 3),
        'deriva_p_mV': round((m['v_p'] - m['a_p']) * 1e3, 3), 'i_p': carga,
        'eamp_p': round(m['eamp_p'], 3),
        'v_m': round(m['v_m'], 4), 'pp_m_mV': round(m['pp_m'] * 1e3, 3),
        'deriva_m_mV': round((m['v_m'] - m['a_m']) * 1e3, 3), 'i_m': carga,
        'eamp_m': round(m['eamp_m'], 3), 'segundos': round(time.time() - t0, 1),
        'trilho_p_min': round(m.get('trp', float('nan')), 3),
        'trilho_m_max': round(m.get('trm', float('nan')), 3),
        'p12': round(m.get('p12', float('nan')), 3),
        'vcc_pp_mV': round(m.get('vccpp', float('nan')) * 1e3, 3),
    }


def feitos():
    if not os.path.exists(CSV):
        return set()
    return {(float(r['alvo']), float(r['carga'])) for r in csv.DictReader(open(CSV))}


def rodar(a):
    os.makedirs(OUT, exist_ok=True)
    fonte = None
    if a.fonte_real:
        fonte = dict(pot=a.pot, ctl=a.ctl, ivcc=a.ivcc)
    circ = circuito(a.carga, a.troca, a.nome, fonte, a.extra)
    n = int(round((a.ate - a.de) / a.passo)) + 1
    alvos = a.pontos or [round(a.de + i * a.passo, 3) for i in range(n)]
    ja = feitos()
    falta = [v for v in alvos if (v, a.carga) not in ja]
    print(f'{len(alvos)} pontos, {len(alvos) - len(falta)} já feitos, {len(falta)} a rodar, {a.j} em paralelo')
    novo = not os.path.exists(CSV)
    with open(CSV, 'a', newline='') as fh, ThreadPoolExecutor(a.j) as pool:
        w = csv.DictWriter(fh, FIELDS)
        if novo:
            w.writeheader()
        futs = {pool.submit(um_ponto, v, a.carga, circ, a.tempo, a.janela, bool(fonte)): v for v in falta}
        t0 = time.time()
        for k, f in enumerate(as_completed(futs), 1):
            r = f.result()
            if r is None:
                print(f'  {futs[f]} V: simulação falhou')
                continue
            w.writerow(r)
            fh.flush()
            print(f'  [{k}/{len(falta)}] {r["alvo"]:5.1f} V: +{r["v_p"]:.3f} V {r["pp_p_mV"]:.3f} mV | '
                  f'{r["v_m"]:.3f} V {r["pp_m_mV"]:.3f} mV  ({time.time() - t0:.0f} s)', flush=True)


args_resumo_curto = False


def resumo(_):
    rows = sorted(csv.DictReader(open(CSV)), key=lambda r: float(r['alvo']))
    print('alvo   V+       pp+(mV) der+   V-       pp-(mV) der-   eamp+  eamp-  trilho+min  +12')
    for r in rows:
        if args_resumo_curto:
            continue
        print(f"{float(r['alvo']):5.1f} {float(r['v_p']):8.3f} {float(r['pp_p_mV']):7.3f} {float(r['deriva_p_mV']):6.2f} "
              f"{float(r['v_m']):8.3f} {float(r['pp_m_mV']):7.3f} {float(r['deriva_m_mV']):6.2f} "
              f"{float(r['eamp_p']):6.2f} {float(r['eamp_m']):6.2f}  {r.get('trilho_p_min') or '-':>8}  {r.get('p12') or '-'}")
    for lado in ('p', 'm'):
        pp = [float(r[f'pp_{lado}_mV']) for r in rows]
        der = [abs(float(r[f'deriva_{lado}_mV'])) for r in rows]
        pior = max(range(len(rows)), key=lambda i: pp[i])
        nome = '+' if lado == 'p' else '-'
        print(f'\nsaída {nome}: {len(rows)} pontos | < 1 mV: {sum(x < 1 for x in pp)} | < 5 mV: {sum(x < 5 for x in pp)} | '
              f'pior: {pp[pior]:.3f} mV em {rows[pior]["alvo"]} V | não assentou (>1 mV): {sum(d > 1 for d in der)}')
        ruins = [f"{r['alvo']} V ({float(r[f'pp_{lado}_mV']):.2f} mV)" for r in rows if float(r[f'pp_{lado}_mV']) >= 5]
        if ruins:
            print('  FALHA (>= 5 mV): ' + ', '.join(ruins))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('acao', choices=['rodar', 'resumo'])
    ap.add_argument('--de', type=float, default=0.5)
    ap.add_argument('--ate', type=float, default=47)
    ap.add_argument('--passo', type=float, default=0.5)
    ap.add_argument('--carga', type=float, default=2.5)
    ap.add_argument('--tempo', type=float, default=0.3)
    ap.add_argument('-j', type=int, default=os.cpu_count())
    ap.add_argument('--troca', nargs='*', default=[], help='REF=valor no circuito (ex.: CC3=2.2u)')
    ap.add_argument('--extra', nargs='*', default=[], help='linhas SPICE a acrescentar ao circuito')
    ap.add_argument('--nome', default='resultados', help='nome do conjunto (ripple/<nome>.csv)')
    ap.add_argument('--pontos', nargs='*', type=float, help='tensões-alvo específicas')
    ap.add_argument('--janela', type=float, default=0.02, help='janela de medida (s); com fonte real use 0.05')
    ap.add_argument('--fonte-real', action='store_true', help='usa o módulo de entrada (fonte_entrada.lib)')
    ap.add_argument('--pot', default='VP=50 RW=0.5', help='parâmetros do trafo de potência')
    ap.add_argument('--ctl', default='VP=16 RW=3', help='parâmetros do trafo de controle')
    ap.add_argument('--ivcc', default='0.1', help='carga no 5 V (A)')
    a = ap.parse_args()
    global CSV
    CSV = os.path.join(OUT, f'{a.nome}.csv')
    (rodar if a.acao == 'rodar' else resumo)(a)


if __name__ == '__main__':
    main()
