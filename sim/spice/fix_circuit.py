#!/usr/bin/env python3
"""Aplica as correções propostas ao circuito convertido do Proteus.

Uso: python3 fix_circuit.py psu.cir > psu_fix.cir

Cada correção é uma função pequena com o motivo ao lado. Os valores foram
escolhidos por simulação (veja tran_fix.cir / sweep.py).
"""
import re
import sys

FIXES = []


def fix(desc):
    def deco(fn):
        FIXES.append((desc, fn))
        return fn
    return deco


def sub_line(lines, prefix, old, new):
    for i, l in enumerate(lines):
        if l.split()[:1] == [prefix]:
            lines[i] = re.sub(old, new, l)
            return
    raise SystemExit(f'linha {prefix} não encontrada')


def set_value(lines, prefix, value):
    for i, l in enumerate(lines):
        f = l.split()
        if f[:1] == [prefix]:
            f[3] = value
            lines[i] = ' '.join(f)
            return
    raise SystemExit(f'linha {prefix} não encontrada')


@fix('Sem inversor Q7/Q10 e sem push-pull Q5/Q6 e Q8/Q9: PWM+ (PB1) e PWM- (PB2) direto no filtro R1/R2. '
     'O push-pull não descia a referência abaixo de ~0,8 V (saída mínima ~7,5 V); o pino vai de 0 a 5 V. '
     'De quebra corrige o PWM- que não estava ligado (R59/C9 iam ao PWM+)')
def direct_pwm(lines):
    gone = {'QQ5', 'QQ6', 'QQ7', 'QQ8', 'QQ9', 'QQ10', 'RR32', 'RR33', 'RR50', 'RR51',
            'RR55', 'RR56', 'RR58', 'RR59', 'CC6', 'CC9'}
    lines[:] = [l for l in lines if l.split()[:1] and l.split()[0] not in gone or not l.split()]
    sub_line(lines, 'RR1', r'\bn00140\b', 'pwm_p')
    sub_line(lines, 'RR2', r'\bn00150\b', 'pwm_m')


@fix('Filtro do canal negativo sai em CTRL- (estava em curto com CTRL+)')
def ctrl_minus(lines):
    sub_line(lines, 'RR60', r'\bctrl_p\b', 'ctrl_m')
    sub_line(lines, 'CC10', r'\bctrl_p\b', 'ctrl_m')


@fix('CTRL+ ligado na entrada + do amp. de erro +; U6 (ideal no Proteus) vira a unidade livre U2:C do LM324')
def u6_input(lines):
    for i, l in enumerate(lines):
        f = l.split()
        if f[:1] == ['XU6']:
            lines[i] = f'XU2C ctrl_p {f[2]} p12v m12v {f[3]} LM324'
            return
    raise SystemExit('XU6 não encontrado')


@fix('Malha negativa: referência somada na entrada - do U2:D por R67 3,0k (com os 2k do filtro, ganho 9,4 '
     'igual ao do lado +); entrada + no GND')
def neg_loop(lines):
    sub_line(lines, 'XU2D', r'\bctrl_mt\b', '0')
    lines.append('RR67 ctrl_m n00029 3.0k')


@fix('Compensação tipo II das duas malhas (rejeição do ripple de 120 Hz do trilho): '
     'capacitor de saída de 680uF (C26/C27, eletrolítico), C5/C11 100pF (R27/R29 47k), '
     'realimentação dos amp. de erro R72/R73 150k em série com C28/C29 1nF (U2:C, U2:D). '
     'Margem de fase >= 66 graus, cruzamento ~5 kHz, ripple de 120 Hz 0,24-0,58 mV com 2,5 A (malha.py, psrr.py)')
def compensation(lines):
    set_value(lines, 'RR29', '47k')
    set_value(lines, 'CC5', '100p')
    lines += ['CC11 n00034 0 100p',
              'RR72 n00031 nz72 150k', 'CC28 nz72 n00026 1n',
              'RR73 n00033 nz73 150k', 'CC29 nz73 n00029 1n',
              'CC26 n00013 n_c26 680u', 'RC26 n_c26 0 0.05',
              'CC27 n_c27 n00015 680u', 'RC27 n_c27 0 0.05']


