import schemdraw, schemdraw.elements as elm
schemdraw.config(fontsize=11)
V12, G = 22, 0
def W(*pts):
    for a, b in zip(pts, pts[1:]): elm.Line().at(a).to(b)
def net(p, nome, loc='right'):
    elm.Label().at(p).label(nome, loc=loc, fontsize=10, color='blue')
with schemdraw.Drawing(file='folha2_logica.png', show=False, dpi=150) as d:
    elm.Label().at((30, 25)).label('FOLHA 2 — detector de 220 V (lado da rede) e lógica de decisão (12 V isolado)', fontsize=13)
    # ---------- lado da rede ----------
    elm.Label().at((6, 23.3)).label('LADO DA REDE (perigo: 127/220 V)', fontsize=10, color='red')
    elm.Dot(open=True).at((0, 20)).label('F (depois do F1)', loc='left')
    elm.Diode().at((0, 20)).to((2.6, 20)).label('D1\n1N4007', loc='top')
    elm.Resistor().at((2.6, 20)).to((5.2, 20)).label('R1\n15k ½W', loc='top')
    elm.Resistor().at((5.2, 20)).to((7.8, 20)).label('R2\n15k ½W', loc='top')
    elm.Zener().reverse().at((7.8, 20)).to((10.4, 20)).label('DZ1\n100 V', loc='top')
    elm.Zener().reverse().at((10.4, 20)).to((13, 20)).label('DZ2\n100 V', loc='top')
    W((13, 20), (13, 19)); elm.Zener().reverse().at((13, 19)).to((13, 16.4)).label('DZ3 22 V\n(1N4748A)', loc='top', ofst=0.2)
    W((13, 16.4), (14.6, 16.4))
    elm.LED().at((14.6, 16.4)).to((14.6, 13.8)).label('1', loc='top', fontsize=8)
    W((14.6, 13.8), (14.6, 12.6), (0, 12.6)); elm.Dot(open=True).at((0, 12.6)).label('N', loc='left')
    elm.Label().at((6.5, 10.6)).label('Conduz só no pico da senoide quando\na rede passa de ~163 Vef (230 Vp).\n127 V +20% = 152 V → não acende\n220 V −25% = 165 V → acende', fontsize=9, halign='center')
    elm.Label().at((4, 7)).label('DZ1, DZ2 = 1N4764A (100 V 1 W)\nAfastar ≥ 6 mm das trilhas de 12 V.', fontsize=9)
    # opto
    W((14, 18.4), (19, 18.4), (19, 12.2), (14, 12.2), (14, 18.4))
    elm.Label().at((16.5, 18.9)).label('U2 PC817', fontsize=10)
    q = elm.NpnPhoto().anchor('base').at((16.2, 15.1)).right()
    elm.Label().at((16.6, 11.5)).label('isolação 5 kV', fontsize=8)
    # ---------- lado de 12 V ----------
    elm.Label().at((34, 23.3)).label('LADO DE BAIXA (12 V do HLK-PM12, isolado da rede)', fontsize=10, color='green')
    W((q.collector[0], V12), (66, V12)); W((22, G), (66, G))
    elm.Label().at((q.collector[0], V12)).label('+12 V', loc='left'); elm.Label().at((22, G)).label('0 V', loc='left')
    elm.Capacitor(polar=True).at((66, V12)).to((66, G)).label('C1 470µ 25 V\n+ 100 nF', loc='top', ofst=0.2)
    elm.Dot().at((66, V12)); elm.Dot().at((66, G))
    W(q.collector, (q.collector[0], V12))
    W(q.emitter, (q.emitter[0], 11), (24, 11))
    net((q.collector[0], 17.5), '4', 'left'); net((q.emitter[0], 13), '3', 'left')
    # gate: 10k // 10n
    elm.Dot().at((24, 11)); 
    elm.Resistor().at((24, 11)).to((24, G)).label('R3\n10k', loc='bottom', ofst=0.2)
    W((24, 11), (26, 11)); elm.Capacitor().at((26, 11)).to((26, G)).label('C2\n10n', loc='bottom', ofst=0.2)
    elm.Dot().at((24, G)); elm.Dot().at((26, G))
    W((26, 11), (28.2, 11))
    # SCR
    elm.Resistor().at((29.5, V12)).to((29.5, 16)).label('R4\n680 ½W', loc='bottom', ofst=0.2); elm.Dot().at((29.5, V12))
    scr = elm.SCR().down().at((29.5, 13.4)).label('Q3\n2N5060', loc='bottom', ofst=0.3)
    W((29.5, 16), (29.5, 13.4)); elm.Dot().at((29.5, 14.6)); elm.Label().at((29.9, 14.6)).label('LAT', fontsize=10, color='blue', halign='left')
    W(scr.gate, (28.2, scr.gate[1]), (28.2, 11)); elm.Dot().at((26, 11))
    W(scr.end, (29.5, G)); elm.Dot().at((29.5, G))
    elm.Label().at((29.5, 5.5)).label('trava: dispara no 1º pico\nde 220 V e fica ligada\naté faltar o 12 V', fontsize=9, halign='left', ofst=(0.6, 0))
    # trava -> descarrega o temporizador
    W((29.5, 14.6), (31.5, 14.6))
    elm.Diode().reverse().at((31.5, 14.6)).to((34.5, 14.6)).label('D4\n1N4148', loc='top')
    elm.Resistor().at((34.5, 14.6)).to((37.5, 14.6)).label('R9\n220', loc='top')
    W((37.5, 14.6), (40.5, 14.6), (40.5, 13))
    # temporizador
    x = 40.5
    elm.Dot().at((x, V12))
    elm.Resistor().at((x, V12)).to((x, 16.5)).label('R8\n1 M', loc='bottom', ofst=0.2)
    W((x, 16.5), (x, 13))
    elm.Capacitor().at((x, 13)).to((x, G)).label('C3\n1 µF\nfilme', loc='bottom', ofst=0.2); elm.Dot().at((x, G))
    elm.Dot().at((x, 13)); elm.Dot().at((x, 14.6))
    elm.Label().at((x-0.4, 12.3)).label('TIM', fontsize=10, color='blue', halign='right')
    W((x, 16.5), (42.5, 16.5)); elm.Diode().at((42.5, 16.5)).to((42.5, V12)).label('D2\n1N4148', loc='bottom', ofst=0.2); elm.Dot().at((42.5, V12)); elm.Dot().at((x, 16.5))
    elm.Label().at((30.5, 20.4)).label('Tiristor disparado: segura TIM em ~1,6 V\n(nunca chega a 4 V → K não liga)', fontsize=9, halign='left')
    elm.Label().at((41.5, 5.5)).label('TIM chega a 4 V em 0,4 s.\nD2 descarrega C3 quando\no 12 V cai.', fontsize=9, halign='left')
    # divisor 4 V
    x = 45.5
    elm.Dot().at((x, V12))
    elm.Resistor().at((x, V12)).to((x, 12)).label('R5\n20k', loc='bottom', ofst=0.2)
    elm.Resistor().at((x, 12)).to((x, G)).label('R6\n10k', loc='bottom', ofst=0.2); elm.Dot().at((x, G))
    elm.Dot().at((x, 12)); elm.Label().at((x+0.3, 11.4)).label('4 V', fontsize=10, color='blue', halign='left')
    # comparador
    o = elm.Opamp(leads=True).anchor('in1').at((49, 13)).right()
    elm.Label().at(o.center).label('U1a', fontsize=8, ofst=(-0.3, 0))
    W((x, 12), (47.5, 12), (47.5, o.in1[1]), o.in1)
    W(o.in2, (o.in2[0]-1.2, o.in2[1])); elm.Label().at((o.in2[0]-1.4, o.in2[1])).label('TIM', fontsize=10, color='blue', halign='right', valign='center')
    elm.Label().at(o.in1).label('(2) −', fontsize=8, halign='right', ofst=(-0.1, 0.35))
    elm.Label().at(o.in2).label('(3) +', fontsize=8, halign='right', ofst=(-0.1, -0.35))
    elm.Label().at(o.out).label('(1)', fontsize=8, ofst=(0, 0.35))
    elm.Label().at((47, 20.6)).label('U1 = LM393: pino 8 = +12 V, 4 = 0 V.\nU1b sem uso: 5 → 0 V, 6 → 4 V, 7 aberto.', fontsize=9, halign='left')
    xo = 56
    W(o.out, (xo, o.out[1])); elm.Dot().at((xo, o.out[1]))
    elm.Resistor().at((xo, 18.5)).to((xo, o.out[1])).label('R10\n10k', loc='bottom'); elm.Vdd().at((xo, 18.5)).label('+12 V', fontsize=8)
    W((xo, o.out[1]), (xo, 9)); elm.Resistor().at((xo, 9)).to((58.5, 9)).label('R11 4k7', loc='top')
    q1 = elm.BjtNpn().anchor('base').at((58.5, 9)).right().label('Q1\nBC337', loc='right')
    W(q1.emitter, (q1.emitter[0], G)); elm.Dot().at((q1.emitter[0], G))
    xc = q1.collector[0]
    W(q1.collector, (xc, 12))
    elm.Inductor2(loops=2).at((xc, 16)).to((xc, 12)).label('K\n(4PDT 12 V)', loc='bottom')
    W((xc, 16), (xc, V12)); elm.Dot().at((xc, V12))
    elm.Diode().at((xc-1.4, 12)).to((xc-1.4, 16)).label('D3', loc='top', fontsize=9)
    W((xc-1.4, 12), (xc, 12)); W((xc-1.4, 16), (xc, 16)); elm.Dot().at((xc, 12)); elm.Dot().at((xc, 16))
    elm.Label().at((xc+0.6, 18.3)).label('opcional: LED "127 V"\n+ 2k2 em paralelo com K', fontsize=8, halign='left')
    elm.Label().at((20, -2.5)).label(
        'K liga só se TIM chegar a 4 V (0,4 s depois do 12 V) sem o tiristor ter disparado, ou seja, sem nenhum pico de 220 V.\n'
        'Se a rede passar de ~163 V a qualquer momento, o tiristor dispara, descarrega TIM e K solta em ~10 ms (série/220). Só decide de novo depois de tirar da tomada.',
        halign='left', fontsize=10)
