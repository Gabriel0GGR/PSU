#!/usr/bin/env python3
"""Roteiro visual no SimulIDE (tela virtual :77) sem coordenadas fixas.

  python3 roteiro_tela.py          (gera o .sim1 antes: python3 gera_simulide.py; firmware: pio run)

Abre o circuito, liga a simulação e aproxima a vista do LCD/teclado. A cada passo localiza na
captura o LCD (verde), o teclado (moldura azul-acinzentada) e o botão de energia (vermelho),
aperta as teclas pelo centro de cada célula e guarda em resultados/ um recorte com o LCD, o
teclado e o LED dos relés. O log diz se a simulação estava rodando em cada passo.
"""
import os
import subprocess
import time

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(AQUI, 'resultados')
TELA = os.path.join(RES, '_tela.ppm')
ENV = dict(os.environ, DISPLAY=':77')
TECLAS = ['123A', '456B', '789C', '*0#D']


def sh(*a):
    return subprocess.run(a, env=ENV, capture_output=True, text=True).stdout


def captura():
    sh('import', '-window', 'root', '-depth', '8', TELA)
    d = open(TELA, 'rb').read()
    p = d.split(b'\n', 3)
    w, h = map(int, p[1].split())
    return np.frombuffer(p[3], dtype=np.uint8)[:w * h * 3].reshape(h, w, 3)


def caixa(mask):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None
    return xs.min(), ys.min(), xs.max(), ys.max()


def perto(im, cor, tol=6):
    return np.all(np.abs(im.astype(int) - cor) <= tol, axis=2)


