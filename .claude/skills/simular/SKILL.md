---
name: simular
description: Simula a fonte PSU — firmware no simavr (testes automáticos), circuito analógico no ngspice/Qucs-S (netlist gerada do Proteus) e conjunto no SimulIDE. Use quando pedirem para simular, testar o firmware, rodar o circuito, varrer parâmetros, regenerar o esquemático do Qucs-S ou conferir ligações.
---

> Skill específica do PSU (comandos, arquivos e números deste projeto). O método geral de simulação
> (Qucs-S, ngspice, simavr, SimulIDE) está na skill de usuário `eletronica` (~/.claude/skills/eletronica).

# Simular a fonte PSU

Três simuladores, cada um para uma coisa. Escolha pelo que precisa ser verificado:

| O quê | Ferramenta | Onde |
|---|---|---|
| Lógica do firmware (menus, malha digital, calibração, EEPROM) | simavr + modelo da placa | `sim/` |
| Circuito analógico (referências, malhas, medidas, ripple, curto) | ngspice (o mesmo motor do Qucs-S) | `sim/spice/` |
| Esquemático editável e simulação com interface | Qucs-S (`PSU.sch` na raiz) | gerado de `sim/spice/PSU.SDF` |
| Firmware + circuito juntos (aproximado) | SimulIDE (`simulide`) | ainda não montado |

Proteus: instalado no Wine do usuário `gabriel`, mas lento demais para uso. Serve só para
exportar a netlist (veja "Atualizar a netlist").

## 1. Firmware (simavr)

```sh
pio run                                   # compila .pio/build/uno/firmware.elf (20 MHz)
cd sim && make test                       # 6 roteiros; o 05 (horas ligado) leva ~5 min
./sim ../.pio/build/uno/firmware.elf tests/01_boot_set.txt   # um roteiro
./sim ../.pio/build/uno/firmware.elf      # interativo: digite os comandos
```

Comandos dos roteiros em `sim/README.md` (`key`, `lcd`, `state`, `load`, `trace`, `expect*`...).
Rode os roteiros em paralelo quando forem vários: `ls tests/*.txt | xargs -P 8 -I{} ./sim ../.pio/build/uno/firmware.elf {}`.
Sempre termine com `make test` inteiro e relate o total de verificações e falhas.

## 2. Analógico (ngspice)

```sh
cd sim/spice
python3 sdf2spice.py PSU.SDF > psu.cir    # circuito (regenerar após mudar o esquemático)
ngspice -b tran_basic.cir                 # PWM 50 %: referência, saídas, AREF, ADC
ngspice -b tran_fix.cir                   # variante com os erros de ligação corrigidos (fix.sed)
python3 sweep.py tran_basic.cir duty_p=0.1,0.5,0.9 -j 8   # varredura em paralelo
```

- O ATmega vira fontes: `duty_p`, `duty_m` (0–1), `fpwm`, `on_level` (`.param`).
- `models.lib`: LM324 (TI), 2N2222/2N2907, BD139/140, TIP142/147, zeners, relé.
- Use sempre `.option rshunt=1e12`: o esquemático tem entradas soltas e sem isso o ponto
  de operação não converge.
- Desempenho: ~23 s por 50 ms simulados (PWM de 4,88 kHz). Não há GPU no ngspice para
  BJT; o solucionador KLU foi 3x mais lento. Para ganhar tempo: rode várias simulações em
  paralelo (`sweep.py`, 1 por núcleo) e simule só o tempo necessário (a malha + assenta
  em ~0,2 s por causa de R27/C5). Não troque o PWM pela média no pino: o Q7 chaveia e o
  resultado fica errado.
- `.meas` dentro de `.control` imprime `nome = valor`; `sweep.py` junta numa tabela.

## 3. Qucs-S

```sh
cd sim/spice
python3 sdf2qucs.py PSU.SDF > ../../PSU.sch
# conferir: exportar a netlist pelo próprio Qucs-S e comparar com a do Proteus
QT_QPA_PLATFORM=offscreen qucs-s -n -i ../../PSU.sch -o /tmp/qucs.cir --ngspice
python3 compare_netlists.py psu.cir /tmp/qucs.cir    # só diferenças de nome são esperadas
# imagem do esquemático
QT_QPA_PLATFORM=offscreen qucs-s -p -i ../../PSU.sch -o /tmp/psu.png --dpi 60
```

- Ligações por rótulo de nó (como os terminals do Proteus); terra pelo símbolo GND.
- Para rodar a simulação do Qucs-S sem interface: troque o bloco `.control` da netlist
  exportada por `tran` + `meas` e rode `ngspice -b` (o `write spice4qucs...` é só para a GUI).
- Abrir na tela do usuário: `sudo -u gabriel env DISPLAY=:0 XAUTHORITY=$(ls /run/user/1001/.mutter-Xwaylandauth.*) qucs-s PSU.sch &`
  (a pasta do projeto é do root; copie o arquivo para um lugar legível por `gabriel` se precisar).

## 4. SimulIDE

Instalado (`simulide`, AUR). Roda o `.hex` real do ATmega com LCD, 74HC595 e teclado;
analógico simplificado. Circuito ainda não montado — combine com o usuário antes.

## Atualizar a netlist (quando o esquemático do Proteus mudar)

No Proteus: Tool → Netlist Compiler → Output **File**, Scope **Whole Design**, formato SDF;
salve como `sim/spice/PSU.SDF` e regenere `psu.cir` e `PSU.sch`. O U1 precisa de
CLKDIV8 = Unprogrammed e CKSEL = 1111 para rodar a 20 MHz.

## Instalação

Pacotes oficiais com `pacman`; AUR com `yay` (nunca AppImage/Snap). `makepkg` não roda como
root: compile como `gabriel` em `/tmp/aur/<pacote>` e instale com `pacman -U`.
