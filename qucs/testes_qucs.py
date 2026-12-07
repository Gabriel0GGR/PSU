#!/usr/bin/env python3
"""Testes do circuito analógico no próprio Qucs-S (tela virtual :77).

  python3 testes_qucs.py [nome ...]      (sem nomes: todos os casos)

Para cada caso: copia "PSU - controle.sch" para simulacoes/teste_<nome>.sch mudando só o duty
dos PWM (V_pwm_p / V_pwm_m) e as cargas R52 / R53, abre no Qucs-S, aperta F2 (o Qucs-S roda o
ngspice), espera o arquivo de dados do Qucs-S, fotografa a tela (simulacoes/teste_<nome>.png) e
lê os resultados do próprio .dat.ngspice: tensão média nos últimos 50 ms, ripple pico a pico
nos últimos 20 ms e corrente na carga. Resumo em simulacoes/resumo.txt.

Saída esperada: |V| ~ 47 V x duty (ganho 11,4 sobre CV = 4,11 V x duty: buffer U8 na VREF), igual com e sem carga.
"""
import os
import re
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(AQUI, 'simulacoes')
VTELA = os.path.join(AQUI, '..', '.claude', 'skills', 'desenho-qucs', 'scripts', 'vtela.py')
BASE = os.path.join(AQUI, 'PSU - controle.sch')
PERIODO_US = 204.8                       # 20 MHz / 4096
SEM_CARGA = '1 GOhm'
RAMPA = 0.8                              # s, duty de 0 a 100 % no esquema completo                     # relé fechado, nada ligado (só a pré-carga de 1 k)

# nome: (tensão pedida nas duas saídas, carga em ohms ou None)
CASOS = {
    '12V_sem_carga': (12.0, None),
    '12V_2.5A': (12.0, 12.0 / 2.5),
    '30V_sem_carga': (30.0, None),
    '30V_2.5A': (30.0, 30.0 / 2.5),
    '38V_2.5A': (38.0, 38.0 / 2.5),
    '2V_2.5A': (2.0, 2.0 / 2.5),
}


def variante(nome, volts, carga):
    s = open(BASE, encoding='utf-8').read()
    duty = volts / 47.0
    th, tl = duty * PERIODO_US, (1 - duty) * PERIODO_US
    for fonte in ('V_pwm_p', 'V_pwm_m'):
        s, n = re.subn(rf'(<Vrect {fonte} [^>]*?"5 V" 1 )"[^"]*" 1 "[^"]*" 1',
                       rf'\g<1>"{th:.3f} us" 1 "{tl:.3f} us" 1', s)
        assert n == 1, fonte
    valor = SEM_CARGA if carga is None else f'{carga:.4g} Ohm'
    for r in ('R52', 'R53'):
        s, n = re.subn(rf'(<R {r} [^>]*?)"16 Ohm"', rf'\g<1>"{valor}"', s)
        assert n == 1, r
    s = s.replace('PSU - controle.dat', f'teste_{nome}.dat').replace('PSU - controle.dpl', f'teste_{nome}.dpl')
    s = s.replace('PSU - controle.m', f'teste_{nome}.m')
    arq = os.path.join(SIM, f'teste_{nome}.sch')
    open(arq, 'w', encoding='utf-8').write(s)
    return arq


def le_dat(arq):
    """Formato de dados do Qucs-S: <indep time N> valores </indep>, <dep nome time> valores </dep>."""
    dados, atual, vals = {}, None, []
    for linha in open(arq, encoding='utf-8', errors='replace'):
        linha = linha.strip()
        m = re.match(r'<(indep|dep) (\S+)', linha)
        if m:
            atual, vals = m.group(2), []
        elif linha.startswith('</'):
            if atual:
                dados[atual] = vals
            atual = None
        elif atual:
            vals.append(float(linha.split()[0].replace('j', '')) if 'j' not in linha else complex(linha).real)
    return dados


