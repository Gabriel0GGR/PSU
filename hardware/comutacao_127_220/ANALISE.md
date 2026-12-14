# Análise geral: comutação 127/220 V + crowbar, comparada com as referências

Este documento compara o circuito final (folhas 1, 2 e 3, `README.md`) com as notas de aplicação, as patentes e os circuitos amadores pesquisados. Os números vêm de `sim/spice/comutacao/resultado_conjunto.txt` (conjunto completo) e `resultado.txt` (só a lógica).

## 1. O circuito, em uma frase por bloco

| Bloco | Como funciona | Peças |
|---|---|---|
| Estado ao ligar | relé solto: os trafos ficam em **série** e o Unitel no tap de **220** | — |
| Detecção | meia onda + zeners de 222 V + LED do PC817: só acende no pico de uma rede acima de ~163 Vef | 7 |
| Decisão | o tiristor trava no 1º pico de 220 e segura o temporizador. Sem 220 em 0,4 s, o LM393 liga o relé | 15 |
| Comutação | 1 relé 4PDT: Ka/Kb trocam série/paralelo e Kc troca o tap do Unitel | 1 (+ soquete) |
| Alimentação da lógica | HLK-PM12, isolado, 100–240 V | 3 |
| Proteção final | crowbar: mede a tensão nos enrolamentos e, acima de ~175 V, faz curto F–N; o F1 cerâmico abre | 19 |

São 48 peças no total. Sem o crowbar, são 29.

## 2. Comparação com as referências

Fontes no fim do documento. Das patentes, li o resumo e as reivindicações, não o texto completo. Da BR9100897A só obtive o título.

| | **Este projeto** | onsemi AND8005 | ST AVS (AN389/390/391) | US4843301 | EP0444792A2 | US4658345 | Amadores (Homemade Circuits, EFY) |
|---|---|---|---|---|---|---|---|
| O que comuta | primários de 2 trafos (série/paralelo) + tap | primário do trafo | estrutura da ponte retificadora (dobrador) de fonte chaveada | tap do primário | tensão de alimentação | detecção 115/230 | primários do trafo (DPDT) |
| Elemento | relé 4PDT | triac (MAC15A8, BTB16) | triac dedicado | relé | relé | — | relé |
| Detecção | zeners + opto, pico | comparadores LM339 | CI dedicado | zener + resistor → transistor | zener + transistor, com atraso RC | retificador 1N4005 + 470 µF + 160k | comparador ou transistor com zener |
| Estado ao ligar | **220 (seguro)** | (não confirmado) | **230 (seguro)** | (não confirmado) | atraso antes do relé | — | em geral 127, e passa a 220 ao detectar |
| Trava | sim, até tirar da tomada | não citada | **sim** (continua em 230 se a rede cair) | não | não citada | — | não |
| Alimentação da lógica | HLK isolado | — | resistiva ou **capacitiva**, não isolada | da própria fonte | regulador zener + transistor | — | do secundário do trafo |
| Se o detector falhar | crowbar → F1 | triac pode ficar em curto | trava protege o modo 230 | 220 V no tap de 110 | — | — | **220 V em paralelo** |
| Peças (ordem de grandeza) | 48 | ~25–30 | ~10 (kit) | ~10 | ~15 | — | ~10–15 |

### O que veio de cada uma

- **ST AVS:** partir sempre no modo de tensão alta e **travar** nele. É o princípio central do projeto. A ST usa isso para não reconfigurar a ponte com a rede alta; aqui serve para nunca pôr 220 V num primário em paralelo.
- **Patentes US4843301 e EP0444792:** um **relé** com acionamento por transistor e **atraso** antes de comutar. Nelas, o atraso deixa a alimentação estabilizar; aqui, os 0,4 s são a janela para o detector ver pelo menos 20 picos.
- **AND8005:** foi a única referência com triac comutando primário de trafo. Avaliei o triac e descartei:
  - um triac queimado fica em curto, e dois triacs de modos diferentes conduzindo juntos põem um enrolamento em curto;
  - cada triac precisa de um MOC próprio, o que dá ~5 triacs com MOC e snubber;
  - a queda é de ~1 V e a dissipação de ~0,8 W por triac a 1 A.
