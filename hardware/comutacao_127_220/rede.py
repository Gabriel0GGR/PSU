import schemdraw, schemdraw.elements as elm
schemdraw.config(fontsize=11)
YL, YN = 14, 0
def W(*pts):
    for a, b in zip(pts, pts[1:]): elm.Line().at(a).to(b)
def box(x0, y0, x1, y1, txt):
    W((x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)); elm.Label().at(((x0+x1)/2,(y0+y1)/2)).label(txt, fontsize=10)
def spdt(com, nf, na, nome, lpos):
    """comum em com; contatos NF e NA; braço desenhado em repouso tocando NF"""
    elm.Dot().at(com)
    elm.Dot(open=True).at(nf); elm.Dot(open=True).at(na)
    # braço até perto do NF
    import math
    dx, dy = nf[0]-com[0], nf[1]-com[1]; L = math.hypot(dx, dy)
    elm.Line().at(com).to((com[0]+dx*(L-0.25)/L, com[1]+dy*(L-0.25)/L))
    elm.Label().at(nf).label('NF', fontsize=8, ofst=(0, 0.35))
    elm.Label().at(na).label('NA', fontsize=8, ofst=(0, 0.35))
    elm.Label().at(lpos).label(nome, fontsize=10)
with schemdraw.Drawing(file='folha1_rede.png', show=False, dpi=150) as d:
    elm.Label().at((19, 17.5)).label('FOLHA 1 — lado da rede: fusível, MOV, fonte de 12 V e ligação dos dois trafos pelo relé K (4 reversíveis)', fontsize=13)
    elm.Dot(open=True).at((0, YL)).label('F (fase)', loc='left')
    elm.Dot(open=True).at((0, YN)).label('N', loc='left')
    elm.Fuse().at((0, YL)).to((3.5, YL)).label('F1  T 4 A\ncerâmico 1500 A', loc='top')
    W((3.5, YL), (13, YL)); W((0, YN), (44, YN))
    # MOV
    elm.Dot().at((5, YL)); elm.Dot().at((5, YN))
    elm.RBoxVar().at((5, YL)).to((5, YN)).label('MOV\n275 Vca\n14D431K', loc='top', ofst=0.3)
    # HLK
    elm.Dot().at((8.5, YL)); elm.Dot().at((8.5, YN))
    W((8.5, YL), (8.5, 9)); W((8.5, 5), (8.5, YN))
    box(7.3, 5, 11.3, 9, 'HLK-PM12\n100–240 Vca\n→ 12 V / 3 W')
    W((11.3, 8), (13, 8)); elm.Label().at((13, 8)).label('+12 V  → folha 2', loc='right', halign='left', fontsize=10)
    W((11.3, 6), (13, 6)); elm.Label().at((13, 6)).label('0 V  → folha 2', loc='right', halign='left', fontsize=10)
    elm.Label().at((9.3, 4.2)).label('(isolada)', fontsize=9)
    # derivação para o detector
    elm.Dot().at((11.5, YL)); W((11.5, YL), (11.5, 15.4))
    elm.Label().at((11.5, 15.4)).label('F → detector de 220 V (folha 2)', loc='top', fontsize=10)
    W((13, YL), (44, YL))
    # crowbar (folha 3): triac entre F e N depois do F1, e as duas tomadas de medição
    elm.Dot().at((17, YL)); elm.Dot().at((17, YN))
    W((17, YL), (17, 9)); W((17, 4.5), (17, YN))
    box(16.1, 4.5, 17.9, 9, 'TR1\ncrowbar\n(folha 3)')
    elm.Label().at((x1 if False else 19, 4.4)).label('VM → folha 3', fontsize=9, color='blue', halign='left', ofst=(0.3, -0.4))

    # ---- trafo de potência ----
    elm.Label().at((24, 12.2)).label('TRAFO DE POTÊNCIA  (W1 = PT–VM, W2 = AM–VD; ● = início)', fontsize=10)
    x1, x2 = 19, 29
    elm.Dot().at((x1, YL)); W((x1, YL), (x1, 10))
    elm.Inductor2(loops=4).at((x1, 10)).to((x1, 5))
    elm.Label().at((x1, 10)).label('● PT', loc='left', halign='right', ofst=(-0.25, 0))
    elm.Label().at((x1, 5)).label('VM', loc='left', halign='right', ofst=(-0.25, 0))
    elm.Inductor2(loops=4).at((x2, 10)).to((x2, 5))
    elm.Label().at((x2, 10)).label('AM ●', loc='right', halign='left', ofst=(0.25, 0))
    elm.Label().at((x2, 5)).label('VD', loc='right', halign='left', ofst=(0.25, 0))
    W((x2, 5), (x2, YN)); elm.Dot().at((x2, YN))
    # Ka: comum ligado ao AM; NA -> FK; NF -> X
    ca = (26, 10.5); W((x2, 10), (x2, 10.5), ca)
    nfa, naa = (24, 9.6), (24, 11.4)
    spdt(ca, nfa, naa, 'Ka', (25.6, 9.1))
    W(naa, (24, YL)); elm.Dot().at((24, YL))
    # Kb: comum ligado ao VM; NA -> N; NF -> X
    cb = (22, 4.5); W((x1, 5), (x1, 4.5), cb)
    nfb, nab = (24, 5.4), (24, 3.6)
    spdt(cb, nfb, nab, 'Kb', (22.4, 5.4))
    W(nab, (24, YN)); elm.Dot().at((24, YN))
    # X = NF(Ka) – NF(Kb)
    W(nfa, nfb); elm.Label().at((24, 7.5)).label('X', loc='right', fontsize=10, ofst=(0.2, 0))

    # ---- trafo de controle Unitel ----
    elm.Label().at((40, 11.2)).label('TRAFO DE CONTROLE\n(Unitel 0-127-220)', fontsize=10)
    xt = 37
    c3 = (33, 12.8); elm.Dot().at((33, YL)); W((33, YL), c3)
    nf3, na3 = (33.9, 10.8), (32.1, 10.8)
    spdt(c3, nf3, na3, 'Kc', (34.4, 12.6))
    elm.Inductor2(loops=3).at((xt, 9)).to((xt, 6)); elm.Inductor2(loops=3).at((xt, 6)).to((xt, 3))
    elm.Label().at((xt, 9)).label('VM (220 V)', loc='right', halign='left', ofst=(0.6, 0))
    elm.Label().at((xt, 6)).label('AZ (127 V)  → folha 3', loc='right', halign='left', ofst=(0.6, 0))
    elm.Label().at((xt, 3)).label('PT (0)', loc='right', halign='left', ofst=(0.6, 0))
    elm.Dot().at((xt, 6))
    W(nf3, (33.9, 9), (xt, 9))
    W(na3, (32.1, 6), (xt, 6))
    W((xt, 3), (xt, YN)); elm.Dot().at((xt, YN))
    elm.Label().at((38, 1.3)).label('secundário 16+16 V → ±12 V e +5 V', loc='right', halign='left', fontsize=9)

    elm.Label().at((0, -2.6)).label(
        'K desligado (padrão: ao ligar, sem 12 V, ou rede de 220 V): Ka/Kb em NF → VM e AM unidos em X (série), rede entre PT e VD; Kc em NF → rede no VM (220) do Unitel.\n'
        'K ligado (rede de 127 V): Ka NA → AM na fase e Kb NA → VM no neutro (paralelo: PT+AM na fase, VM+VD no neutro); Kc NA → rede no AZ (127). Kd: reserva.\n'
        'K = um relé de 4 contatos reversíveis, bobina 12 Vcc (ex.: Finder 55.34 12 Vcc ou Omron MY4N DC12, com soquete).\n'
        'Crowbar (folha 3): mede W1 (PT–VM) e o trecho PT–AZ do Unitel; se algum passar de ~175 V, TR1 põe F–N em curto e F1 abre. Por isso F1 é cerâmico (1500 A).',
        halign='left', fontsize=10)
