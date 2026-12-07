#!/usr/bin/env python3
"""Converte a netlist do Proteus (SDF) em um esquemático do Qucs-S (.sch).

Uso: python3 sdf2qucs.py PSU.SDF > ../../PSU.sch

Cada componente é desenhado em um bloco (fonte, controle +, controle -,
medidas, saída...). As ligações são feitas por rótulos de nó: cada pino recebe
um rótulo com o nome da rede, e pinos com o mesmo rótulo estão ligados, como os
"terminals" do Proteus. Os pinos ligados ao GND recebem o símbolo de terra.

O ATmega328P vira fontes: PWM+/PWM- (Vrect de 5 V, 4,88 kHz), ON e a carga de
AVCC/AREF. 74HC595, LCD e cristal ficam de fora (o firmware é simulado no
SimulIDE/simavr).
"""
import re
import sys

from sdf2spice import parse, node, value

# Nomes legíveis para as redes principais
RENAME = {
    'n00013': 'out_p', 'n00015': 'out_m', 'n00012': 'pass_p', 'n00014': 'pass_m',
    'n00031': 'u6_out', 'n00032': 'drv_p', 'n00033': 'u2d_out', 'n00034': 'drv_m_b',
    'n00086': 'aref', 'n00112': 'load_p', 'n00113': 'load_m',
    'n00140': 'buf_p', 'n00150': 'buf_m', 'n00127': 'u6_inp',
}

# Partes da biblioteca do Qucs-S: (biblioteca, componente, {pino Proteus: (x, y)})
LIB = {
    'TIP142': ('BJT_Darlington', 'TIP142', {'2': (20, -30), '1': (-30, 0), '3': (20, 50)}),
    'TIP147': ('BJT_Darlington', 'TIP147', {'2': (20, -30), '1': (-30, 0), '3': (20, 50)}),
}
LM324_PORTS = {'+': (-40, -20), '-': (-40, 20), 'vp': (10, -40), 'vn': (10, 40), 'o': (60, 0)}
LM324_UNITS = {'A': ('3', '2', '1'), 'B': ('5', '6', '7'), 'C': ('10', '9', '8'), 'D': ('12', '13', '14')}

# _BJT: base (-30,0), coletor (0,-30), emissor (0,30). Parâmetros das bibliotecas do Qucs-S.
BJT_LINES = {
    '2N2222': ('npn', '"npn" 0 "1e-14" 0 "1" 0 "1" 0 "0.3" 0 "0" 0 "100" 0 "0" 0 "0" 0 "1.5" 0 "0" 0 "2" 0 "200" 0 "3" 0 "0" 0 "0" 0 "3" 0 "1" 0 "10" 0 "25e-12" 0 "0.75" 0 "0.33" 0 "8e-12" 0 "0.75" 0 "0.33" 0 "1.0" 0 "0" 0 "0.75" 0 "0" 0 "0.5" 0 "400e-12" 0 "3" 0 "0.0" 0 "2" 0 "100e-9" 0 "26.85" 0 "0.0" 0 "1.0" 0 "1.0" 0 "0.0" 0 "1.0" 0 "1.0" 0 "0.0" 0'),
    '2N2907': ('pnp', '"pnp" 0 "1e-14" 0 "1" 0 "1" 0 "0.3" 0 "0" 0 "120" 0 "0" 0 "0" 0 "1.5" 0 "0" 0 "2" 0 "250" 0 "3" 0 "0" 0 "0" 0 "3" 0 "1" 0 "10" 0 "30e-12" 0 "0.75" 0 "0.33" 0 "8e-12" 0 "0.75" 0 "0.33" 0 "1.0" 0 "0" 0 "0.75" 0 "0" 0 "0.5" 0 "400e-12" 0 "3" 0 "2" 0 "1" 0 "100e-9" 0 "26.85" 0 "0.0" 0 "1.0" 0 "1.0" 0 "0.0" 0 "1.0" 0 "1.0" 0 "0.0" 0'),
}
BJT_LIB_MODEL = {'BD139': 'BD139', 'BD140': 'BD140'}  # copiados de BJT_Extended.lib
BJT_PINS = {'2N2222': ('2', '3', '1'), '2N2907': ('2', '3', '1'),
            'BD139': ('3', '2', '1'), 'BD140': ('3', '2', '1')}  # (base, coletor, emissor)

