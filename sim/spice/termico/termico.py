#!/usr/bin/env python3
"""Simulação térmica de um canal (3 TIPs num dissipador) no ngspice.

Analogia elétrica: potência = corrente (A = W), temperatura = tensão (V = °C),
resistência térmica = resistor (Ω = °C/W), massa térmica = capacitor (F = J/°C).

Rede de cada TIP:  junção (Cj) --Rjc-- carcaça (Cc) --Rcs-- base do dissipador
Dissipador:        base (Cb) --Rbf-- aletas (Ca) --Rsa-- ar da caixa (40 °C)

Uso: python3 termico.py     (grava resultados.txt e os gráficos .png nesta pasta)
"""
import subprocess
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

AQUI = Path(__file__).parent

# ---- parâmetros (ver README.md desta pasta)
TA = 40.0            # ar dentro da caixa, °C
RJC = 1.0            # TIP142/147, datasheet
RCS = 0.15           # pasta térmica, sem isolante (TO-247)
CJ = 0.2             # pastilha de silício + solda, J/°C
CC = 1.5             # aba de cobre do TO-247 (~3,5 g), J/°C
# dissipadores: base 5 mm + 4 aletas de 1,5 mm, 78 mm de altura; profundidade 61 mm (só na placa)
# ou 90 mm (passando 20 mm da borda). Rsa = convecção (h 25-50 W/m²K, área com eficiência 0,9)
# + aquecimento do ar entre as aletas (~3 L/s por dissipador: 1/(2 x vazão x cp) = 0,14 °C/W)
DISSIPADORES = {
    '61 mm (só na placa)':  dict(cb=58.0, ca=69.0, rsa=(0.67, 0.90, 1.20), est=(1.2, 110)),
    '90 mm (+20 mm fora)': dict(cb=86.0, ca=102.0, rsa=(0.46, 0.65, 0.89), est=(0.9, 165)),
}
CB, CA = 58.0, 69.0
EST = (1.2, 110)
RBF = 0.08           # condução base -> aletas
TJMAX = 125.0        # limite de projeto (o máximo absoluto do TIP é 150 °C)
PARTILHA = (0.37, 0.33, 0.30)   # divisão da corrente entre os 3 TIPs (descasamento de ~10 %)
VRAIL0, RRAIL = 50.0, 11.0 / 3  # trilho: 50 V em vazio, 39 V com 3 A


def netlist(nome, vout, iset, rsa, tfim, protecao=False):
    """Netlist de um cenário. Com proteção, o firmware estima a temperatura do dissipador por um
    modelo próprio (pessimista: Rsa 1,0 °C/W, 110 J/°C) e reduz a corrente acima de 72 °C."""
    if protecao:
        i = 'min(%g, 3*max(0.05, min(1, (80 - v(est))/8)))' % iset
    else:
        i = '%g' % iset
    linhas = [f'* {nome}',
              # potência total do canal (tensão do nó pt, em W): I x (Vtrilho - Vsaída)
              f'Bp pt 0 V = ({i}) * max(0, {VRAIL0} - {RRAIL}*({i}) - {vout})',
              f'Vamb amb 0 dc {TA}']
    for k, s in enumerate(PARTILHA, 1):
        linhas += [f'Bj{k} amb j{k} I = {s} * v(pt)',
                   f'Cj{k} j{k} amb {CJ} ic=0',
                   f'Rjc{k} j{k} c{k} {RJC}',
                   f'Cc{k} c{k} amb {CC} ic=0',
                   f'Rcs{k} c{k} base {RCS}']
    linhas += [f'Cb base amb {CB} ic=0',
               f'Rbf base aleta {RBF}',
               f'Ca aleta amb {CA} ic=0',
               f'Rsa aleta amb {rsa}']
    if protecao:
        # modelo do firmware: só conhece V e I medidos; não sabe a temperatura real
        linhas += ['Best amb est I = v(pt)', f'Cest est amb {EST[1]} ic=0', f'Rest est amb {EST[0]}']
    # capacitâncias referidas ao nó amb (40 V): ic=0 = partida na temperatura do ar
    linhas += [f'.tran 0.5 {tfim} 0 1 uic',
               '.control', 'run',
               f'wrdata {AQUI / (nome + ".dat")} v(j1) v(base) v(aleta) v(pt)' + (' v(est)' if protecao else ''),
               '.endc', '.end']
    return '\n'.join(linhas) + '\n'


