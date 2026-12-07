# PSU — fonte de bancada simétrica

Firmware (PlatformIO, ATmega328P a 20 MHz) de uma fonte simétrica de 0–50 V / 0–3 A
por saída, com LCD 16x2 e teclado 4x4 ligados por um 74HC595.

```
pio run          # compila; o Proteus usa .pio/build/uno/firmware.elf
cd sim && make test   # simulação do firmware (ver sim/README.md)
```

## Uso

```
1 2 3 A    A = SET       ajusta tensão e corrente
4 5 6 B    B = SHOW      mostra os valores ajustados
7 8 9 C    C = POWER     liga / desliga as saídas e mostra os valores medidos
* 0 # D    D = SETTINGS  contraste, calibração, horas ligado, programas
```

Tela principal: o mesmo modelo do SET, `V +12.00 -09.00` / `I +1.000 -0.500`. Com a saída
desligada (ou no SHOW) mostra os valores ajustados; com ela ligada, os medidos, com um `*` no fim
da linha 1 em CV ou no fim da linha 2 quando alguma saída limita a corrente (CC).

**POWER** fecha os relés (PB0), espera o contato e sobe a tensão em rampa
(~50 V/s); passa a mostrar as medidas. Ao desligar, zera o PWM, abre os relés
e volta aos valores ajustados. As saídas sempre começam desligadas.
Com a saída ligada, **SHOW** alterna entre ajustes e medidas.

**Abertura** — `  Power Supply` / `Gabriel Devices` fica na tela até a primeira tecla, que já
vale como comando (A = SET, B = SHOW, C = POWER, D = SETTINGS).

**SET** (como no código original) — mostra ` SET VOLTAGE + -` / ` SET CURRENT + -` por 1 s e
depois o modelo `V +__.__ -__.__` / `I +_.___ -_.___`. Digite os 4 campos em sequência
(`V+`, `V−`, `I+`, `I−`); `*` apaga, `D` troca de linha, `#` termina, `A` recomeça e `B` grava e
vai para o SHOW. Regras dos campos:
- **Tensão:** não digitar nada nas duas saídas dá 5,00 V; só uma digitada, a outra copia;
  **digitar 0 dá a tensão mínima `Vmin`** configurada na calibração; qualquer valor fica entre
  `Vmin` e `Vmax`.
- **Corrente (regra original):** campo não digitado vale zero; as duas em zero viram 3,000 A
  (limitado por `Imax`) e uma só em zero copia a outra.

No fim os valores aparecem no próprio modelo por 2 s e a tela vai para o
SHOW.

**SETTINGS**
- `1-CR` contraste: `4`/`6` = ±10, `1`/`3` = ±1, `#` grava, `*` cancela.
  Se o display ficar ilegível, ligue a fonte segurando `*` para voltar ao padrão.
- `2-CAL` calibração (abaixo).
- `3-POH` horas ligado.
- `4-PROG` programas no tempo (abaixo).
- `5-OCP` proteção de sobrecorrente (abaixo).

## Programas no tempo

Cada saída pode variar a **tensão** ou o **limite de corrente** no tempo; a
outra grandeza fica no valor do SET. O programa começa do zero cada vez que
POWER liga a saída, e fica gravado na EEPROM.

`SETTINGS → 4-PROG` → saída (`1` = +, `2` = −) → modo:

| Modo | Telas | O que faz |
|---|---|---|
| `1:DC` | — | desliga o programa (saída fixa) |
| `2:WAVE` | grandeza → forma (`SINE`, `TRIANG`, `SQUARE`, `SAW`) → `Lo`, `Hi`, `T` | oscila entre `Lo` e `Hi` com período `T` |
| `3:RAMP` | grandeza → `St`, `En`, `T` | vai de `St` a `En` em `T` segundos e fica em `En` |
| `4:LIST` | grandeza → até 8 passos (`valor`, `T`) → repetir? | cada passo fica `T` segundos; `#` num passo vazio encerra a lista |

Tempos em `SSS.S` s (0,1 a 999,9 s). Nos campos: `*` apaga, `D` pula para o
próximo campo, `#` confirma (campo vazio mantém o valor anterior), `B` cancela.

Limites práticos: a malha roda a cada 8 ms e o PWM é filtrado, então use
períodos de décimos de segundo para cima na tensão. Na corrente a malha é
propositalmente lenta (para não oscilar em curto, bateria ou LED): em cargas
de resistência alta ela leva segundos para acomodar, então use tempos longos.

## Resolução (14 bits)

- **PWM:** 12 bits a 4,88 kHz com dither. A cada período o duty alterna entre N e N+1
  (sigma-delta na interrupção de overflow do Timer 1), o que dá 14 bits: ~2,9 mV de passo na saída
  em vez de 11,5 mV. O padrão se repete em 4 períodos (1,22 kHz) e o filtro do PWM deixa ~2 µV
  disso na saída. No simulador, a variação lenta da saída caiu cerca de pela metade (de 4–11 para
  2–7 mV pico a pico).
- **ADC:** a malha usa a leitura rápida (16 conversões, 8 ms). O display usa a leitura de 14 bits
  (média de 256 conversões por canal, nova a cada ~128 ms): ~2,9 mV na escala alta, ~0,95 mV na
  baixa e ~0,2 mA na corrente. Só rende isso com ~1 passo de ruído na entrada. O PWM do contraste
  (Timer 2) roda em fase correta (39 kHz) para servir de dither, porque as conversões pegam 255
  pontos diferentes da onda. Se o ruído natural da placa não bastar, injete essa onda nas
  entradas do ADC (RC no PB3 + capacitor e resistor em cada entrada).
