#!/usr/bin/env python3
"""Gera "PSU - digital.sim1" para o SimulIDE: parte digital completa da fonte com o firmware real.

  python3 gera_simulide.py        (antes: pio run na raiz; depois abra o .sim1 no SimulIDE)

Ligações iguais às da netlist do Proteus (sim/spice/PSU.SDF):
  ATmega328 (20 MHz, .pio/build/uno/firmware.hex, EEPROM guardada no arquivo)
  74HC595: DS=PB5, SH_CP=PD4, ST_CP=PB4, !MR=5 V, !OE=GND; Q0..Q3 -> linhas do teclado, Q4..Q7 -> LCD D4..D7
  LCD HD44780 16x2: RS=PD5, RW=PD6, E=PD7
  Teclado 4x4 (123A / 456B / 789C / *0#D): colunas em PD0..PD3 (pull-up interno)
  ON (PB0) -> 1k -> LED "RELÉS"
  PWM+ (PB1) / PWM- (PB2) -> filtro RC duplo (1k + 4,7 uF, como no circuito corrigido) -> CV+ / CV-
      -> divisor 15k/82k -> ADC2 / ADC3 (escala alta): faz o papel do amplificador de potência
      (saída = CV × 9,4) seguido do divisor de medição (ADC = saída × 0,0901).
  AREF (pino "Ar", id PORTV1) = 4,10 V, como o TL431 do circuito.
  Escala baixa (ADC4/ADC5) em 5 V: saturada, o firmware usa a escala alta.
  Corrente: potenciômetros (0 a 5 V) em ADC0 / ADC1 -> gire para simular carga (CC).

Cada pino do SimulIDE aceita uma ligação só: derivações usam nós ("Node"). Ligações precisam de
pontos de traçado (pointList vazio derruba o SimulIDE ao abrir).
"""
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
HEX = os.path.normpath(os.path.join(AQUI, '..', '.pio', 'build', 'uno', 'firmware.hex'))

items, conns, pos, nets = [], [], {}, {}
KP_ID = 'KeyPad-4'
BAIXO = 420
seq = {'c': 0, 'n': 0}


def item(kind, cid, x, y, props='', rot=0, label=None):
    pos[cid] = (x, y)
    items.append(f'<item itemtype="{kind}" CircId="{cid}" mainComp="false" Show_id="true" Show_Val="true" '
                 f'Pos="{x},{y}" rotation="{rot}" hflip="1" vflip="1" label="{label or cid}" '
                 f'idLabPos="-16,-24" labelrot="0" valLabPos="-16,20" valLabRot="0" {props} />')


def ligar(rede, *pinos):
    nets.setdefault(rede, []).extend(pinos)


def xy(pino):
    for cid in sorted(pos, key=len, reverse=True):
        if pino.startswith(cid + '-'):
            return pos[cid]
    return (0, 0)


def conector(a, b):
    seq['c'] += 1
    (x1, y1), (x2, y2) = xy(a), xy(b)
    if KP_ID in (a + b):
        # fios do teclado chegam por fora (linhas pela direita, colunas por baixo): um fio por
        # cima das teclas faz o clique cair no fio, o que edita o circuito e para a simulação
        if a.startswith(KP_ID):
            (x1, y1), (x2, y2) = (x2, y2), (x1, y1)
        kp = a if a.startswith(KP_ID) else b
        k = int(kp.rsplit('Pin', 1)[1])
        kx, ky = pos[KP_ID]
        if k < 4:                                   # linha: entra pela direita
            xv = kx + 130 - 12 * k
            pts = (f'{x1},{y1},{x1},{BAIXO + 40 + 8 * k},{xv},{BAIXO + 40 + 8 * k},'
                   f'{xv},{ky + 8 + 16 * k},{kx + 90},{ky + 8 + 16 * k}')
        else:                                       # coluna: entra por baixo
            j = k - 4
            pts = f'{x1},{y1},{x1},{BAIXO + 8 * j},{kx + 16 * j},{BAIXO + 8 * j},{kx + 16 * j},{ky + 95}'
        if a.startswith(KP_ID):                     # pointList vai do pino inicial ao final
            v = pts.split(',')
            pts = ','.join(c for i in range(len(v) - 2, -1, -2) for c in v[i:i + 2])
    else:
        pts = f'{x1},{y1},{x2},{y1},{x2},{y2}'
    conns.append(f'<item itemtype="Connector" uid="Connector-{seq["c"]}" startpinid="{a}" endpinid="{b}" '
                 f'pointList="{pts}" />')


