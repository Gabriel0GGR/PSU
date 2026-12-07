#!/usr/bin/env python3
"""Gera "PSU - controle.sch" (Qucs-S): circuito do Proteus corrigido, no estilo dos
esquemáticos do projeto: canal + em cima, canal - espelhado embaixo, GND no meio,
blocos com fios e rótulos entre blocos (CVP, VLP, CP, FVP1...).

Rodar: python3 gera_controle.py  (grava ao lado e imprime a verificação)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../.claude/skills/desenho-qucs/scripts'))
from qucs_draw import Schematic, verifica  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
sch = Schematic()
# fontes_ideais: alimentações ideais (False quando o módulo de entrada desenha Vp50, Vn12...)
# pwm: 'fixo' (Vrect com duty constante) ou 'rampa' (subcircuito PWL de pwm_rampa.lib)
BUF_LIB = os.path.join(AQUI, 'buffer.lib')
MODO = dict(fontes_ideais=True, pwm='fixo', pwm_lib=os.path.join(AQUI, 'pwm_rampa.lib'), pwm_sub='PWM_RAMPA')


def frame(b, x0, y0, x1, y1, title):
    """Moldura e título de um bloco (coordenadas locais)."""
    ax, ay = b.g((x0, y0))
    bx, by = b.g((x1, y1))
    x, y = min(ax, bx), min(ay, by)
    w, h = abs(bx - ax), abs(by - ay)
    sch.paint.append(f'<Rectangle {x} {y} {w} {h} #808080 1 2 #c0c0c0 1 0>')
    sch.paint.append(f'<Text {x + 10} {y + 6} 11 #000080 0 "{title}">')


# ---------------------------------------------------------------------------
# Referência: PWM do ATmega -> inversor Q7 -> push-pull Q5/Q6 -> filtro RC duplo -> CVP
# ---------------------------------------------------------------------------
def referencia(neg):
    """Pino do PWM (ATmega) -> filtro RC duplo (1k/4,7uF, corte ~34 Hz) -> CVP/CVN.
    Sem o inversor Q7/Q10 e o push-pull Q5/Q6, Q8/Q9 do esquema original, que não
    deixavam a referência descer de ~0,8 V (saída mínima ~7,5 V)."""
    s = '-' if neg else '+'
    n = dict(pwm='PWMN' if neg else 'PWMP', cv='CVN' if neg else 'CVP')
    r = dict(R1='R2', C3='C4', R57='R60', C8='C10') if neg else dict(R1='R1', C3='C3', R57='R57', C8='C8')
    b = sch.block(-40, 0, mirror=neg, title=f'Referência {s}')
    frame(b, 0, -180, 520, -480, f'Referência {s}: PWM{s} (ATmega) -> filtro -> CV{s}')
    # buffer U8 (74LVC2G34) alimentado pela VREF: o filtro recebe 0 a 4,11 V, sem depender do 5 V;
    # R86/R87 100k: no reset o pino do ATmega fica solto e a referência tem de ficar em 0 V
    b.wire(b.P(20, -330), b.P(50, -330))
    b.label(b.P(20, -330), n['pwm'])
    rpd = b.R('R87' if neg else 'R86', 35, -280, '100 kOhm', rot=1)
    b.wire(b.P(35, -330), rpd['2'])
    b.gnd(rpd['1'])
    u8 = b.SpLib3('U8B' if neg else 'U8A', 80, -300, BUF_LIB, 'BUF125')
    b.label(u8['3'], 'VREF')
    r1 = b.R(r['R1'], 160, -330, '1 kOhm')
    b.wire(u8['2'], r1['1'])
    c3 = b.C(r['C3'], 230, -270, '4.7 uF', rot=1)
    b.wire(r1['2'], b.P(230, -330), c3['2'])
    b.gnd(c3['1'])
    r57 = b.R(r['R57'], 310, -330, '1 kOhm')
    b.wire(b.P(230, -330), r57['1'])
    c8 = b.C(r['C8'], 400, -270, '4.7 uF', rot=1)
    b.wire(r57['2'], b.P(400, -330), c8['2'])
    b.gnd(c8['1'])
    b.wire(b.P(400, -330), b.P(470, -330))
    b.label(b.P(470, -330), n['cv'])
    b.text(130, -230, 'U8: 74LVC2G34 na VREF (0-4,11 V)', size=9)
    return b




# ---------------------------------------------------------------------------
# Potência: amp. de erro -> driver -> 2 Darlingtons em paralelo -> shunt -> VL
# ---------------------------------------------------------------------------
def potencia(neg):
    s = '-' if neg else '+'
    if neg:
        r = dict(Q11='Q12', Q1='Q2', R63='R66', R64='R65', R5='R6', R28='R30', R61='R62',
                 Q3='Q4', R54='R71', C5='C11', R27='R29', U='U2D', R23='R25', R24='R26', D16='D17')
        n = dict(vs='Vn50', vl='VLN', ps='PSN', fb='FBN', cv='CVN')
    else:
        r = {k: k for k in ('Q11', 'Q1', 'R63', 'R64', 'R5', 'R28', 'R61', 'Q3', 'R54', 'C5',
                            'R27', 'R23', 'R24', 'D16')}
        r['U'] = 'U2C'
        n = dict(vs='Vp50', vl='VLP', ps='PSP', fb='FBP', cv='CVP')
    tip = 'TIP142' if neg else 'TIP147'
    b = sch.block(870, 0, mirror=neg)
    frame(b, -300, -760, 720, -270, f'Potência {s}: amp. de erro, driver, {tip} x2, shunt')
    # Darlingtons: emissor (resistor 0,33) no {vs}, coletores juntos -> shunt -> VL
    # o espelho do bloco já vira o transistor na metade negativa
    q11 = b.TIP(r['Q11'], 100, -600, tip)
    q1 = b.TIP(r['Q1'], 260, -600, tip)
    for q, rn, x in ((q11, r['R63'], 120), (q1, r['R64'], 280)):
        re_ = b.R(rn, x, -510, '0.33 Ohm', rot=1)
        b.wire(q['E'], re_['2'])
        b.label(re_['1'], n['vs'])
    b.wire(q11['C'], b.P(120, -660), b.P(280, -660), q1['C'])
    b.wire(b.P(280, -660), b.P(320, -660))
    sh = b.R(r['R5'], 350, -660, '0.1 Ohm')
    b.wire(b.P(320, -660), sh['1'])
    b.label(b.P(240, -660), n['ps'])
    b.wire(sh['2'], b.P(560, -660))
    b.label(b.P(560, -660), n['vl'])
    # capacitor de saída 680 uF (polo dominante) com ESR de 50 mohm
    c26 = b.C('C27' if neg else 'C26', 620, -610, '680 uF', rot=1)
    b.wire(b.P(560, -660), b.P(620, -660), c26['2'])
    rc = b.R('RC27' if neg else 'RC26', 620, -520, '0.05 Ohm', rot=1)
    b.wire(c26['1'], rc['2'])
    b.gnd(rc['1'])
    # pré-carga 1 k (10 W): coletores -> trilho oposto, antes do shunt (fora da medida de corrente)
    rp = b.R('R78' if neg else 'R77', 260, -720, '1 kOhm')
    b.wire(b.P(200, -660), b.P(200, -720), rp['1'])
    b.wire(rp['2'], b.P(330, -720))
    b.label(b.P(330, -720), 'Vp50' if neg else 'Vn50')
    # resistores de base e driver
    r28 = b.R(r['R28'], 70, -560, '22 kOhm', rot=1)
    r61 = b.R(r['R61'], 230, -560, '22 kOhm', rot=1)
    b.wire(q11['B'], r28['2'])
    b.wire(q1['B'], r61['2'])
    b.wire(r28['1'], b.P(70, -450), b.P(230, -450), r61['1'])
    q3 = b.Q(r['Q3'], 150, -410, 'BD140' if neg else 'BD139')
    b.wire(q3['C'], b.P(150, -450))
    r54 = b.R(r['R54'], 150, -340, '1 kOhm', rot=1)
    b.wire(q3['E'], r54['2'])
    b.gnd(r54['1'])
    c5 = b.C(r['C5'], 90, -350, '100 pF', rot=1)
    b.wire(q3['B'], b.P(90, -410), c5['2'])
    b.gnd(c5['1'])
    r27 = b.R(r['R27'], 40, -410, '47 kOhm')
    b.wire(r27['2'], b.P(90, -410))
    u = b.OP(r['U'], -50, -410)
    b.wire(u['O'], r27['1'])
    # compensação tipo II: Rf 150k em série com Cf 1 nF (rejeita o ripple de 120 Hz)
    cf = b.C('C29' if neg else 'C28', -70, -320, '1 nF')
    rf = b.R('R73' if neg else 'R72', 30, -320, '150 kOhm')
    b.wire(u['-'], b.P(-100, -390), b.P(-100, -320), cf['1'])
    b.wire(cf['2'], rf['1'])
    b.wire(rf['2'], b.P(60, -360), b.P(10, -360), u['O'])
    # entradas do amp. de erro
    if neg:
        # somador: - recebe FBN (divisor de VLN + referência CVN por R67); + no GND
        b.wire(u['+'], b.P(-110, -430))
        b.gnd(b.P(-110, -430))
        b.wire(b.P(-100, -390), b.P(-120, -390))
        b.label(b.P(-120, -390), n['fb'])
        # referência: CVN -> R79 1,5k -> (C30 4,7uF ao GND) -> R67 1,5k -> nó somador FBN
        # (terceiro polo: tira o resíduo do PWM; em DC continuam 3 k + os 2 k do filtro = 5 k)
        r67 = b.R('R67', -150, -390, '1.5 kOhm')
        c30 = b.C('C30', -200, -360, '4.7 uF', rot=1)
        b.gnd(c30['1'])
        r79 = b.R('R79', -250, -390, '1.5 kOhm')
        b.wire(r79['2'], r67['1'])
        b.label(r79['1'], n['cv'])
    else:
        # referência: CVP -> R80 1,5k -> (C31 470nF ao GND) -> entrada + (terceiro polo; menor que o C30
        # porque lá o capacitor descarrega também por R67: assim os dois lados têm o mesmo atraso)
        r80 = b.R('R80', -150, -430, '1.5 kOhm')
        b.wire(u['+'], r80['2'])
        c31 = b.C('C31', -110, -460, '470 nF', rot=1)
        b.gnd_up(c31['2'])
        b.label(r80['1'], n['cv'])
        b.wire(b.P(-100, -390), b.P(-120, -390))
        b.label(b.P(-120, -390), n['fb'])
    # divisor de realimentação pendurado em VL
    # ganho 11,4 / 11,5: ~47 V com a referência de 4,11 V (lado +: 47k / 4,53k; lado -: 57,6k / 5k)
    r23 = b.R(r['R23'], 500, -620, '57.6 kOhm' if neg else '47 kOhm', rot=1)
    b.wire(r23['2'], b.P(500, -660))
    r24 = b.R(r['R24'], 500, -530, '5.6 kOhm' if neg else '4.53 kOhm', rot=1)
    b.wire(r23['1'], r24['2'])
    b.gnd(r24['1'])
    # zener 12 V: catodo no nó (positivo) / anodo no nó (negativo)
    dz = b.Z(r['D16'], 450, -560, '12', rot=1 if neg else 3)
    b.wire(r23['1'], b.P(450, -590), dz['A' if neg else 'K'])
    b.gnd(dz['K' if neg else 'A'])
    b.wire(b.P(500, -580), b.P(560, -580))
    b.label(b.P(560, -580), n['fb'])
    return b




# ---------------------------------------------------------------------------
# Corrente: divisores dos dois lados do shunt -> diferencial (ganho ~167) -> CP/CN
# ---------------------------------------------------------------------------
def coluna(b, x, top_label, rtop, pot, rbot, zener, ztap, zx, zpos):
    """Divisor vertical: rótulo em cima, R de cima, trimpot (opcional), R de baixo ao GND.
    Devolve o ponto do nó (no fio entre o trimpot e o R de baixo) na altura ztap."""
    b.wire(b.P(x, -670), b.P(x, -650))
    b.label(b.P(x, -670), top_label)
    rt = b.R(rtop[0], x, -620, rtop[1], rot=1)
    b.wire(b.P(x, -650), rt['2'])
    if pot:
        rv = b.Pot(pot[0], x, -550, '1k', pos=pot[1], rot=1)
        b.wire(rv['M'], b.P(x - 20, -590), rt['1'])
        b.wire(rv['B'], b.P(x, -470))
    else:
        b.wire(rt['1'], b.P(x, -470))
    rb = b.R(rbot[0], x, -440, rbot[1], rot=1)
    b.gnd(rb['1'])
    dz = b.Z(zener, zx, ztap + 30, '12', rot=1 if zpos else 3)
    b.wire(b.P(x, ztap), b.P(zx, ztap))
    b.gnd(dz['K' if zpos else 'A'])
    return b.P(x, ztap)


def corrente(neg):
    s = '-' if neg else '+'
    b = sch.block(1800, 0, mirror=neg)
    frame(b, -200, -700, 460, -340, f'Corrente {s}: shunt R{6 if neg else 5} -> diferencial -> C{"N" if neg else "P"}')
    if neg:
        # + do diferencial vem do lado da saída (VLN), - do lado dos transistores (PSN)
        na = coluna(b, -100, 'VLN', ('R16', '47 kOhm'), None, ('R18', '5.6 kOhm'), 'D13', -500, -150, True)
        nb = coluna(b, 0, 'PSN', ('R15', '47 kOhm'), None, ('R17', '5.6 kOhm'), 'D15', -480, 40, True)
        r = dict(Ra='R21', Rb='R22', Rg='R19', Rf='R20', U='U2B', Ro='R4', Dz='D2', out='CN', Roff='R85')
    else:
        na = coluna(b, -100, 'PSP', ('R7', '47 kOhm'), None, ('R9', '5.6 kOhm'), 'D14', -500, -150, False)
        nb = coluna(b, 0, 'VLP', ('R8', '47 kOhm'), None, ('R10', '5.6 kOhm'), 'D12', -480, 40, False)
        r = dict(Ra='R13', Rb='R14', Rg='R11', Rf='R12', U='U2A', Ro='R3', Dz='D1', out='CP', Roff='R84')
    u = b.OP(r['U'], 200, -480)
    ra = b.R(r['Ra'], 100, -500, '1 kOhm')
    b.wire(na, ra['1'])
    b.wire(ra['2'], u['+'])
    rg = b.R(r['Rg'], 140, -530, '680 kOhm', rot=1)
    b.gnd_up(rg['2'])
    rb = b.R(r['Rb'], 100, -420, '1 kOhm')
    b.wire(nb, b.P(60, -480), b.P(60, -420), rb['1'])
    b.wire(rb['2'], b.P(140, -420), b.P(140, -460), u['-'])
    rf = b.R(r['Rf'], 210, -390, '680 kOhm')
    b.wire(u['O'], b.P(280, -480), b.P(280, -390), rf['2'])
    b.wire(rf['1'], b.P(140, -390), b.P(140, -420))
    ro = b.R(r['Ro'], 320, -480, '1 kOhm')
    b.wire(b.P(280, -480), ro['1'])
    dz = b.Z(r['Dz'], 380, -450, '5.1', rot=3)
    b.wire(ro['2'], b.P(380, -480), dz['K'])
    b.gnd(dz['A'])
    b.wire(b.P(380, -480), b.P(420, -480))
    b.label(b.P(420, -480), r['out'])
    # offset positivo (sem trimpot): VREF / 13 = 0,32 V no ADC, o zero nunca fica abaixo de 0
    roff = b.R(r['Roff'], 380, -540, '12 kOhm', rot=1)
    b.wire(roff['1'], b.P(380, -480))
    b.label(roff['2'], 'VREF')
    b.text(-180, -360, 'R7..R10: rede casada (razão <= 0,05 %), sem trimpot', size=9)
    return b


# ---------------------------------------------------------------------------
# Tensão: escala alta (47k) e baixa (12k) -> seguidor (+) / inversor (-) -> FV1/FV2
# ---------------------------------------------------------------------------
def escala(b, x0, neg, nm, top_label, out_label):
    """Uma escala de medida de tensão. nm: nomes (Rtop, Rbot/Rin, Dz, U, Rf, Ro, Dout)."""
    b.wire(b.P(x0, -670), b.P(x0, -650))
    b.label(b.P(x0, -670), top_label)
    rt = b.R(nm['Rtop'], x0, -620, nm['vtop'], rot=1)
    b.wire(b.P(x0, -650), rt['2'])
    if not neg:
        # seguidor: divisor Rtop / Rbot (0,1 %, sem trimpot: a calibração digital corrige)
        node = b.P(x0, -490)
        b.wire(rt['1'], node)
        rb = b.R(nm['Rbot'], x0, -440, nm['vbot'], rot=1)
        b.wire(node, rb['2'])
        b.gnd(rb['1'])
        dz = b.Z(nm['Dz'], x0 - 50, -460, '12', rot=3)
        b.wire(b.P(x0, -490), b.P(x0 - 50, -490))
        b.gnd(dz['A'])
        u = b.OP(nm['U'], x0 + 120, -470)
        b.wire(b.P(x0, -490), u['+'])
        b.wire(u['-'], b.P(x0 + 60, -450), b.P(x0 + 60, -410), b.P(x0 + 200, -410),
               b.P(x0 + 200, -470))
        out = b.P(x0 + 180, -470)
        b.wire(u['O'], out)
    else:
        # inversor U4B/U4D: ganho Rf / (Rtop + Rin), sem trimpot
        node = b.P(x0, -530)
        b.wire(rt['1'], node)
        dz = b.Z(nm['Dz'], x0 - 50, -500, '12', rot=1)
        b.wire(node, b.P(x0, -530), b.P(x0 - 50, -530), dz['A'])
        b.gnd(dz['K'])
        rin = b.R(nm['Rbot'], x0 + 50, -470, '5.6 kOhm')
        b.wire(node, b.P(x0, -470), rin['1'])
        u = b.OP(nm['U'], x0 + 140, -490)
        b.wire(rin['2'], u['-'])
        b.wire(u['+'], b.P(x0 + 100, -540))
        b.gnd_up(b.P(x0 + 100, -540))
        rf = b.R(nm['Rf'], x0 + 150, -410, nm['vbot'])
        b.wire(rf['1'], b.P(x0 + 90, -410), b.P(x0 + 90, -470))
        out = b.P(x0 + 220, -490)
        b.wire(u['O'], out)
        b.wire(rf['2'], b.P(x0 + 220, -410), out)
    ro = b.R(nm['Ro'], x0 + 250, -490 if neg else -470, '1 kOhm')
    b.wire(out, ro['1'])
    yo = -490 if neg else -470
    dz2 = b.Z(nm['Dout'], x0 + 310, yo + 30, '5.1', rot=3)
    b.wire(ro['2'], b.P(x0 + 310, yo), dz2['K'])
    b.gnd(dz2['A'])
    b.wire(b.P(x0 + 310, yo), b.P(x0 + 350, yo))
    b.label(b.P(x0 + 350, yo), out_label)


def tensao(neg):
    s = '-' if neg else '+'
    b = sch.block(2400, 0, mirror=neg)
    frame(b, -120, -700, 830, -300, f'Tensão {s}: escala alta (~47 V) e baixa (~15,6 V) -> ADC, sem trimpots')
    if neg:
        escala(b, 0, True, dict(Rtop='R36', vtop='56 kOhm', Rbot='R37', Dz='D4', U='U4B',
                                Rf='R38', vbot='5.36 kOhm', Ro='R40', Dout='D6'), 'VLN', 'FVN1')
        escala(b, 420, True, dict(Rtop='R43', vtop='15 kOhm', Rbot='R44', Dz='D8', U='U4D',
                                  Rf='R45', vbot='5.36 kOhm', Ro='R47', Dout='D10'), 'VLN', 'FVN2')
    else:
        escala(b, 0, False, dict(Rtop='R34', vtop='56 kOhm', Rbot='R35', vbot='5.36 kOhm',
                                 Dz='D3', U='U4A', Ro='R39', Dout='D5'), 'VLP', 'FVP1')
        escala(b, 420, False, dict(Rtop='R41', vtop='15 kOhm', Rbot='R42', vbot='5.36 kOhm',
                                   Dz='D7', U='U4C', Ro='R46', Dout='D9'), 'VLP', 'FVP2')
    return b


# ---------------------------------------------------------------------------
# Saída: relé (NA -> VL), carga de 16 ohm com amperímetro
# ---------------------------------------------------------------------------
def saida(neg):
    s = '-' if neg else '+'
    b = sch.block(3430, 0, mirror=neg)
    rl, d, rc, pr = ('RL2', 'D19', 'R53', 'test_m') if neg else ('RL1', 'D18', 'R52', 'test_p')
    frame(b, -160, -700, 330, -360, f'Saída {s}: relé e carga de teste')
    k = b.Relay(rl, 100, -540)
    coil = b.R(rl + '_coil', 0, -540, '240 Ohm', rot=1)
    b.wire(k['+'], b.P(40, -570), b.P(0, -570))
    b.wire(k['-'], b.P(40, -510), b.P(0, -510))
    dd = b.D4007(d, -60, -540, rot=3)
    b.wire(b.P(0, -570), b.P(-60, -570), dd['K'])
    b.wire(b.P(0, -510), b.P(-60, -510), dd['A'])
    b.wire(b.P(-60, -570), b.P(-100, -570))
    b.label(b.P(-100, -570), 'RLY')
    b.gnd(b.P(0, -480))
    b.wire(b.P(0, -510), b.P(0, -480))
    b.wire(k['NO'], b.P(130, -640))
    b.label(b.P(130, -640), 'VLN' if neg else 'VLP')
    b.wire(k['NC'], b.P(150, -600), b.P(200, -600))
    b.gnd_up(b.P(200, -600))
    # COM -> carga R52/R53 -> amperímetro -> GND
    rl_ = b.R(rc, 190, -500, '16 Ohm', rot=1, style='US')
    b.wire(k['COM'], b.P(130, -470), b.P(160, -470), b.P(160, -540), b.P(190, -540), rl_['2'])
    p = b.IProbe(pr, 260, -470)
    b.wire(rl_['1'], p['1'])
    b.wire(p['2'], b.P(300, -470), b.P(300, -440))
    b.gnd(b.P(300, -440))
    return b




# ---------------------------------------------------------------------------
# Meio: alimentações, ATmega (fontes de PWM e ON), driver dos relés, AREF, simulação
# ---------------------------------------------------------------------------
def meio():
    b = sch.block(-40, 0)
    frame(b, 0, -150, 1720, 150, 'Alimentações, ATmega (PWM+/PWM-/ON), driver dos relés, VREF (= AREF)')
    # alimentações: positivas em cima, negativas embaixo, GND no meio
    if MODO['fontes_ideais']:
        for x, name, val, lab in ((40, 'V3', '12 V', 'Vp12'), (120, 'V5', '50 V', 'Vp50'), (200, 'V6', '5 V', 'Vcc')):
            v = b.V(name, x, -60, val)
            b.label(v['+'], lab)
            b.gnd(v['-'])
        for x, name, val, lab in ((40, 'V4', '12 V', 'Vn12'), (120, 'V8', '50 V', 'Vn50')):
            v = b.V(name, x, 60, val)
            b.gnd_up(v['+'])
            b.label(v['-'], lab)
    else:
        b.text(30, -60, 'Vp50, Vn50, Vp12, Vn12 e Vcc', size=9)
        b.text(30, -40, 'vêm do módulo de entrada (abaixo)', size=9)
    # ATmega: PWM+ / PWM- (Vrect 5 V, período 204,8 us = 20 MHz / 4096) com 25 ohm do pino
    rp = b.R('R_pwm_p', 350, -110, '25 Ohm')
    b.wire(rp['2'], b.P(420, -110))
    b.label(b.P(420, -110), 'PWMP')
    rn = b.R('R_pwm_m', 350, 110, '25 Ohm')
    b.wire(rn['2'], b.P(420, 110))
    b.label(b.P(420, 110), 'PWMN')
    if MODO['pwm'] == 'rampa':
        # os dois PWM varrem o duty de 0 a 100 % (pwm_rampa.lib): 1 = PWM+, 3 = PWM-, 2 = GND
        u = b.SpLib3('X_pwm', 300, 0, MODO['pwm_lib'], MODO['pwm_sub'])
        b.wire(u['1'], b.P(270, -110), rp['1'])
        b.wire(u['3'], b.P(270, 110), rn['1'])
        b.wire(u['2'], b.P(360, -30))
        b.gnd(b.P(360, -30))
        b.text(380, 10, 'duty 0 -> 100 % em rampa', size=9)
    else:
        vp = b.Vrect('V_pwm_p', 300, -60, '102.4 us', '102.4 us')
        b.gnd(vp['-'])
        b.wire(vp['+'], b.P(300, -110), rp['1'])
        vn = b.Vrect('V_pwm_m', 300, 60, '102.4 us', '102.4 us', rot=3)
        b.gnd_up(vn['-'])
        b.wire(vn['+'], b.P(300, 110), rn['1'])
        b.text(240, -20, 'duty = TH/(TH+TL)', size=9)
    # ATmega: ON (PB0) em 5 V = relés fechados
    vo = b.V('V_on', 520, -60, '5 V')
    b.gnd(vo['-'])
    ro = b.R('R_on', 570, -110, '25 Ohm')
    b.wire(vo['+'], b.P(520, -110), ro['1'])
    b.wire(ro['2'], b.P(640, -110))
    b.label(b.P(640, -110), 'ON')
    # driver dos relés: Q13 (NPN) puxa a base do Q14 (PNP), que liga RLY ao +12 V
    r68 = b.R('R68', 760, 60, '4.7 kOhm')
    b.wire(r68['1'], b.P(700, 60))
    b.label(b.P(700, 60), 'ON')
    q13 = b.Q('Q13', 840, 60, '2N2222')
    b.wire(r68['2'], q13['B'])
    b.gnd(b.P(840, 120))
    b.wire(q13['E'], b.P(840, 120))
    r69 = b.R('R69', 840, -10, '4.7 kOhm', rot=1)
    b.wire(q13['C'], r69['1'])
    r70 = b.R('R70', 840, -100, '10 kOhm', rot=1)
    b.label(r70['2'], 'Vp12')
    b.wire(r69['2'], b.P(840, -60), r70['1'])
    q14 = b.Q('Q14', 930, -60, '2N2907', mirror=1)
    b.wire(b.P(840, -60), q14['B'])
    b.label(q14['E'], 'Vp12')
    b.wire(q14['C'], b.P(930, 0), b.P(990, 0))
    b.label(b.P(990, 0), 'RLY')
    # VREF 4,11 V = AREF do ATmega e alimentação dos buffers U8 (74LVC2G34): TL431 + NPN Q15 (seguidor dentro da
    # malha: R75/R76 medem o emissor), base por R74 3,3k do +12 V, R82 1k de polarização,
    # compensação C33 100 nF + R83 10k do catodo ao REF, C32 100 uF + C7 100 nF
    tl = b.TL431('U7', 1100, -40)
    r74 = b.R('R74', 1180, -100, '3.3 kOhm', rot=1)
    b.label(r74['2'], 'Vp12')
    b.wire(r74['1'], tl['K'])
    b.gnd(tl['A'])
    q15 = b.Q('Q15', 1240, -40, '2N2222')
    b.wire(tl['K'], q15['B'])
    b.wire(q15['C'], b.P(1240, -130))
    b.label(b.P(1240, -130), 'Vp12')
    b.wire(q15['E'], b.P(1240, 20), b.P(1600, 20))
    b.label(b.P(1600, 20), 'VREF')
    r75 = b.R('R75', 1300, 50, '6.49 kOhm', rot=1)
    b.wire(b.P(1300, 20), r75['2'])
    r76 = b.R('R76', 1300, 110, '10 kOhm', rot=1)
    b.gnd(r76['1'])
    b.wire(r75['1'], b.P(1140, 80), tl['R'])
    c33 = b.C('C33', 1060, -10, '100 nF', rot=1)
    r83 = b.R('R83', 1060, 50, '10 kOhm', rot=1)
    b.wire(c33['2'], b.P(1060, -70), r74['1'])
    b.wire(c33['1'], r83['2'])
    b.wire(r83['1'], b.P(1060, 80), b.P(1140, 80))
    for x, nome, val in ((1360, 'C7', '100 nF'), (1480, 'R82', '1 kOhm'), (1540, 'R_avcc', '32 kOhm')):
        e = (b.C if nome[0] == 'C' else b.R)(nome, x, 50, val, rot=1)
        b.wire(b.P(x, 20), e['2'])
        b.gnd(e['1'])
    c32 = b.C('C32', 1420, 50, '100 uF', rot=1)
    b.wire(b.P(1420, 20), c32['2'])
    rc32 = b.R('RC32', 1420, 110, '5 mOhm', rot=1)
    b.wire(c32['1'], rc32['2'])
    b.gnd(rc32['1'])
    b.text(1380, -120, 'VREF = AREF do ATmega', size=9)


def simulacao():
    b = sch.block(-40, 0)
    gx, gy = b.g((1520, -110))
    sch.extra.append(f'<SpiceOptions SpiceOptions1 1 {gx} {gy} -32 15 0 0 "DEVICE" 0 "rshunt=1e12" 1>')
    gx, gy = b.g((1520, -20))
    sch.extra.append(f'<.TR TR1 1 {gx} {gy} 0 68 0 0 "lin" 1 "0" 1 "500 ms" 1 "10001" 0 "Trapezoidal" 0 "2" 0 "1 ns" 0 "1e-16" 0 "150" 0 "0.001" 0 "1 pA" 0 "1 uV" 0 "26.85" 0 "1e-3" 0 "1e-6" 0 "1" 0 "CroutLU" 0 "no" 0 "yes" 0 "0" 0>')


def graficos():
    """Diagramas à direita, como nos esquemas do projeto."""
    for y, sig, (ymin, ymax) in ((-200, ('vlp', 'cvp', 'cp', 'fvp1', 'fvp2'), (-5, 50)),
                                  (650, ('vln', 'cvn', 'cn', 'fvn1', 'fvn2'), (-50, 5))):
        cores = ('#0000ff', '#ff0000', '#ff00ff', '#00aa00', '#00aaaa')
        sch.diagrams.append(f'  <Rect 3980 {y} 700 400 3 #c0c0c0 1 00 1 0 0.1 0.5 1 {ymin} 10 {ymax} 1 -1 0.5 1 315 0 225 1 0 0 "" "" "">')
        for s_, c in zip(sig, cores):
            sch.diagrams.append(f'\t<"ngspice/tran.v({s_})" {c} 0 3 0 0 0>')
        sch.diagrams.append('  </Rect>')


def desenha():
    """Desenha tudo no `sch` atual (gera_completo.py troca `sch` e `MODO` antes de chamar)."""
    for neg in (False, True):
        referencia(neg)
        potencia(neg)
        corrente(neg)
        tensao(neg)
        saida(neg)
    meio()


if __name__ == '__main__':
    desenha()
    simulacao()
    graficos()
    problems = verifica(sch)
    out = os.path.join(AQUI, 'PSU - controle.sch')
    open(out, 'w').write(sch.render(view=(-100, -750, 4750, 750)))
    print('\n'.join(problems) if problems else 'verificação: ok')
    print(out)
