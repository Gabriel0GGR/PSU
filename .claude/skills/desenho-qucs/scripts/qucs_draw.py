"""Desenho de esquemáticos do Qucs-S com fios de verdade.

Uso típico:

    sch = Schematic()
    b = sch.block(x0, y0, mirror=False, title='Potência +')
    r = b.R('R5', 0, 0, '0.1', rot=0)        # posição local, rotação 0..3
    b.wire(r['2'], (60, 0), (60, 40))         # fio ortogonal pelos pontos dados
    b.label(r['1'], 'VLP')                    # rótulo de nó
    b.gnd((60, 40))
    print(sch.render())

Geometria do Qucs-S (components/component.cpp): o arquivo guarda espelho e
rotação; o Qucs aplica primeiro o espelho (y -> -y) e depois `rot` vezes a
rotação (x, y) -> (y, -x). Um bloco espelhado (metade negativa) é refletido em
torno do seu eixo horizontal: (x, y) -> (x, -y), e cada componente passa a ter
mirror' = 1 - mirror e rot' = (4 - rot) % 4.
"""

# Portas na orientação padrão (rot 0, sem espelho)
PORTS = {
    'R': {'1': (-30, 0), '2': (30, 0)},
    'C': {'1': (-30, 0), '2': (30, 0)},
    'Diode': {'K': (-30, 0), 'A': (30, 0)},
    'Zener': {'K': (-30, 0), 'A': (30, 0)},
    '_BJT': {'B': (-30, 0), 'C': (0, -30), 'E': (0, 30)},
    'TIP': {'C': (20, -30), 'B': (-30, 0), 'E': (20, 50)},
    'LM324': {'+': (-40, -20), '-': (-40, 20), 'V+': (10, -40), 'V-': (10, 40), 'O': (60, 0)},
    'Vdc': {'+': (30, 0), '-': (-30, 0)},
    'Vrect': {'+': (30, 0), '-': (-30, 0)},
    'IProbe': {'1': (-30, 0), '2': (30, 0)},
    'Pot': {'B': (-40, 0), 'M': (0, -20), 'T': (40, 0)},
    'Relay': {'+': (-30, -30), '-': (-30, 30), 'COM': (30, 30), 'NO': (30, -30), 'NC': (50, -30)},
    'TL431': {'K': (80, 0), 'A': (80, 90), 'R': (40, 50)},
    'Vac': {'+': (30, 0), '-': (-30, 0)},
    'L': {'1': (-30, 0), '2': (30, 0)},
    'SpLib3': {'1': (-30, -30), '2': (30, -30), '3': (-30, 30)},
    'GND': {'0': (0, 0)},
}

BJT = {
    '2N2222': '"npn" 0 "1e-14" 0 "1" 0 "1" 0 "0.3" 0 "0" 0 "100" 0 "0" 0 "0" 0 "1.5" 0 "0" 0 "2" 0 "200" 0 "3" 0 "0" 0 "0" 0 "3" 0 "1" 0 "10" 0 "25e-12" 0 "0.75" 0 "0.33" 0 "8e-12" 0 "0.75" 0 "0.33" 0 "1.0" 0 "0" 0 "0.75" 0 "0" 0 "0.5" 0 "400e-12" 0 "3" 0 "0.0" 0 "2" 0 "100e-9" 0 "26.85" 0 "0.0" 0 "1.0" 0 "1.0" 0 "0.0" 0 "1.0" 0 "1.0" 0 "0.0" 0',
    '2N2907': '"pnp" 0 "1e-14" 0 "1" 0 "1" 0 "0.3" 0 "0" 0 "120" 0 "0" 0 "0" 0 "1.5" 0 "0" 0 "2" 0 "250" 0 "3" 0 "0" 0 "0" 0 "3" 0 "1" 0 "10" 0 "30e-12" 0 "0.75" 0 "0.33" 0 "8e-12" 0 "0.75" 0 "0.33" 0 "1.0" 0 "0" 0 "0.75" 0 "0" 0 "0.5" 0 "400e-12" 0 "3" 0 "2" 0 "1" 0 "100e-9" 0 "26.85" 0 "0.0" 0 "1.0" 0 "1.0" 0 "0.0" 0 "1.0" 0 "1.0" 0 "0.0" 0',
}
DIODE_1N4007 = '"76.9p" 1 "1.45" 0 "26.5p" 0 "0.333" 0 "0.7" 0 "0.5" 0 "0.0 fF" 0 "0.0" 0 "2.0" 0 "42m" 0 "4.32u" 0 "0" 0 "0.0" 0 "1.0" 0 "1.0" 0 "1k" 0 "5u" 0 "26.85" 0 "3.0" 0 "1.11" 0 "0.0" 0 "0.0" 0 "0.0" 0 "0.0" 0 "0.0" 0 "0.0" 0 "26.85" 0 "1.0" 0 "normal" 0 "yes" 0 "Generic" 0 "Generic" 0'
ZENER_LIB = {'5.1': '1N4733A', '12': '1N4742A'}
TIP_LIB = {'TIP142': 'TIP142', 'TIP147': 'TIP147'}


