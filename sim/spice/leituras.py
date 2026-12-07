import sys, re, os, subprocess, tempfile, psrr
circ = sys.argv[1]
texto = psrr.base(circ, [])
print('alvo   Vout+    Vout-    AREF    C+(V)  C-(V)  V1+(V) V1-(V) V2+(V) V2-(V)')
for alvo in (0.5, 5, 10, 15, 20, 30, 38):
    dp, dm, vp, vm = psrr.ajusta(texto, alvo)
    cir = f"""* leituras
{texto}
.option rshunt=1e12
.param duty_p={dp} duty_m={dm} on_level=5 acp=0 acm=0
.control
op
print v(n00013) v(n00015) v(n00086) v(c_p) v(c_m) v(v1_p) v(v1_m) v(v2_p) v(v2_m)
.endc
.end
"""
    with tempfile.NamedTemporaryFile('w', suffix='.cir', dir='.', delete=False) as fh:
        fh.write(cir); p = fh.name
    out = subprocess.run(['ngspice', '-b', p], capture_output=True, text=True).stdout
    os.unlink(p)
    v = dict(re.findall(r'^(v\(\w+\))\s*=\s*([-+0-9.eE]+)', out, re.M))
    g = lambda k: float(v[f'v({k})'])
    print(f'{alvo:5.1f}  {g("n00013"):7.3f}  {g("n00015"):7.3f}  {g("n00086"):6.4f}  {g("c_p"):5.3f}  {g("c_m"):5.3f}  '
          f'{g("v1_p"):5.3f}  {g("v1_m"):5.3f}  {g("v2_p"):5.3f}  {g("v2_m"):5.3f}')