- **Conferir na placa se o ruído natural basta:** `SETTINGS → 2-CAL → 7ADC`. A tela mostra quantos
  códigos cada entrada variou no último segundo (`C` corrente, `A` escala alta, `B` escala baixa,
  `+`/`-` o canal). Com a saída ligada e parada, numa carga fixa: **2 ou mais** em todas = o ruído
  natural já faz o dither e os 14 bits funcionam; **0** = leitura presa (aí vale injetar o PWM do
  contraste nas entradas); **1** = pouco, pode ser só a saída cruzando uma transição. Teste em mais de
  uma tensão.
- A exatidão depois da calibração continua limitada pela linearidade do ADC (~5–10 mV na escala
  alta, ~2–3 mV na baixa). O display continua mostrando 10 mV e 1 mA.

## Proteção de sobrecorrente (OCP)

`SETTINGS → 5-OCP` — `+:CC   -:CC`: `1` e `2` trocam cada saída entre `CC` (só limita a corrente,
como sempre) e `OCP` (desliga). `#` vai para o tempo de espera `T _.__s` (0,00 a 9,99 s; de
fábrica 0,05 s, para não desarmar no pico de carga de capacitores); `#` grava, `*` volta, `B`
cancela.

Em `OCP`, se a corrente ficar no limite (ou no fim da escala do ADC) por mais que o tempo de
espera, a saída desarma: o PWM zera e o relé abre, pondo a saída em curto pelo contato NC. Como o
relé é um só, **as duas saídas desligam**. Durante a espera a corrente continua limitada. A tela
mostra `OCP trip: +` (ou `-`) e, se rodava uma lista, o passo em que desarmou (`step 2`).
Qualquer tecla tira o aviso; a saída **só volta com POWER** (nem desligar a fonte a religa).

## Calibração

Precisa de um multímetro. Faça a tensão antes da corrente, com a fonte aquecida.

**Tensão (`1:V+`, `2:V-`)** — sem carga, multímetro na saída. A fonte passa por
6 tensões (≈1, 5, 10, 13,5, 25 e 40 V); em cada uma digite o valor lido
(`DD.DDD` V) e `#`. `#` sem digitar pula o ponto. O firmware guarda a média de
~0,5 s das duas escalas do ADC em cada ponto e monta tabelas interpoladas por
trechos, que corrigem ganho, offset e não linearidade.

**Corrente (`3:I+`, `4:I-`)** — antes, ajuste no SET uma tensão que dê de 1 a 3 A
na sua carga. O zero é medido sozinho com a saída desligada; depois ligue carga
e amperímetro em série, `#`, e digite a corrente lida (`D.DDD` A). Quanto mais
perto de 3 A, menor o erro de ganho.

`5:RST` volta às tabelas nominais. `7ADC` mostra o ruído de cada entrada do ADC (veja Resolução). `D` cancela a calibração sem gravar.

**Limites (`6:LIM`)** — tela `V00.00-48.00 #ok` / `Imax 2.800A *esc`: tensão mínima `Vmin`
(o que o SET usa quando se digita 0; de fábrica 0,00 V), tensão máxima `Vmax` (até 48,00 V) e
corrente máxima `Imax` (até 2,800 A). A tela mostra os valores atuais; digite por cima (`D` troca
de linha, `*` apaga ou sai, `#` grava; campo vazio mantém). Ao mudar os limites, os valores
ajustados e os programas são trazidos para dentro deles.

## Memória e segurança do firmware

- **Calibração separada:** a calibração e os limites (`CAL`) ficam num bloco próprio da EEPROM, em
  duas cópias gravadas uma depois da outra; as configurações do usuário (SET, programas, OCP,
  contraste) ficam em outro. Configurações corrompidas, ou uma atualização do firmware que mude o
  formato delas, voltam ao padrão sem perder a calibração. Se a energia cair no meio de uma
  gravação da calibração, a outra cópia continua valendo. Na primeira partida depois da
  atualização, a EEPROM do formato antigo (versão 7) é convertida sozinha.
- **Gravação sem travar:** a EEPROM é gravada um byte por vez no loop (cada byte leva ~3,4 ms no
  chip). Um SET ou uma lista salvos com a saída ligada não param mais a malha nem o OCP.
- **Malha sincronizada com o ADC:** a malha roda a cada 8 ms, mas só com um quadro novo de
  medidas; nunca corrige duas vezes a mesma medida.
- **Watchdog (250 ms):** se o loop travar ou o ADC parar de entregar quadros por 100 ms, o chip
  reinicia e a saída desliga (relé aberto, PWMs soltos).

## Organização do código (`src/`)

| Arquivo | Função |
|---|---|
| `config.h` | pinos, limites, fundos de escala e ganhos da malha |
| `shiftreg`, `display`, `keypad` | 74HC595, LCD e teclado |
| `adc` | leitura dos 6 canais por interrupção, com sobreamostragem |
| `control` | medidas calibradas (`Meter`), relés e malha CV/CC que gera os PWMs (`Control`) |
| `program` | formas de onda, rampa e lista de passos |
| `store` | calibração (duas cópias), configurações e horas ligado na EEPROM, gravadas sem bloquear |
| `ui` | telas e menus (máquina de estados) |