@fix('Q4 com resistor de emissor de 1k (R71), como o R54 do Q3: sem ele a malha negativa oscila')
def q4_degeneration(lines):
    sub_line(lines, 'QQ4', r'^(QQ4 \S+ \S+) 0 ', r'\1 n_q4e ')
    lines.append('RR71 n_q4e 0 1k')


@fix('R19 (1M da entrada + do U2:B) vai ao GND, não ao -12V: a medida de corrente negativa saía negativa')
def r19_gnd(lines):
    sub_line(lines, 'RR19', r'\bm12v\b', '0')


@fix('D13/D15 (12 V) invertidos: anodo no nó, catodo no GND (no nó negativo eles conduziam e prendiam a medida de corrente -)')
def d13_d15(lines):
    for ref in ('DD13', 'DD15'):
        for i, l in enumerate(lines):
            f = l.split()
            if f[:1] == [ref]:
                f[1], f[2] = f[2], f[1]
                lines[i] = ' '.join(f)


@fix('Filtro do PWM: capacitores de 4,7uF (dois polos em ~34 Hz) para tirar o ripple de 4,88 kHz: '
     'com 1uF a saída tinha até 4,5 mVpp em 50 % de duty; com 4,7uF fica < 0,3 mV (varredura ripple.py)')
def pwm_filter(lines):
    for c in ('CC3', 'CC8', 'CC4', 'CC10'):
        set_value(lines, c, '4.7u')


@fix('AREF: TL431 alimentado pelos 5 V (R74 470 ohm), ajustado para 4,11 V (R75 6,49k / R76 10k, 1 %); '
     'saem R48, R49 e D11 (zener pelo +50 V: ±5 %, ripple e queda do trilho). AVCC fica separado (VCC com filtro); '
     'a carga no AREF passa a ser só a entrada de referência do ADC (~32k)')
def aref(lines):
    lines[:] = [l for l in lines if l.split()[:1] not in (['RR48'], ['RR49'], ['DD11'])]
    for i, l in enumerate(lines):
        if l.split()[:1] == ['Ravcc']:
            lines[i] = 'Ravcc n00086 0 32k'
    lines += ['RR74 vcc n00086 470', 'XU7 n00086 0 n_tlref TL431',
              'RR75 n00086 n_tlref 6.49k', 'RR76 n_tlref 0 10k']


@fix('Fundos de escala para AREF de 4,11 V: R34/R36 47k -> 56k (escala alta ~45 V), '
     'R41/R43 12k -> 15k (escala baixa ~15,4 V), R11/R12/R19/R20 1M -> 750k (corrente ~3,1 A)')
def escalas(lines):
    for r, v in (('RR34', '56k'), ('RR36', '56k'), ('RR41', '15k'), ('RR43', '15k'),
                 ('RR11', '750k'), ('RR12', '750k'), ('RR19', '750k'), ('RR20', '750k')):
        set_value(lines, r, v)


@fix('Pré-carga fixa de 1k (10 W) em cada saída, ligada ao trilho oposto e antes do shunt (R77: coletores '
     'dos TIP147 -> -50 V; R78: +50 V -> coletores dos TIP142): sem carga os TIP quase desligam e a margem '
     'de fase caía a ~10 graus; com 42-80 mA de pré-carga fica em 60-74 graus. Não entra na medida de corrente')
def precarga(lines):
    lines += ['RR77 n00012 m50v 1k', 'RR78 p50v n00014 1k']


