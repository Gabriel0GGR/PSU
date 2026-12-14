# Simulação térmica do estágio de potência (um canal)

`python3 termico.py` gera as netlists (`*.cir`), roda no ngspice e grava `resultados.txt` e `aquecimento.png`.

Analogia elétrica: W = A, °C = V, °C/W = Ω, J/°C = F.

| Elemento | Valor | Origem |
|---|---|---|
| Rjc (cada TIP) | 1,0 °C/W | datasheet TIP142/147 |
| Rcs (pasta, sem isolante) | 0,15 °C/W | típico TO-247 |
| Cj / Cc (cada TIP) | 0,2 / 1,5 J/°C | pastilha / aba de cobre |
| Base do dissipador | 58 J/°C (61 mm) / 86 J/°C (90 mm) | 5 mm × profundidade × 78 mm de alumínio |
| Aletas | 69 / 102 J/°C | 4 aletas de 1,5 mm × profundidade × 78 mm |
| Base → aletas | 0,08 °C/W | condução |
| Rsa (aletas → ar) | 61 mm: 0,67 / 0,90 / 1,20 °C/W; 90 mm: 0,46 / 0,65 / 0,89 °C/W; ventoinha parada: 5 °C/W | convecção (h 25–50 W/m²K) + aquecimento do ar entre as aletas (~3 L/s por dissipador) |
| Ar da caixa | 40 °C | |
| Divisão de corrente | 37 / 33 / 30 % | descasamento de ~10 % entre os TIPs |
| Trilho | 50 V em vazio, 39 V com 3 A | |

Proteção simulada: o firmware estima a temperatura do dissipador só com V e I medidos
(modelo pessimista: o Rsa mais alto da faixa e ~90 % da massa real) e reduz a corrente acima de 72 °C estimados.
