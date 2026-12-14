import subprocess, re, sys, concurrent.futures as cf
ARQ = sys.argv[1] if len(sys.argv) > 1 else 'comutacao.cir'
casos = [  # nome, VRMS, VRMS2, TSTEP, TOFF, TON2, CTR, TEND
 ('127 V nominal',            127, 127, 10, 10, 10, 0.5, 2.0),
 ('127 V +10% (140 V)',       140, 140, 10, 10, 10, 1.0, 2.0),
 ('127 V +20% (152 V), CTR 1', 152, 152, 10, 10, 10, 1.0, 2.0),
 ('220 V nominal',            220, 220, 10, 10, 10, 0.5, 2.0),
 ('220 V -15% (187 V)',       187, 187, 10, 10, 10, 0.5, 2.0),
 ('220 V -15% (187 V), CTR 0,2', 187, 187, 10, 10, 10, 0.2, 2.0),
 ('220 V -25% (165 V), CTR 0,2', 165, 165, 10, 10, 10, 0.2, 2.0),
 ('127 V e surto p/ 220 V em 2 s', 127, 220, 2.0, 10, 10, 0.5, 2.5),
 ('220 V, cai p/ 150 V em 2 s', 220, 150, 2.0, 10, 10, 0.5, 4.0),
 ('220 V, falta 300 ms, volta em 127 V', 220, 127, 2.3, 2.0, 2.3, 0.5, 4.5),
]
def roda(c):
    nome, v1, v2, ts, toff, ton, ctr, tend = c
    txt = open(ARQ).read()
    txt = txt.replace('FIMT', str(tend-1e-3))
    txt = re.sub(r'^\.param .*$', f'.param VRMS={v1} VRMS2={v2} TSTEP={ts} TOFF={toff} TON2={ton} CTR={ctr} TEND={tend}', txt, flags=re.M)
    fn = f'tmp_{abs(hash(nome))}.cir'; open(fn,'w').write(txt)
    out = subprocess.run(['ngspice','-b',fn],capture_output=True,text=True).stdout
    import os; os.remove(fn)
    r = {}
    for k in ('t_v12','t_lat','t_k2on','t_k2off','iled_pk','k2_fim'):
        m = re.search(rf'^{k}\s*=\s*([-\d.e+]+)', out, re.M)
        r[k] = float(m.group(1)) if m else None
    return nome, r
def f(x, esc=1, u=''): return '—' if x is None else f'{x*esc:.0f}{u}'
with cf.ThreadPoolExecutor(8) as ex:
    res = list(ex.map(roda, casos))
print(f"{'caso':42s} {'12V ok':>7s} {'trava':>7s} {'K liga*':>8s} {'K solta*':>8s} {'LED pico':>9s}  final")
for nome, r in res:
    fim = '127 (paralelo, tap AZ)' if r['k2_fim'] and r['k2_fim']>0.5 else '220 (série, tap VM)'
    print(f"{nome:42s} {f(r['t_v12'],1e3,'ms'):>7s} {f(r['t_lat'],1e3,'ms'):>7s} {f(r['t_k2on'],1e3,'ms'):>8s} {f(r['t_k2off'],1e3,'ms'):>8s} {f(r['iled_pk'],1e3*1000,'uA'):>9s}  {fim}")
