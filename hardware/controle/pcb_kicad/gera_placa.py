#!/usr/bin/env python3
"""Gera a placa de controle/potência no KiCad (posicionamento + ligações).

Coordenadas da placa em mm: x da esquerda para a direita (0..190), y da frente
para trás (0..90; a parede de trás, com a ventoinha, fica em y = 90).
No KiCad: X = OX + x, Y = OY + (90 - y).

Uso: python3 gera_placa.py   -> controle.kicad_pcb + controle_preview.png
"""
import math
import subprocess
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).parent))
from pecas import pecas  # noqa: E402

AQUI = Path(__file__).parent
SAIDA = AQUI / 'controle.kicad_pcb'
LIBS = Path('/usr/share/kicad/footprints')
W, H, R_CANTO = 190.0, 90.0, 3.0
OX, OY = 100.0, 100.0
FUROS = [(5, 5), (95, 5), (185, 5), (5, 85), (95, 85), (185, 85)]
R_FURO = 4.5                     # área livre em volta de cada furo (cabeça do M3 + folga)

# dissipadores (iguais à planta): bases no centro, aletas para fora
DISS_Y0, DISS_Y1 = -20.0, 70.0      # passa 20 mm da borda y = 0 (lado oposto à ventoinha)
DISS_X0, DISS_X1 = 30.0, 97.0     # recuados do painel (x = -5): bananas e LCD ocupam x < 30
XC = 63.5                         # linha central entre os TIPs dos dois canais
VENT_X0, VENT_X1, VENT_Y0 = 17.0, 97.0, 72.5   # ventoinha na parede lateral (y = 90), a 22 mm do painel
# Peças sob os dissipadores, sob a ventoinha e junto do painel (bananas) têm de ser baixas:
# nelas os resistores e zeners vão deitados.
BAIXAS = set()


def mm(v):
    return pcbnew.FromMM(float(v))


def kpt(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + H - y))


def bpt(v):
    """VECTOR2I do KiCad -> (x, y) da placa."""
    return pcbnew.ToMM(v.x) - OX, H - (pcbnew.ToMM(v.y) - OY)


# ------------------------------------------------------------------ posições
# ref: (x, y, direção) — (x, y) é o pad 1; direção (graus, 0 = +x, 90 = +y/para trás)
# é o sentido do pad 1 para o pad 2 (DIP: para o pad 2, ao longo da fileira).
P = {}

# --- estágio de potência, canal + (à esquerda de XC): aba dos TIPs virada para a base
TP, TM = XC - 5.06, XC + 5.06               # linha dos pinos dos TIPs + e -
for ref, y in (('Q1', 11.5), ('Q11', 28.5), ('Q16', 45.5)):
    P[ref] = (TP, y, 90)
P['R77'] = (XC - 4.2, 62.5, 90)
# resistores do canal + em pé ao longo de y (colunas junto dos TIPs), para liberar x = 30..44
for rb, yb in (('R61', 11.5), ('R28', 28.5), ('R88', 45.5)):
    P[rb] = (47.5, yb - 7.62, 90)            # base: DRV+ (pad 1, embaixo) -> base do TIP (pad 2)
for re_, ye in (('R64', 6.9), ('R63', 25.3), ('R89', 43.7)):
    P[re_] = (52.5, ye, 90)                  # emissor: +50 V (pad 1) -> emissor (pad 2, junto do E)
BAIXAS.update(('R61', 'R28', 'R88', 'R64', 'R63', 'R89'))
# --- canal - (espelhado, à direita de XC)
for ref, y in (('Q2', 22.4), ('Q12', 39.4), ('Q17', 56.4)):
    P[ref] = (TM, y, 270)
P['R78'] = (XC + 4.2, 67.6, 270)
for (rb, re_), y in ((('R62', 'R65'), 22.4), (('R30', 'R66'), 39.4), (('R90', 'R91'), 56.4)):
    P[rb] = (TM + 4.3 + 7.62, y, 180)
    P[re_] = (TM + 4.3 + 15.24, y - 10.9, 180)
    BAIXAS.update((rb, re_))