def bloco(mask, min_lin=8):
    """Maior faixa contínua de linhas com pelo menos min_lin pixels da cor, e as colunas dela."""
    linhas = mask.sum(axis=1) >= min_lin
    melhor, ini = (0, 0, -1), None
    for y, v in enumerate(list(linhas) + [False]):
        if v and ini is None:
            ini = y
        elif not v and ini is not None:
            if y - ini > melhor[0]:
                melhor = (y - ini, ini, y - 1)
            ini = None
    if melhor[0] == 0:
        return None
    _, y0, y1 = melhor
    cols = np.nonzero(mask[y0:y1 + 1].sum(axis=0) >= max(1, (y1 - y0) // 3))[0]
    if len(cols) == 0:
        cols = np.nonzero(mask[y0:y1 + 1].sum(axis=0) >= 1)[0]
    return int(cols.min()), y0, int(cols.max()), y1


def lcd(im):
    return bloco(perto(im, (200, 220, 180)), 20)


def teclado(im):
    """Moldura azul do teclado, procurada só abaixo do LCD (a cor muda um pouco com o foco)."""
    m = perto(im, (68, 82, 103), 6) | perto(im, (50, 70, 100), 6)
    l = lcd(im)
    m[:(l[3] + 15) if l else 40, :] = False
    # componente ligado quase quadrado (moldura fechada); chips e fios têm outras formas
    visto = np.zeros_like(m)
    melhor = None
    for y, x in zip(*np.nonzero(m)):
        if visto[y, x]:
            continue
        pilha, ys, xs = [(y, x)], [], []
        visto[y, x] = True
        while pilha:
            cy, cx = pilha.pop()
            ys.append(cy); xs.append(cx)
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < m.shape[0] and 0 <= nx < m.shape[1] and m[ny, nx] and not visto[ny, nx]:
                    visto[ny, nx] = True
                    pilha.append((ny, nx))
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        h, w = y1 - y0 + 1, x1 - x0 + 1
        if h >= 20 and w >= 20 and 0.7 < w / h < 1.4 and (melhor is None or h * w > melhor[0]):
            melhor = (h * w, int(x0), int(y0), int(x1), int(y1))
    return melhor and melhor[1:]


def estado(im=None):
    """Rodando se o relógio "Simulation Time" (canto inferior esquerdo) avança em 0,8 s."""
    a = captura()[610:660, 150:330].copy()
    time.sleep(0.8)
    b = captura()[610:660, 150:330]
    return 'rodando' if np.any(a != b) else 'parado'


def botao_energia(im):
    barra = im[2:32, 300:1000].astype(int)
    ys, xs = np.nonzero((barra[:, :, 0] - barra[:, :, 1] > 60) & (barra[:, :, 0] > 150))
    return (int(xs.mean()) + 300, int(ys.mean()) + 2) if len(xs) else None


def clica(x, y, segura=0.35):
    sh('xdotool', 'mousemove', str(x), str(y), 'mousedown', '1')
    time.sleep(segura)
    sh('xdotool', 'mouseup', '1')


def tecla(k):
    im = captura()
    x0, y0, x1, y1 = teclado(im)
    # área das teclas: moldura de ~6 % em volta
    mx, my = (x1 - x0) * 0.08, (y1 - y0) * 0.08
    gx0, gy0, gw, gh = x0 + mx, y0 + my, (x1 - x0) - 2 * mx, (y1 - y0) - 2 * my
    for r, linha in enumerate(TECLAS):
        if k in linha:
            c = linha.index(k)
            clica(int(gx0 + (c + 0.5) * gw / 4), int(gy0 + (r + 0.5) * gh / 4))
            time.sleep(0.4)
            return
    raise ValueError(k)


n = [0]
log = []


def foto(nome):
    n[0] += 1
    im = captura()
    e = estado(im)
    # circuito inteiro (área de desenho): LCD, teclado, LED dos relés e pontas CV+/CV-
    x0, y0, x1, y1 = 196, 36, 640, 600
    arq = os.path.join(RES, f'{n[0]:02d}_{nome}.png')
    sh('magick', TELA, '-crop', f'{x1 - x0}x{y1 - y0}+{x0}+{y0}', '+repage', '-scale', '300%', arq)
    linha = f'{os.path.basename(arq)}  simulação: {e}'
    print(linha, flush=True)
    log.append(linha)


def main():
    os.makedirs(RES, exist_ok=True)
    for f in os.listdir(RES):
        if f.endswith('.png'):
            os.remove(os.path.join(RES, f))
    sh(os.path.join(AQUI, 'testes', 'abre.sh'), os.path.join(AQUI, 'PSU - digital.sim1'), '25',
       os.path.join(AQUI, 'testes', 'principal.log'))
    b = None
    for _ in range(20):                    # a barra de ferramentas demora a desenhar
        time.sleep(1)
        b = botao_energia(captura())
        if b:
            break
    print('botão de energia em', b, flush=True)
    clica(*b, segura=0.1)
    time.sleep(4)
    # sem zoom: Ctrl+roda não aproxima nesta tela e mexe no circuito; a foto é ampliada depois

    foto('abertura')
    tecla('B'); time.sleep(1); foto('show')
    tecla('A'); foto('set_apresentacao')
    time.sleep(1.2); foto('set_modelo')
    for k in '1200090010000500':
        tecla(k)
    time.sleep(0.3); foto('set_resumo')
    time.sleep(2.5); foto('show_valores')
    tecla('C'); time.sleep(4); foto('power_medidas')
    tecla('B'); time.sleep(1); foto('power_show')
    tecla('B'); time.sleep(1); foto('power_medidas_de_novo')
    tecla('C'); time.sleep(1.5); foto('power_desligado')
    tecla('D'); time.sleep(1); foto('settings')
    tecla('2'); time.sleep(1); foto('cal_menu')
    tecla('6'); time.sleep(1); foto('cal_limites')
    tecla('*'); time.sleep(1); foto('volta_cal_menu')
    tecla('*'); time.sleep(1); foto('volta_settings')
    tecla('*'); time.sleep(1); foto('principal')
    os.remove(TELA)
    print('FIM', flush=True)


if __name__ == '__main__':
    main()
