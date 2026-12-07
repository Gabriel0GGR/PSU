#!/usr/bin/env python3
"""Quanto de cada alimentação chega à saída, por frequência (AC no ponto de operação).
Uso: python3 caminhos.py circuito.cir [alvo_V]"""
import sys, re, os, subprocess, tempfile
import psrr
circ = sys.argv[1]; alvo = float(sys.argv[2]) if len(sys.argv) > 2 else 20
texto = psrr.base(circ, [])
# fontes de controle com AC
def com_ac(t, qual):
    out = []
    for l in t.split('\n'):
        f = l.split()
        if f[:1] == ['Vp12v'] and qual == 'p12': l = 'Vp12v p12v 0 DC 12 AC 1'
        if f[:1] == ['Vm12v'] and qual == 'm12': l = 'Vm12v m12v 0 DC -12 AC 1'
        if f[:1] == ['Vvcc'] and qual == 'vcc': l = 'Vvcc vcc 0 DC 5 AC 1'
        out.append(l)
    return '\n'.join(out)
dp, dm, vp, vm = psrr.ajusta(texto, alvo)
print(f'{circ} em {alvo} V (duty+ {dp:.4f}, duty- {dm:.4f}): ganho alimentação -> saída (dB)')
print('fonte   saída   120Hz   240Hz   360Hz   480Hz   1kHz')
for qual, acp, acm in (('p50', 1, 0), ('m50', 0, 1), ('p12', 0, 0), ('m12', 0, 0), ('vcc', 0, 0)):
    t = com_ac(texto, qual)
    cir = f"""* caminhos
{t}
.option rshunt=1e12
.param duty_p={dp} duty_m={dm} on_level=5 acp={acp} acm={acm}
.control
op
ac lin 1 120 120
print vdb(n00013) vdb(n00015)
ac lin 1 240 240
print vdb(n00013) vdb(n00015)
ac lin 1 360 360
print vdb(n00013) vdb(n00015)
ac lin 1 480 480
print vdb(n00013) vdb(n00015)
ac lin 1 1000 1000
print vdb(n00013) vdb(n00015)
.endc
.end
"""
    with tempfile.NamedTemporaryFile('w', suffix='.cir', dir='.', delete=False) as fh:
        fh.write(cir); p = fh.name
    out = subprocess.run(['ngspice', '-b', p], capture_output=True, text=True).stdout
    os.unlink(p)
    vals = re.findall(r'vdb\((n000\d\d)\)\s*=\s*([-+0-9.eE]+)', out)
    pp = [float(v) for n, v in vals if n == 'n00013']; mm = [float(v) for n, v in vals if n == 'n00015']
    print(f'{qual:6s}  +     ' + '  '.join(f'{x:6.1f}' for x in pp))
    print(f'{"":6s}  -     ' + '  '.join(f'{x:6.1f}' for x in mm))
