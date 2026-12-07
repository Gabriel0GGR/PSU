#!/usr/bin/env python3
"""Qucs-S numa tela virtual (Xvfb :77), sem precisar da sessão do usuário.

  python3 vtela.py abre arquivo.sch [--simula]   # abre (copia para qucs/simulacoes/ do projeto) e maximiza
  python3 vtela.py foto saida.png [--recorte WxH+X+Y]
  python3 vtela.py tecla F2 | ctrl+s ...          # manda teclas para a janela do Qucs-S
  python3 vtela.py clica X Y                      # clique na tela
  python3 vtela.py fecha

A tela é 1920x1080; o Qucs-S roda como root com QT_QPA_PLATFORM=xcb.
Depois da simulação (F2) o Qucs-S abre a aba de dados (.dpl) se houver diagramas.
"""
import os
import shutil
import subprocess
import sys
import time

DISPLAY = ':77'
# fora do /tmp: os resultados (.dat.ngspice) ficam guardados depois de um reboot
PASTA = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../qucs/simulacoes'))
ENV = dict(os.environ, DISPLAY=DISPLAY, QT_QPA_PLATFORM='xcb')


def sh(*args, check=False):
    return subprocess.run(args, env=ENV, capture_output=True, text=True, check=check).stdout.strip()


def garante_tela():
    if not sh('pgrep', '-f', f'Xvfb {DISPLAY}'):
        subprocess.Popen(['Xvfb', DISPLAY, '-screen', '0', '1920x1080x24', '-nolisten', 'tcp'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        time.sleep(1.5)


def janela():
    ids = sh('xdotool', 'search', '--onlyvisible', '--name', '^qucs-s [0-9]').split()
    return ids[-1] if ids else None


def foco(w):
    """Sem gerenciador de janelas o foco segue o ponteiro: põe o mouse sobre a janela."""
    sh('xdotool', 'mousemove', '960', '600')
    sh('xdotool', 'windowfocus', w)


def abre(arq, simula=False):
    garante_tela()
    os.makedirs(PASTA, exist_ok=True)
    dst = os.path.join(PASTA, os.path.basename(arq))
    if os.path.abspath(arq) != dst:
        shutil.copy(arq, dst)
    subprocess.Popen(['qucs-s', dst], env=ENV, cwd=PASTA, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(40):
        time.sleep(0.5)
        for t in ('Set simulator', 'Open document'):
            for w in sh('xdotool', 'search', '--onlyvisible', '--name', t).split():
                sh('xdotool', 'windowfocus', w)
                sh('xdotool', 'key', '--window', w, 'Return')
        w = janela()
        if w:
            break
    w = janela()
    sh('xdotool', 'windowsize', w, '1920', '1080')
    sh('xdotool', 'windowmove', w, '0', '0')
    time.sleep(0.5)
    foco(w)
    sh('xdotool', 'key', '--window', w, '0')       # zoom para caber
    if simula:
        sh('xdotool', 'key', '--window', w, 'F2')
    print(w)


def main():
    cmd, *args = sys.argv[1:] or ['?']
    if cmd == 'abre':
        abre(args[0], '--simula' in args)
    elif cmd == 'foto':
        out = args[0]
        sh('import', '-window', 'root', out)
        if '--recorte' in args:
            g = args[args.index('--recorte') + 1]
            sh('magick', out, '-crop', g, '+repage', out)
        print(out)
    elif cmd == 'tecla':
        w = janela()
        foco(w)
        for k in args:
            sh('xdotool', 'key', '--window', w, k)
            time.sleep(0.3)
    elif cmd == 'clica':
        sh('xdotool', 'mousemove', args[0], args[1], 'click', '1')
    elif cmd == 'fecha':
        sh('pkill', '-f', f'qucs-s {PASTA}')
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