# --- coluna junto dos dissipadores: entrada de potência (trás), capacitores de saída, shunts, relés
# A borda y = 90 é a FRENTE da caixa (parede com a ventoinha, o LCD, o teclado e os bornes de saída);
# a borda y = 0 é a de trás (cabos que vêm da placa de saída).
P['J1'] = (103.0, 5.5, 0)                 # +50 / GND_P / -50 da placa de saída
P['C26'] = (104.75, 21.0, 0)
P['C27'] = (104.75, 38.6, 0)
P['R5'] = (101.5, 51.0, 0)
P['R6'] = (101.5, 58.5, 0)
P['RL1'] = (101.6, 70.8, 0, 'abs')
P['RL2'] = (124.0, 70.8, 0, 'abs')
P['J3'] = (103.0, 84.2, 0)                # saídas: OUT+ / GND_P / OUT-  (para os bornes do painel)
P['NT1'] = (108.08, 80.2, 90)             # GND (pad 1) -> GND_P (pad 2 sobre o J3.2)
# ligações Kelvin: a medida de corrente e de tensão sai direto dos terminais dos shunts
P['NT2'] = (97.5, 51.0, 0)                # COL+_S (pad 1) - COL+ (pad 2 sobre o R5.1)
P['NT4'] = (97.5, 58.5, 0)                # COL-_S - COL- (pad 2 sobre o R6.1)
P['NT3'] = (121.82, 51.0, 0)              # SAIDA+ (pad 1 sobre o R5.2) - SAIDA+_S
P['NT5'] = (121.82, 58.5, 0)              # SAIDA- (pad 1 sobre o R6.2) - SAIDA-_S               # ponto único de terra, junto do GND das saídas

# --- conectores
P['J2'] = (140.0, 5.5, 0)                 # +12 / GND / -12 / +5 da placa de saída
P['J7'] = (124.0, 81.0, 0)                # ventoinha
P['J4'] = (148.0, 84.3, 0)                # LCD (IDC 2x8) na borda da frente, lado direito
P['J5'] = (186.5, 76.0, 270)              # teclado, borda direita
# ATmega deitado no centro da metade direita: perto do 74HC595, do LCD, do teclado e das medidas
P['U1'] = (181.0, 58.0, 180)
# Kelvin: o pad de sinal de cada ponte SMD (só cobre em cima) encosta num pad de furo passante da mesma
# rede, para a ligação seguir pelas duas faces sem via
P['R7'] = (94.5, 51.0, 180)              # R7.1 = COL+_S, junto do NT2.1
P['R15'] = (86.88, 58.5, 0)              # R15.2 = COL-_S, junto do NT4.1
P['R8'] = (128.8, 51.0, 0)               # R8.1 = SAIDA+_S, junto do NT3.2
P['R16'] = (136.42, 58.5, 180)           # R16.2 = SAIDA-_S, junto do NT5.2
# U8 (SOT-23-6, só cobre em cima): cada pino encosta num pad de furo passante da mesma rede
UX, UY = 150.0, 44.0
P['U8'] = (UX, UY, -90)                  # pinos 1-3 em x = UX (de cima p/ baixo), 6-4 em x = UX + 2,3
P['R86'] = (UX - 3.0, UY + 1.6, 180) if __import__('os').environ.get('PSU_PERNAS', '1') != '0' else (UX - 3.0, UY + 1.6, -90)     # R86.1 PWM+ (pino 1), R86.2 GND (pino 2)
P['R87'] = (UX - 3.0, UY - 3.8, 180)     # R87.1 PWM- (pino 3)
P['R1'] = (UX + 5.3, UY + 2.2, 0)        # R1.1 PWM+_BUF (pino 6)
P['C7'] = (UX + 10.3, UY - 1.0, 180)     # C7.2 VREF (pino 5)
P['R2'] = (UX + 5.3, UY - 4.2, 0)        # R2.1 PWM-_BUF (pino 4)            # canto digital: pinos 2-5 junto do teclado, 11-13 do LCD
# amplificadores de erro sob o dissipador do canal +, perto dos drivers: peças baixas (<= 9 mm)
BAIXAS.update(('R72', 'R73', 'R67', 'R79', 'R80'))
# medida de tensão sob o dissipador do canal - (divisores casados juntos: mesma temperatura)
BAIXAS.update(('R39', 'R40', 'R46', 'R47'))
# drivers na faixa da borda y = 0, agora também sob os dissipadores
BAIXAS.update(('R54', 'R27', 'R29', 'R71'))