# Diodo: porta 1 (-30,0) = catodo, porta 2 (30,0) = anodo  (conferido no netlist exportado)
DIODES = {
    '1N5231B': '"1n" 1 "1.5" 0 "200p" 0 "0.5" 0 "0.7" 0 "0.5" 0 "0.0 fF" 0 "0.0" 0 "2.0" 0 "5" 0 "0.0 ps" 0 "0" 0 "0.0" 0 "1.0" 0 "1.0" 0 "5.1" 1 "20m" 0',
    '1N5242B': '"1n" 1 "1.5" 0 "100p" 0 "0.5" 0 "0.7" 0 "0.5" 0 "0.0 fF" 0 "0.0" 0 "2.0" 0 "10" 0 "0.0 ps" 0 "0" 0 "0.0" 0 "1.0" 0 "1.0" 0 "12" 1 "20m" 0',
    '1N4007': '"76.9p" 1 "1.45" 0 "26.5p" 0 "0.333" 0 "0.7" 0 "0.5" 0 "0.0 fF" 0 "0.0" 0 "2.0" 0 "42m" 0 "4.32u" 0 "0" 0 "0.0" 0 "1.0" 0 "1.0" 0 "1k" 1 "5u" 0',
}
DIODE_TAIL = ' "26.85" 0 "3.0" 0 "1.11" 0 "0.0" 0 "0.0" 0 "0.0" 0 "0.0" 0 "0.0" 0 "0.0" 0 "26.85" 0 "1.0" 0 "normal" 0 "yes" 0 "Generic" 0 "Generic" 0'

# Blocos: (título, prefixo de referências, coluna, linha)
BLOCKS = [
    ('Fontes e ATmega328P (PWM, ON, AREF)', None),
    ('Referência + (PWM+ -> CTRL+)', ['R55', 'R56', 'C6', 'Q7', 'R32', 'R33', 'Q5', 'Q6', 'R1', 'C3', 'R57', 'C8']),
    ('Referência - (PWM- -> CTRL+)', ['R58', 'R59', 'C9', 'Q10', 'R50', 'R51', 'Q8', 'Q9', 'R2', 'C4', 'R60', 'C10']),
    ('Malha +: U6, Q3, pass TIP147', ['U6', 'R23', 'R24', 'D16', 'R27', 'C5', 'Q3', 'R54', 'R28', 'R61', 'Q11', 'Q1', 'R63', 'R64', 'R5']),
    ('Malha -: U2:D, Q4, pass TIP142', ['U2D', 'R25', 'R26', 'D17', 'R29', 'Q4', 'R30', 'R62', 'Q12', 'Q2', 'R65', 'R66', 'R6']),
    ('Corrente: U2:A / U2:B', ['U2A', 'U2B', 'R7', 'R8', 'R9', 'R10', 'R11', 'R12', 'R13', 'R14', 'RV1', 'D12', 'D14', 'R3', 'D1',
                               'R15', 'R16', 'R17', 'R18', 'R19', 'R20', 'R21', 'R22', 'RV2', 'D13', 'D15', 'R4', 'D2']),
    ('Tensão: U4 (escalas alta e baixa)', ['U4A', 'U4B', 'U4C', 'U4D', 'R34', 'R35', 'RV5', 'D3', 'R39', 'D5', 'R36', 'R37', 'R38', 'RV6', 'D4', 'R40', 'D6',
                                           'R41', 'R42', 'RV7', 'D7', 'R46', 'D9', 'R43', 'R44', 'R45', 'RV8', 'D8', 'R47', 'D10']),
    ('AREF e saídas (relés, cargas)', ['R48', 'R49', 'D11', 'C7', 'RL1', 'D18', 'R52', 'RL2', 'D19', 'R53']),
]