def montar_redes():
    for rede, pinos in nets.items():
        if len(pinos) == 2:
            conector(*pinos)
            continue
        # cadeia de nós: cada nó liga um pino (1) e o próximo nó (2)
        anterior = pinos[0]
        for p in pinos[1:-1]:
            seq['n'] += 1
            nid = f'Node-{seq["n"]}'
            x, y = xy(p)
            pos[nid] = (x - 8, y - 8)
            items.append(f'<item itemtype="Node" CircId="{nid}" mainComp="false" Pos="{x - 8},{y - 8}" />')
            conector(anterior, f'{nid}-0')
            conector(f'{nid}-1', p)
            anterior = f'{nid}-2'
        conector(anterior, pinos[-1])


MCU = 'mega328-1'
pos[MCU] = (-200, -120)
items.append(f'<item itemtype="MCU" CircId="{MCU}" mainComp="false" Show_id="true" Show_Val="false" '
             f'Pos="-200,-120" rotation="0" hflip="1" vflip="1" label="ATmega328P" idLabPos="-8,-14" '
             f'labelrot="0" valLabPos="0,0" valLabRot="0" Frequency="20 MHz" Program="{HEX}" '
             f'Auto_Load="true" saveEepr="true" Logic_Symbol="false" Rst_enabled="false" Ext_Osc="false" '
             f'Wdt_enabled="false" Clk_Out="false" SerialMon="-1" />')
P = lambda port: f'{MCU}-PORT{port}'

item('Rail', 'Rail-5V', -360, -260, 'ShowProp="Voltage" Voltage="5 V"', label='5 V')
item('Ground', 'GND', -360, 260)

# 74HC595
SR = '74HC595-2'
pos[SR] = (40, -200)
items.append(f'<item itemtype="Subcircuit" CircId="{SR}" mainComp="false" Show_id="true" Show_Val="false" '
             f'Pos="40,-200" rotation="0" hflip="1" vflip="1" label="74HC595" idLabPos="-1,-15" labelrot="0" '
             f'valLabPos="0,0" valLabRot="0" Logic_Symbol="false" />')
ligar('DS', P('B5'), f'{SR}-DS')
ligar('SHC', P('D4'), f'{SR}-SHC')
ligar('STC', P('B4'), f'{SR}-STC')
ligar('5V', 'Rail-5V-outnod', f'{SR}-!MR')
ligar('GND', 'GND-Gnd', f'{SR}-!OE')

# LCD
LCD = 'Hd44780-3'
item('Hd44780', LCD, 260, -320, 'Rows="2" Cols="16"', label='LCD 16x2')
for i in range(4):
    ligar(f'D{4 + i}', f'{SR}-Q{4 + i}', f'{LCD}-dataPin{4 + i}')
ligar('RS', P('D5'), f'{LCD}-PinRS')
ligar('RW', P('D6'), f'{LCD}-PinRW')
ligar('E', P('D7'), f'{LCD}-PinEn')

# teclado 4x4: Pin0..3 = linhas (74HC595 Q0..Q3), Pin4..7 = colunas (PD0..PD3)
KP = 'KeyPad-4'
item('KeyPad', KP, 440, -60, 'Rows="4" Cols="4" Key_Labels="123A456B789C*0#D"', label='Teclado')
for i in range(4):
    ligar(f'LIN{i}', f'{SR}-Q{i}', f'{KP}-Pin{i}')
    ligar(f'COL{i}', f'{KP}-Pin{4 + i}', P(f'D{i}'))

