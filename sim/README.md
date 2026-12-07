# Simulador do firmware

Roda o `firmware.elf` real num ATmega328P simulado ([simavr](https://github.com/buserror/simavr))
a 20 MHz, com modelos do que está em volta dele:

- 74HC595, LCD 16x2 (inclusive o tempo mínimo entre comandos) e teclado 4x4;
- os relés de saída acionados por PB0;
- as duas saídas: PWM → filtro → tensão → carga resistiva → entradas do ADC,
  com erros de ganho (2 a 5 %), offset, não linearidade e ruído, para
  exercitar a calibração.

Não simula o estágio analógico de potência (LM324, transistores, limite de
corrente por hardware). Para isso continuam valendo o Proteus e o LTspice.
O ADC do simavr converte cerca de 5 vezes mais rápido que o chip real (quadro de ~1,7 ms
contra ~8 ms; o `state` mostra o tempo medido), então as medidas chegam mais "frescas" à malha
do que na placa. A malha roda a cada 8 ms nos dois casos. A gravação da EEPROM é instantânea no
simavr (no chip leva ~3,4 ms por byte).

## Como usar

```sh
# uma vez: toolchain e simavr
sudo pacman -S avr-gcc avr-libc libelf platformio-core
git clone https://github.com/buserror/simavr ~/tools/simavr && make -C ~/tools/simavr/simavr

pio run                 # na raiz do projeto: gera .pio/build/uno/firmware.elf
cd sim
make                    # compila o simulador
make test               # roda todos os roteiros de tests/
./sim ../.pio/build/uno/firmware.elf tests/01_boot_set.txt
./sim ../.pio/build/uno/firmware.elf          # interativo: digite os comandos
```

Se o simavr estiver em outro lugar: `make SIMAVR=/caminho/simavr/simavr`.

## Comandos dos roteiros

| Comando | O que faz |
|---|---|
| `run <ms>` | avança o tempo simulado |
| `key <t>` / `keys <ttt>` | aperta teclas (`0-9 * # A B C D`), 60 ms cada |
| `lcd` | mostra o conteúdo do LCD |
| `state` | tensão e corrente reais, duty dos PWMs, contraste, tempo de conversão do ADC |
| `load <canal> <ohms>` | carga na saída (canal 0 = +, 1 = −) |
| `cm <canal> <mV/V>` | erro de modo comum da medida de corrente (mV no ADC por volt na saída; padrão 2,0 e 1,5) |
| `dmm <canal>` | "lê o multímetro" e digita a tensão real + `#` (calibração) |
| `amm <canal>` | idem para a corrente |
| `reset` | reinicia o microcontrolador (a EEPROM é mantida) |
| `eeprom save <arquivo>` | grava a EEPROM (1 KB) num arquivo |
| `eeprom load <arquivo>` | carrega a EEPROM de um arquivo (vale a partir do próximo `reset`) |
| `eeprom poke <endereço> <valor>` | muda um byte da EEPROM (para simular corrupção) |
| `expectwdt <0/1> [n]` | confere se o watchdog está armado e se ele reiniciou o chip `n` vezes (padrão 0) |
| `adcstop` | desliga o ADC (simula o firmware parado sem medidas: o watchdog deve reiniciar o chip) |
| `noise <0/1>` | desliga/liga o ruído do ADC |
| `expect "<texto>"` | falha se o LCD não contiver o texto |
| `expectnot "<texto>"` | falha se o LCD contiver o texto |
| `expectv <canal> <V> <tol>` | confere a tensão real da saída |
| `expecti <canal> <A> <tol>` | confere a corrente real |
| `expectmeas <canal> <tolV> <tolA>` | compara o que o display mostra com os valores reais |
| `expectduty <canal> <0/1>` | confere se o PWM está desligado/ligado |
| `expectrelay <0/1>` | confere se o relé de saída está aberto/fechado |
| `trace <ms> <passo ms>` | imprime tensão e corrente das saídas ao longo do tempo |
| `expectpp <canal> <ms> <mV>` | falha se a saída real variar mais que isso (pico a pico) no intervalo |
| `echo <texto>` | imprime um título |

A semente do ruído do ADC é fixa (1), para os testes darem sempre o mesmo resultado; outra
semente: `SIM_SEED=2 ./sim ...`.

Um reinício pelo watchdog aparece na saída como `*** reinício por watchdog` e faz o
`expectwdt` falhar.

`tests/dados/eeprom_v7.bin` é uma EEPROM calibrada no formato antigo (versão 7), usada pelo
`10_eeprom.txt` para testar a conversão. Foi gerada com o firmware da versão 7 e
`tests/dados/gera_eeprom_v7.txt`; o firmware atual não consegue refazê-la.

Os parâmetros do modelo (fundo de escala, erros de cada medida, constante de
tempo do filtro) estão no começo de `sim.c`, na tabela `ch[]`.