def bd_params():
    import re
    text = open('/usr/share/qucs-s/library/BJT_Extended.lib', encoding='utf-8', errors='replace').read()
    out = {}
    for comp in ('BD139', 'BD140'):
        block = text.split(f'<Component {comp}>')[1].split('</Component>')[0]
        out[comp] = re.search(r'<_BJT \S+ 1 \S+ \S+ \S+ \S+ \S+ \S+ (.*)>', block).group(1)
    return out


def transform(pt, mirror, rot):
    x, y = pt
    if mirror:
        y = -y
    for _ in range(rot % 4):
        x, y = y, -x
    return x, y


class Comp:
    def __init__(self, kind, name, x, y, mirror, rot):
        self.kind, self.name, self.x, self.y, self.mirror, self.rot = kind, name, x, y, mirror, rot
        self.ports = {p: self._abs(off) for p, off in PORTS[kind].items()}

    def _abs(self, off):
        dx, dy = transform(off, self.mirror, self.rot)
        return self.x + dx, self.y + dy

    def __getitem__(self, pin):
        return self.ports[pin]


class Block:
    def __init__(self, sch, x0, y0, mirror, title, rename):
        self.sch, self.x0, self.y0, self.flip, self.title = sch, x0, y0, mirror, title
        self.rename = rename or {}
        self.bbox = [10**9, 10**9, -10**9, -10**9]

    # --- coordenadas -----------------------------------------------------
    def g(self, p):
        """Local -> global."""
        x, y = p
        if self.flip:
            y = -y
        gx, gy = self.x0 + x, self.y0 + y
        b = self.bbox
        b[0], b[1], b[2], b[3] = min(b[0], gx), min(b[1], gy), max(b[2], gx), max(b[3], gy)
        return gx, gy

    def _place(self, kind, name, x, y, rot, mirror):
        if self.flip:
            mirror, rot = 1 - mirror, (4 - rot) % 4
        gx, gy = self.g((x, y))
        c = Comp(kind, name, gx, gy, mirror, rot)
        for p in c.ports.values():
            self.g(self.local(p))
        self.sch.comps.append(c)
        return c

    def local(self, p):
        x, y = p[0] - self.x0, p[1] - self.y0
        return (x, -y) if self.flip else (x, y)

    def _line(self, c, model, props, tx=-26, ty=15):
        self.sch.lines.append(f'<{model} {c.name} 1 {c.x} {c.y} {tx} {ty} {c.mirror} {c.rot} {props}>')
        return c

    # --- componentes ------------------------------------------------------
    def R(self, name, x, y, val, rot=0, mirror=0, style='european'):
        c = self._place('R', name, x, y, rot, mirror)
        tx, ty = (15, -26) if c.rot % 2 else (-26, 15)
        return self._line(c, 'R', f'"{val}" 1 "26.85" 0 "0.0" 0 "0.0" 0 "26.85" 0 "{style}" 0', tx, ty)

    def C(self, name, x, y, val, rot=0, mirror=0):
        c = self._place('C', name, x, y, rot, mirror)
        tx, ty = (17, -26) if c.rot % 2 else (-26, 17)
        return self._line(c, 'C', f'"{val}" 1 "" 0 "neutral" 0', tx, ty)

    def D4007(self, name, x, y, rot=0, mirror=0):
        c = self._place('Diode', name, x, y, rot, mirror)
        return self._line(c, 'Diode', DIODE_1N4007, 15 if c.rot % 2 else -26, -26 if c.rot % 2 else 13)

    def Z(self, name, x, y, volts, rot=0, mirror=0):
        c = self._place('Zener', name, x, y, rot, mirror)
        tx, ty = (15, -26) if c.rot % 2 else (-26, 13)
        return self._line(c, 'Lib', f'"Z-Diodes" 0 "{ZENER_LIB[volts]}" 0', tx, ty)

    def Q(self, name, x, y, part, rot=0, mirror=0):
        c = self._place('_BJT', name, x, y, rot, mirror)
        params = BJT.get(part) or self.sch.bd[part]
        return self._line(c, '_BJT', params.replace('"npn" 0', '"npn" 1').replace('"pnp" 0', '"pnp" 1'), 8, -26)

    def TIP(self, name, x, y, part, rot=0, mirror=0):
        c = self._place('TIP', name, x, y, rot, mirror)
        return self._line(c, 'Lib', f'"BJT_Darlington" 0 "{part}" 0', 30, -6)

    def OP(self, name, x, y, rot=0, mirror=0, supplies=('Vp12', 'Vn12')):
        c = self._place('LM324', name, x, y, rot, mirror)
        self._line(c, 'Lib', '"SpiceOpamp" 0 "LM324" 0', 50, 24)
        self.sch.label_at(c['V+'], supplies[0])
        self.sch.label_at(c['V-'], supplies[1])
        return c

    def TL431(self, name, x, y, rot=0, mirror=0):
        c = self._place('TL431', name, x, y, rot, mirror)
        return self._line(c, 'Lib', '"VoltageReferences" 0 "TL431" 0', 120, 24)

    def Vac(self, name, x, y, amp, freq, fase=0, rot=1, mirror=0):
        c = self._place('Vac', name, x, y, rot, mirror)
        return self._line(c, 'Vac', f'"{amp}" 1 "{freq}" 1 "{fase}" 1 "0" 0', 18, -26)

    def L(self, name, x, y, val, rot=0, mirror=0):
        c = self._place('L', name, x, y, rot, mirror)
        tx, ty = (12, -26) if c.rot % 2 else (-26, 10)
        return self._line(c, 'L', f'"{val}" 1 "" 0', tx, ty)

    def D(self, name, x, y, params, rot=0, mirror=0):
        """Diodo com parâmetros: dict com Is, N, Cj0, Rs, Tt, Bv, Ibv (resto padrão do 1N4007)."""
        p = DIODE_1N4007.split(' ')
        ordem = {'Is': 0, 'N': 2, 'Cj0': 4, 'Rs': 19, 'Tt': 21, 'Bv': 31, 'Ibv': 33}   # índices após split(' ')
        for k, v in params.items():
            p[ordem[k]] = f'"{v}"'
        c = self._place('Diode', name, x, y, rot, mirror)
        return self._line(c, 'Diode', ' '.join(p), 15 if c.rot % 2 else -26, -26 if c.rot % 2 else 13)

    def SpLib3(self, name, x, y, lib, sub, params='', rot=0, mirror=0):
        """Subcircuito de um arquivo .lib (símbolo automático): pinos 1 (-30,-30), 2 (30,-30), 3 (-30,30)."""
        c = self._place('SpLib3', name, x, y, rot, mirror)
        return self._line(c, 'SpLib', f'"{lib}" 0 "{sub}" 1 "auto" 0 "{params}" 0 "" 0', -26, 40)

    def V(self, name, x, y, val, rot=1, mirror=0):
        c = self._place('Vdc', name, x, y, rot, mirror)
        return self._line(c, 'Vdc', f'"{val}" 1', 18, -26)

    def Vrect(self, name, x, y, th, tl, rot=1, mirror=0):
        c = self._place('Vrect', name, x, y, rot, mirror)
        return self._line(c, 'Vrect', f'"5 V" 1 "{th}" 1 "{tl}" 1 "20 ns" 0 "20 ns" 0 "0 ns" 0 "0 V" 0', 18, -26)

    def IProbe(self, name, x, y, rot=0, mirror=0):
        c = self._place('IProbe', name, x, y, rot, mirror)
        return self._line(c, 'IProbe', '', -26, 16)

    def Pot(self, name, x, y, val, pos=120, rot=0, mirror=0):
        c = self._place('Pot', name, x, y, rot, mirror)
        return self._line(c, 'potentiometer', f'"{val}" 1 "{pos}" 1 "0" 0 "1" 0 "240.0" 1 "0.2" 0 "0.2" 0 "1" 0 "100" 0 "26.85" 0 "26.85" 0', 19, -32)

    def Relay(self, name, x, y, rot=0, mirror=0):
        c = self._place('Relay', name, x, y, rot, mirror)
        return self._line(c, 'Relais', '"6.2 V" 1 "2.2 V" 1 "0.1" 0 "1e9" 0 "26.85" 0 "SPDT" 0', 60, -26)

    def gnd_up(self, p):
        """Terra num ponto de cima (símbolo virado para cima), como o R8 dos esquemas do projeto."""
        x, y = p
        rot = 0 if self.flip else 2
        self.sch.lines.append(f'<GND * 1 {x} {y} 0 0 0 {rot}>')
        self.sch.gnd_points.append((x, y))

    def gnd(self, p):
        x, y = p
        rot = 2 if self.flip else 0   # metade negativa: terra apontando para cima (como nos esquemas do projeto)
        self.sch.lines.append(f'<GND * 1 {x} {y} 0 0 0 {rot}>')
        self.sch.gnd_points.append((x, y))

    # --- ligações ---------------------------------------------------------
    def wire(self, *pts):
        """Fio passando pelos pontos (globais ou locais via tupla 'L')."""
        gp = [p if not (isinstance(p, tuple) and len(p) == 3) else self.g(p[:2]) for p in pts]
        for a, b in zip(gp, gp[1:]):
            if a[0] != b[0] and a[1] != b[1]:
                raise ValueError(f'fio diagonal em {self.title}: {a} -> {b}')
            if a != b:
                self.sch.wires.append((a, b))

    def P(self, x, y):
        """Ponto local para usar em wire()."""
        return self.g((x, y))

    def text(self, x, y, txt, size=10, color='#000000'):
        gx, gy = self.g((x, y))
        self.sch.paint.append(f'<Text {gx} {gy} {size} {color} 0 "{txt}">')

    def label(self, p, name):
        self.sch.label_at(p, self.rename.get(name, name))


