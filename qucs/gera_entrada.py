#!/usr/bin/env python3
"""Gera "PSU - entrada.sch" (Qucs-S): módulo de entrada da fonte ("fonte da fonte").

  python3 gera_entrada.py [--carga]      (--carga: cargas de teste ligadas; sem: só 1 GOhm)

Mesmo circuito de sim/spice/fonte_entrada.lib, no estilo dos outros esquemas: lado + em cima,
lado - espelhado embaixo, terra (centro dos trafos) no meio.
  Potência: trafo 50+50 Vp / 3 A (meio enrolamento = senoide 60 Hz + 1 ohm + 0,5 mH), ponte
            GBU810, por trilho 330 nF poliéster + 2 x 10000 uF + 2 x 10 uF cerâmico -> Vp50 / Vn50
  Controle: trafo 16+16 Vp / 0,5 A (3 ohm, 2 mH), ponte RS407, 330 nF + 10000 uF + 10 uF;
            7812 / 7912 (10 uF na entrada, 1000 uF + 10 uF na saída, 1N4007 de proteção) ->
            Vp12 / Vn12; 7805 pelo +12 V -> Vcc
Peças numeradas a partir de 100 (C101..., D103..., U101...) para não repetir nomes do controle
no esquema completo. Cerâmicos de 10 uF entram com o valor efetivo sob tensão DC (4,7 uF a 50 V, 7 uF a 12-16 V).
Os reguladores são subcircuitos de reguladores.lib (componente SpLib do Qucs-S).
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, '../.claude/skills/desenho-qucs/scripts'))
from qucs_draw import Schematic, verifica  # noqa: E402

LIB = os.path.join(AQUI, 'reguladores.lib')
PONTE = dict(Is='1e-8', N='1.8', Rs='0.01', Cj0='100p', Tt='5u', Bv='1000', Ibv='10u')
CARGA = '--carga' in sys.argv
sch = Schematic()
CARGAS_TESTE = True   # False no esquema completo: quem consome é o circuito de controle
DY = 0          # deslocamento vertical (gera_completo.py põe o módulo abaixo do controle)


def frame(b, x0, y0, x1, y1, title):
    ax, ay = b.g((x0, y0))
    bx, by = b.g((x1, y1))
    x, y = min(ax, bx), min(ay, by)
    sch.paint.append(f'<Rectangle {x} {y} {abs(bx - ax)} {abs(by - ay)} #808080 1 2 #c0c0c0 1 0>')
    sch.paint.append(f'<Text {x + 10} {y + 6} 11 #000080 0 "{title}">')


def enrolamento(b, nome, vp, rw, lw, fase):
    """Meio enrolamento do trafo, do centro (GND em y=0) até a ponta em (0,-270)."""
    v = b.Vac(f'V{nome}', 0, -60, f'{vp} V', '60 Hz', fase)
    b.wire(v['-'], b.P(0, 0))
    r = b.R(f'Rw{nome}', 0, -150, f'{rw} Ohm', rot=1)
    b.wire(v['+'], r['1'])
    ll = b.L(f'Lw{nome}', 0, -240, lw, rot=1)
    b.wire(r['2'], ll['1'])
    # perdas do trafo: 1 k em paralelo com a dispersão. Em 60 Hz não muda nada (a dispersão é
    # 0,2-0,8 ohm), mas amortece a ressonância dela com a capacitância dos diodos (~700 kHz,
    # Q ~1500 sem isso): com os diodos cortados a ponta do enrolamento oscilava ±90 V e o
    # simulador ia a passos de 0,1 us
    rd = b.R(f'Rd{nome}', -60, -240, '1 kOhm', rot=1)
    b.wire(ll['1'], b.P(-60, -210), rd['1'])
    b.wire(ll['2'], b.P(-60, -270), rd['2'])
    return ll['2']


def ponte(b, pref, neg):
    """Metade da ponte: dois diodos entre as pontas (ac1 x=200, ac2 x=300, y=-40) e o trilho y=-200.
    No lado + o catodo vai ao trilho; no lado - (bloco espelhado) o anodo vai ao trilho."""
    rot = 1 if neg else 3
    da = b.D(f'{pref}a', 200, -120, PONTE, rot=rot)
    db = b.D(f'{pref}b', 300, -120, PONTE, rot=rot)
    for d, x in ((da, 200), (db, 300)):
        top, bot = (d['A'], d['K']) if neg else (d['K'], d['A'])
        b.wire(top, b.P(x, -200))
        b.wire(bot, b.P(x, -40))
    b.wire(b.P(200, -200), b.P(300, -200))


def cap(b, nome, x, val, y=-200):
    """Capacitor do trilho (y) ao GND."""
    c = b.C(nome, x, y + 30, val, rot=1)
    b.wire(b.P(x, y), c['2'])
    b.gnd(c['1'])
    return c


def carga(b, nome, x, ohms, y=-200):
    if not CARGAS_TESTE:
        return
    r = b.R(nome, x, y + 40, ohms if CARGA else '1 GOhm', rot=1, style='US')
    b.wire(b.P(x, y), r['2'])
    b.gnd(r['1'])


def junta(b, neg):
    """Liga as pontas da ponte das duas metades (ac1 em x=200, ac2 em x=300) e põe o GND no centro."""
    if neg:
        for x in (200, 300):
            b.wire(b.P(x, -40), (x, b.y0 - 40))
    else:
        b.wire(b.P(0, 0), b.P(-60, 0))
        b.gnd(b.P(-60, 0))


# ---------------------------------------------------------------------------
# Potência: ±50 V
# ---------------------------------------------------------------------------
def potencia(neg):
    s = '-' if neg else '+'
    b = sch.block(0, DY, mirror=neg)
    frame(b, -120, -330, 1000, -10, f'Potência {s}: meio enrolamento 50 Vp, ponte GBU810, filtro -> V{"n" if neg else "p"}50')
    ponta = enrolamento(b, 'Pn' if neg else 'Pp', 50, 1, '0.5 mH', 180 if neg else 0)
    if neg:
        # ponta B -> ac2 (x=300), contornando por fora do trilho
        b.wire(ponta, b.P(250, -270), b.P(250, -40), b.P(300, -40))
    else:
        b.wire(ponta, b.P(150, -270), b.P(150, -40), b.P(200, -40))
    ponte(b, 'DP3' if neg else 'DP1', neg)
    junta(b, neg)
    b.wire(b.P(300, -200), b.P(780, -200))
    if neg:
        nomes = (('C117', '330 nF'), ('C119', '10000 uF'), ('C121', '4.7 uF'), ('C123', '10000 uF'), ('C125', '4.7 uF'))
    else:
        nomes = (('C116', '330 nF'), ('C118', '10000 uF'), ('C120', '4.7 uF'), ('C122', '10000 uF'), ('C124', '4.7 uF'))
    for (n, v), x in zip(nomes, (400, 480, 560, 640, 720)):
        cap(b, n, x, v)
    b.label(b.P(780, -200), 'Vn50' if neg else 'Vp50')
    if CARGAS_TESTE:
        b.wire(b.P(780, -200), b.P(900, -200))
    carga(b, 'Rcarga_n50' if neg else 'Rcarga_p50', 900, '17.6 Ohm')
    if CARGAS_TESTE:
        b.text(820, -100, 'carga de teste 2,5 A', size=9)
    return b


# ---------------------------------------------------------------------------
# Controle: ±12 V (7812/7912) e 5 V (7805)
# ---------------------------------------------------------------------------
def controle(neg):
    s = '-' if neg else '+'
    b = sch.block(0, DY + 760, mirror=neg)
    frame(b, -120, -330, 1720, -10,
          f'Controle {s}: meio enrolamento 16 Vp, ponte RS407, {"7912" if neg else "7812 e 7805"}')
    ponta = enrolamento(b, 'Cn' if neg else 'Cp', 16, 3, '2 mH', 180 if neg else 0)
    if neg:
        b.wire(ponta, b.P(250, -270), b.P(250, -40), b.P(300, -40))
    else:
        b.wire(ponta, b.P(150, -270), b.P(150, -40), b.P(200, -40))
    ponte(b, 'DC3' if neg else 'DC1', neg)
    junta(b, neg)
    b.wire(b.P(300, -200), b.P(870, -200))
    c = ('C102', 'C104', 'C106', 'C108') if neg else ('C101', 'C103', 'C105', 'C107')
    cap(b, c[0], 400, '330 nF')
    cap(b, c[1], 480, '10000 uF')
    cap(b, c[2], 560, '7 uF')
    cap(b, c[3], 800, '7 uF')
    # regulador: entrada em (870,-200), saída em (930,-200), GND embaixo
    u = b.SpLib3('U102' if neg else 'U101', 900, -170, LIB, 'REG7912' if neg else 'REG7812')
    b.label(b.P(840, -200), 'Vin7912' if neg else 'Vin7812')
    b.gnd(u['3'])
    # diodo de proteção: catodo na entrada (+) / anodo na entrada (-)
    d = b.D4007('D104' if neg else 'D103', 900, -260, rot=2 if neg else 0)
    b.wire(d['K'] if not neg else d['A'], b.P(870, -260), b.P(870, -200))
    b.wire(d['A'] if not neg else d['K'], b.P(930, -260), b.P(930, -200))
    b.wire(u['2'], b.P(1180, -200))
    cs = ('C110', 'C112') if neg else ('C109', 'C111')
    cap(b, cs[0], 1000, '1000 uF')
    cap(b, cs[1], 1080, '7 uF')
    b.label(b.P(1180, -200), 'Vn12' if neg else 'Vp12')
    if neg:
        if CARGAS_TESTE:
            b.wire(b.P(1180, -200), b.P(1250, -200))
        carga(b, 'Rcarga_n12', 1250, '120 Ohm')
        if CARGAS_TESTE:
            b.text(1290, -100, 'carga de teste 100 mA', size=9)
        return b
    # 7805 pelo +12 V
    cap(b, 'C113', 1140, '7 uF')
    b.wire(b.P(1180, -200), b.P(1270, -200))
    u3 = b.SpLib3('U103', 1300, -170, LIB, 'REG7805')
    b.gnd(u3['3'])
    d5 = b.D4007('D105', 1300, -260)
    b.wire(d5['K'], b.P(1270, -260), b.P(1270, -200))
    b.wire(d5['A'], b.P(1330, -260), b.P(1330, -200))
    b.wire(u3['2'], b.P(1560, -200))
    cap(b, 'C114', 1400, '1000 uF')
    cap(b, 'C115', 1480, '7 uF')
    b.label(b.P(1560, -200), 'Vcc')
    if CARGAS_TESTE:
        b.wire(b.P(1560, -200), b.P(1640, -200))
    carga(b, 'Rcarga_5', 1640, '50 Ohm')
    carga(b, 'Rcarga_p12', 1220, '120 Ohm')
    if CARGAS_TESTE:
        b.text(1350, -100, 'cargas de teste: 100 mA no 12 V e no 5 V', size=9)
    return b


# condição inicial: filtros já carregados (a partida a frio com os reguladores comportamentais
# faz o passo de tempo do ngspice desabar)
IC = ('<SpiceIC SpiceIC1 1 1100 -380 -9 17 0 0 "v(Vp50)=44" 1 "v(Vn50)=-44" 1 "v(Vin7812)=14" 1 '
      '"v(Vin7912)=-14" 1 "v(Vp12)=12" 1 "v(Vn12)=-12" 1 "v(Vcc)=5" 1>')


def desenha():
    for neg in (False, True):
        potencia(neg)
        controle(neg)


if __name__ == '__main__':
    desenha()
    sch.extra.append(IC)
    # simulação e gráficos
    sch.extra.append('<SpiceOptions SpiceOptions1 1 1100 -280 -32 15 0 0 "DEVICE" 0 "rshunt=1e12" 1>')
    sch.extra.append('<.TR TR1 1 1100 -200 0 68 0 0 "lin" 1 "0" 1 "600 ms" 1 "12001" 0 "Trapezoidal" 0 "2" 0 '
                     '"1 ns" 0 "1e-16" 0 "150" 0 "0.001" 0 "1 pA" 0 "1 uV" 0 "26.85" 0 "1e-3" 0 "1e-6" 0 "1" 0 '
                     '"CroutLU" 0 "no" 0 "yes" 0 "0" 0>')
    for y, sig, (ymin, ymax) in ((-330, ('vp50', 'vn50'), (-60, 60)),
                                  (430, ('vp12', 'vn12', 'vcc'), (-15, 15))):
        cores = ('#0000ff', '#ff0000', '#00aa00')
        sch.diagrams.append(f'  <Rect 1900 {y} 700 300 3 #c0c0c0 1 00 1 0 0.1 0.6 1 {ymin} 10 {ymax} 1 -1 0.5 1 315 0 225 1 0 0 "" "" "">')
        for s_, c in zip(sig, cores):
            sch.diagrams.append(f'\t<"ngspice/tran.v({s_})" {c} 0 3 0 0 0>')
        sch.diagrams.append('  </Rect>')

    problems = verifica(sch)
    nome = 'PSU - entrada.sch'
    txt = sch.render(view=(-200, -400, 2700, 1200)).replace('PSU - controle', 'PSU - entrada')
    open(os.path.join(AQUI, nome), 'w').write(txt)
    print('\n'.join(problems) if problems else 'verificação: ok')
    print(os.path.join(AQUI, nome))
