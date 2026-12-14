# Comutação automática 127/220 V

O circuito é independente: não usa nenhum pino do ATmega.

**Folhas** (desenhos gerados com schemdraw):

| Folha | Conteúdo | Script |
|---|---|---|
| `folha1_rede.png` | rede, relé e trafos | `rede.py` |
| `folha2_logica.png` | detector e lógica | `logica.py` |
| `folha3_crowbar.png` | crowbar | `crowbar.py` |

**Outros arquivos:**
- placa base: `pcb/`;
- análise comparativa com as notas de aplicação e as patentes: `ANALISE.md`.

**Simulação** em `sim/spice/comutacao/`:
- `python3 roda_conjunto.py` roda o conjunto inteiro: rede, fusível, lógica, relé, dois trafos, retificadores e crowbar;
- `python3 roda.py` roda só a lógica.

Versão escolhida: a mais robusta com menos peças. São **1 relé 4PDT, 1 comparador, 1 tiristor e um crowbar a triac**.

- **Por que é robusta:** liga sempre em série/220, que é a posição segura, e trava em 220 ao ver qualquer pico acima de ~163 V. É o mesmo princípio dos seletores AVS da ST.
- **O que o crowbar acrescenta:** se mesmo assim um enrolamento receber 220 V, o crowbar põe a rede em curto depois do fusível, e o F1 abre em menos de 5 ms.

## Fios dos trafos (pelas etiquetas)

**Trafo de potência**, primário duplo. Etiqueta: PT = preto, VM = vermelho, AM = amarelo, VD = verde.

- **110/127 V (paralelo):** PT+AM juntos, VM+VD juntos. Então os enrolamentos são W1 = PT–VM e W2 = AM–VD, com PT e AM no início.
- **220 V (série):** VM unido ao AM, rede em PT e VD.

**Trafo de controle Unitel 0-127-220:** PT = 0, AZ (azul) = 127 V, VM (vermelho) = 220 V.

> Antes de ligar, confira com o multímetro: deve haver continuidade em PT–VM e em AM–VD, e nenhuma entre os dois pares.

## Ligação no relé K (4 contatos reversíveis)

| Contato | Comum (C) | NF (desligado = 220) | NA (ligado = 127) |
|---|---|---|---|
| Ka | AM (amarelo) | ponto X | fase (depois do F1) |
| Kb | VM (vermelho, potência) | ponto X | neutro |
| Kc | fase (depois do F1) | VM do Unitel (220) | AZ do Unitel (127) |
| Kd | — | — | reserva |

- **Ligações fixas:** PT (preto, potência) na fase, VD (verde) no neutro e PT do Unitel no neutro. O ponto X é só a união dos dois NF de Ka e Kb.
- **Na troca não há curto:** mesmo se um contato mudar antes do outro, cada enrolamento fica solto ou sozinho em 127 V.

## Funcionamento

1. **Ao ligar:** o relé está desligado, então os trafos já entram em **série** e o Unitel no tap de 220 V. Em rede de 127 V, a fonte fica com metade da tensão por 0,45 s, sem dano.
2. **Detector:** D1 + 2×15k + zeners de 100+100+22 V + LED do PC817.
   - Conduz no pico da senoide quando a rede passa de ~163 Vef.
   - O primeiro pulso dispara o tiristor Q3, que fica travado até faltar o 12 V.
3. **Temporizador:**
   - R8 (1 M) e C3 (1 µF) sobem até 4 V em 0,4 s.
   - Se Q3 disparou, ele segura C3 em ~1,6 V por D4+R9, e o comparador nunca liga o relé.
4. **Sem 220 V em 0,4 s:**
   - U1a liga Q1 e K fecha. Os trafos vão para **paralelo** e o Unitel para o tap de 127 V.
   - Nesse momento a saída da fonte ainda está desligada pelo firmware, então a carga é quase nula.
