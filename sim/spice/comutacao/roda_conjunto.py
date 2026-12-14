# roda os cenários do conjunto (comutação + trafos + crowbar) em paralelo
import subprocess, re, os, sys, concurrent.futures as cf
P = dict(VRMS=127, VRMS2=127, TSTEP=10, TOFF=10, TON2=10, CTR=0.5, WELD=0, KCF=0, IFT='5m', RSRC=0.5, SURGE=0, TSURGE=10, I2T=50, CGK='10n', TEND=1.5)
casos_padrao = [
 ('127 V nominal',                         dict()),
 ('127 V +10% (140 V), PC817 sensível',    dict(VRMS=140, VRMS2=140, CTR=1)),
 ('220 V nominal',                         dict(VRMS=220, VRMS2=220)),
 ('220 V +10% (242 V)',                    dict(VRMS=242, VRMS2=242)),
 ('220 V -10% (198 V), PC817 fraco',       dict(VRMS=198, VRMS2=198, CTR=0.2)),
 ('FALHA: 220 V, detector morto',          dict(VRMS=220, VRMS2=220, CTR=0)),
 ('FALHA: 198 V, detector morto',          dict(VRMS=198, VRMS2=198, CTR=0)),
 ('FALHA: 220 V, K colado em 127',         dict(VRMS=220, VRMS2=220, WELD=1, TEND=0.5)),
 ('FALHA: 220 V, só Kc colado (Unitel)',   dict(VRMS=220, VRMS2=220, KCF=1, TEND=0.5)),
 ('127 V, sobe p/ 220 V em 1,0 s (neutro)',dict(VRMS2=220, TSTEP=1.0, TEND=1.4)),
 ('127 V + surto 1 kV em 1,0 s, MOC 1 mA', dict(SURGE=1000, TSURGE=1.0+1/240, RSRC=2, IFT='1m', TEND=1.3)),
 ('220 V + surto 1 kV em 1,0 s, MOC 1 mA', dict(VRMS=220, VRMS2=220, SURGE=1000, TSURGE=1.0+1/240, RSRC=2, IFT='1m', TEND=1.3)),
 ('127 V nominal, MOC 1 mA (troca do relé)',dict(IFT='1m')),
 ('220 V, falta 300 ms, volta em 127 V',   dict(VRMS=220, VRMS2=127, TSTEP=1.15, TOFF=1.0, TON2=1.3, TEND=2.3)),
]
import json
casos = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else casos_padrao
KEYS = ('t_kon','t_koff','t_lat','t_cb','t_fus','ifus_pk','ledA_pk','ledB_pk','w1_rms','uaz_rms','vp_fim','tp_fim','w1_pk','k_fim','i2t_tr','itr_pk','i2t_fim')
def roda(c):
    nome, ov = c; p = dict(P); p.update(ov)
    txt = open('conjunto.cir').read()
    txt = re.sub(r'^\.param .*$', '.param ' + ' '.join(f'{k}={v}' for k, v in p.items()), txt, flags=re.M)
    txt = txt.replace('FIMT', str(p['TEND'] - 1e-3)).replace('FIMA', str(p['TEND'] - 0.101)).replace('I2TV', str(p['I2T']))
    fn = f'tmp_cj_{abs(hash(nome))}.cir'; open(fn, 'w').write(txt)
    out = subprocess.run(['ngspice', '-b', fn], capture_output=True, text=True).stdout
    os.remove(fn)
    r = {}
    for k in KEYS:
        m = re.search(rf'^{k}\s*=\s*([-\d.e+]+)', out, re.M | re.I); r[k] = float(m.group(1)) if m else None
    return nome, r
def f(x, esc=1, u='', d=0): return '—' if x is None else f'{x*esc:.{d}f}{u}'
with cf.ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 8) as ex:
    res = list(ex.map(roda, casos))
print(f"{'cenário':42s} {'K liga':>7s} {'K solta':>7s} {'trava':>7s} {'crowbar':>8s} {'fusível':>8s} {'I fus pk':>8s} {'LED A/B pk':>12s} {'W1 rms':>7s} {'AZ rms':>7s} {'±50 V':>6s} {'±12 V':>6s} {'I²t F1':>7s}")
for nome, r in res:
    fus = f(r['t_fus'], 1e3, 'ms')
    print(f"{nome:42s} {f(r['t_kon'],1e3,'ms'):>7s} {f(r['t_koff'],1e3,'ms'):>7s} {f(r['t_lat'],1e3,'ms'):>7s} {f(r['t_cb'],1e3,'ms',1):>8s} {fus:>8s} {f(r['ifus_pk'],1,'A'):>8s} "
          f"{f(r['ledA_pk'],1e3,'',1)+'/'+f(r['ledB_pk'],1e3,'',1)+'mA':>12s} {f(r['w1_rms'],1,'V'):>7s} {f(r['uaz_rms'],1,'V'):>7s} {f(r['vp_fim'],1,'V',1):>6s} {f(r['tp_fim'],1,'V',1):>6s} {f(r['i2t_fim'],1,'',1):>7s}"
          + (f"  [triac: pico {r['itr_pk']:.0f} A, I²t {r['i2t_tr']:.1f} A²s]" if r['t_cb'] else ''))