# --- grupos posicionados automaticamente: cada peça vai para o lugar livre mais perto da âncora
# do seu grupo, respeitando as zonas de altura. Ordem: maiores primeiro.
P['U2'] = (43.18, 32.39, 90)              # LM324 dos amplificadores de erro, sob o dissipador +
P['U4'] = (76.21, 62.86, 0)               # LM324 da medida de tensão, sob o dissipador -
# cristal e desacoplamento colados nos pinos do ATmega (pinos 7-10 na fileira de cima, y = 58)
P['X1'] = (158.4, 62.8, 0)                # cristal sobre os pinos 9-10 (não polarizado)
P['C2'] = (161.2, 67.3, 90)              # XTAL1 -> GND
P['C1'] = (156.6, 67.3, 90)              # XTAL2 -> GND
P['C34'] = (168.6, 61.5, 90)              # +5V (pino 7) -> GND
P['U3'] = (173.99, 69.85, 90)             # 74HC595 acima do ATmega, entre o LCD (J4) e o teclado (J5)
GRUPOS = [   # ordem: grupos pequenos e presos a um ponto primeiro (senão sobram longe da âncora)
    ((140, 82), ['Q13', 'Q14', 'R68', 'R69', 'R70', 'D18', 'D19']),  # driver dos relés
    ((150, 14), ['C41', 'C42', 'C43']),                          # entrada das alimentações
    ((43, 4.5), ['Q3', 'R54', 'R27', 'C5']),                     # driver do canal +
    ((82, 4.5), ['Q4', 'R71', 'R29', 'C11']),                    # driver do canal -
    ((168, 80), ['U3', 'J6', 'X1', 'C1', 'C2', 'C34', 'C35', 'R92', 'R31', 'C36',
                 'R93', 'C44', 'R94']),                          # ATmega, 74HC595, LCD
    ((165, 40), ['U7', 'Q15', 'R74', 'R75', 'R76', 'R82', 'R83', 'C33', 'C32', 'C3', 'R57', 'C8', 'C4', 'R60', 'C10']),  # VREF e PWM
    ((133, 54), ['R10', 'R9', 'R18', 'R17', 'R13', 'R14', 'R21', 'R22',
                 'R11', 'R12', 'R19', 'R20', 'D12', 'D14', 'D13', 'D15', 'R3', 'R4', 'R84', 'R85',
                 'D1', 'D2']),                                   # medida de corrente
    ((82, 50), ['U4', 'C39', 'C40', 'R34', 'R35', 'R36', 'R37', 'R38', 'R41', 'R42', 'R43',
                 'R44', 'R45', 'D3', 'D4', 'D7', 'D8', 'R39', 'R40', 'R46', 'R47',
                 'D5', 'D6', 'D9', 'D10']),                      # medida de tensão
    ((30, 40), ['U2', 'C37', 'C38', 'R23', 'R24', 'R25', 'R26', 'R72', 'C28', 'R73', 'C29',
                 'D16', 'D17', 'R67', 'R79', 'C30', 'R80', 'C31']),  # amplificadores de erro (resistores podem ir para a faixa do painel)
]

