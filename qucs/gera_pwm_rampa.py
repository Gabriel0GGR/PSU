#!/usr/bin/env python3
"""Gera pwm_rampa.lib: subcircuitos PWM_RAMPA (PWM de verdade) e PWM_MEDIA (só a média) (PWM+ e PWM- iguais) com o duty subindo em rampa.

  python3 gera_pwm_rampa.py [--rampa 2.0] [--fim 2.2]

Pinos (símbolo automático do SpLib no Qucs-S): 1 = PWM+, 2 = GND, 3 = PWM-.
O duty vai de 0 a 100 % entre t = 0 e t = --rampa (s) e fica em 100 % até --fim. Cada período
do PWM do ATmega (20 MHz / 4096 = 204,8 us) é escrito como pontos de PWL (bordas de 20 ns):
o simulador para em cada borda, como no PWM de verdade (uma fonte comportamental pularia bordas).
"""
import argparse
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument('--rampa', type=float, default=2.0)
ap.add_argument('--fim', type=float, default=2.2)
a = ap.parse_args()

TP, BORDA, V = 204.8e-6, 20e-9, 5.0
pts = [(0.0, 0.0)]
k = 0
while (k + 1) * TP <= a.fim:
    t0 = k * TP
    d = min(t0 / a.rampa, 1.0)
    alto = d * TP
    if alto > 3 * BORDA:
        pts += [(t0 + BORDA, V)]
        if d < 1.0 and TP - alto > 3 * BORDA:
            pts += [(t0 + alto, V), (t0 + alto + BORDA, 0.0), (t0 + TP, 0.0)]
        else:
            pts += [(t0 + TP, V)]
    else:
        pts += [(t0 + TP, 0.0)]
    k += 1
# PWL exige tempos crescentes: tira pontos repetidos
lim = []
for t, v in pts:
    if lim and t <= lim[-1][0]:
        continue
    lim.append((t, v))

linhas = [f'* PWM do ATmega (204,8 us) com duty em rampa: 0 -> 100 % em {a.rampa} s, até {a.fim} s',
          '* gerado por gera_pwm_rampa.py', '.subckt PWM_RAMPA p g n', 'Vp p g PWL(']
for i in range(0, len(lim), 6):
    linhas.append('+ ' + ' '.join(f'{t:.9g} {v:g}' for t, v in lim[i:i + 6]))
linhas += ['+ )', 'En n g p g 1', '.ends', '',
           '* PWM_MEDIA: só a média do PWM (5 V x duty), mesma rampa. Muito mais rápido de simular;',
           '* o resíduo de 4,88 kHz do PWM fica de fora (medido nos testes com duty fixo).',
           '.subckt PWM_MEDIA p g n',
           f'Vp p g PWL(0 0 {a.rampa:g} {V:g} {a.fim:g} {V:g})',
           'En n g p g 1', '.ends', '']
arq = os.path.join(AQUI, 'pwm_rampa.lib')
open(arq, 'w').write('\n'.join(linhas))
print(arq, len(lim), 'pontos')
