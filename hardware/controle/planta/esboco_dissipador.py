#!/usr/bin/env python3
"""Esboço da placa de controle com os dissipadores, a ventoinha e o painel (vista de cima e de lado).

Lê as peças de ../pcb_kicad/controle.kicad_pcb e grava esboco_dissipador.png nesta pasta.
Coordenadas da placa: x 0..190 (do painel para o fundo), y 0..90 (y = 90 é a parede da ventoinha).
"""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrow, Circle
import pcbnew

AQUI = Path(__file__).parent
PCB = AQUI.parent / 'pcb_kicad' / 'controle.kicad_pcb'
OX, OY, W, H = 100.0, 100.0, 190.0, 90.0
FUROS = [(5, 5), (95, 5), (185, 5), (5, 85), (95, 85), (185, 85)]
D_Y0, D_Y1 = -20.0, 70.0                     # dissipadores (passam 20 mm da borda y = 0)
DP = (30.0, 56.0)                            # dissipador + (aletas em x 30..51, base 51..56)
DM = (71.0, 97.0)                            # dissipador - (base 71..76, aletas 76..97)
VENT = (17.0, 97.0)                          # ventoinha de 80 mm na parede y = 90
ALT_PLACA, ALT_D0, ALT_D1 = 1.6, 12.0, 90.0  # altura sobre a placa: fundo e topo do dissipador


def pecas():
    b = pcbnew.LoadBoard(str(PCB))
    out = []
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith('H'):
            continue
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if not cy.OutlineCount():
            continue
        bb = cy.BBox()
        x0, x1 = pcbnew.ToMM(bb.GetX()) - OX, pcbnew.ToMM(bb.GetRight()) - OX
        y1, y0 = H - (pcbnew.ToMM(bb.GetY()) - OY), H - (pcbnew.ToMM(bb.GetBottom()) - OY)
        out.append((ref, x0, y0, x1, y1))
    return out


def dissipador(ax, x0, x1, base_dentro, cor, nome):
    """Aletas (placas paralelas ao vento, ao longo de y) e base do lado dos TIPs."""
    ax.add_patch(Rectangle((x0, D_Y0), x1 - x0, D_Y1 - D_Y0, fc=cor, ec='k', lw=1.2, alpha=0.30, zorder=3))
    if base_dentro == 'direita':
        base = (x1 - 5, x1); aletas = [x0 + k * 5 for k in range(5)]
    else:
        base = (x0, x0 + 5); aletas = [x1 - 1.5 - k * 5 for k in range(5)]
    ax.add_patch(Rectangle((base[0], D_Y0), 5, D_Y1 - D_Y0, fc=cor, ec='k', lw=0.8, alpha=0.75, zorder=4))
    for xa in aletas:
        if base[0] - 0.1 <= xa <= base[1]:
            continue
        ax.add_patch(Rectangle((xa, D_Y0), 1.5, D_Y1 - D_Y0, fc=cor, ec='none', alpha=0.75, zorder=4))
    ax.text((x0 + x1) / 2, D_Y0 + 4, nome, ha='center', va='bottom', fontsize=8.5, weight='bold', zorder=6)