- **Amadores:** a forma de medir pelo pico com zeners e de trocar série/paralelo com relé DPDT. **Não** adotei a lógica de partir em 127, que é o principal defeito deles.

### O que este projeto tem que nenhuma referência lida tem

1. **Crowbar no primário, independente da lógica.** Nenhuma das referências lidas tem uma segunda proteção que **meça o resultado**, ou seja, a tensão real em cada enrolamento, em vez da rede. A ideia é a do crowbar clássico de saída de fontes de bancada (tiristor que curto-circuita a saída em sobretensão), aplicada ao primário. Ele pega falhas que a detecção da rede não vê:
   - contato do relé colado;
   - fio trocado na montagem;
   - Kc colado só no Unitel;
   - neutro rompido com o relé já em paralelo.
2. **Medida nos dois trafos.** O Unitel também tem detector, porque o tap dele é trocado pelo mesmo relé.
3. **Lógica isolada da rede**, pelo PC817 e pelo HLK. Nos kits da ST e nas fontes capacitivas, a lógica fica no potencial da rede.

## 3. Resultados que sustentam as escolhas

| Pergunta | Resultado simulado |
|---|---|
| Escolhe certo em toda a faixa? | 127 a 152 V → paralelo; 165 a 242 V → série, com CTR do PC817 de 0,2 a 1 |
| A troca do relé dispara o crowbar? | Não. Corrente nos LEDs = 0,0 mA mesmo com a abertura instantânea do contato: os retificadores e os capacitores do secundário seguram o pico. |
| Um surto de 1 kV dispara o crowbar? | Não. O LED chega a 0,8–0,9 mA, abaixo de 1 mA (o MOC mais sensível possível; o pior caso garantido é 5 mA) |
| Detector morto em 220 V | o crowbar dispara 5 ms depois do relé fechar; F1 aberto |
| Relé colado, ligando em 220 V | o crowbar dispara em 4 ms, no primeiro pico |
| Neutro rompido em paralelo | trava em 2 ms, mas o crowbar dispara antes do relé soltar (4 ms). F1 aberto. |
| O triac sobrevive ao curto? | pico de 536 A com 0,5 Ω de rede; I²t de 49 A²s, contra 340 A²s do BTA24 |

O F1 não abre em funcionamento normal: o maior I²t simulado foi de 0,7 A²s, contra 50 A²s para fundir.

## 4. Pontos fracos e limitações (o que ainda não está provado)

1. **Surto forte em rede de 127 V trava em série.** Com ~1 kV, o detector de 220 V trava e a fonte fica com meia tensão até tirar da tomada.
   - É seguro e segue a mesma filosofia da trava dos AVS.
   - Um filtro no gate do tiristor (testei de 10 a 470 nF) não resolve sem perder o limiar de 165 V.
   - Se incomodar na prática, a saída é exigir 220 V por 2 ou 3 ciclos seguidos, com um contador, ao custo de mais peças.