# zonas com limite de altura (x0, y0, x1, y1, altura máxima em mm)
ZONAS = [
    (0, 12, 30, 82, 5.0),            # bananas do painel (x < 30)
    (VENT_X0, VENT_Y0, VENT_X1, H, 5.0),   # sob a ventoinha
    (DISS_X0, 0.0, DISS_X1, DISS_Y1, 9.0),  # sob os dissipadores (erguidos >= 12 mm)
]
ALTURA = {  # altura aproximada de cada footprint acima da placa (mm)
    'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal': 3, 'D_DO-35_SOD27_P7.62mm_Horizontal': 2.5,
    'D_DO-41_SOD81_P10.16mm_Horizontal': 3.5, 'R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal': 5,
    'R_Axial_DIN0617_L17.0mm_D6.0mm_P20.32mm_Horizontal': 6.5, 'C_Disc_D5.0mm_W2.5mm_P5.00mm': 7,
    'CP_Radial_D5.0mm_P2.00mm': 12, 'CP_Radial_D6.3mm_P2.50mm': 12, 'CP_Radial_D16.0mm_P7.50mm': 32,
    'R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical': 11, 'D_DO-35_SOD27_P2.54mm_Vertical_AnodeUp': 9,
    'TO-92_Inline_Wide': 6.5, 'TO-126-3_Vertical': 13, 'DIP-14_W7.62mm_Socket': 8.5,
    'DIP-16_W7.62mm_Socket': 8.5, 'DIP-28_W7.62mm_Socket': 8.5, 'SOT-23-6': 1.5,
    'Crystal_HC49-4H_Vertical': 4, 'PinHeader_2x03_P2.54mm_Vertical': 8.5,
}


# ------------------------------------------------------------------ utilidades
def carregar(fp_id):
    lib, nome = fp_id.split(':')
    fp = pcbnew.FootprintLoad(str(LIBS / f'{lib}.pretty'), nome)
    if fp is None:
        raise SystemExit(f'footprint não encontrado: {fp_id}')
    return fp


def pad_local(fp, num):
    for p in fp.Pads():
        if p.GetNumber() == num:
            return pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
    return None


def colocar(fp, x, y, direcao, absoluto=False):
    """Põe o pad 1 em (x, y) da placa e o pad 2 na direção dada (graus, sentido anti-horário).
    Com absoluto=True a direção é a rotação do footprint."""
    fp.SetOrientationDegrees(0)
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    p1 = pad_local(fp, '1') or (0, 0)
    p2 = pad_local(fp, '2')
    ang_local = 0.0 if (p2 is None or absoluto) else math.degrees(math.atan2(-(p2[1] - p1[1]), p2[0] - p1[0]))
    rot = (direcao - ang_local) % 360
    fp.SetOrientationDegrees(rot)
    q = pad_local(fp, '1') or (0, 0)       # posição do pad 1 depois de girar (origem em 0,0)
    fp.SetPosition(pcbnew.VECTOR2I(mm(OX + x - q[0]), mm(OY + H - y - q[1])))


def caixa(fp):
    """Retângulo do courtyard em coordenadas da placa: (x0, y0, x1, y1)."""
    try:
        b = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        if b.GetWidth() == 0:
            raise ValueError
    except Exception:
        b = fp.GetBoundingBox(False)
    xa, ya = bpt(b.GetOrigin())
    xb, yb = bpt(pcbnew.VECTOR2I(b.GetRight(), b.GetBottom()))
    return min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb)


def empacotar(fps, rect, folga=0.9):
    """Coloca as peças em fileiras dentro do retângulo, na ordem dada (da esquerda p/ direita, de trás p/ frente)."""
    x0, y0, x1, y1 = rect
    def altura(fp):
        colocar(fp, 0, 0, 0); b = caixa(fp); return -(b[3] - b[1])
    fps = sorted(fps, key=altura)
    cx, cy, alt = x0, y1, 0.0
    sobrou = []
    for fp in fps:
        colocar(fp, 0, 0, 0)
        bx0, by0, bx1, by1 = caixa(fp)
        w, h = bx1 - bx0, by1 - by0
        if cx + w > x1 + 1e-6:              # próxima fileira
            cx, cy, alt = x0, cy - alt - folga, 0.0
        if cy - h < y0 - 1e-6:
            sobrou.append(fp.GetReference())
            continue
        # canto superior esquerdo do courtyard em (cx, cy)
        dx, dy = cx - bx0, cy - by1
        pos = fp.GetPosition()
        fp.SetPosition(pcbnew.VECTOR2I(pos.x + mm(dx), pos.y - mm(dy)))
        cx += w + folga
        alt = max(alt, h)
    return sobrou


