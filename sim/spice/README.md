# Simulação analógica (ngspice)

O circuito vem da netlist exportada pelo Proteus (`PSU.SDF`, Tool → Netlist
Compiler → File, Whole Design). O conversor troca as partes digitais por fontes:

- ATmega328P → `PWM+`/`PWM-` (pulsos de 5 V, `duty_p`/`duty_m`, 4,88 kHz),
  `ON` (`on_level`) e uma carga de 15 kΩ em AVCC/AREF (consumo do ADC);
- 74HC595, LCD, cristal → omitidos.

```sh
python3 sdf2spice.py PSU.SDF > psu.cir   # regenerar depois de mudar o esquemático
ngspice -b tran_basic.cir                # PWM 50 %, mede referência, saídas, AREF
ngspice -b tran_fix.cir                  # mesma análise com os erros de ligação corrigidos
python3 sweep.py tran_basic.cir duty_p=0.1,0.5,0.9   # varredura, uma simulação por núcleo
python3 sdf2qucs.py PSU.SDF > ../../PSU.sch          # esquemático do Qucs-S
```

`fix.sed` descreve as correções hipotéticas usadas em `psu_fix.cir`
(`sed -f fix.sed psu.cir > psu_fix.cir`).

`models.lib` tem os modelos (LM324 da TI, 2N2222/2N2907, BD139/140, TIP142/147
como Darlington com os resistores internos, zeners, 1N4007, relé de 12 V e o
amp-op ideal U6 do Proteus).

No `psu.cir` (netlist do Proteus) os trimpots RV1..RV8 estão no meio do curso; o `psu_fix.cir`
não tem trimpots (calibração toda digital). As fontes de ±12 V e ±50 V são
ideais; os `.sch` de fonte na raiz do projeto modelam o transformador e a ponte.

## Correções propostas (`fix_circuit.py` → `psu_fix.cir`)

As principais: PWM direto do pino ao filtro (sem Q5..Q10, saída mínima ~0,45 V com 1 % de
duty), U6 trocado pela unidade U2:C, malha negativa somadora com compensação, filtros de
1 µF, driver de relé, referência única VREF = AREF (TL431 + NPN) alimentando os buffers U8 do PWM,
sem trimpots. A lista completa sai no cabeçalho de `psu_fix.cir`.

- `referencia/ensaio.py` — a referência isolada (TL431D, modelo com o polo interno do TL431):
  regulação de carga e de linha, margem de fase e degrau de carga para várias compensações.
- `referencia/ensaio_pwm.py` — a referência com os dois buffers chaveando nos filtros do PWM:
  ripple, média e quanto o duty de um canal mexe no outro.
- `corrente_pior_caso.py` — medida de corrente sem trimpot com a rede do shunt descasada.
