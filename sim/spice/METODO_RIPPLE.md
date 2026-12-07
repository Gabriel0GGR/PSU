# Método — ripple da saída em toda a faixa

Objetivo: ripple pico a pico **< 5 mV** (meta: **< 1 mV**) nas duas saídas, de 0,5 V até a
tensão máxima, em passos de 0,5 V, com **2,5 A de carga constante** (independente da tensão).

## Montagem

- Circuito: `psu_fix.cir` (Proteus convertido + correções de `fix_circuit.py`).
- Carga: no lugar dos resistores de teste R52/R53 (16 Ω), uma **carga de corrente constante**
  de 2,5 A ligada pelos relés (fonte B: `I = 2,5·tanh(V/50 mV)`; acima de ~0,15 V já é 2,5 A
  cheio, perto de 0 V vira resistiva para a partida não forçar tensão negativa).
- Relés fechados (`ON` = 5 V, driver Q13/Q14).
- Limite de corrente "no máximo": o limite de corrente é feito pelo firmware, que não roda no
  ngspice; na simulação analógica a malha é só de tensão, então equivale ao limite no máximo.
- Duty: calculado para cada tensão-alvo pela reta medida antes
  (24,07 V em 50 %, 46,91 V em 97 % → `duty = (V + 0,23) / 48,6`), igual nos dois canais.
  O que vale é a tensão **medida**; o alvo só define o ponto.

## Medida (por ponto)

- Transitório de **0,30 s** (passo máximo 5 µs; o PWM de 4,88 kHz tem as bordas como pontos
  obrigatórios).
- Ripple = pico a pico de V(saída) em **0,28–0,30 s** (≈ 100 períodos do PWM).
- Regime: média em 0,26–0,28 s contra 0,28–0,30 s; diferença > 1 mV = "não assentou"
  (o ponto é marcado e pode ser refeito com mais tempo).
- Também: tensão média, corrente na carga, saída do amp. de erro (para ver saturação).

## Execução

- `python3 ripple.py rodar [--de 0.5 --ate 47 --passo 0.5]`: um ngspice por núcleo, cada ponto
  grava uma linha em `ripple/resultados.csv` assim que termina (pode parar e retomar: pontos já
  feitos são pulados).
- `python3 ripple.py resumo`: tabela curta, pior caso por faixa, quantos passam < 1 mV e < 5 mV,
  e a lista dos que não passam.

## Critério

| resultado | ripple pp |
|---|---|
| OK (meta) | < 1 mV |
| OK | < 5 mV |
| FALHA | ≥ 5 mV ou não assentou |

## Resultados (15/11/2026, carga de 2,5 A, 0,5 a 47 V em passos de 0,5 V, 94 pontos)

Tempo: ~4 min por varredura completa (8 pontos em paralelo, ~21 s por lote).

| filtro do PWM (C3, C8, C4, C10) | saída + | saída - |
|---|---|---|
| 1 µF (`ripple/resultados.csv`) | todos < 5 mV; 10 < 1 mV; pior 4,48 mV em ~19,5 V | todos < 5 mV; 10 < 1 mV; pior 4,22 mV |
| **4,7 µF** (`ripple/final_4u7.csv`) | **94 de 94 < 1 mV**; pior 0,32 mV | 93 < 1 mV; o outro (−0,16 V) ainda assentando aos 0,3 s: com 0,8 s dá ~0 mV (`ponto_1v_longo.csv`) |

- Com 1 µF o ripple é máximo perto de 50 % de duty (resto do PWM de 4,88 kHz), não é oscilação.
- 4,7 µF leva os dois polos do filtro para ~34 Hz: a referência acomoda em ~20–30 ms (antes ~5 ms).
- A saída − tem uma zona morta perto de 0 V (com duty de 1 % fica em 0 V; começa a sair em ~0,15 V);
  perto dela a malha assenta mais devagar. Para tensões de saída o firmware corrige o duty pela medida.
- A tensão real fica um pouco abaixo do alvo (a reta duty→tensão é aproximada); no firmware a malha
  digital ajusta o duty até a medida bater, então o que vale aqui é o ripple em cada tensão.
