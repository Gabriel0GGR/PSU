import sys, psrr
cout, c5, rf, cf = sys.argv[1:5]
trocas = ['RR67=3.0k', 'RR72=1e12', 'RR73=1e12', f'CC5={c5}', f'CC11={c5}']
extra = [f'Cout_p n00013 ncop {cout}', 'Rcop ncop 0 0.05', f'Cout_m nconm n00015 {cout}', 'Rcom nconm 0 0.05',
         f'RZ72 n00031 nz72 {rf}', f'CZ72 nz72 n00026 {cf}', f'RZ73 n00033 nz73 {rf}', f'CZ73 nz73 n00029 {cf}']
texto = psrr.base('psu_fix.cir', trocas) + '\n' + '\n'.join(extra)
print(f'Cout {cout}, C5/C11 {c5}, Rf {rf} + Cf {cf}')
for alvo in (0.5, 5, 10, 20, 30, 38):
    dp, dm, vp, vm = psrr.ajusta(texto, alvo)
    rp = float(psrr.roda(texto, dp, dm, 1, 0)['vdb(n00013)']); rm = float(psrr.roda(texto, dp, dm, 0, 1)['vdb(n00015)'])
    print(f'  {alvo:5.1f} V: + {rp:6.1f} dB -> {700*10**(rp/20):6.3f} mV   - {rm:6.1f} dB -> {700*10**(rm/20):6.3f} mV')
