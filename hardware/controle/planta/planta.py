# Planta (vista de cima) da placa de Controle/potência: posições dos dissipadores, TIPs e áreas.
# Medidas em mm, origem no canto inferior esquerdo da placa; parede de trás em y = 90.
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch
from PIL import Image

W, H = 190, 90
FUROS = [(5, 5), (95, 5), (185, 5), (5, 85), (95, 85), (185, 85)]
VENT_X0, VENT_X1 = 10, 90          # ventoinha de 80 mm (SUPOSTO: centrada entre os parafusos de trás x=5 e x=95)
VENT_Y0 = 85 - 12.5                # entra 12,5 mm além dos parafusos de trás
DISS_Y0, DISS_Y1 = 9, 70           # profundidade dos dissipadores: começa depois dos furos da frente, folga de 2,5 mm até a ventoinha
XC = (VENT_X0 + VENT_X1) / 2        # centro da ventoinha (motor): bases e TIPs ficam aqui
TO247_W, TO247_T = 15.9, 5.0       # corpo do TO-247 (largura, espessura)

def desenha(ax, escala_txt=1.0):
    fs = lambda s: s * escala_txt
    ax.add_patch(FancyBboxPatch((0, 0), W, H, boxstyle='round,pad=0,rounding_size=3', fc='#e3f0e3', ec='#1d5c1d', lw=1.5))
    for x, y in FUROS:
        ax.add_patch(Circle((x, y), 1.6, fc='white', ec='black', lw=0.8))
        ax.add_patch(Circle((x, y), 3.5, fc='none', ec='gray', lw=0.5, ls=':'))
    # ventoinha
    ax.add_patch(Rectangle((VENT_X0, VENT_Y0), VENT_X1 - VENT_X0, H - VENT_Y0, fc='#ffd9d9', ec='#c00000', lw=1, hatch='///'))
    ax.text((VENT_X0 + VENT_X1) / 2, (VENT_Y0 + H) / 2, 'ventoinha 80 mm por cima (só componentes BAIXOS)\nentre as linhas tracejadas: motor (~35 mm), quase sem vento', ha='center', va='center', fontsize=fs(7), color='#900000')
    # dissipadores: bases no centro (na frente do motor da ventoinha), TIPs presos nas faces internas,
    # aletas para fora, passando um pouco da ventoinha. Canal + à esquerda, canal − à direita.
    folga_tip = 5.0                                   # entre os corpos dos TIPs dos dois canais
    for nome, s_ in (('CANAL +\n(3× TIP147)', -1), ('CANAL −\n(3× TIP142)', +1)):
        x_tip_in = XC + s_ * folga_tip / 2            # face plástica do TIP voltada para o centro
        x_base_in = x_tip_in + s_ * TO247_T           # face da base onde o TIP encosta
        x_base_out = x_base_in + s_ * 5               # base de 5 mm
        x_aleta = 3 if s_ < 0 else 97                 # aletas até perto da borda / do furo do meio
        x0, x1 = sorted((x_base_in, x_base_out))
        ax.add_patch(Rectangle((x0, DISS_Y0), x1 - x0, DISS_Y1 - DISS_Y0, fc='#9aa7b5', ec='black', lw=0.8))
        a0, a1 = sorted((x_base_out, x_aleta))
        ax.add_patch(Rectangle((a0, DISS_Y0), a1 - a0, DISS_Y1 - DISS_Y0, fc='#cfd8e0', ec='black', lw=0.8))
        for k in range(1, 9):
            yy = DISS_Y0 + k * (DISS_Y1 - DISS_Y0) / 9
            ax.plot([a0, a1], [yy, yy], color='#7f8c99', lw=0.4)
        ax.text((a0 + a1) / 2, (DISS_Y0 + DISS_Y1) / 2, nome, ha='center', va='center', fontsize=fs(6.5), color='#203040',
                bbox=dict(fc='#cfd8e0', ec='none', pad=0.3))
        # 3 TIPs (TO-247) + resistor de pré-carga em TO-220 isolado na mesma base
        t0, t1 = sorted((x_tip_in, x_base_in))
        y = DISS_Y0 + 0.5
        for i in range(3):
            ax.add_patch(Rectangle((t0, y), t1 - t0, TO247_W, fc='#303030', ec='black', lw=0.5)); y += TO247_W + 0.6
        ax.add_patch(Rectangle((t0 + (0 if s_ < 0 else 0.5), y), (t1 - t0) - 0.5, 10.2, fc='#7a4a1a', ec='black', lw=0.5))
        ax.text((t0 + t1) / 2, y + 5, 'R', ha='center', va='center', fontsize=fs(5), color='white')
    # motor da ventoinha (~35 mm no centro): a ventoinha é vertical, então aqui só a faixa em x
    ax.plot([XC - 17.5, XC - 17.5], [VENT_Y0, H], color='#900000', lw=0.8, ls='--')
    ax.plot([XC + 17.5, XC + 17.5], [VENT_Y0, H], color='#900000', lw=0.8, ls='--')
    ax.annotate('', xy=(20, DISS_Y0 + 1), xytext=(20, VENT_Y0 - 1), arrowprops=dict(arrowstyle='->', color='#1060c0', lw=1.2))
    ax.text(20, 36, 'ar', ha='center', va='center', fontsize=fs(7), color='#1060c0', bbox=dict(fc='white', ec='none', pad=0.5))
    # áreas do resto do circuito
    areas = [((101, 74, 79, 14), 'conectores dos trilhos (±50, ±12, +5, GND)\nvindos da placa de saída', '#fff3c4'),
             ((101, 28, 85, 44), 'analógico: LM324 ×2, referência TL431,\ndivisores 0,1 %, shunts, drivers BD139/140\n(SMD)', '#e8e0ff'),
             ((101, 2, 40, 24), 'ATmega328P, 74HC595,\ncristal, ISP (SMD)', '#d9f2ff'),
             ((143, 2, 37, 24), 'relés de saída\n+ conectores das saídas\ne do LCD/teclado', '#ffe3c4')]
    for (x, y, w, h), t, c in areas:
        ax.add_patch(Rectangle((x, y), w, h, fc=c, ec='#666', lw=0.6, ls='--'))
        ax.text(x + w / 2, y + h / 2, t, ha='center', va='center', fontsize=fs(6))
    ax.set_xlim(-12, W + 6); ax.set_ylim(-12, H + 8); ax.set_aspect('equal'); ax.axis('off')