def janela(t, v, t0, t1):
    return [x for tt, x in zip(t, v) if t0 <= tt <= t1]


def mede(dados):
    t = dados['time']
    fim = t[-1]
    out = {}
    for lado in ('p', 'n'):
        v = dados[f'tran.v(vl{lado})']
        med = janela(t, v, fim - 0.05, fim)
        rip = janela(t, v, fim - 0.02, fim)
        out[lado] = (sum(med) / len(med), (max(rip) - min(rip)) * 1000)
    corr = {}
    for k, v in dados.items():
        if 'test_p' in k.lower() or 'test_m' in k.lower():
            w = janela(t, v, fim - 0.05, fim)
            corr['p' if 'test_p' in k.lower() else 'n'] = sum(w) / len(w)
    return out, corr


def simula_na_tela(arq):
    """Abre no Qucs-S, F2, espera os dados, fecha o console, fotografa e fecha. Devolve o .dat."""
    dat = arq[:-4] + '.dat.ngspice'
    if os.path.exists(dat):
        os.remove(dat)
    t0 = time.time()
    subprocess.run(['python3', VTELA, 'abre', arq, '--simula'], capture_output=True)
    tam = -1
    while time.time() - t0 < 2400:          # espera o Qucs-S terminar de gravar os dados
        time.sleep(5)
        if os.path.exists(dat):
            n = os.path.getsize(dat)
            if n == tam and n > 0:
                break
            tam = n
    time.sleep(8)                            # diagramas desenhados
    subprocess.run(['python3', VTELA, 'clica', '1110', '734'], capture_output=True)   # Exit do console
    time.sleep(2)
    subprocess.run(['python3', VTELA, 'foto', arq[:-4] + '.png'], capture_output=True)
    subprocess.run(['python3', VTELA, 'fecha'], capture_output=True)
    return dat


def roda_entrada(nome):
    """Módulo de entrada: com carga (2,5 A nos 50 V, 100 mA no 12 V e no 5 V) ou sem nada."""
    s = open(os.path.join(AQUI, 'PSU - entrada.sch'), encoding='utf-8').read()
    if nome == 'entrada_com_carga':
        for r, v in (('Rcarga_p50', '17.6 Ohm'), ('Rcarga_n50', '17.6 Ohm'), ('Rcarga_p12', '120 Ohm'),
                     ('Rcarga_n12', '120 Ohm'), ('Rcarga_5', '50 Ohm')):
            s, n = re.subn(rf'(<R {r} [^>]*?)"1 GOhm"', rf'\g<1>"{v}"', s)
            assert n == 1, r
    s = s.replace('PSU - entrada.', f'teste_{nome}.')
    arq = os.path.join(SIM, f'teste_{nome}.sch')
    open(arq, 'w', encoding='utf-8').write(s)
    t0 = time.time()
    dat = simula_na_tela(arq)
    if not os.path.exists(dat):
        return f'{nome:18s} sem dados do Qucs-S'
    d = le_dat(dat)
    t = d['time']
    partes = []
    for sinal in ('vp50', 'vn50', 'vp12', 'vn12', 'vcc'):
        w = janela(t, d[f'tran.v({sinal})'], t[-1] - 0.1, t[-1])
        partes.append(f'{sinal} {sum(w) / len(w):7.3f} V ({(max(w) - min(w)) * 1000:7.1f} mVpp, '
                      f'{"mín" if sum(w) > 0 else "máx"} {min(w) if sum(w) > 0 else max(w):7.3f})')
    return f'{nome:18s} ' + ' | '.join(partes) + f'  ({time.time() - t0:.0f} s)'


def detrend_pp(t, v):
    """Pico a pico depois de tirar a reta (a rampa da tensão não conta como ripple)."""
    n = len(t)
    mt, mv = sum(t) / n, sum(v) / n
    a = sum((x - mt) * (y - mv) for x, y in zip(t, v)) / max(sum((x - mt) ** 2 for x in t), 1e-30)
    r = [y - (mv + a * (x - mt)) for x, y in zip(t, v)]
    return max(r) - min(r)


