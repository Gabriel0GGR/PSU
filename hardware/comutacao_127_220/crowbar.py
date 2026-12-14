import schemdraw, schemdraw.elements as elm
schemdraw.config(fontsize=11)

# valores (iguais aos da simulação sim/spice/comutacao/conjunto.cir)
RS, RL, CF = '820 Ω\n2 W', '100', '47 µF\n25 V'
ZA, ZB = '100 V 5 W\n1N5378B', '39 V 5 W\n1N5366B'
YF, YN = 21.5, 0

def W(*pts):
    for a, b in zip(pts, pts[1:]): elm.Line().at(a).to(b)

def cadeia(y, yr, n, r, z, c, entrada, retorno, u, pin_top, pin_bot):
    """detector: entrada → 1N4007 → R → 3 zeners → (C // R + LED do MOC) → retorno"""
    elm.Dot(open=True).at((0, y)).label(entrada, loc='left')
    elm.Diode().at((0, y)).to((2.6, y)).label(f'D{n}\n1N4007', loc='top')
    elm.Resistor().at((2.6, y)).to((5.2, y)).label(f'R{r}\n{RS}', loc='top')
    elm.Zener().reverse().at((5.2, y)).to((7.8, y)).label(f'DZ{z}\n'+ZA, loc='top', fontsize=9)
    elm.Zener().reverse().at((7.8, y)).to((10.4, y)).label(f'DZ{z+1}\n'+ZA, loc='top', fontsize=9)
    elm.Zener().reverse().at((10.4, y)).to((13, y)).label(f'DZ{z+2}\n'+ZB, loc='top', fontsize=9)
    elm.Dot().at((13, y))
    elm.Capacitor(polar=True).at((13, y)).to((13, yr)).label(f'C{c}\n{CF}', loc='bottom', ofst=0.15, fontsize=9)
    elm.Resistor().at((13, y)).to((15.6, y)).label(f'R{r+1}\n{RL}', loc='top', fontsize=9)
    # MOC3023
    W((15.9, yr - 0.7), (20.6, yr - 0.7), (20.6, y + 1.2), (15.9, y + 1.2), (15.9, yr - 0.7))
    elm.Label().at((18.25, y + 1.65)).label(f'{u} MOC3023', fontsize=10)
    W((15.6, y), (16.7, y))
    elm.LED().at((16.7, y)).to((16.7, yr + 0.9)).label('1–2', loc='bottom', fontsize=8, ofst=0.1)
    W((16.7, yr + 0.9), (16.7, yr), (0, yr)); elm.Dot().at((13, yr))
    elm.Dot(open=True).at((0, yr)).label(retorno, loc='left')
    elm.Triac().down().at((19.4, y)).to((19.4, yr + 0.9))
    W((19.4, y), (21, y)); W((19.4, yr + 0.9), (21, yr + 0.9))
    elm.Label().at((20.8, y)).label(pin_top, fontsize=8, ofst=(0, 0.3))
    elm.Label().at((20.8, yr + 0.9)).label(pin_bot, fontsize=8, ofst=(0, -0.3))
    return (21, y), (21, yr + 0.9)

with schemdraw.Drawing(file='folha3_crowbar.png', show=False, dpi=150) as d:
    elm.Label().at((17, 24.6)).label('FOLHA 3 — crowbar: se um enrolamento passar de ~175 V, curto F–N e o F1 queima', fontsize=13)
    elm.Label().at((7, 23.2)).label('TUDO AQUI ESTÁ NA REDE (perigo: 127/220 V)', fontsize=10, color='red')

    # detector A: sobre W1 do trafo de potência (PT–VM)
    a6, a4 = cadeia(17, 13.2, 5, 12, 4, 4, 'PT do trafo de potência\n(= F depois do F1)', 'VM do trafo\nde potência', 'U3', '6', '4')
    # detector B: sobre o trecho PT–AZ do Unitel
    b4, b6 = cadeia(8, 4.2, 6, 14, 7, 5, 'AZ do Unitel\n(tap 127)', 'N\n(= PT do Unitel)', 'U4', '4', '6')

    # trilhos do lado do triac
    elm.Dot(open=True).at((22, YF)).label('F (depois do F1)', loc='left')
    W((22, YF), (31, YF))
    elm.Dot(open=True).at((22, YN)).label('N', loc='left')
    W((22, YN), (31, YN))
    # pinos 4 (gate) em x = 22.5, pinos 6 (via R) em x = 24.5
    W(a4, (22.5, a4[1]), (22.5, b4[1]), b4)
    W(a6, (24.5, a6[1])); W(b6, (24.5, b6[1]))
    W((24.5, b6[1]), (24.5, a6[1]))
    elm.Dot().at((22.5, a4[1])); elm.Dot().at((24.5, a6[1]))
    elm.Resistor().at((24.5, YF)).to((24.5, a6[1] + 0.3)).label('R16\n360 Ω\n1 W', loc='bottom', ofst=0.15, fontsize=9)
    W((24.5, a6[1] + 0.3), (24.5, a6[1])); elm.Dot().at((24.5, YF))
    # triac de potência
    t = elm.Triac().down().flip().at((29, 13)).label('TR1\nBTA24-600B\n(TO-220)', loc='bottom', ofst=0.5)
    W((29, YF), (29, 13)); W(t.end, (29, YN)); elm.Dot().at((29, YF)); elm.Dot().at((29, YN))
    # gate até o barramento dos pinos 4, pulando (sem ligar) o barramento dos pinos 6
    yg = t.gate[1]
    W(t.gate, (24.85, yg)); elm.Arc2(k=0.9).at((24.85, yg)).to((24.15, yg)); W((24.15, yg), (22.5, yg))
    elm.Dot().at((22.5, yg))
    elm.Dot().at((26.5, t.gate[1]))
    elm.Resistor().at((26.5, t.gate[1])).to((26.5, YN)).label('R17\n330 Ω', loc='bottom', ofst=0.15, fontsize=9)
    elm.Dot().at((26.5, YN))
    elm.Label().at((29.4, 18.5)).label('MT2', fontsize=8, halign='left')
    elm.Label().at((29.4, 9.4)).label('MT1', fontsize=8, halign='left')

    elm.Label().at((0, -2.4)).label(
        'Ligado certo, W1 (PT–VM) e o trecho PT–AZ do Unitel ficam sempre entre 110 e 140 V (série em 220, paralelo em 127). Ligado errado (220 V em paralelo ou no tap de 127),\n'
        'chegam a 220 V: os zeners (239 V no total) conduzem, C carrega e o LED do MOC acende → o MOC dispara TR1 → curto F–N depois do F1 → F1 abre.\n'
        'Não depende da lógica nem do relé: pega detector queimado, contato colado, fio trocado e neutro rompido. C4/C5 seguram surtos de até 1 kV (o MOV já limita).\n'
        'F1 tem que ser CERÂMICO de alta capacidade (5×20, 1500 A em 250 V, ex. Littelfuse 215 4 A). TR1 sem dissipador: conduz só até F1 abrir (< 1 ms).\n'
        'MOC3023 = o de menor corrente de disparo (5 mA máx.). Pinos 4 e 6 do MOC são os terminais do fototriac (sem polaridade).',
        halign='left', fontsize=10)