def reguas(ax):
    for x in range(0, W + 1, 10):
        ax.plot([x, x], [-2, -4 if x % 50 else -5], color='k', lw=0.6)
        ax.text(x, -7.5, str(x), ha='center', fontsize=6)
    for y in range(0, H + 1, 10):
        ax.plot([-2, -4 if y % 50 else -5], [y, y], color='k', lw=0.6)
        ax.text(-6, y, str(y), ha='right', va='center', fontsize=6)
    ax.text(W / 2, H + 4, 'parede de trás (ventoinha à esquerda, ranhuras à direita)', ha='center', fontsize=7)
    ax.text(W / 2, -11, 'frente', ha='center', fontsize=7)

# 1) imagem de conferência
fig = plt.figure(figsize=(20.8, 11.0), dpi=100)
ax = fig.add_axes([0, 0, 1, 1]); desenha(ax, 1.8); reguas(ax)
fig.savefig('planta_controle.png', dpi=100); plt.close(fig)

# 2) 1:1 na tela do usuário (4,315 px/mm)
K = 4.315
L, R, B, T = -12, W + 6, -12, H + 8
fig = plt.figure(figsize=((R - L) * K / 100, (T - B) * K / 100), dpi=100)
ax = fig.add_axes([0, 0, 1, 1]); desenha(ax, 0.75); reguas(ax)
ax.set_xlim(L, R); ax.set_ylim(B, T)
fig.savefig('planta_controle_1x1_tela.png', dpi=100); plt.close(fig)
print(Image.open('planta_controle.png').size, Image.open('planta_controle_1x1_tela.png').size)