def rodar(nome, *a, **k):
    cir = AQUI / f'{nome}.cir'
    cir.write_text(netlist(nome, *a, **k))
    r = subprocess.run(['ngspice', '-b', str(cir)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    d = np.loadtxt(AQUI / f'{nome}.dat')
    t = d[:, 0]
    return dict(t=t, tj=d[:, 1], base=d[:, 3], aleta=d[:, 5], p=d[:, 7],
                est=d[:, 9] if d.shape[1] > 9 else None)


def tempo_ate(t, y, lim):
    i = np.argmax(y >= lim)
    return t[i] if y[i] >= lim else None


def fmt(s):
    if s is None:
        return 'contínuo'
    return f'{s:.0f} s' if s < 120 else f'{s/60:.1f} min'


def main():
    global CB, CA, EST
    out, todas = [], {}
    tensoes = (0, 5, 10, 15, 20, 25)
    for nome_d, d in DISSIPADORES.items():
        CB, CA, EST = d['cb'], d['ca'], d['est']
        rsas = d['rsa']
        tag = nome_d.split()[0]
        curvas = todas[nome_d] = {}
        out.append(f'===== Dissipador {nome_d}: Rsa {rsas[0]} / {rsas[1]} / {rsas[2]} °C/W')
        out.append('Tempo a 3 A até Tj = 125 °C no TIP mais carregado (37 % da corrente), partindo de 40 °C')
        out.append('saída   ' + ''.join(f'Rsa {r:.2f}'.rjust(14) for r in rsas) + f'   Tj final (Rsa {rsas[1]})')
        for vo in tensoes:
            linha = f'{vo:3d} V  '
            for r in rsas:
                res = rodar(f'{tag}_c_{vo}V_{r}', vo, 3.0, r, 1800)
                curvas[(vo, r)] = res
                linha += fmt(tempo_ate(res['t'], res['tj'], TJMAX)).rjust(14)
            linha += f'   {curvas[(vo, rsas[1])]["tj"][-1]:6.1f} °C após 30 min'
            out.append(linha)
        out.append('Curto (0 V) pedindo 3 A, com proteção térmica no firmware '
                   f'(modelo do firmware: {EST[0]} °C/W, {EST[1]} J/°C):')
        for r in rsas + (5.0,):
            res = rodar(f'{tag}_protecao_{r}', 0, 3.0, r, 1800, protecao=True)
            curvas[('prot', r)] = res
            pf = res['p'][-1]
            ifim = (VRAIL0 - np.sqrt(VRAIL0**2 - 4 * RRAIL * pf)) / (2 * RRAIL)
            i3 = tempo_ate(res['t'], -res['p'], -(3 * (VRAIL0 - 3 * RRAIL)) * 0.98)
            out.append(f'  Rsa {r:.2f}{" (ventoinha parada)" if r == 5.0 else ""}: Tj máx {res["tj"].max():5.1f} °C,'
                       f' corrente após 30 min {ifim:.2f} A')
        out.append('')
    (AQUI / 'resultados.txt').write_text('\n'.join(out) + '\n')
    print('\n'.join(out))

    # ---- gráficos: dissipador de 90 mm, Rsa do meio
    nome_d = '90 mm (+20 mm fora)'
    d = DISSIPADORES[nome_d]; r = d['rsa'][1]; curvas = todas[nome_d]
    fig, ax = plt.subplots(1, 2, figsize=(13, 5))
    cores = {0: '#c0392b', 5: '#e67e22', 10: '#d4ac0d', 15: '#27ae60', 20: '#2980b9', 25: '#8e44ad'}
    for vo in tensoes:
        res = curvas[(vo, r)]
        ax[0].plot(res['t'] / 60, res['tj'], color=cores[vo], label=f'saída {vo} V')
        ax[0].plot(res['t'] / 60, res['base'], color=cores[vo], ls=':', lw=1)
    ax[0].axhline(TJMAX, color='k', ls='--', lw=1); ax[0].text(0.3, TJMAX + 2, 'limite de projeto 125 °C')
    ax[0].set(title=f'Dissipador de 90 mm, 3 A por canal, Rsa {r} °C/W\n(cheia: junção do TIP mais quente; pontilhada: base)',
              xlabel='tempo (min)', ylabel='temperatura (°C)', xlim=(0, 15), ylim=(35, 180))
    ax[0].legend(loc='upper right', fontsize=8); ax[0].grid(alpha=0.3)
    for rr, c in zip(d['rsa'] + (5.0,), ('#27ae60', '#2980b9', '#c0392b', '#7f8c8d')):
        res = curvas[('prot', rr)]
        ax[1].plot(res['t'] / 60, res['tj'], color=c,
                   label=f'Rsa {rr:.2f}' + (' (ventoinha parada)' if rr == 5.0 else ''))
    ax[1].axhline(TJMAX, color='k', ls='--', lw=1)
    ax[1].set(title='Curto pedindo 3 A, com proteção térmica no firmware',
              xlabel='tempo (min)', ylabel='junção do TIP mais carregado (°C)', xlim=(0, 30), ylim=(35, 180))
    ax[1].legend(fontsize=8); ax[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(AQUI / 'aquecimento.png', dpi=110)
    for f in AQUI.glob('*.dat'):
        f.unlink()


if __name__ == '__main__':
    main()
