#!/usr/bin/env python3
"""Gera "PSU - digital.sch" (Qucs-S, só para ver e imprimir; não simula): parte digital da fonte.

  python3 gera_digital.py

Ligações tiradas da netlist do Proteus (sim/spice/PSU.SDF) e do firmware (src/config.h):
  ATmega328P (DIP-28, 20 MHz: X1 + C1/C2 22 pF, reset R31 10k)
  74HC595: DS=PB5, SH_CP(CLK)=PD4, ST_CP(RCLK)=PB4, OE=GND; QA..QD -> linhas do teclado (A..D),
           QE..QH -> LCD D4..D7
  LCD 16x2 (LM016L): RS=PD5, RW=PD6, E=PD7, VO=PB3 (PWM do contraste), D0..D3 no GND
  Teclado 4x4 (123A/456B/789C/*0#D): colunas K0..K3 em PD0..PD3 (pull-up interno)
  Analógico pelos rótulos da folha de controle: PWMP=PB1, PWMN=PB2, ON=PB0, CP/CN=ADC0/1,
  FVP1/FVN1=ADC2/3 (escala alta), FVP2/FVN2=ADC4/5 (escala baixa), AREF.
Os CIs são desenhos (o Qucs-S não tem ATmega/595/LCD): por isso a verificação ignora as pontas de
fio nos pinos deles.
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, '../.claude/skills/desenho-qucs/scripts'))
from qucs_draw import Schematic, verifica  # noqa: E402

sch = Schematic()
AZUL = '#000080'


def texto(x, y, t, size=9, cor='#000000'):
    sch.paint.append(f'<Text {x} {y} {size} {cor} 0 "{t}">')


def chip(x0, y0, nome, titulo, esquerda, direita, larg=200, passo=20):
    """Corpo do CI com pinos dos dois lados (listas de (numero, texto)). Devolve {numero: (x, y)}
    da ponta de cada pino (20 para fora do corpo)."""
    n = max(len(esquerda), len(direita))
    alt = (n + 1) * passo
    sch.paint.append(f'<Rectangle {x0} {y0} {larg} {alt} {AZUL} 2 1 #c0c0c0 1 0>')
    texto(x0, y0 - 34, nome, 10, AZUL)
    texto(x0, y0 - 20, titulo, 9, AZUL)
    pontas = {}
    for lado, pinos in (('e', esquerda), ('d', direita)):
        for k, (num, txt) in enumerate(pinos):
            y = y0 + (k + 1) * passo
            if lado == 'e':
                sch.paint.append(f'<Line {x0 - 20} {y} 20 0 {AZUL} 2 1>')
                texto(x0 - 18, y - 16, str(num), 7, '#808080')
                texto(x0 + 4, y - 8, txt, 8)
                pontas[num] = (x0 - 20, y)
            else:
                sch.paint.append(f'<Line {x0 + larg} {y} 20 0 {AZUL} 2 1>')
                texto(x0 + larg + 4, y - 16, str(num), 7, '#808080')
                texto(x0 + larg - 8 * len(txt) - 2, y - 8, txt, 8)
                pontas[num] = (x0 + larg + 20, y)
    return pontas


def frame(x, y, w, h, titulo):
    sch.paint.append(f'<Rectangle {x} {y} {w} {h} #808080 1 2 #c0c0c0 1 0>')
    texto(x + 10, y + 6, titulo, 11, AZUL)


b = sch.block(0, 0)


def rotulo(p, nome, dx):
    """Fio de dx a partir da ponta do pino e rótulo no fim."""
    q = (p[0] + dx, p[1])
    b.wire(p, q)
    b.label(q, nome)
    return q


# ---------------------------------------------------------------------------
# ATmega328P
# ---------------------------------------------------------------------------
frame(-560, -120, 1060, 720, 'Microcontrolador: ATmega328P (20 MHz), cristal, reset, alimentação, AREF')
esq = [(1, 'PC6/RESET'), (2, 'PD0'), (3, 'PD1'), (4, 'PD2'), (5, 'PD3'), (6, 'PD4'), (7, 'VCC'),
       (8, 'GND'), (9, 'PB6/XTAL1'), (10, 'PB7/XTAL2'), (11, 'PD5'), (12, 'PD6'), (13, 'PD7'), (14, 'PB0')]
dir_ = [(28, 'PC5/ADC5'), (27, 'PC4/ADC4'), (26, 'PC3/ADC3'), (25, 'PC2/ADC2'), (24, 'PC1/ADC1'),
        (23, 'PC0/ADC0'), (22, 'GND'), (21, 'AREF'), (20, 'AVCC'), (19, 'PB5'), (18, 'PB4'),
        (17, 'PB3/OC2A'), (16, 'PB2/OC1B'), (15, 'PB1/OC1A')]
u1 = chip(0, 0, 'U1', 'ATmega328P', esq, dir_)
for num, nome in ((2, 'K0'), (3, 'K1'), (4, 'K2'), (5, 'K3'), (6, 'CLK'), (11, 'RS'), (12, 'RW'),
                  (13, 'E'), (14, 'ON')):
    rotulo(u1[num], nome, -60)
for num, nome in ((28, 'FVN2'), (27, 'FVP2'), (26, 'FVN1'), (25, 'FVP1'), (24, 'CN'), (23, 'CP'),
                  (21, 'AREF'), (19, 'DS'), (18, 'RCLK'), (17, 'VO'), (16, 'PWMN'), (15, 'PWMP')):
    rotulo(u1[num], nome, 60)

# reset: R31 10k ao Vcc
p = u1[1]
r31 = b.R('R31', p[0] - 120, p[1] - 40, '10 kOhm', rot=1)
b.wire(p, (p[0] - 120, p[1]), r31['1'])
b.label(r31['2'], 'Vcc')

# alimentação do ATmega: rótulos curtos (desacoplamento na fileira de baixo)
rotulo(u1[7], 'Vcc', -60)
rotulo(u1[8], 'GND', -60)
rotulo(u1[20], 'Vcc', 60)
rotulo(u1[22], 'GND', 60)

# cristal 20 MHz entre 9 e 10, levado por fora dos rótulos; C1/C2 22 pF ao GND
p9, p10 = u1[9], u1[10]
yx = 330
b.wire(p9, (-260, p9[1]), (-260, yx), (-230, yx))
b.wire(p10, (-140, p10[1]), (-140, yx), (-170, yx))
c1 = b.C('C1', -260, yx + 30, '22 pF', rot=1)
c2 = b.C('C2', -140, yx + 30, '22 pF', rot=1)
b.wire((-260, yx), c1['2'])
b.wire((-140, yx), c2['2'])
b.gnd(c1['1'])
b.gnd(c2['1'])
sch.paint.append(f'<Rectangle -214 {yx - 16} 28 32 {AZUL} 2 1 #c0c0c0 1 0>')
sch.paint.append(f'<Line -230 {yx} 10 0 {AZUL} 2 1>')
sch.paint.append(f'<Line -180 {yx} 10 0 {AZUL} 2 1>')
sch.paint.append(f'<Line -220 {yx - 12} 0 24 {AZUL} 2 1>')
sch.paint.append(f'<Line -180 {yx - 12} 0 24 {AZUL} 2 1>')
texto(-240, yx - 44, 'X1 20 MHz', 9, AZUL)

# desacoplamento: 100 nF junto de cada pino de alimentação
for k, (nome, onde) in enumerate((('C11d', 'U1 VCC (7)'), ('C12d', 'U1 AVCC (20)'), ('C13d', 'U3 VCC (16)'))):
    x = -520 + k * 110
    c = b.C(nome, x, 480, '100 nF', rot=1)
    b.label(c['2'], 'Vcc')
    b.gnd(c['1'])
    texto(x - 30, 530, onde, 7, '#808080')
texto(-540, 560, 'C11d..C13d: desacoplamento de 100 nF (não estão no Proteus)', 8, '#a00000')
texto(240, 330, 'ADC0/1 corrente, ADC2/3 escala alta, ADC4/5 escala baixa', 8, '#808080')
texto(240, 344, 'AREF = VREF 4,11 V (TL431 + NPN, folha de controle)', 8, '#808080')
texto(240, 358, 'PWM de 12 bits (4,88 kHz) -> filtros CVP / CVN', 8, '#808080')

# ---------------------------------------------------------------------------
# 74HC595
# ---------------------------------------------------------------------------
frame(640, -120, 520, 420, 'Registrador 74HC595: linhas do teclado (QA..QD) e dados do LCD (QE..QH)')
esq595 = [(14, 'DS'), (11, 'SH_CP'), (12, 'ST_CP'), (10, '/MR'), (16, 'VCC'), (13, '/OE'), (8, 'GND')]
dir595 = [(15, 'QA'), (1, 'QB'), (2, 'QC'), (3, 'QD'), (4, 'QE'), (5, 'QF'), (6, 'QG'), (7, 'QH'), (9, "QH'")]
u3 = chip(820, 0, 'U3', '74HC595', esq595, dir595, larg=140)
rotulo(u3[14], 'DS', -60)
rotulo(u3[11], 'CLK', -60)
rotulo(u3[12], 'RCLK', -60)
rotulo(u3[10], 'Vcc', -60)
rotulo(u3[16], 'Vcc', -60)
b.wire(u3[13], (780, u3[13][1]), (780, u3[8][1]))
b.wire(u3[8], (760, u3[8][1]))
b.gnd((760, u3[8][1]))
texto(660, 230, '/MR (pino 10): solto no Proteus -> ligar ao Vcc', 8, '#a00000')
for num, nome in ((15, 'LA'), (1, 'LB'), (2, 'LC'), (3, 'LD'), (4, 'D4'), (5, 'D5'), (6, 'D6'), (7, 'D7')):
    rotulo(u3[num], nome, 60)
texto(1060, u3[9][1] - 8, 'livre', 8, '#808080')
texto(660, 270, "QH' livre: um 2º 595 encadeado daria +8 saídas sem pino novo", 8, '#808080')

# ---------------------------------------------------------------------------
# LCD 16x2
# ---------------------------------------------------------------------------
frame(1240, -120, 560, 420, 'LCD 16x2 (HD44780 / LM016L), modo de 4 bits')
esqlcd = [(1, 'VSS'), (2, 'VDD'), (3, 'VO'), (4, 'RS'), (5, 'RW'), (6, 'E'), (7, 'D0')]
dirlcd = [(14, 'D7'), (13, 'D6'), (12, 'D5'), (11, 'D4'), (10, 'D3'), (9, 'D2'), (8, 'D1')]
lcd = chip(1420, 0, 'LCD1', 'LM016L', esqlcd, dirlcd, larg=140)
b.wire(lcd[1], (lcd[1][0] - 40, lcd[1][1]))
b.gnd_up((lcd[1][0] - 40, lcd[1][1]))
rotulo(lcd[2], 'Vcc', -60)
for num, nome in ((3, 'VO'), (4, 'RS'), (5, 'RW'), (6, 'E')):
    rotulo(lcd[num], nome, -60)
for num, nome in ((14, 'D7'), (13, 'D6'), (12, 'D5'), (11, 'D4')):
    rotulo(lcd[num], nome, 60)
b.wire(lcd[7], (lcd[7][0] - 40, lcd[7][1]))
b.gnd((lcd[7][0] - 40, lcd[7][1]))
xg = lcd[10][0] + 30
for num in (10, 9, 8):
    b.wire(lcd[num], (xg, lcd[num][1]))
b.wire((xg, lcd[10][1]), (xg, lcd[8][1]))
b.gnd((xg, lcd[8][1]))
texto(1600, lcd[9][1] - 8, 'D0..D3 no GND', 8, '#808080')
texto(1260, 230, 'VO: PWM direto do PB3 (Proteus); sugestão:', 8, '#a00000')
texto(1260, 244, 'RC 1k + 10 uF entre PB3 e VO para virar DC', 8, '#a00000')

# ---------------------------------------------------------------------------
# Teclado 4x4
# ---------------------------------------------------------------------------
frame(1240, 340, 560, 420, 'Teclado 4x4: linhas LA..LD (595), colunas K0..K3 (PD0..PD3, pull-up)')
tx, ty, passo = 1420, 440, 50
teclas = ['123A', '456B', '789C', '*0#D']
for i, nome in enumerate(('LA', 'LB', 'LC', 'LD')):
    y = ty + i * passo
    b.wire((tx - 80, y), (tx + 4 * passo - 20, y))
    b.label((tx - 80, y), nome)
for j, nome in enumerate(('K0', 'K1', 'K2', 'K3')):
    x = tx + j * passo
    b.wire((x, ty - 30), (x, ty + 4 * passo - 20))
    b.label((x, ty + 4 * passo - 20), nome)
for i, linha in enumerate(teclas):
    for j, k in enumerate(linha):
        x, y = tx + j * passo, ty + i * passo
        sch.paint.append(f'<Ellipse {x - 6} {y - 6} 12 12 {AZUL} 1 1 #c0c0c0 1 0>')
        texto(x + 6, y - 22, k, 10, AZUL)
texto(1260, 700, 'sem proteção: duas teclas na mesma coluna põem duas saídas do 595 em curto;', 8, '#a00000')
texto(1260, 714, 'sugestão: 1k em série em LA..LD (ou diodos)', 8, '#a00000')

# ---------------------------------------------------------------------------
problemas = [p for p in verifica(sch) if not p.startswith('fio solto')]
out = os.path.join(AQUI, 'PSU - digital.sch')
open(out, 'w').write(sch.render(view=(-700, -200, 1900, 800), nome='PSU - digital'))
print('\n'.join(problemas) if problemas else 'verificação: ok (pontas nos pinos desenhados ignoradas)')
print(out)
