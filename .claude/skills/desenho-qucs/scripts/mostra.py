#!/usr/bin/env python3
"""Abre esquemáticos do Qucs-S na tela do usuário (sessão gráfica do gabriel),
lado a lado, e opcionalmente roda a simulação em cada um.

Uso:
  python3 mostra.py arq1.sch [arq2.sch ...] [--simula] [--fecha-antigos]

- A pasta do projeto é do root; o Qucs-S roda como `gabriel` e precisa gravar o
  .dat da simulação ao lado do .sch. Por isso cada arquivo é copiado para
  /home/gabriel/psu-qucs/vista/ (mesmo nome) antes de abrir. Ao terminar, use
  `--traz <nome.sch>` para copiar de volta um arquivo que o usuário editou.
- As janelas são distribuídas em colunas que ocupam a tela toda.
- --simula aperta F2 em cada janela (o Qucs-S roda o ngspice e desenha os
  diagramas). Simulações longas rodam em paralelo, cada uma na sua janela.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import time

VISTA = '/home/gabriel/psu-qucs/vista'   # fora do /tmp; o gabriel precisa gravar ali
USER = 'gabriel'


def env():
    auth = sorted(glob.glob('/run/user/1001/.mutter-Xwaylandauth.*'))
    if not auth:
        sys.exit('sem sessão gráfica do gabriel (/run/user/1001)')
    return ['env', 'DISPLAY=:0', f'XAUTHORITY={auth[0]}', 'XDG_RUNTIME_DIR=/run/user/1001']


def xdo(*args):
    r = subprocess.run(['sudo', '-u', USER] + env() + ['xdotool', *map(str, args)],
                       capture_output=True, text=True)
    return r.stdout.strip()


def windows_of(pid):
    out = xdo('search', '--onlyvisible', '--pid', pid, '--name', 'qucs-s')
    return [w for w in out.split() if w]


def dismiss_dialogs():
    """Fecha os avisos de primeira execução / nome de dataset (OK/Yes)."""
    for title in ('Set simulator', 'Open document'):
        for w in xdo('search', '--onlyvisible', '--name', title).split():
            xdo('windowactivate', '--sync', w)
            xdo('key', 'Return')
            time.sleep(0.5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--simula', action='store_true')
    ap.add_argument('--fecha-antigos', action='store_true')
    ap.add_argument('--traz', help='copia /home/gabriel/psu-qucs/vista/<nome> de volta para o caminho dado em files[0]')
    a = ap.parse_args()

    if a.traz:
        src = os.path.join(VISTA, os.path.basename(a.traz))
        shutil.copy(src, a.files[0] if a.files else a.traz)
        print(f'copiado {src} -> {a.files[0] if a.files else a.traz}')
        return

    if a.fecha_antigos:
        subprocess.run(['pkill', '-u', USER, '-x', 'qucs-s'])
        time.sleep(1.5)

    os.makedirs(VISTA, exist_ok=True)
    pids = []
    for f in a.files:
        dst = os.path.join(VISTA, os.path.basename(f))
        shutil.copy(f, dst)
        shutil.chown(dst, USER, USER)
        cmd = ['sudo', '-u', USER] + env() + ['qucs-s', dst]
        p = subprocess.Popen(cmd, cwd=VISTA, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        pids.append(p.pid)
    shutil.chown(VISTA, USER, USER)

    # espera as janelas (o pid do sudo não é o do qucs-s: procura pelos filhos)
    deadline = time.time() + 30
    wins = []
    while time.time() < deadline:
        dismiss_dialogs()
        procs = subprocess.run(['pgrep', '-u', USER, '-x', 'qucs-s', '-n' if len(a.files) == 1 else '-l'],
                               capture_output=True, text=True).stdout
        qpids = sorted(int(l.split()[0]) for l in procs.splitlines() if l.strip())[-len(a.files):]
        wins = [ws[-1] for ws in (windows_of(q) for q in qpids) if ws]
        if len(wins) == len(a.files):
            break
        time.sleep(1)
    if len(wins) < len(a.files):
        print(f'só {len(wins)} de {len(a.files)} janelas apareceram')

    # lado a lado
    W, H = map(int, xdo('getdisplaygeometry').split())
    top = 37
    n = max(1, len(wins))
    cols = n if n <= 3 else (n + 1) // 2
    rows = 1 if n <= 3 else 2
    w, h = W // cols, (H - top) // rows
    for i, win in enumerate(wins):
        r, c = divmod(i, cols)
        xdo('windowactivate', '--sync', win)
        xdo('windowsize', win, w, h)
        xdo('windowmove', win, c * w, top + r * h)
        xdo('key', '0')            # zoom: caber na janela
        time.sleep(0.3)
    if a.simula:
        for win in wins:
            xdo('windowactivate', '--sync', win)
            xdo('key', 'F2')
            time.sleep(0.5)
    print(' '.join(wins))


if __name__ == '__main__':
    main()