# ON -> LED dos relés
item('Resistor', 'R-on', -40, 120, 'ShowProp="Resistance" Resistance="1 kΩ"', label='R ON')
item('Led', 'Led-reles', 40, 120, 'Color="Red" Grounded="false" Threshold="1.8 V" MaxCurrent="0.03 A" Resistance="0.6 Ω"', label='RELÉS (ON)')
ligar('ON', P('B0'), 'R-on-lPin')
ligar('LED', 'R-on-rPin', 'Led-reles-lPin')
ligar('GND', 'Led-reles-rPin')


def canal(nome, pino, adc, y):
    r1, c1, r2, c2 = (f'{x}-{nome}' for x in ('R1', 'C1', 'R2', 'C2'))
    item('Resistor', r1, -40, y, 'ShowProp="Resistance" Resistance="1 kΩ"', label=f'R filtro {nome}')
    item('Capacitor', c1, 20, y + 40, 'ShowProp="Capacitance" Capacitance="4.7 µF"', rot=90, label=f'C filtro {nome}')
    item('Resistor', r2, 80, y, 'ShowProp="Resistance" Resistance="1 kΩ"', label=f'R filtro {nome}')
    item('Capacitor', c2, 140, y + 40, 'ShowProp="Capacitance" Capacitance="4.7 µF"', rot=90, label=f'C filtro {nome}')
    item('Probe', f'Probe-CV{nome}', 200, y - 40, 'ShowVolt="true" Threshold="2.5 V"', label=f'CV{nome}')
    ligar(f'PWM{nome}', P(pino), f'{r1}-lPin')
    ligar(f'F1{nome}', f'{r1}-rPin', f'{c1}-lPin', f'{r2}-lPin')
    ligar('GND', f'{c1}-rPin', f'{c2}-rPin')
    # divisor 15k/82k (0,845): no circuito real o ADC vê a saída × 0,0901 e o CV é a saída × 0,1064
    ra, rb = f'RA-{nome}', f'RB-{nome}'
    item('Resistor', ra, 260, y, 'ShowProp="Resistance" Resistance="15 kΩ"', label=f'div {nome}')
    item('Resistor', rb, 320, y + 40, 'ShowProp="Resistance" Resistance="82 kΩ"', rot=90, label=f'div {nome}')
    ligar(f'CV{nome}', f'{r2}-rPin', f'{c2}-lPin', f'Probe-CV{nome}-inpin', f'{ra}-lPin')
    ligar(f'ADC{nome}', f'{ra}-rPin', f'{rb}-lPin', P(adc))
    ligar('GND', f'{rb}-rPin')


canal('P', 'B1', 'C2', 180)
canal('N', 'B2', 'C3', 300)
ligar('5V', P('C4'), P('C5'))
# AREF (pino "Ar" = PORTV1): 4,10 V do TL431
item('Rail', 'Rail-AREF', -360, -40, 'ShowProp="Voltage" Voltage="4.1 V"', label='AREF 4,10 V')
ligar('AREF', 'Rail-AREF-outnod', P('V1'))

for nome, adc, x in (('Ip', 'C0', -320), ('Im', 'C1', -240)):
    pid = f'Pot-{nome}'
    item('Potentiometer', pid, x, 140, 'ShowProp="Resistance" Resistance="10 kΩ" Value_Ohm="9000 Ω" Slider="true" Scale="1"',
         rot=-90, label=f'corrente {"+" if nome == "Ip" else "-"}')
    ligar('5V', f'{pid}-PinA')
    ligar('GND', f'{pid}-PinB')
    ligar(f'I{nome}', f'{pid}-PinM', P(adc))

montar_redes()

out = ['<circuit version="1.1.0-SR0" rev="1981" stepSize="1000000" stepsPS="1000000" NLsteps="100000" '
       'reaStep="1000000" animate="0" >', '']
out += [i + '\n' for i in items + conns]
out.append('</circuit>')
dst = os.path.join(AQUI, 'PSU - digital.sim1')
open(dst, 'w').write('\n'.join(out))
print(dst, f'{len(items)} itens, {len(conns)} ligações')