def roda_completo(nome):
    """Circuito inteiro (trafos -> controle) com o PWM varrendo o duty de 0 a 100 % em RAMPA s."""
    s = open(os.path.join(AQUI, 'PSU - completo.sch'), encoding='utf-8').read()
    if nome == 'completo_sem_carga':
        for r in ('R52', 'R53'):
            s, n = re.subn(rf'(<R {r} [^>]*?)"16 Ohm"', rf'\g<1>"1 GOhm"', s)
            assert n == 1, r
    s = s.replace('PSU - completo.', f'teste_{nome}.')
    arq = os.path.join(SIM, f'teste_{nome}.sch')
    open(arq, 'w', encoding='utf-8').write(s)
    t0 = time.time()
    dat = simula_na_tela(arq)
    if not os.path.exists(dat):
        return f'{nome}: sem dados do Qucs-S'
    d = le_dat(dat)
    t = d['time']
    linhas = [f'{nome}  ({time.time() - t0:.0f} s)',
              '   duty   pedido |  V+ (V)  rip+ (mV)  I+ (A)  trilho+ mín |  V- (V)  rip- (mV)  I- (A)  trilho- máx']
    for k in range(1, 26):
        tc = 0.04 * k                        # meio da janela de 1/60 s (rampa de 0,8 s)
        if tc + 0.0084 > t[-1]:
            break
        duty = min(tc / RAMPA, 1.0)
        a, b = tc - 1 / 120, tc + 1 / 120
        cols = []
        for lado, trilho, prova in (('p', 'vp50', 'vtest_p'), ('n', 'vn50', 'vtest_m')):
            tt = [x for x in t if a <= x <= b]
            vv = janela(t, d[f'tran.v(vl{lado})'], a, b)
            ii = janela(t, d.get(f'tran.i({prova})', [0] * len(t)), a, b)
            tr = janela(t, d[f'tran.v({trilho})'], a, b)
            cols.append(f'{sum(vv) / len(vv):8.3f} {detrend_pp(tt, vv) * 1000:9.2f} {abs(sum(ii) / len(ii)):7.3f} '
                        f'{(min(tr) if lado == "p" else max(tr)):10.2f}')
        linhas.append(f'  {duty * 100:5.1f} % {47 * duty:6.2f} | ' + ' | '.join(cols))
    return '\n'.join(linhas)


def roda(nome):
    if nome.startswith('entrada'):
        return roda_entrada(nome)
    if nome.startswith('completo'):
        return roda_completo(nome)
    volts, carga = CASOS[nome]
    arq = variante(nome, volts, carga)
    t0 = time.time()
    dat = simula_na_tela(arq)
    if not os.path.exists(dat):
        return f'{nome:15s} sem dados do Qucs-S ({time.time() - t0:.0f} s)'
    v, i = mede(le_dat(dat))
    txt_c = 'sem carga' if carga is None else f'{carga:.2f} ohm'
    linha = (f'{nome:15s} pedido ±{volts:5.1f} V  {txt_c:10s} | '
             f'+ {v["p"][0]:7.3f} V {v["p"][1]:7.3f} mVpp | - {v["n"][0]:7.3f} V {v["n"][1]:7.3f} mVpp')
    if i:
        linha += f' | I+ {i.get("p", 0):.3f} A  I- {i.get("n", 0):.3f} A'
    return linha + f'  ({time.time() - t0:.0f} s)'


def main():
    os.makedirs(SIM, exist_ok=True)
    nomes = sys.argv[1:] or list(CASOS) + ['entrada_sem_carga', 'entrada_com_carga', 'completo_carga',
                                           'completo_sem_carga']
    with open(os.path.join(SIM, 'resumo.txt'), 'a', encoding='utf-8') as f:
        for nome in nomes:
            linha = roda(nome)
            print(linha, flush=True)
            f.write(linha + '\n')


if __name__ == '__main__':
    main()