class Schematic:
    def __init__(self):
        self.comps, self.lines, self.wires, self.labels, self.paint, self.diagrams = [], [], [], [], [], []
        self.gnd_points = []
        self.extra = []
        self.bd = bd_params()

    def block(self, x0, y0, mirror=False, title='', rename=None):
        b = Block(self, x0, y0, mirror, title, rename)
        self._blocks = getattr(self, '_blocks', []) + [b]
        return b

    def label_at(self, p, name):
        self.labels.append((p, name))

    def _split(self):
        """Divide fios onde um ponto de ligação cai no meio de outro fio (junção)."""
        points = set()
        for a, b in self.wires:
            points |= {a, b}
        for c in self.comps:
            points |= set(c.ports.values())
        points |= {p for p, _ in self.labels}
        points |= set(self.gnd_points)
        out = []
        for a, b in self.wires:
            inner = [p for p in points if p not in (a, b) and _on(p, a, b)]
            seq = sorted([a, b] + inner, key=lambda p: (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2)
            out += list(zip(seq, seq[1:]))
        return out

    def render(self, view=(-300, -1300, 2800, 1300), tran='600 ms', tran_pts='30001', nome='circuito'):
        """nome: base do .sch (o Qucs-S grava os dados em <nome>.dat)."""
        wires = self._split()
        out = ['<Qucs Schematic 26.1.1>', '<Properties>',
               f'  <View={view[0]},{view[1]},{view[2]},{view[3]},0.6,0,0>',
               '  <Grid=10,10,1>', f'  <DataSet={nome}.dat>', f'  <DataDisplay={nome}.dpl>',
               '  <OpenDisplay=0>', f'  <Script={nome}.m>', '  <RunScript=0>', '  <showFrame=0>',
               '</Properties>', '<Symbol>', '</Symbol>', '<Components>']
        out += ['  ' + l for l in self.lines + self.extra]
        out += ['</Components>', '<Wires>']
        out += [f'  <{a[0]} {a[1]} {b[0]} {b[1]} "" 0 0 0 "">' for a, b in wires]
        out += [f'  <{p[0]} {p[1]} {p[0]} {p[1]} "{n}" {p[0] + 10} {p[1] - 20} 0 "">' for p, n in self.labels]
        out += ['</Wires>', '<Diagrams>'] + self.diagrams + ['</Diagrams>', '<Paintings>']
        out += ['  ' + p for p in self.paint]
        out += ['</Paintings>']
        return '\n'.join(out)


def verifica(sch):
    """Pinos e fios soltos, componentes sobrepostos. Lista vazia = ok."""
    wires = sch._split()
    ends = {}
    for a, b in wires:
        for p in (a, b):
            ends[p] = ends.get(p, 0) + 1
    labels = {p for p, _ in sch.labels}
    gnds = set(sch.gnd_points)
    ports = {}
    for c in sch.comps:
        for pin, p in c.ports.items():
            ports.setdefault(p, []).append(f'{c.name}.{pin}')
    out = []
    for p, owners in ports.items():
        if len(owners) == 1 and p not in ends and p not in labels and p not in gnds:
            out.append(f'pino solto: {owners[0]} em {p}')
    for p, n in ends.items():
        if n == 1 and p not in ports and p not in labels and p not in gnds:
            out.append(f'fio solto em {p}')
    # redes: fios + rótulos de mesmo nome + terras
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        parent[find(a)] = find(b)

    for a, b in wires:
        union(a, b)
    byname = {}
    for p, n in sch.labels:
        byname.setdefault(n, []).append(p)
    for pts in byname.values():
        for p in pts[1:]:
            union(pts[0], p)
    for p in sch.gnd_points[1:]:
        union(sch.gnd_points[0], p)
    curto = {'R': ('1', '2'), 'C': ('1', '2'), 'Diode': ('K', 'A'), 'Zener': ('K', 'A'),
             '_BJT': ('C', 'E'), 'TIP': ('C', 'E'), 'IProbe': ('1', '2'),
             'Vdc': ('+', '-'), 'Vrect': ('+', '-'), 'Vac': ('+', '-'), 'L': ('1', '2'), 'LM324': ('+', 'O'), 'TL431': ('K', 'A')}
    for c in sch.comps:
        pins = curto.get(c.kind)
        if pins and find(c[pins[0]]) == find(c[pins[1]]):
            out.append(f'CURTO: {c.name} {pins[0]}-{pins[1]} na mesma rede')
    seen = {}
    for c in sch.comps:
        k = (c.x, c.y)
        if k in seen:
            out.append(f'{c.name} em cima de {seen[k]} em {k}')
        seen[k] = c.name
    return out


def _on(p, a, b):
    (x, y), (x1, y1), (x2, y2) = p, a, b
    if x1 == x2 == x:
        return min(y1, y2) < y < max(y1, y2)
    if y1 == y2 == y:
        return min(x1, x2) < x < max(x1, x2)
    return False