SKIP = {'U3', 'LCD1', 'X1', 'C1', 'C2', 'U1', 'R31'}
COLS = 6
DX, DY = 200, 180
BLOCK_W = COLS * DX + 120


class Sch:
    def __init__(self):
        self.comps, self.wires, self.paint = [], [], []

    def label(self, x, y, net):
        if net == '0':
            self.comps.append(f'<GND * 1 {x} {y} 0 0 0 0>')
        else:
            self.wires.append(f'<{x} {y} {x} {y} "{net}" {x + 6} {y - 18} 0 "">')


def main():
    parts, pins = parse(sys.argv[1])

    def net(ref, pin):
        n = pins.get((ref, pin), f'nc_{ref}_{pin}'.lower())
        return RENAME.get(n, n)

    s = Sch()
    placed = set()

    def place(ref, bx, by, slot):
        """Desenha `ref` na posição `slot` do bloco que começa em (bx, by)."""
        col, row = slot % COLS, slot // COLS
        x, y = bx + 80 + col * DX, by + 90 + row * DY
        name = ref
        unit = None
        if re.match(r'U[24][A-D]$', ref):
            name, unit = ref[:-1], ref[-1]
        t = parts[name]['type']
        v = parts[name]['value']

        def ports(defs):
            for pin, (dx, dy) in defs.items():
                s.label(x + dx, y + dy, net(name, pin))

        if t == 'RESISTOR':
            s.comps.append(f'<R {ref} 1 {x} {y} -26 15 0 0 "{value(v)}" 1 "26.85" 0 "0.0" 0 "0.0" 0 "26.85" 0 "european" 0>')
            ports({'1': (-30, 0), '2': (30, 0)})
        elif t == 'CAP':
            s.comps.append(f'<C {ref} 1 {x} {y} -26 17 0 0 "{value(v)}" 1 "" 0 "neutral" 0>')
            ports({'1': (-30, 0), '2': (30, 0)})
        elif t.startswith('3252W'):
            # trimpot 1k no meio: dois resistores de 500 ohm (1-2 e 2-3)
            s.comps.append(f'<R {ref}a 1 {x} {y - 30} -26 -40 0 0 "500" 1 "26.85" 0 "0.0" 0 "0.0" 0 "26.85" 0 "european" 0>')
            s.comps.append(f'<R {ref}b 1 {x} {y + 30} -26 15 0 0 "500" 1 "26.85" 0 "0.0" 0 "0.0" 0 "26.85" 0 "european" 0>')
            s.label(x - 30, y - 30, net(name, '1'))
            s.label(x + 30, y - 30, net(name, '2'))
            s.label(x - 30, y + 30, net(name, '2'))
            s.label(x + 30, y + 30, net(name, '3'))
        elif t in DIODES:
            s.comps.append(f'<Diode {ref} 1 {x} {y} -26 13 0 0 {DIODES[t]}{DIODE_TAIL}>')
            ports({'K': (-30, 0), 'A': (30, 0)})
        elif t in LIB:
            lib, comp, defs = LIB[t]
            s.comps.append(f'<Lib {ref} 1 {x} {y} 30 -6 0 0 "{lib}" 0 "{comp}" 0>')
            ports(defs)
        elif t in BJT_LINES or t in BJT_LIB_MODEL:
            if t in BJT_LINES:
                params = BJT_LINES[t][1]
            else:
                params = BD_PARAMS[t]
            s.comps.append(f'<_BJT {ref} 1 {x} {y} 8 -26 0 0 {params}>')
            b, c, e = BJT_PINS[t]
            ports({b: (-30, 0), c: (0, -30), e: (0, 30)})
        elif t == 'LM324':
            ip, im, o = LM324_UNITS[unit]
            s.comps.append(f'<Lib {ref} 1 {x} {y} 50 24 0 0 "SpiceOpamp" 0 "LM324" 0>')
            s.label(x - 40, y - 20, net(name, ip))
            s.label(x - 40, y + 20, net(name, im))
            s.label(x + 10, y - 40, net(name, '4'))
            s.label(x + 10, y + 40, net(name, '11'))
            s.label(x + 60, y, net(name, o))
        elif t == 'OPAMP':
            s.comps.append(f'<OpAmp {ref} 1 {x} {y} -26 42 0 0 "1e6" 1 "12 V" 0>')
            s.label(x - 30, y - 20, net(name, 'POS_IP'))
            s.label(x - 30, y + 20, net(name, 'NEG_IP'))
            s.label(x + 40, y, net(name, 'OP'))
        elif t == 'RELAY':
            # Relé SPDT do Qucs-S (sem bobina): + (-30,-30), - (-30,30), COM (30,30), NO (30,-30), NC (50,-30)
            s.comps.append(f'<Relais {ref} 1 {x} {y} 60 -26 0 0 "6.2 V" 1 "2.2 V" 1 "0.1" 0 "1e9" 0 "26.85" 0 "SPDT" 0>')
            ports({'2': (-30, -30), '1': (-30, 30), '3': (30, 30), '5': (30, -30), '4': (50, -30)})
            # bobina de 240 ohm entre os mesmos nós
            s.comps.append(f'<R {ref}_coil 1 {x - 120} {y} -26 15 0 0 "240" 1 "26.85" 0 "0.0" 0 "0.0" 0 "26.85" 0 "european" 0>')
            s.label(x - 150, y, net(name, '2'))
            s.label(x - 90, y, net(name, '1'))
        else:
            raise SystemExit(f'sem conversão: {ref} ({t})')
        placed.add(ref)

    # Expande as unidades dos LM324 presentes
    refs = []
    for ref, p in parts.items():
        if ref in SKIP:
            continue
        if p['type'] == 'LM324':
            refs += [ref + u for u in LM324_UNITS if f'EID_{u}' in p['props']]
        else:
            refs.append(ref)

    # Blocos
    bx0, by = 0, 0
    leftovers = [r for r in refs if not any(r in (b[1] or []) for b in BLOCKS)]
    blocks = list(BLOCKS)
    if leftovers:
        blocks.append(('Outros', leftovers))
    y_cursor = 0
    for i, (title, members) in enumerate(blocks):
        bx = (i % 2) * (BLOCK_W + 100)
        if i % 2 == 0 and i:
            y_cursor += prev_h
        by = y_cursor
        if members is None:
            h = sources(s, bx, by)
        else:
            members = [m for m in members if m in refs]
            for slot, ref in enumerate(members):
                place(ref, bx, by, slot)
            rows = (len(members) + COLS - 1) // COLS
            h = 140 + rows * DY
        s.paint.append(f'<Rectangle {bx} {by} {BLOCK_W} {h - 40} #000080 1 1 #c0c0c0 1 0>')
        s.paint.append(f'<Text {bx + 10} {by + 10} 14 #000080 0 "{title}">')
        if i % 2 == 0:
            prev_h = h
        else:
            prev_h = max(prev_h, h)

    missing = set(refs) - placed
    if missing:
        raise SystemExit(f'não desenhados: {sorted(missing)}')
    write(s)


