#pragma once
#include <Arduino.h>

// ---------------------------------------------------------------------------
// Configuração do hardware e limites da fonte.
// Tudo que depende da placa fica aqui.
//
// Pinos (ATmega328P):
//   PB0        ON: aciona os relés de saída RL1/RL2
//   PB1 (OC1A) PWM 12 bits, referência de tensão do canal + (CH1)
//   PB2 (OC1B) PWM 12 bits, referência de tensão do canal - (CH2)
//   PB3 (OC2A) PWM do contraste do LCD
//   PB4        74HC595 ST_CP (latch)
//   PB5        74HC595 DS (dado)
//   PD4        74HC595 SH_CP (clock)
//   PD5        LCD RS
//   PD6        LCD RW (sempre em nível baixo)
//   PD7        LCD E
//   PD0..PD3   colunas do teclado (entrada com pull-up)
//   74HC595 Q0..Q3 -> linhas do teclado, Q4..Q7 -> LCD D4..D7
//   ADC0/ADC1  corrente CH1/CH2           (C+ / C-)
//   ADC2/ADC3  tensão CH1/CH2, escala alta (V1+ / V1-)
//   ADC4/ADC5  tensão CH1/CH2, escala baixa (V2+ / V2-)
//   AREF       4,10 V (TL431)
// Conferido com a netlist do Proteus (PSU.pdsprj).
// ---------------------------------------------------------------------------

namespace Config
{
    const uint8_t CHANNELS = 2; // 0 = saída positiva, 1 = saída negativa

    // Teto absoluto dos limites (fundos de escala do ADC abaixo). Os limites
    // usados de fato (Calibration::vMax/iMax) são ajustados no menu CAL -> 6:LIM.
    const uint16_t V_MAX_MV = 45000;
    const uint16_t I_MAX_MA = 3000;
    // Piso dos limites ajustáveis (evita travar a fonte num limite inútil)
    const uint16_t V_LIMIT_MIN_MV = 1000;
    // Tensão mínima de fábrica (Vmin): é o que o SET usa quando se digita 0 V
    const uint16_t DEFAULT_V_MIN_MV = 0;
    const uint16_t I_LIMIT_MIN_MA = 100;

    // SET: campo deixado em zero nas duas saídas recebe estes valores (como no
    // código original); limitados por Vmax/Imax.
    const uint16_t SET_DEFAULT_V_MV = 5000;
    const uint16_t SET_DEFAULT_I_MA = 3000;

    // Valores de fábrica
    const uint16_t DEFAULT_V_MV = 5000;
    const uint16_t DEFAULT_I_MA = 1000;
    const uint8_t DEFAULT_CONTRAST = 200;
    // OCP: tempo no limite de corrente até desligar (ignora o pico de carga de capacitores)
    const uint16_t DEFAULT_OCP_DELAY_MS = 50;
    const uint16_t OCP_DELAY_MAX_MS = 9990;

    // PWM (Timer 1, modo 14, TOP = ICR1)
    const uint16_t PWM_TOP = 4095;
    // Tensão nominal com duty de 100 %: o buffer U8 (74LVC2G34) chaveia o filtro entre 0 e a
    // referência de 4,11 V (TL431 + NPN, a mesma do AREF) x ganho 11,4 (R23 47k / R24 4,53k;
    // lado -: R25 57,6k / 5k). A calibração corrige.
    const uint16_t PWM_FULL_SCALE_MV = 47000;

    // Dither do PWM: a cada período (interrupção de overflow do Timer 1) o duty alterna entre N e
    // N+1 para dar 2 bits a mais (14 bits, ~2,9 mV na saída). O padrão se repete em 4 períodos
    // (1,22 kHz): o filtro do PWM deixa ~2 uV disso na saída.
    const uint8_t PWM_DITHER_BITS = 2;

    // Polaridade do PWM. false: o pino vai direto ao filtro RC (circuito
    // corrigido, sem Q5..Q10), duty maior = tensão maior, saída mínima ~0 V.
    // true: com o inversor Q7/Q10 do esquemático original (pino em nível alto
    // = referência baixa); nesse caso o buffer Q5/Q6 limita a saída a ~7,5 V.
    const bool PWM_ACTIVE_LOW = false;