@fix('Terceiro polo na referência dos dois lados (resíduo do PWM de 4,88 kHz): R67 3,0k vira R79 1,5k + '
     'C30 4,7uF ao GND + R67 1,5k (mesmo ganho DC 9,4); no lado + R80 1,5k + C31 470nF antes da entrada + '
     'do U2:C. Sem isso o lado - tinha ganho 47k/3k = 15,7 para o resíduo (o filtro é fonte de ~7 ohm em '
     '4,88 kHz) contra 9,4 do lado +. C31 é menor que C30 porque no lado - o capacitor descarrega também por R67 '
     '(constante ~5 ms contra ~16 ms): com 470nF os dois lados atrasam igual (~16 ms) numa rampa')
def terceiro_polo(lines):
    for i, l in enumerate(lines):
        f = l.split()
        if f[:1] == ['RR67']:
            lines[i] = 'RR67 n_r67 n00029 1.5k'
        elif f[:1] == ['XU2C']:
            lines[i] = l.replace('XU2C ctrl_p ', 'XU2C n_r80 ', 1)
    lines += ['RR79 ctrl_m n_r67 1.5k', 'CC30 n_r67 0 4.7u', 'RR80 ctrl_p n_r80 1.5k', 'CC31 n_r80 0 470n']


@fix('Relés: driver de 12 V (Q13 NPN + Q14 PNP) acionado por ON (PB0)')
def relay_driver(lines):
    for ref in ('XRL1', 'XRL2'):
        sub_line(lines, ref, r'^(\S+ \S+) on ', r'\1 rly ')
    for ref in ('DD18', 'DD19'):
        sub_line(lines, ref, r' on ', ' rly ')
    lines += ['RR68 on n_rb 4.7k',
              'QQ13 n_rd n_rb 0 Q2N2222',
              'RR69 n_rd n_pb 4.7k',
              'RR70 p12v n_pb 10k',
              'QQ14 rly n_pb p12v Q2N2907']


@fix('(simulação) amperímetros de 0 V em série com as cargas R52/R53')
def ammeters(lines):
    # troca o terminal ligado ao GND (0) pelo amperímetro
    sub_line(lines, 'RR52', r'^(RR52(?: \S+)?) 0\b', r'\1 load_p_i')
    sub_line(lines, 'RR53', r'^(RR53(?: \S+)?) 0\b', r'\1 load_m_i')
    lines += ['Vtest_p load_p_i 0 0', 'Vtest_m load_m_i 0 0']


@fix('Referência única de 4,11 V (VREF = AREF) com TL431 + NPN: Q15 2N2222 (coletor no +12 V) seguidor de '
     'emissor dentro da malha do TL431 (R75/R76 medem o emissor), base por R74 3,3k do +12 V, R82 1k de '
     'polarização no emissor, compensação C33 100nF + R83 10k do catodo ao REF, C32 100uF + C7 100nF. Sem o '
     'NPN o TL431 (R74 470 ohm do 5 V) não aguenta a carga dos buffers (caía 0,3 V); sem a compensação a malha '
     'oscila (margem ~3 graus); com ela, margem de ~100 graus (referencia/ensaio.py). A média da VREF muda < 1 uV '
     'quando o duty de um canal vai de 10 a 90 % (referencia/ensaio_pwm.py)')
def referencia_unica(lines):
    lines[:] = [l for l in lines if l.split()[:1] != ['RR74'] and l.split()[:1] != ['XU7']]
    lines += ['RR74 p12v n_tlk 3.3k', 'XU7 n_tlk 0 n_tlref TL431',
              'QQ15 p12v n_tlk n00086 Q2N2222', 'RR82 n00086 0 1k',
              'CC33 n_tlk n_rc 100n', 'RR83 n_rc n_tlref 10k',
              'CC32 n00086 n_c32 100u', 'RC32 n_c32 0 5m']