5. **Surto em rede de 127 V:** se a rede passar de ~163 V, Q3 dispara, descarrega C3 e K solta em ~10 ms, voltando para série. Só decide de novo depois de tirar da tomada.
6. **Crowbar (folha 3):** funciona de forma independente da lógica.
   - **O que mede:** dois detectores, um sobre W1 (PT–VM) e outro sobre o trecho PT–AZ do Unitel. Com a ligação certa, os dois ficam sempre entre 99 e 140 V; com a ligação errada, chegam a 220 V.
   - **Como cada detector funciona:** 1N4007 + 820 Ω + zeners de 100+100+39 V. Um capacitor de 47 µF no LED do MOC3023 ignora surtos curtos.
   - **Disparo:** acima de ~175 V, o MOC dispara o TR1 (BTA24-600B), que põe F–N em curto depois do F1, e o F1 abre.

### Falhas

| Falha | O que acontece |
|---|---|
| Falta de 12 V, bobina aberta, Q1 ou U1 queimado | K fica solto → série/220. Em rede de 127 V a fonte fica com meia tensão, sem dano. |
| Detector de 220 V aberto (PC817, zener, D1) numa rede de 220 V | K fecha em 0,45 s, o crowbar dispara 5 ms depois e o F1 abre. |
| Contato de K colado em NA, ao ligar numa rede de 220 V | o crowbar dispara em 4 ms, e o F1 abre. |
| Só o Kc colado (Unitel no tap de 127) numa rede de 220 V | o detector do Unitel dispara em 4 ms, e o F1 abre. |
| Fio trocado na montagem que põe 220 V num enrolamento | o crowbar dispara, e o F1 abre. |
| Neutro rompido (127 vira 220) com K em paralelo | o crowbar dispara em 4 ms, antes do relé soltar, e o F1 abre. |
| Surto forte (≈ 1 kV) numa rede de 127 V | o detector trava em série e a fonte fica com meia tensão até tirar da tomada. O crowbar não dispara. |
| TR1 aberto (não dispara) | sem o crowbar, volta a valer só a lógica e o F1 por sobrecorrente. |
| TR1 em curto | o F1 abre ao ligar. A fonte não liga até trocar o TR1. |

## Lista de material

| Ref. | Peça | Obs. |
|---|---|---|
| F1 | fusível **cerâmico** retardado 4 A, 5×20, **1500 A em 250 V** (ex.: Littelfuse 215 4 A) + porta-fusível | **Não use fusível de vidro**: ele interrompe só ~35 A, e o curto do crowbar passa de 500 A. |
| MOV | varistor 275 Vca (14D431K) | depois do F1 |
| — | HLK-PM12 (12 V 3 W, 100–240 Vca) | consumo ≈ 100 mA com K ligado |
| K | relé 4PDT 12 Vcc, ≥ 5 A/250 Vca, com soquete (ex.: Finder 55.34 12 Vcc, Omron MY4N DC12) | conferir a corrente de contato no datasheet |
| D1 | 1N4007 | |
| R1, R2 | 15k ½ W | dois em série por causa da tensão |
| DZ1, DZ2 | 1N4764A (100 V 1 W) | |
| DZ3 | 1N4748A (22 V 1 W) | |
| U2 | PC817 | barreira de isolação |
| R3, C2 | 10k, 10 nF | gate do tiristor |
| Q3 | 2N5060 ou MCR100-6 | trava |
| R4 | 680 Ω ½ W | mantém o tiristor (16 mA) |
| R8, C3 | 1 MΩ, 1 µF filme | temporizador de 0,4 s |
| D2 | 1N4148 | descarrega C3 quando o 12 V cai |
| D4, R9 | 1N4148, 220 Ω | a trava descarrega C3 |
| R5, R6 | 20k, 10k | referência de 4 V |
| U1 | LM393 | U1b sem uso: 5 → 0 V, 6 → 4 V |
| R10, R11, Q1 | 10k, 4k7, BC337 | driver do relé |
| D3 | 1N4148 | roda-livre da bobina |
| C1 | 470 µF 25 V + 100 nF | saída do HLK |
| LED | LED "127 V" + 2k2 em paralelo com K | opcional |
| **Crowbar** | | |
| D5, D6 | 1N4007 | |
| R12, R14 | 820 Ω 2 W, filme metálico, ≥ 500 V | Num surto, ficam com ~460 V por 50 µs. |
| DZ4, DZ5, DZ7, DZ8 | 1N5378B (100 V 5 W) | Os de 5 W aguentam o pico de 0,5 A do surto. |
| DZ6, DZ9 | 1N5366B (39 V 5 W) | |
| C4, C5 | 47 µF 25 V eletrolítico | filtro contra disparo por surto |
| R13, R15 | 100 Ω | |
| U3, U4 | MOC3023 | O MOC302x de menor corrente de disparo: 5 mA no máximo. |
| R16 | 360 Ω 1 W | limita a corrente do fototriac |
| R17 | 330 Ω | gate–MT1 |
| TR1 | BTA24-600B (25 A, TO-220, I²t 340 A²s) | Não precisa de dissipador: conduz só até o F1 abrir. |

