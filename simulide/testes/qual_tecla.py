"""Liga a simulação e aperta as teclas uma a uma, anotando se ela continua rodando."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import roteiro_tela as r
AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
r.sh(os.path.join(AQUI, 'testes', 'abre.sh'), os.path.join(AQUI, 'PSU - digital.sim1'), '25', os.path.join(AQUI, 'testes', 'principal.log'))
b = None
for _ in range(20):
    time.sleep(1); b = r.botao_energia(r.captura())
    if b: break
r.clica(*b, segura=0.1); time.sleep(3)
print('teclado na tela:', r.teclado(r.captura()), flush=True)
print('ligada:', r.estado(), flush=True)
for k in (sys.argv[1] if len(sys.argv) > 1 else 'BA120009001000050'):
    r.tecla(k); time.sleep(0.3)
    print(f'tecla {k}: {r.estado()}', flush=True)
r.foto('fim_teste')