def sources(s, bx, by):
    """Fontes de alimentação, fontes que substituem o ATmega e a análise transitória."""
    x, y = bx + 80, by + 90
    rails = [('p12v', '12 V'), ('m12v', '-12 V'), ('p50v', '50 V'), ('m50v', '-50 V'), ('vcc', '5 V')]
    for i, (n, v) in enumerate(rails):
        xx = x + i * DX
        s.comps.append(f'<Vdc V_{n} 1 {xx} {y} -26 18 0 0 "{v}" 1>')
        s.label(xx + 30, y, n)
        s.label(xx - 30, y, '0')
    y += DY
    # PWM: período 204,8 us (20 MHz / 4096). TH/TL = duty. Resistência de saída do pino: 25 ohm
    for i, (n, th) in enumerate((('pwm_p', '102.4 us'), ('pwm_m', '102.4 us'))):
        xx = x + i * 2 * DX
        s.comps.append(f'<Vrect V_{n} 1 {xx} {y} -26 18 0 0 "5 V" 1 "{th}" 1 "{th}" 1 "20 ns" 0 "20 ns" 0 "0 ns" 0 "0 V" 0>')
        s.label(xx - 30, y, '0')
        s.label(xx + 30, y, n + '_src')
        s.comps.append(f'<R R_{n} 1 {xx + 100} {y} -26 15 0 0 "25" 1 "26.85" 0 "0.0" 0 "0.0" 0 "26.85" 0 "european" 0>')
        s.label(xx + 70, y, n + '_src')
        s.label(xx + 130, y, n)
    xx = x + 4 * DX
    s.comps.append(f'<Vdc V_on 1 {xx} {y} -26 18 0 0 "0 V" 1>')
    s.label(xx - 30, y, '0')
    s.label(xx + 30, y, 'on_src')
    s.comps.append(f'<R R_on 1 {xx + 100} {y} -26 15 0 0 "25" 1 "26.85" 0 "0.0" 0 "0.0" 0 "26.85" 0 "european" 0>')
    s.label(xx + 70, y, 'on_src')
    s.label(xx + 130, y, 'on')
    y += DY
    s.comps.append(f'<R R_avcc 1 {x} {y} -26 15 0 0 "15k" 1 "26.85" 0 "0.0" 0 "0.0" 0 "26.85" 0 "european" 0>')
    s.label(x - 30, y, 'aref')
    s.label(x + 30, y, '0')
    s.paint.append(f'<Text {x + 60} {y - 10} 11 #000000 0 "consumo de AVCC/AREF (~0,3 mA)">')
    # Resistência de 1e12 ohm em todos os nós: sem ela as entradas soltas do
    # esquemático (U6 +, U2:D pino 12) impedem o ngspice de achar o ponto de operação
    s.comps.append(f'<SpiceOptions SpiceOptions1 1 {x + 5 * DX} {y - 20} -32 15 0 0 "DEVICE" 0 "rshunt=1e12" 1>')
    s.comps.append(f'<.TR TR1 1 {x + 3 * DX} {y - 20} 0 68 0 0 "lin" 1 "0" 1 "300 ms" 1 "15001" 0 "Trapezoidal" 0 "2" 0 "1 ns" 0 "1e-16" 0 "150" 0 "0.001" 0 "1 pA" 0 "1 uV" 0 "26.85" 0 "1e-3" 0 "1e-6" 0 "1" 0 "CroutLU" 0 "no" 0 "yes" 0 "0" 0>')
    return 140 + 3 * DY