São 48 peças: 29 na comutação e 19 no crowbar.

**Corrente nos contatos:**
- Em 127 V/paralelo, Ka e Kb levam a corrente de um enrolamento cada (~1 A com o trafo em plena carga) e Kc leva ~0,1 A.
- A corrente total de ~2 A passa pelo PT, que é ligação fixa.
- A corrente de partida do trafo passa só pelo F1, porque o relé não liga o trafo: ele só troca a ligação.

## Simulação do conjunto (`sim/spice/comutacao/resultado_conjunto.txt`)

**Modelo:**
- rede com 0,5 Ω de impedância;
- F1 abre quando a integral de i² passa de 50 A²s;
- trafos lineares (sem saturação), com os retificadores e os capacitores;
- relé com ~1,6 ms sem contato na troca (pior caso para picos na abertura);
- MOC3023 com corrente de disparo de 5 mA (pior caso) nas falhas e de 1 mA (o mais sensível possível) nos testes de disparo falso.

| Caso | Resultado |
|---|---|
| 127 V e 140 V | K liga em 450 ms → paralelo. W1 = 127/140 V. Nenhuma corrente nos LEDs do crowbar, inclusive durante a troca. |
| 198, 220 e 242 V | K nunca liga → série. W1 = 99/110/121 V, trecho do Unitel = 114/127/140 V. |
| 220 V, detector morto | K liga em 449 ms, o crowbar dispara em 454 ms e o F1 abre. Pico de 536 A; I²t no TR1 de 49 A²s, contra 340 A²s de limite. |
| 198 V, detector morto | crowbar em 471 ms, F1 aberto |
| 220 V, K colado em 127 | crowbar em 4,1 ms, F1 aberto |
| 220 V, só Kc colado | detector do Unitel em 4,0 ms, F1 aberto |
| 127 V que sobe para 220 V (neutro) | trava em 2 ms, crowbar em 4 ms, F1 aberto |
| 127 V + surto de 1 kV | o crowbar não dispara (LED a 0,9 mA, abaixo de 1 mA). O detector trava → série/meia tensão. |
| 220 V + surto de 1 kV | nada muda |
| 220 V, falta de 300 ms, volta em 127 V | decide de novo: K liga 0,43 s depois da volta → paralelo |

**Limiares:**
- **Detector de 220 V:** fica entre 152 V (127 +20%, não trava nem com o PC817 mais sensível) e 165 V (trava mesmo com CTR de 0,2).
- **Crowbar:** não conduz até 165 V; passa de 5 mA a partir de ~187 V (em 21 ms) e em 220 V leva 4 ms.

## Montagem

- **Distância de isolação:** todo o lado da rede deve ficar a pelo menos 6 mm do lado de 12 V. Isso inclui F1, MOV, contatos de K, o detector, os pinos 1–2 do PC817, a entrada do HLK e a folha 3 inteira.
- **Trilhas largas:** os contatos Ka/Kb e o PT pedem trilhas de ≥ 2 mm em cobre de 1 oz. O laço F1 → TR1 → N leva o curto de ~500 A por menos de 1 ms, então use trilhas de ≥ 3 mm e curtas.
- **Primeiro teste:** monte sem os trafos, com uma lâmpada incandescente no lugar de cada enrolamento, ou com um variador.
  - Confira que em 127 V o K fecha depois de ~0,5 s e que em 220 V ele não fecha.
  - Teste o crowbar à parte, com um variador e um fusível de 0,5 A no lugar do F1: ele deve queimar o fusível acima de ~190 V no enrolamento.
