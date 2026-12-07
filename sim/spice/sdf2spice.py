#!/usr/bin/env python3
"""Converte a netlist exportada pelo Proteus (SDF) em um circuito SPICE (ngspice).

Uso: python3 sdf2spice.py PSU.SDF > psu.cir

As partes digitais (ATmega328P, 74HC595, LCD, cristal) não têm modelo SPICE:
o microcontrolador vira fontes nos pinos que importam para o analógico
(PWM+, PWM-, ON e a carga de AVCC/AREF). Os parâmetros dessas fontes ficam em
`.param` no começo do arquivo e podem ser trocados no arquivo de análise.
"""
import re
import sys

SKIP = {'U3', 'LCD1', 'X1', 'C1', 'C2'}  # digitais e o cristal

# Pinos do Proteus -> ordem dos terminais SPICE
BJT_PINS = {  # (coletor, base, emissor)
    '2N2222': ('3', '2', '1'), '2N2907': ('3', '2', '1'),
    'BD139': ('2', '3', '1'), 'BD140': ('2', '3', '1'),
    'TIP142': ('2', '1', '3'), 'TIP147': ('2', '1', '3'),
}
BJT_MODEL = {'2N2222': 'Q2N2222', '2N2907': 'Q2N2907', 'BD139': 'QBD139',
             'BD140': 'QBD140', 'TIP142': 'XTIP142', 'TIP147': 'XTIP147'}
DIODE_MODEL = {'1N5231B': 'DZ5V1', '1N5242B': 'DZ12', '1N4007': 'D1N4007'}
LM324_UNITS = {  # unidade: (in+, in-, out)
    'A': ('3', '2', '1'), 'B': ('5', '6', '7'),
    'C': ('10', '9', '8'), 'D': ('12', '13', '14')}


def node(name):
    """Nome de rede do Proteus -> nó SPICE."""
    if name == 'GND':
        return '0'
    if name == 'VCC/VDD':
        return 'vcc'
    n = name.replace('#', 'n').replace('+', '_p').replace('-', '_m').replace('/', '_')
    if n.startswith('_m'):
        n = 'm' + n[2:]
    if n.startswith('_p'):
        n = 'p' + n[2:]
    return n.lower()


def value(v):
    v = v.replace('uF', 'u').replace('nF', 'n').replace('pF', 'p').replace('F', '')
    v = v.replace('M', 'meg').replace('K', 'k')
    return v


def parse(path):
    text = open(path, encoding='latin-1').read()
    parts_txt = text.split('*PARTLIST')[1].split('*NETLIST')[0]
    nets_txt = text.split('*NETLIST')[1].split('\n', 1)[1]  # sem a linha ',104'
    parts = {}
    for line in parts_txt.strip().split('\n')[1:]:
        f = line.split(',')
        if len(f) >= 3:
            parts[f[0]] = {'type': f[1], 'value': f[2],
                           'props': dict(x.split('=', 1) for x in f[3:] if '=' in x)}
    pins = {}  # (ref, pino) -> nó
    for block in nets_txt.strip().split('\n\n'):
        lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
        if not lines:
            continue
        net = node(lines[0].split(',')[0])
        for l in lines[1:]:
            f = l.split(',')
            if len(f) == 3:
                pins[(f[0], f[2])] = net
    return parts, pins


def main():
    parts, pins = parse(sys.argv[1])
    p = lambda ref, pin: pins.get((ref, pin), f'nc_{ref}_{pin}'.lower())
    out = []
    w = out.append
    w('* PSU - circuito analógico gerado a partir da netlist do Proteus (sdf2spice.py)')
    w('* Nós com nome: pwm_p, pwm_m, on (pinos do ATmega), ctrl_p, n00013 (saída +),')
    w('* n00015 (saída -), c_p/c_m e v1_p.. (entradas do ADC).')
    w('.include models.lib')
    w('')
    w('* ---- alimentação (ideal) ----')
    for name, v in (('p12v', 12), ('m12v', -12), ('p50v', 50), ('m50v', -50), ('vcc', 5)):
        w(f'V{name} {name} 0 DC {v}')
    w('')
    w('* ---- ATmega328P: só o que afeta o analógico ----')
    w('.param duty_p=0.5 duty_m=0.5 fpwm=4882.8 on_level=0')
    w('* PWM: pino push-pull de 5 V com ~25 ohm de resistência de saída')
    w('Vpwm_p pwm_p_src 0 PULSE(0 5 0 20n 20n {duty_p/fpwm} {1/fpwm})')
    w('Rpwm_p pwm_p_src ' + p('U1', '15') + ' 25')
    w('Vpwm_m pwm_m_src 0 PULSE(0 5 0 20n 20n {duty_m/fpwm} {1/fpwm})')
    w('Rpwm_m pwm_m_src ' + p('U1', '16') + ' 25')
    w('Von on_src 0 DC {on_level}')
    w('Ron on_src ' + p('U1', '14') + ' 25')
    w('* AVCC + AREF: consumo do ADC (~0,3 mA)')
    w('Ravcc ' + p('U1', '20') + ' 0 15k')
    w('')
    w('* ---- componentes ----')
    for ref in sorted(parts, key=lambda r: (re.sub(r'\d', '', r), int(re.sub(r'\D', '', r) or 0))):
        if ref in SKIP or ref == 'U1':
            continue
        t, v, props = parts[ref]['type'], parts[ref]['value'], parts[ref]['props']
        if t == 'RESISTOR':
            w(f'R{ref} {p(ref, "1")} {p(ref, "2")} {value(v)}')
        elif t == 'CAP':
            w(f'C{ref} {p(ref, "1")} {p(ref, "2")} {value(v)}')
        elif t.startswith('3252W'):
            # trimpot de 1k no meio do curso (STATE=5): 1-2 e 2-3 de 500 ohm
            w(f'R{ref}a {p(ref, "1")} {p(ref, "2")} 500')
            w(f'R{ref}b {p(ref, "2")} {p(ref, "3")} 500')
        elif t in DIODE_MODEL:
            w(f'D{ref} {p(ref, "A")} {p(ref, "K")} {DIODE_MODEL[t]}')
        elif t in BJT_PINS:
            c, b, e = (p(ref, x) for x in BJT_PINS[t])
            m = BJT_MODEL[t]
            prefix = 'X' if m.startswith('X') else 'Q'
            w(f'{prefix}{ref} {c} {b} {e} {m[1:] if prefix == "X" else m}')
        elif t == 'LM324':
            for unit, (ip, im, o) in LM324_UNITS.items():
                if f'EID_{unit}' in props:
                    w(f'X{ref}{unit} {p(ref, ip)} {p(ref, im)} {p(ref, "4")} {p(ref, "11")} {p(ref, o)} LM324')
        elif t == 'OPAMP':
            w(f'X{ref} {p(ref, "POS_IP")} {p(ref, "NEG_IP")} {p(ref, "OP")} OPAMP_IDEAL')
        elif t == 'RELAY':
            w(f'X{ref} {p(ref, "1")} {p(ref, "2")} {p(ref, "3")} {p(ref, "4")} {p(ref, "5")} RELAY12V')
        else:
            w(f'* sem modelo: {ref} ({t})')
    w('')
    print('\n'.join(out))


if __name__ == '__main__':
    main()
