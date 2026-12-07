import malha, psrr
print('pré-carga 1k: margem de fase (0,5/5/20/38 V) e ripple de 120 Hz com 0,7 Vpp no trilho')
for carga in (0, 2.5):
    t = psrr.base('psu_fix.cir', [], carga=carga)
    tm = malha.injeta(t)
    for alvo in (0.5, 5, 20, 38):
        dp, dm, _, _ = psrr.ajusta(t, alvo)
        a, b = (malha.malha(tm, dp, dm, l) for l in 'pm')
        rp = float(psrr.roda(t, dp, dm, 1, 0)['vdb(n00013)']); rm = float(psrr.roda(t, dp, dm, 0, 1)['vdb(n00015)'])
        print(f'carga {carga} A  {alvo:5.1f} V | + MF {a[1]:4.0f}° ({a[0]:6.0f} Hz)  - MF {b[1]:4.0f}° ({b[0]:6.0f} Hz) | ripple + {700*10**(rp/20):.3f} mV  - {700*10**(rm/20):.3f} mV', flush=True)