# Parâmetros dos BD139/BD140 (BJT_Extended.lib)
BD_PARAMS = {}


def load_bd_params():
    text = open('/usr/share/qucs-s/library/BJT_Extended.lib', encoding='utf-8', errors='replace').read()
    for comp in ('BD139', 'BD140'):
        block = text.split(f'<Component {comp}>')[1].split('</Component>')[0]
        line = re.search(r'<_BJT \S+ 1 \S+ \S+ \S+ \S+ \S+ \S+ (.*)>', block).group(1)
        BD_PARAMS[comp] = line


def write(s):
    out = ['<Qucs Schematic 26.1.1>', '<Properties>', '  <View=-100,-100,2900,2700,0.5,0,0>',
           '  <Grid=10,10,1>', '  <DataSet=PSU.dat>', '  <DataDisplay=PSU.dpl>', '  <OpenDisplay=0>',
           '  <Script=PSU.m>', '  <RunScript=0>', '  <showFrame=0>', '</Properties>',
           '<Symbol>', '</Symbol>', '<Components>']
    out += ['  ' + c for c in s.comps]
    out += ['</Components>', '<Wires>']
    out += ['  ' + w for w in s.wires]
    out += ['</Wires>', '<Diagrams>', '</Diagrams>', '<Paintings>']
    out += ['  ' + p for p in s.paint]
    out += ['</Paintings>']
    print('\n'.join(out))


if __name__ == '__main__':
    load_bd_params()
    main()