    // Relés de saída (PB0). Ao ligar, o relé fecha e só depois a tensão sobe;
    // ao desligar, o PWM zera e só depois o relé abre. Tempos em passos da
    // malha de controle (8 ms cada).
    const bool RELAY_ACTIVE_HIGH = true;
    const uint8_t RELAY_CLOSE_STEPS = 4;
    const uint8_t RELAY_OPEN_STEPS = 6;

    // ADC: cada leitura publicada é a soma de ADC_OVERSAMPLE conversões
    const uint8_t ADC_OVERSAMPLE = 16;
    const uint16_t ADC_FULL = 1023U * ADC_OVERSAMPLE;
    // Leitura de 14 bits: média de ADC_FINE_FRAMES quadros (16 x 16 = 256 conversões por canal,
    // ~128 ms), nas mesmas unidades da leitura rápida (as tabelas de calibração valem para as duas).
    // Só rende 14 bits com ~1 passo de ruído na entrada: o PWM do contraste (Timer 2) roda em fase
    // correta (39 kHz, período de 510 ciclos), que as conversões (a cada 1664 ciclos) pegam em
    // 255 pontos diferentes, e serve de dither se for injetado nas entradas do ADC.
    const uint8_t ADC_FINE_FRAMES = 16;
    // Fundos de escala nominais com AREF = 4,11 V (TL431 + NPN, R75 6,49k / R76 10k), sem
    // trimpots (calibração toda digital), com ~4 % de folga para a tolerância do AREF;
    // conferidos no ngspice (sim/spice/leituras.py):
    //   escala alta:  4,11 V x (56k + 5,36k) / 5,36k = 47,1 V
    //   escala baixa: 4,11 V x (15k + 5,36k) / 5,36k = 15,6 V
    //   corrente:     shunt 0,1 ohm -> 1,111 V/A (R11/R12 680k, R84 12k / R3 1k), mais um offset
    //                 de VREF / 13 = 316 mV (R84/R85 12k da VREF): o zero nunca fica abaixo de 0 no
    //                 ADC, mesmo com o descasamento da rede do shunt (sim/spice/corrente_pior_caso.py)
    //                 -> (4110 - 316) mV / 1,111 V/A = 3,42 A no fim da escala
    const uint16_t ADC_V15_FULL_SCALE_MV = 15630;
    const uint16_t ADC_V50_FULL_SCALE_MV = 47100;
    const uint16_t ADC_I_FULL_SCALE_MA = 3418;
    const uint16_t ADC_I_OFFSET = (uint16_t)(ADC_FULL * 316UL / 4110); // leitura com 0 A
    // Entrada de corrente no fim da escala: a corrente real pode ser bem maior
    const uint16_t ADC_I_SATURATION = (uint16_t)(ADC_FULL * 0.985);
    // Acima disto a escala de 15 V é considerada saturada e usa-se a de 50 V
    const uint16_t ADC_V15_SATURATION = (uint16_t)(ADC_FULL * 0.96);

    // Malha de controle: passo mínimo, próximo do tempo de um quadro do ADC (6 canais x 16
    // conversões, ~8 ms); a malha só roda com um quadro novo (main.cpp). Os relés contam em passos;
    // o OCP mede o tempo real.
    const uint8_t CONTROL_PERIOD_MS = 8;
    // Ganhos em 1/256 de passo de PWM por mV / por mA de erro.
    const int32_t CONTROL_KV = 3;
    const int32_t CONTROL_KI = 1;      // corrente abaixo do limite: sobe devagar
    // Corrente acima do limite. Valores maiores recuam mais rápido em cargas de
    // resistência alta, mas oscilam em cargas "duras" (curto, bateria, LED).
    const int32_t CONTROL_KI_OVER = 1;
    const int32_t CONTROL_MAX_STEP = 32L * 256; // rampa máxima por quadro (~50 V/s)

    // Canais do ADC
    const uint8_t ADC_CH_I = 0;   // + canal
    const uint8_t ADC_CH_V50 = 2; // + canal
    const uint8_t ADC_CH_V15 = 4; // + canal
}