def posicionar(fps, alturas, folga=0.7, passo=0.635):
    """Para cada grupo, põe as peças (maiores primeiro) no lugar livre mais perto da âncora."""
    import numpy as np
    fixos = [caixa(fps[r]) for r in P]
    ocup = np.array(fixos, dtype=float).reshape(-1, 4)
    xs = np.arange(0, W + 1e-9, passo)
    ys = np.arange(0, H + 1e-9, passo)
    gx, gy = np.meshgrid(xs, ys)
    gx, gy = gx.ravel(), gy.ravel()
    faltou = []
    for (ax, ay), refs in GRUPOS:
        ordem = np.argsort((gx - ax) ** 2 + (gy - ay) ** 2)
        def area(r):
            colocar(fps[r], 0, 0, 0); b = caixa(fps[r]); return -(b[2] - b[0]) * (b[3] - b[1])
        for r in sorted((r for r in refs if r not in P), key=area):   # as de posição fixa (P) ficam onde estão
            fp, h = fps[r], alturas[r]
            opcoes = []
            for d in (0, 90):
                colocar(fp, 0, 0, d)
                b = caixa(fp)
                opcoes.append((d, b))
            feito = False
            for k in ordem:
                cx, cy = gx[k], gy[k]
                for d, b in opcoes:
                    w2, h2 = (b[2] - b[0]) / 2, (b[3] - b[1]) / 2
                    r0 = (cx - w2, cy - h2, cx + w2, cy + h2)
                    if r0[0] < 0.5 or r0[1] < 0.5 or r0[2] > W - 0.5 or r0[3] > H - 0.5:
                        continue
                    if any(math.hypot(min(max(fx, r0[0]), r0[2]) - fx, min(max(fy, r0[1]), r0[3]) - fy) < R_FURO
                           for fx, fy in FUROS):
                        continue
                    if any(h > zl and r0[0] < z1 and z0 < r0[2] and r0[1] < w1 and w0 < r0[3]
                           for z0, w0, z1, w1, zl in ZONAS):
                        continue
                    if len(ocup) and np.any((ocup[:, 0] < r0[2] + folga) & (r0[0] - folga < ocup[:, 2]) &
                                            (ocup[:, 1] < r0[3] + folga) & (r0[1] - folga < ocup[:, 3])):
                        continue
                    # pad 1 tal que o centro do courtyard caia em (cx, cy)
                    colocar(fp, cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2, d)
                    ocup = np.vstack([ocup, caixa(fp)])
                    feito = True
                    break
                if feito:
                    break
            if not feito:
                faltou.append(r)
    return faltou