2. **Crowbar = fusível queimado.** É a intenção, mas toda falha pede a troca do F1. Ele **tem** que ser cerâmico de 1500 A. Um de vidro pode explodir ou fazer arco com o curto de ~500 A.
3. **Modelo dos trafos.** Os trafos são lineares, sem saturação, e com indutâncias estimadas (~60 mA de magnetização). Na falha real, o trafo satura, a corrente sobe e o F1 tende a abrir ainda mais rápido. O que não está modelado é a corrente de partida real do trafo grande, que pode ser de 10 a 30 vezes a nominal por meio ciclo. É preciso conferir na bancada se o T 4 A aguenta ligar o trafo várias vezes seguidas.
4. **I²t de fusão do F1** foi estimado em 50 A²s. O valor real depende do modelo exato; a conclusão só muda se passar de ~300 A²s, perto do limite do TR1.
5. **Peças em quantidade:** são 48 contra ~10–15 de um circuito amador. O que se ganha é que nenhuma falha de uma única peça põe 220 V num enrolamento em paralelo por mais de 5 ms.
6. **Espaço na placa: este é o problema mais sério agora.** A placa da entrada/bivolt ficou em 70 × 50 mm (35 cm²). Estimativa das áreas com as peças deitadas:

   | Grupo | cm² |
   |---|---|
   | HLK-PM12 (34 × 20) | 6,8 |
   | Relé 4PDT + soquete de PCB | 6,4 |
   | Porta-fusível 5×20 de PCB | 2,4 |
   | Bornes: rede 2 + trafo de potência 4 + Unitel 3 | 3,7 |
   | Zeners de 5 W (6) e resistores de 2 W (2) | 7,6 |
   | MOV, TR1, 1N4007, zeners de 1 W, resistores de ½ W | 6,3 |
   | CIs (PC817, 2 MOC, LM393) e capacitores | 5,8 |
   | Peças pequenas da lógica (~16) | 4,0 |
   | **Total** | **≈ 43 cm²** |

   - **Área útil:** sobram ~32 cm² depois de tirar os 4 furos.
   - **Isolação:** ainda é preciso deixar 6 mm entre a rede e os 12 V.
   - **Conclusão:** como está, **não cabe**.
   - **O que dá para fazer**, nesta ordem:
     - porta-fusível de painel, fora da placa;
     - lógica em SMD (LM393 SOIC, 0805, SOT-23), que ganha ~5 cm² e pode ir embaixo;
     - zeners e resistores de potência em pé;
     - fios dos trafos soldados direto, sem bornes.

   Com tudo isso, cai para ~28 cm², ainda apertado para a isolação. A outra saída é aumentar a margem da placa ou passar o crowbar para uma plaquinha separada.

## 5. Conclusão

- **Comparação com as referências:** o circuito é mais complexo que os amadores e as patentes de relé, e menos integrado que os kits AVS (que não servem para primário de trafo).
- **Garantia contra falha de peça:** é o único dos comparados em que **nenhuma falha de uma única peça põe 220 V num enrolamento em paralelo por mais de alguns milissegundos**.
- **Onde vem essa garantia:** do crowbar. Ele mede o resultado (a tensão nos enrolamentos) e não a causa (a tensão da rede).
- **O que falta conferir na prática:**
  - corrente de partida do trafo contra o F1;
  - teste do crowbar com variador e fusível pequeno;
  - **espaço na placa de 70 × 50 mm**.

## Fontes

- [onsemi AND8005: Automatic AC Line Voltage Selector](https://onsemi.com/pub/Collateral/AND8005-D.PDF)
- [ST AN390: AVS kit guidelines](https://www.st.com.cn/resource/en/application_note/an390-avs-kit-guidelines-stmicroelectronics.pdf)
- [ST: Automatic voltage switches](https://st.com/en/thyristors-scr-and-ac-switches/automatic-voltage-switches.html)
- [ST AN389 (cópia de T. Lequeu)](https://www.thierry-lequeu.fr/data/AN389.pdf)
- [ST AN391 (cópia de T. Lequeu)](https://www.thierry-lequeu.fr/data/AN391.pdf)
- [US4843301A: Power supply with switching means responsive to line voltage](https://patents.google.com/patent/US4843301)
- [EP0444792A2: Automat supply voltage switching circuit](https://patents.google.com/patent/EP0444792A2/en)
- [US4658345 (PDF)](https://patentimages.storage.googleapis.com/09/d3/cd/94363fb81a29a5/US4658345.pdf)
- [BR9100897A: Circuito automático de comutação de tensão de suprimento](https://patents.google.com/patent/BR9100897A/en) (só o título)
- [Homemade Circuits: seletor automático](https://www.homemade-circuits.com/how-to-make-small-homemade-automatic/)
- [EFY Automatic Phase Changer (SlideShare)](https://pt.slideshare.net/viv3ksharma/automatic-phase-changer)
