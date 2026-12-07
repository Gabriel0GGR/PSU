#!/usr/bin/env python3
"""Gera "PSU - completo.sch" (Qucs-S): circuito analógico inteiro numa folha só.

  python3 gera_completo.py [--sem-carga] [--fim 2.2]

Em cima, o controle e a potência (mesmo desenho de "PSU - controle.sch"); embaixo, o módulo de
entrada (mesmo desenho de "PSU - entrada.sch"). Os dois se ligam pelos rótulos Vp50, Vn50, Vp12,
Vn12 e Vcc: não há fonte ideal, a energia vem dos trafos. O ATmega é representado pelo PWM em
rampa (pwm_rampa.lib: duty de 0 a 100 % nas duas saídas em 0,8 s, até 1 s; gere com
gera_pwm_rampa.py --rampa 0.8 --fim 1.0) e pelo ON em 5 V (relés
fechados). Carga: R52 / R53 de 16 ohm (2,5 A em 40 V) ou, com --sem-carga, 1 GOhm (fica só a
pré-carga de 1 k).
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, '../.claude/skills/desenho-qucs/scripts'))
from qucs_draw import Schematic, verifica  # noqa: E402
import gera_controle as gc  # noqa: E402
import gera_entrada as ge  # noqa: E402

SEM_CARGA = '--sem-carga' in sys.argv
FIM = sys.argv[sys.argv.index('--fim') + 1] if '--fim' in sys.argv else '1.0'
# padrão: PWM de 4,88 kHz de verdade; --pwm-media: só a média do PWM (ainda mais rápido)
PWM = 'PWM_MEDIA' if '--pwm-media' in sys.argv else 'PWM_RAMPA'

sch = Schematic()
gc.sch = sch
gc.MODO.update(fontes_ideais=False, pwm='rampa', pwm_sub=PWM)
gc.desenha()
ge.sch = sch
ge.CARGAS_TESTE = False
ge.DY = 1350
ge.desenha()
if SEM_CARGA:
    sch.lines = [l.replace('"16 Ohm"', '"1 GOhm"') if l.startswith(('<R R52 ', '<R R53 ')) else l
                 for l in sch.lines]

sch.extra.append(ge.IC.replace(' 1100 -380 ', ' 1500 900 '))
# guarda só os sinais com rótulo (os que o Qucs-S escreve no arquivo de dados): sem isso o ngspice
# guarda todos os nós internos a cada passo e passa de 9 GB
SALVAR = os.path.join(AQUI, 'salvar_completo.inc')
open(SALVAR, 'w').write('* sinais guardados na simulação do esquema completo (gera_completo.py)\n.save '
                        + ' '.join(f'v({n})' for n in sorted({nm for _, nm in sch.labels}))
                        + ' i(Vtest_p) i(Vtest_m)\n')
sch.extra.append(f'<SpiceInclude SpiceInclude1 1 1500 820 -34 16 0 0 "{SALVAR}" 1 "" 0 "" 0 "" 0 "" 0>')
sch.extra.append('<SpiceOptions SpiceOptions1 1 1500 1000 -32 15 0 0 "DEVICE" 0 "rshunt=1e12" 1>')
sch.extra.append(f'<.TR TR1 1 1500 1080 0 68 0 0 "lin" 1 "0" 1 "{FIM} s" 1 "22001" 0 "Trapezoidal" 0 "2" 0 '
                 '"1 ns" 0 "1e-16" 0 "150" 0 "0.001" 0 "1 pA" 0 "1 uV" 0 "26.85" 0 "1e-3" 0 "1e-6" 0 "1" 0 '
                 '"CroutLU" 0 "no" 0 "yes" 0 "0" 0>')
sch.paint.append(f'<Text 1500 940 12 #000080 0 "Carga: R52/R53 = {"1 GOhm (sem carga)" if SEM_CARGA else "16 ohm"}; '
                 f'PWM em rampa 0 -> 100 %">')
# gráficos: saída, trilho de potência e CV de cada lado
for y, sig, (ymin, ymax) in ((-200, ('vlp', 'vp50', 'vp12'), (-5, 60)),
                              (650, ('vln', 'vn50', 'vn12'), (-60, 5))):
    cores = ('#0000ff', '#ff0000', '#00aa00')
    sch.diagrams.append(f'  <Rect 3980 {y} 700 400 3 #c0c0c0 1 00 1 0 0.2 {FIM} 1 {ymin} 10 {ymax} 1 -1 0.5 1 315 0 225 1 0 0 "" "" "">')
    for s_, c in zip(sig, cores):
        sch.diagrams.append(f'\t<"ngspice/tran.v({s_})" {c} 0 3 0 0 0>')
    sch.diagrams.append('  </Rect>')

problems = verifica(sch)
nome = 'PSU - completo.sch'
txt = sch.render(view=(-200, -800, 4750, 2200)).replace('PSU - controle', 'PSU - completo')
open(os.path.join(AQUI, nome), 'w').write(txt)
print('\n'.join(problems) if problems else 'verificação: ok')
print(os.path.join(AQUI, nome))