# ------------------------------------------------------------------ placa
def contorno(board):
    def seg(a, b):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(kpt(*a)); s.SetEnd(kpt(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); board.Add(s)

    def arco(c, ini, fim):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(kpt(*c)); s.SetStart(kpt(*ini)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); board.Add(s)
    r = R_CANTO
    seg((r, 0), (W - r, 0)); seg((W, r), (W, H - r)); seg((W - r, H), (r, H)); seg((0, H - r), (0, r))
    # arcos de 90° no sentido horário da tela, cada um começando no fim de um segmento
    arco((r, H - r), (0, H - r), None); arco((W - r, H - r), (W - r, H), None)
    arco((W - r, r), (W, r), None); arco((r, r), (r, 0), None)


def desenho(board, pts, camada, largura=0.15, fechado=True):
    seq = pts + ([pts[0]] if fechado else [])
    for a, b in zip(seq, seq[1:]):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(kpt(*a)); s.SetEnd(kpt(*b)); s.SetLayer(camada); s.SetWidth(mm(largura))
        board.Add(s)


def texto(board, s, x, y, camada, tam=1.2):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(kpt(x, y)); t.SetLayer(camada)
    t.SetTextSize(pcbnew.VECTOR2I(mm(tam), mm(tam))); t.SetTextThickness(mm(tam * 0.15))
    board.Add(t)


def main():
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    contorno(board)

    # furos de fixação
    for i, (x, y) in enumerate(FUROS, 1):
        fp = carregar('MountingHole:MountingHole_3.2mm_M3')
        fp.SetReference(f'H{i}'); fp.SetValue('M3')
        fp.SetPosition(kpt(x, y)); board.Add(fp)

    # redes
    lista = pecas()
    nomes = sorted({n for p in lista for n in p['pads'].values()})
    redes = {}
    for n in nomes:
        ni = pcbnew.NETINFO_ITEM(board, n)
        board.Add(ni)
        redes[n] = ni

    fps = {}
    alturas = {}
    troca = {'R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical': 'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal',
             'D_DO-35_SOD27_P2.54mm_Vertical_AnodeUp': 'D_DO-35_SOD27_P7.62mm_Horizontal'}
    for p in lista:
        if p['ref'] in BAIXAS:
            lib, nome = p['fp'].split(':')
            p['fp'] = f"{lib}:{troca.get(nome, nome)}"
        fp = carregar(p['fp'])
        alturas[p['ref']] = ALTURA.get(p['fp'].split(':')[1], 20)
        fp.SetReference(p['ref']); fp.SetValue(p['valor'])
        for pad in fp.Pads():
            n = p['pads'].get(pad.GetNumber())
            if n:
                pad.SetNet(redes[n])
        board.Add(fp)
        fps[p['ref']] = fp

    for ref, v in P.items():
        colocar(fps[ref], v[0], v[1], v[2], absoluto=len(v) > 3)
    faltou = posicionar(fps, alturas, folga=1.1)
    soltas = [r for r in fps if r not in P and not any(r in refs for _, refs in GRUPOS)]

    # dissipadores e ventoinha no desenho (Dwgs.User) e aviso na serigrafia
    for x0, x1 in ((DISS_X0, XC - 7.5), (XC + 7.5, DISS_X1)):
        desenho(board, [(x0, DISS_Y0), (x1, DISS_Y0), (x1, DISS_Y1), (x0, DISS_Y1)], pcbnew.Dwgs_User, 0.3)
    desenho(board, [(VENT_X0, VENT_Y0), (VENT_X1, VENT_Y0), (VENT_X1, H), (VENT_X0, H)], pcbnew.Cmts_User, 0.3)
    texto(board, 'DISSIPADOR + (COL+)', (DISS_X0 + XC - 7.5) / 2, 67.5, pcbnew.Dwgs_User)
    texto(board, 'DISSIPADOR - (COL-)', (XC + 7.5 + DISS_X1) / 2, 67.5, pcbnew.Dwgs_User)
    desenho(board, [(0, 12), (28, 12), (28, 80), (0, 80)], pcbnew.Cmts_User, 0.3)
    texto(board, 'BANANAS: SÓ PEÇAS BAIXAS', 14, 46, pcbnew.Cmts_User)
    texto(board, 'VENTOINHA: SÓ PEÇAS BAIXAS', 50, 88.5, pcbnew.Cmts_User)

    board.Save(str(SAIDA))

    # conferência: sobreposição de courtyards e furos
    cx = {r: caixa(f) for r, f in fps.items()}
    probl = []
    rs = sorted(r for r in cx if not r.startswith('NT'))
    for i, a in enumerate(rs):
        ax0, ay0, ax1, ay1 = cx[a]
        if ax0 < 0 or ay0 < 0 or ax1 > W or ay1 > H:
            probl.append(f'{a} fora da placa {tuple(round(v, 1) for v in cx[a])}')
        for fx, fy in FUROS:
            nx, ny = min(max(fx, ax0), ax1), min(max(fy, ay0), ay1)
            if math.hypot(nx - fx, ny - fy) < R_FURO:
                probl.append(f'{a} encosta no furo ({fx},{fy})')
        for b in rs[i + 1:]:
            bx0, by0, bx1, by1 = cx[b]
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                probl.append(f'{a} x {b}')
    print('não couberam nos blocos:', faltou)
    print('sem posição:', soltas)
    print(f'{len(probl)} problemas:', *probl[:60], sep='\n  ')

    svg = AQUI / 'controle_preview.svg'
    subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--mode-single', '--exclude-drawing-sheet', '--page-size-mode', '2',
                    '--layers', 'Edge.Cuts,F.Cu,B.Cu,F.SilkS,F.CrtYd,Dwgs.User,Cmts.User',
                    '-o', str(svg), str(SAIDA)], check=True, capture_output=True)
    subprocess.run(['rsvg-convert', '-w', '2400', '-b', 'white', '-o', str(AQUI / 'controle_preview.png'), str(svg)],
                   check=True)
    svg.unlink()


if __name__ == '__main__':
    main()