def main():
    fig = plt.figure(figsize=(15, 11))
    ax = fig.add_axes([0.04, 0.33, 0.92, 0.64])
    ax2 = fig.add_axes([0.04, 0.04, 0.92, 0.24])

    # ---------------- vista de cima
    ax.add_patch(Rectangle((0, 0), W, H, fc='#2e7d32', ec='k', lw=1.5, alpha=0.18, zorder=1))
    for ref, x0, y0, x1, y1 in pecas():
        tip = ref in ('Q1', 'Q11', 'Q16', 'Q2', 'Q12', 'Q17')
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc='#555' if tip else '#9e9e9e',
                               ec='#424242', lw=0.4, alpha=0.9 if tip else 0.45, zorder=2 if not tip else 5))
        if tip:
            ax.text((x0 + x1) / 2, (y0 + y1) / 2, ref, ha='center', va='center', fontsize=6, color='w',
                    rotation=90, zorder=6)
    for x, y in FUROS:
        ax.add_patch(Circle((x, y), 1.6, fc='w', ec='k', lw=0.8, zorder=7))
    dissipador(ax, *DP, 'direita', '#e53935', 'dissipador +\n(no COL+)')
    dissipador(ax, *DM, 'esquerda', '#1e88e5', 'dissipador −\n(no COL−)')
    ax.annotate('3 TIP do canal + presos na base\n(só pasta térmica)', xy=(57.5, 30), xytext=(40, 78),
                fontsize=8, arrowprops=dict(arrowstyle='->', lw=0.8), zorder=8,
                bbox=dict(fc='w', ec='0.6', alpha=0.9))
    ax.annotate('3 TIP do canal −', xy=(69.5, 40), xytext=(103, 78), fontsize=8,
                arrowprops=dict(arrowstyle='->', lw=0.8), zorder=8, bbox=dict(fc='w', ec='0.6', alpha=0.9))
    # parede da ventoinha e ventoinha
    ax.plot([-5, W + 3], [H + 3, H + 3], color='k', lw=3, zorder=8)
    ax.add_patch(Rectangle((VENT[0], H - 17.5), VENT[1] - VENT[0], 20.5, fc='#ffb300', ec='k', alpha=0.35, zorder=6))
    ax.text((VENT[0] + VENT[1]) / 2, H + 5, 'parede lateral com a ventoinha de 80 mm (o ar atravessa as aletas ao longo de y)',
            ha='center', fontsize=9, weight='bold')
    for xa in (36, 50, 64, 78, 90):
        ax.add_patch(FancyArrow(xa, H - 3, 0, -95, width=0.5, head_width=2.5, head_length=3,
                                color='#ff8f00', alpha=0.8, zorder=7))
    # painel da frente
    ax.plot([-5, -5], [-24, H + 3], color='k', lw=3, zorder=8)
    for yb in (76, 57, 38, 20):
        ax.add_patch(Rectangle((-5, yb - 4.5), 30, 9, fc='#fdd835', ec='k', lw=0.6, alpha=0.55, zorder=6))
    ax.text(10, 47.5, 'bornes banana\n(baixos, até x ≈ 25-30)', ha='center', va='center', fontsize=7.5, zorder=8)
    ax.text(-7, H / 2, 'PAINEL DA FRENTE (LCD em cima, bananas embaixo)', rotation=90, ha='right', va='center',
            fontsize=9, weight='bold')
    ax.plot([-5, 6], [13, 13], color='#6a1b9a', lw=6, alpha=0.6, zorder=6)
    ax.plot([-5, 6], [85, 85], color='#6a1b9a', lw=6, alpha=0.6, zorder=6)
    ax.text(7, 10.5, 'LCD (sai 11 mm do painel, no alto)', fontsize=7, color='#6a1b9a')
    # borda y = 0 e trecho fora da placa
    ax.plot([0, W], [0, 0], color='k', lw=1.5)
    ax.text(100, -12, '← dissipadores passam 20 mm da placa deste lado\n    (lado oposto à ventoinha)',
            fontsize=8.5, va='center')
    ax.text(150, 45, 'resto do circuito\n(analógico, ATmega, relés, conectores)', ha='center', va='center',
            fontsize=10, color='#33691e', weight='bold', alpha=0.8, zorder=8)
    # cotas
    ax.annotate('', xy=(DP[0], 74), xytext=(DM[1], 74), arrowprops=dict(arrowstyle='<->', lw=0.8))
    ax.text((DP[0] + DM[1]) / 2, 75, 'x 30 a 97 (67 mm, dois dissipadores de 26 mm + 15 mm dos TIPs)',
            ha='center', fontsize=7.5)
    ax.annotate('', xy=(99.5, D_Y0), xytext=(99.5, D_Y1), arrowprops=dict(arrowstyle='<->', lw=0.8))
    ax.text(100.5, 30, '90 mm\n(y −20 a 70)', fontsize=7.5)
    ax.set_xlim(-14, W + 4); ax.set_ylim(-25, H + 9)
    ax.set_aspect('equal'); ax.set_xlabel('x (mm)'); ax.set_ylabel('y (mm)')
    ax.set_title('Vista de cima: placa de controle 190 × 90 mm com os dois dissipadores', fontsize=11)
    ax.grid(alpha=0.15)

    # ---------------- vista de lado (olhando da borda y = −20 para a ventoinha): corte em x
    ax2.add_patch(Rectangle((0, 0), W, ALT_PLACA, fc='#2e7d32', ec='k', zorder=3))
    for (x0, x1), cor, base in ((DP, '#e53935', 'direita'), (DM, '#1e88e5', 'esquerda')):
        ax2.add_patch(Rectangle((x0, ALT_D0), x1 - x0, ALT_D1 - ALT_D0, fc=cor, ec='k', alpha=0.3, zorder=3))
        bx = x1 - 5 if base == 'direita' else x0
        ax2.add_patch(Rectangle((bx, ALT_D0), 5, ALT_D1 - ALT_D0, fc=cor, ec='k', alpha=0.75, zorder=4))
    for xt in (56.0, 66.0):       # corpo dos TIPs (TO-247: 5 mm de espessura, ~21 mm de altura)
        ax2.add_patch(Rectangle((xt, ALT_D0 + 4), 5, 21, fc='#424242', ec='k', zorder=5))
        ax2.plot([xt + 2.5, xt + 2.5], [ALT_PLACA, ALT_D0 + 4], color='#9e9e9e', lw=1.5, zorder=4)
    ax2.text(63.5, ALT_D0 + 30, 'TIPs', ha='center', fontsize=8)
    ax2.add_patch(Rectangle((32, ALT_PLACA), 20, 8.5, fc='#9e9e9e', ec='k', alpha=0.6, zorder=4))
    ax2.text(42, 5.5, 'peças ≤ 9 mm', ha='center', fontsize=7, zorder=6)
    ax2.annotate('', xy=(25, ALT_PLACA), xytext=(25, ALT_D0), arrowprops=dict(arrowstyle='<->', lw=0.8))
    ax2.text(24, 6.5, '≥ 12 mm', ha='right', fontsize=7.5)
    ax2.annotate('', xy=(102, ALT_D0), xytext=(102, ALT_D1), arrowprops=dict(arrowstyle='<->', lw=0.8))
    ax2.text(103, 50, '78 mm de aleta\n(topo a 90 mm da placa)', fontsize=7.5)
    ax2.add_patch(Rectangle((120, ALT_PLACA), 18, 32, fc='#9e9e9e', ec='k', alpha=0.5, zorder=3))
    ax2.text(129, 36, 'C26/C27\n32 mm', ha='center', fontsize=7)
    ax2.plot([-5, -5], [-3, 100], color='k', lw=3)
    ax2.add_patch(Rectangle((-5, 55), 11, 40, fc='#6a1b9a', alpha=0.45, ec='k'))
    ax2.text(7, 75, 'LCD\n11 mm', fontsize=7, color='#6a1b9a')
    ax2.text(-7, 45, 'painel', rotation=90, ha='right', va='center', fontsize=9, weight='bold')
    ax2.set_xlim(-14, W + 4); ax2.set_ylim(-3, 100)
    ax2.set_aspect('equal'); ax2.set_xlabel('x (mm)'); ax2.set_ylabel('altura sobre a placa (mm)')
    ax2.set_title('Vista de lado (alturas). A altura do LCD em relação à placa ainda depende dos espaçadores',
                  fontsize=10)
    ax2.grid(alpha=0.15)
    fig.savefig(AQUI / 'esboco_dissipador.png', dpi=120)


if __name__ == '__main__':
    main()
