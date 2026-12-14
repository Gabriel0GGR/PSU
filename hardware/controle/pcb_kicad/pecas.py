#!/usr/bin/env python3
"""Lista de peças e ligações da placa de controle/potência.

Fonte das ligações:
  - parte analógica: sim/spice/psu_fix.cir (circuito corrigido e simulado),
    com as mesmas referências (RR34 -> R34, XQ1 -> Q1 ...);
  - parte digital: netlist do Proteus (PSU.SDF) e mapa de pinos de src/config.h;
  - acréscimos da placa (3º TIP por canal, desacoplamentos, conectores, filtro do
    contraste, luz de fundo, ISP), marcados com "placa:" no comentário.

Uso: from pecas import pecas  ->  lista de dicts {ref, fp, valor, pads{pad: rede}, nota}
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
NETLIST = RAIZ / 'sim/spice/psu_fix.cir'

# ---------------------------------------------------------------- nomes de redes
NOMES = {
    '0': 'GND', 'p12v': '+12V', 'm12v': '-12V', 'p50v': '+50V', 'm50v': '-50V', 'vcc': '+5V',
    'n00086': 'VREF', 'n00012': 'COL+', 'n00014': 'COL-', 'n00013': 'SAIDA+', 'n00015': 'SAIDA-',
    'n00112': 'OUT+', 'n00113': 'OUT-', 'n00126': 'DRV+', 'n00115': 'DRV-',
    'c_p': 'ADC_C+', 'c_m': 'ADC_C-', 'v1_p': 'ADC_V1+', 'v1_m': 'ADC_V1-', 'v2_p': 'ADC_V2+',
    'v2_m': 'ADC_V2-', 'pwm_p': 'PWM+', 'pwm_m': 'PWM-', 'pwm_pb': 'PWM+_BUF', 'pwm_mb': 'PWM-_BUF',
    'ctrl_p': 'CTRL+', 'ctrl_m': 'CTRL-', 'on': 'ON', 'rly': 'BOBINA', 'n00041': 'RESET',
}
# nós que no modelo passam por resistores de simulação (ESR) e na placa vão direto
FUNDIR = {'n_c26': 'GND_P', 'n_c27': 'GND_P', 'n_c32': '0'}
SO_SIMULACAO = {'RR52', 'RR53', 'RC26', 'RC27', 'RC32', 'Ravcc', 'Rpwm_p', 'Rpwm_m', 'Ron'}


def rede(n):
    n = FUNDIR.get(n, n)
    return NOMES.get(n, n.upper().replace('N00', 'N').replace('N_', ''))


# ---------------------------------------------------------------- footprints
FP = {
    'R': 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal',
    'RV': 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical',
    'DZV': 'Diode_THT:D_DO-35_SOD27_P2.54mm_Vertical_AnodeUp',
    'R2W': 'Resistor_THT:R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal',
    'R3W': 'Resistor_THT:R_Axial_DIN0617_L17.0mm_D6.0mm_P20.32mm_Horizontal',
    'RTO220': 'Package_TO_SOT_THT:TO-220-2_Vertical',
    'DZ': 'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal',
    'D41': 'Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal',
    'C': 'Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm',
    'CP5': 'Capacitor_THT:CP_Radial_D5.0mm_P2.00mm',
    'CP6': 'Capacitor_THT:CP_Radial_D6.3mm_P2.50mm',
    'CP16': 'Capacitor_THT:CP_Radial_D16.0mm_P7.50mm',
    'TO247': 'Package_TO_SOT_THT:TO-247-3_Vertical',
    'TO126': 'Package_TO_SOT_THT:TO-126-3_Vertical',
    'TO92': 'Package_TO_SOT_THT:TO-92_Inline_Wide',
    'DIP14': 'Package_DIP:DIP-14_W7.62mm_Socket',
    'DIP16': 'Package_DIP:DIP-16_W7.62mm_Socket',
    'DIP28': 'Package_DIP:DIP-28_W7.62mm_Socket',
    'SOT236': 'Package_TO_SOT_SMD:SOT-23-6',
    'RELE': 'Relay_THT:Relay_SPDT_SANYOU_SRD_Series_Form_C',
    'XTAL': 'Crystal:Crystal_HC49-4H_Vertical',
    'BORNE3': 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal',
    'BORNE4': 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal',
    'IDC16': 'Connector_IDC:IDC-Header_2x08_P2.54mm_Vertical',
    'PH8': 'Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical',
    'PH2': 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',
    'ISP': 'Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical',
    'NETTIE': 'NetTie:NetTie-2_SMD_Pad2.0mm',   # cobre na face de cima, sem furo
}
import os
# padrão (PSU_PERNAS=0 desliga): resistores e zeners deitados (as pernas servem de ponte entre as faces; sem vias)
if os.environ.get('PSU_PERNAS', '1') != '0':
    FP['RV'] = FP['R'] = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P%smm_Horizontal' % os.environ.get('PSU_PASSO', '7.62')
    FP['DZV'] = FP['DZ']

# resistores que ficam deitados (precisão 0,1 %: divisores de medida, rede casada e VREF);
# os outros resistores de 1/4 W e os zeners ficam em pé para caber.
PRECISAO = {'R7', 'R8', 'R9', 'R10', 'R15', 'R16', 'R17', 'R18', 'R11', 'R12', 'R13', 'R14',
            'R19', 'R20', 'R21', 'R22', 'R23', 'R24', 'R25', 'R26', 'R34', 'R35', 'R36', 'R37',
            'R38', 'R41', 'R42', 'R43', 'R44', 'R45', 'R75', 'R76'}

LM324_UNID = {'A': (3, 2, 1), 'B': (5, 6, 7), 'C': (10, 9, 8), 'D': (12, 13, 14)}


def _valor_r(v):
    return v.replace('.', ',') if not v[-1].isalpha() else v


def analogico():
    """Peças da netlist simulada, com as mesmas referências."""
    out = {}
    for linha in NETLIST.read_text().splitlines():
        f = linha.split()
        if not f or f[0][0] not in 'RCDQX' or f[0] in SO_SIMULACAO or f[0].startswith(('Rpwm', 'Vtest')):
            continue
        nome = f[0]
        if nome[0] == 'R':                      # RRnn a b valor
            ref, a, b, v = nome[1:], f[1], f[2], f[3]
            fp = FP['R']
            if v in ('0.33',):
                fp = FP['R2W']
            elif v == '0.1':
                fp = FP['R3W']
            elif ref in ('R77', 'R78'):
                fp = FP['RTO220']
            elif ref not in PRECISAO:
                fp = FP['RV']
            out[ref] = dict(ref=ref, fp=fp, valor=v, pads={'1': rede(a), '2': rede(b)})
        elif nome[0] == 'C':
            ref, a, b, v = nome[1:], f[1], f[2], f[3]
            if v in ('680u',):
                fp = FP['CP16']
            elif v == '100u':
                fp = FP['CP6']
            else:
                fp = FP['C']
            out[ref] = dict(ref=ref, fp=fp, valor=v, pads={'1': rede(a), '2': rede(b)})
        elif nome[0] == 'D':                    # DDn anodo catodo modelo
            ref, an, ca, m = nome[1:], f[1], f[2], f[3]
            fp = FP['D41'] if m == 'D1N4007' else FP['DZV']
            v = {'DZ5V1': '1N5231B 5V1', 'DZ12': '1N5242B 12V', 'D1N4007': '1N4007'}[m]
            out[ref] = dict(ref=ref, fp=fp, valor=v, pads={'1': rede(ca), '2': rede(an)})
        elif nome[0] == 'Q':                    # QQn c b e modelo (BD139/140, 2N2222/2907)
            ref, c, b, e, m = nome[1:], f[1], f[2], f[3], f[4]
            if m in ('QBD139', 'QBD140'):       # TO-126: 1 E, 2 C, 3 B
                pads = {'1': rede(e), '2': rede(c), '3': rede(b)}
                fp, v = FP['TO126'], m[1:]
            else:                               # PN2222A / PN2907A, TO-92: 1 E, 2 B, 3 C
                pads = {'1': rede(e), '2': rede(b), '3': rede(c)}
                fp, v = FP['TO92'], {'Q2N2222': 'PN2222A', 'Q2N2907': 'PN2907A'}[m]
            out[ref] = dict(ref=ref, fp=fp, valor=v, pads=pads)
        elif nome[0] == 'X':
            m = f[-1]
            if m in ('TIP142', 'TIP147'):       # c b e -> TO-247: 1 B, 2 C, 3 E
                ref = nome[1:]
                out[ref] = dict(ref=ref, fp=FP['TO247'], valor=m,
                                pads={'1': rede(f[2]), '2': rede(f[1]), '3': rede(f[3])})
            elif m == 'LM324':                  # XU2A in+ in- v+ v- out
                ref, unid = nome[1:-1], nome[-1]
                p = out.setdefault(ref, dict(ref=ref, fp=FP['DIP14'], valor='LM324',
                                             pads={'4': '+12V', '11': '-12V'}))
                ip, im, o = LM324_UNID[unid]
                p['pads'].update({str(ip): rede(f[1]), str(im): rede(f[2]), str(o): rede(f[5])})
            elif m == 'TL431':                  # XU7 k a ref -> TO-92 TL431ALP: 1 REF, 2 A, 3 K
                ref = nome[1:]
                out[ref] = dict(ref=ref, fp=FP['TO92'], valor='TL431A',
                                pads={'1': rede(f[3]), '2': rede(f[2]), '3': rede(f[1])})
            elif m == 'BUF125':                 # XU8A a y vcc -> 74LVC2G34 (1A=1,GND=2,2A=3,2Y=4,VCC=5,1Y=6)
                ref, unid = nome[1:-1], nome[-1]
                p = out.setdefault(ref, dict(ref=ref, fp=FP['SOT236'], valor='74LVC2G34',
                                             pads={'2': 'GND', '5': rede(f[3])}))
                a, y = ('1', '6') if unid == 'A' else ('3', '4')
                p['pads'].update({a: rede(f[1]), y: rede(f[2])})
            elif m == 'RELAY12V':               # XRL c1 c2 com nc no -> SRD: 1 COM, 2/5 bobina, 3 NO, 4 NC
                ref = nome[1:]
                com, nc, no = rede(f[3]), rede(f[4]), rede(f[5])
                if nc == 'GND':
                    nc = 'GND_P'                # placa: descarga da saída vai pelo terra de potência
                out[ref] = dict(ref=ref, fp=FP['RELE'], valor='SRD-12VDC-SL-C',
                                pads={'1': com, '2': rede(f[1]), '5': rede(f[2]), '3': no, '4': nc})
    return out


def acrescimos():
    """Peças que não estão na simulação: digital, conectores e o 3º TIP de cada canal."""
    p = []

    def add(ref, fp, valor, pads, nota=''):
        if fp == 'R' and ref not in PRECISAO:
            fp = 'RV'
        p.append(dict(ref=ref, fp=FP[fp], valor=valor, pads={str(k): v for k, v in pads.items()}, nota=nota))

    # 3º TIP por canal (placa: 3 por canal, decidido em 2026-12-12)
    add('Q16', 'TO247', 'TIP147', {1: 'B16', 2: 'COL+', 3: 'E16'}, 'placa: 3º TIP147')
    add('R88', 'R', '22k', {1: 'DRV+', 2: 'B16'}, 'placa: base do Q16')
    add('R89', 'R2W', '0.33', {1: '+50V', 2: 'E16'}, 'placa: emissor do Q16')
    add('Q17', 'TO247', 'TIP142', {1: 'B17', 2: 'COL-', 3: 'E17'}, 'placa: 3º TIP142')
    add('R90', 'R', '22k', {1: 'DRV-', 2: 'B17'}, 'placa: base do Q17')
    add('R91', 'R2W', '0.33', {1: '-50V', 2: 'E17'}, 'placa: emissor do Q17')

    # ATmega328P (DIP-28) — pinos de src/config.h
    u1 = {1: 'RESET', 2: 'K0', 3: 'K1', 4: 'K2', 5: 'K3', 6: 'SR_CLK', 7: '+5V', 8: 'GND',
          9: 'XTAL1', 10: 'XTAL2', 11: 'LCD_RS', 12: 'LCD_RW', 13: 'LCD_E', 14: 'ON',
          15: 'PWM+', 16: 'PWM-', 17: 'CONTRASTE', 18: 'SR_LATCH', 19: 'SR_DS', 20: 'AVCC',
          21: 'VREF', 22: 'GND', 23: 'ADC_C+', 24: 'ADC_C-', 25: 'ADC_V1+', 26: 'ADC_V1-',
          27: 'ADC_V2+', 28: 'ADC_V2-'}
    add('U1', 'DIP28', 'ATmega328P-PU', u1)
    add('X1', 'XTAL', '20MHz', {1: 'XTAL1', 2: 'XTAL2'})
    add('C1', 'C', '22p', {1: 'XTAL2', 2: 'GND'})
    add('C2', 'C', '22p', {1: 'XTAL1', 2: 'GND'})
    add('C34', 'C', '100n', {1: '+5V', 2: 'GND'}, 'placa: desacoplamento VCC do U1')
    add('R92', 'R', '10', {1: '+5V', 2: 'AVCC'}, 'placa: filtro do AVCC')
    add('C35', 'C', '100n', {1: 'AVCC', 2: 'GND'}, 'placa: filtro do AVCC')
    # 74HC595 (DIP-16): Q0..Q3 linhas do teclado, Q4..Q7 LCD D4..D7
    add('U3', 'DIP16', '74HC595', {15: 'KB_L0', 1: 'KB_L1', 2: 'KB_L2', 3: 'KB_L3',
                                   4: 'LCD_D4', 5: 'LCD_D5', 6: 'LCD_D6', 7: 'LCD_D7',
                                   8: 'GND', 10: '+5V', 11: 'SR_CLK', 12: 'SR_LATCH',
                                   13: 'GND', 14: 'SR_DS', 16: '+5V'})
    add('C36', 'C', '100n', {1: '+5V', 2: 'GND'}, 'placa: desacoplamento do U3')
    # desacoplamento dos LM324 e capacitores de entrada das alimentações
    add('C37', 'C', '100n', {1: '+12V', 2: 'GND'}, 'placa: U2 +12 V')
    add('C38', 'C', '100n', {1: 'GND', 2: '-12V'}, 'placa: U2 -12 V')
    add('C39', 'C', '100n', {1: '+12V', 2: 'GND'}, 'placa: U4 +12 V')
    add('C40', 'C', '100n', {1: 'GND', 2: '-12V'}, 'placa: U4 -12 V')
    add('C41', 'CP5', '10u 25V', {1: '+12V', 2: 'GND'}, 'placa: entrada +12 V')
    add('C42', 'CP5', '10u 25V', {1: 'GND', 2: '-12V'}, 'placa: entrada -12 V')
    add('C43', 'CP5', '10u 16V', {1: '+5V', 2: 'GND'}, 'placa: entrada +5 V')
    # LCD: contraste por PWM (PB3) com filtro RC, luz de fundo com resistor
    add('R93', 'R', '4.7k', {1: 'CONTRASTE', 2: 'LCD_VO'}, 'placa: filtro do contraste')
    add('C44', 'CP5', '10u 16V', {1: 'LCD_VO', 2: 'GND'}, 'placa: filtro do contraste')
    add('R94', 'R', '47', {1: '+5V', 2: 'LCD_A'}, 'placa: luz de fundo do LCD')

    # conectores
    add('J1', 'BORNE3', 'Potência (placa de saída)', {1: '+50V', 2: 'GND_P', 3: '-50V'})
    add('J2', 'BORNE4', 'Auxiliar (placa de saída)', {1: '+12V', 2: 'GND', 3: '-12V', 4: '+5V'})
    add('J3', 'BORNE3', 'Saídas (painel)', {1: 'OUT+', 2: 'GND_P', 3: 'OUT-'})
    lcd = {1: 'GND', 2: '+5V', 3: 'LCD_VO', 4: 'LCD_RS', 5: 'LCD_RW', 6: 'LCD_E',
           7: 'GND', 8: 'GND', 9: 'GND', 10: 'GND', 11: 'LCD_D4', 12: 'LCD_D5',
           13: 'LCD_D6', 14: 'LCD_D7', 15: 'LCD_A', 16: 'GND'}
    add('J4', 'IDC16', 'LCD 16x2 (cabo flat)', lcd, 'pino n = pino n do LCD')
    add('J5', 'PH8', 'Teclado 4x4', {1: 'KB_L0', 2: 'KB_L1', 3: 'KB_L2', 4: 'KB_L3',
                                     5: 'K0', 6: 'K1', 7: 'K2', 8: 'K3'})
    add('J6', 'ISP', 'ISP', {1: 'SR_LATCH', 2: '+5V', 3: 'SR_DS', 4: 'CONTRASTE', 5: 'RESET', 6: 'GND'},
        'AVR ISP 6 pinos: 1 MISO(PB4) 3 SCK(PB5) 4 MOSI(PB3)')
    add('J7', 'PH2', 'Ventoinha 12 V', {1: '+12V', 2: 'GND_P'})
    # terra de sinal e terra de potência se unem num ponto só, junto do borne das saídas
    add('NT1', 'NETTIE', 'GND-GND_P', {1: 'GND', 2: 'GND_P'}, 'placa: ponto único de terra')
    add('NT2', 'NETTIE', 'Kelvin COL+', {1: 'COL+_S', 2: 'COL+'}, 'placa: Kelvin no R5')
    add('NT3', 'NETTIE', 'Kelvin SAIDA+', {1: 'SAIDA+', 2: 'SAIDA+_S'}, 'placa: Kelvin no R5')
    add('NT4', 'NETTIE', 'Kelvin COL-', {1: 'COL-_S', 2: 'COL-'}, 'placa: Kelvin no R6')
    add('NT5', 'NETTIE', 'Kelvin SAIDA-', {1: 'SAIDA-', 2: 'SAIDA-_S'}, 'placa: Kelvin no R6')
    return p


KELVIN = {'R7': ('COL+', 'COL+_S'), 'R15': ('COL-', 'COL-_S'),
          'R8': ('SAIDA+', 'SAIDA+_S'), 'R23': ('SAIDA+', 'SAIDA+_S'), 'R34': ('SAIDA+', 'SAIDA+_S'),
          'R41': ('SAIDA+', 'SAIDA+_S'), 'R16': ('SAIDA-', 'SAIDA-_S'), 'R25': ('SAIDA-', 'SAIDA-_S'),
          'R36': ('SAIDA-', 'SAIDA-_S'), 'R43': ('SAIDA-', 'SAIDA-_S')}


def pecas():
    a = analogico()
    # placa: os resistores de medida ligam nas redes "_S", unidas às de potência por net ties
    # colados nos terminais dos shunts (ligação Kelvin: a corrente de 3 A não passa por essas trilhas)
    for ref, (de, para) in KELVIN.items():
        a[ref]['pads'] = {k: (para if v == de else v) for k, v in a[ref]['pads'].items()}
    lista = list(a.values()) + acrescimos()
    refs = [p['ref'] for p in lista]
    dup = {r for r in refs if refs.count(r) > 1}
    if dup:
        raise SystemExit(f'referências repetidas: {sorted(dup)}')
    for p in lista:
        p.setdefault('nota', '')
    return sorted(lista, key=lambda p: (re.sub(r'\d', '', p['ref']), int(re.sub(r'\D', '', p['ref']) or 0)))


if __name__ == '__main__':
    ps = pecas()
    from collections import Counter, defaultdict
    print(len(ps), 'peças;', Counter(p['fp'].split(':')[1] for p in ps).most_common())
    nets = defaultdict(list)
    for p in ps:
        for pad, n in p['pads'].items():
            nets[n].append(f"{p['ref']}.{pad}")
    soltas = {n: v for n, v in nets.items() if len(v) == 1}
    print(len(nets), 'redes; com um pino só:', soltas)