@fix('Buffers do PWM: 74LVC2G34 (U8, buffer duplo, um por canal; ou dois 74LVC1G34/1G17) alimentado pela VREF: o filtro passa a receber '
     '0 a 4,11 V exatos, sem depender do 5 V do 7805 (deriva ~100 ppm/C, ruído e carga do LCD). A entrada '
     'aceita os 5 V do pino com qualquer alimentação. R86/R87 100k do pino ao GND: no reset o pino '
     'do ATmega fica solto e a referência tem de ficar em 0 V. Ganho das malhas sobe para manter ~47 V com duty de 100 %: '
     'R24 5,6k -> 4,53k (lado +, ganho 11,4), R25 47k -> 57,6k (lado -, 57,6k / 5k = 11,5)')
def buffers_pwm(lines):
    sub_line(lines, 'RR1', r'\bpwm_p\b', 'pwm_pb')
    sub_line(lines, 'RR2', r'\bpwm_m\b', 'pwm_mb')
    lines += ['XU8A pwm_p pwm_pb n00086 BUF125', 'XU8B pwm_m pwm_mb n00086 BUF125',
              'RR86 pwm_p 0 100k', 'RR87 pwm_m 0 100k']
    set_value(lines, 'RR24', '4.53k')
    set_value(lines, 'RR25', '57.6k')


@fix('Sem trimpots (calibração toda digital). Escalas de tensão com resistores fixos de 0,1 % e ~4 % de folga '
     'no fundo de escala (a tolerância do AREF não pode deixar o ADC saturar antes de 45 V): R35/R42 5,36k ao GND '
     '(lado +), R38/R45 5,36k na realimentação dos inversores (lado -): escala alta ~47,1 V, baixa ~15,6 V. '
     'Corrente: sem RV1/RV2, divisores do shunt (R7/R9, R8/R10, R15/R17, R16/R18) numa rede casada (razão '
     '<= 0,05 %); o resto do descasamento vira a corrente fantasma que a calibração de modo comum tira. '
     'Offset positivo R84/R85 12k da VREF em C+/C- (~0,32 V, com R3/R4 1k): o zero nunca fica abaixo de 0 V '
     'no ADC. R11/R12/R19/R20 750k -> 680k: fundo de escala ~3,4 A, sobra para o offset e o modo comum')
def sem_trimpots(lines):
    tirar = {'RRV1a', 'RRV1b', 'RRV2a', 'RRV2b', 'RRV5a', 'RRV5b', 'RRV6a', 'RRV6b',
             'RRV7a', 'RRV7b', 'RRV8a', 'RRV8b'}
    lines[:] = [l for l in lines if not (l.split() and l.split()[0] in tirar)]
    novo = {
        'RR34': 'RR34 n00013 n00083 56k',
        'RR36': 'RR36 n00015 n00084 56k',
        'RR41': 'RR41 n00013 n00100 15k',
        'RR43': 'RR43 n00102 n00015 15k',
        'RR35': 'RR35 n00083 0 5.36k',
        'RR42': 'RR42 n00100 0 5.36k',
        'RR38': 'RR38 n00096 n00097 5.36k',
        'RR45': 'RR45 n00101 n00104 5.36k',
        'RR8': 'RR8 n00013 n00017 47k',
        'RR16': 'RR16 n00020 n00015 47k',
    }
    feitos = set()
    for i, l in enumerate(lines):
        f = l.split()
        if f and f[0] in novo:
            lines[i] = novo[f[0]]
            feitos.add(f[0])
    falta = set(novo) - feitos
    if falta:
        raise SystemExit(f'não achei {sorted(falta)}')
    for r in ('RR11', 'RR12', 'RR19', 'RR20'):
        set_value(lines, r, '680k')
    lines += ['RR84 n00086 c_p 12k', 'RR85 n00086 c_m 12k']


def main():
    lines = open(sys.argv[1]).read().rstrip('\n').split('\n')
    for desc, fn in FIXES:
        fn(lines)
    out = ['* ' + '=' * 70, '* Correções aplicadas (fix_circuit.py):']
    out += ['*  - ' + d for d, _ in FIXES]
    out += ['* ' + '=' * 70]
    print('\n'.join(out + lines))


if __name__ == '__main__':
    main()
