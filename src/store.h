#pragma once
#include <Arduino.h>
#include "config.h"

/// Tabela de calibração: pontos (x, y) com x crescente, interpolados linearmente.
const uint8_t CAL_MAX_POINTS = 6;

struct CalPoint
{
    uint16_t x;
    uint16_t y;
};

struct CalTable
{
    uint8_t n;
    CalPoint p[CAL_MAX_POINTS];

    /// @brief Acrescenta um ponto se x e y forem maiores que os do ponto anterior.
    /// @return false se o ponto foi descartado.
    bool add(uint16_t x, uint16_t y);

    /// @brief Interpola (ou extrapola pelas pontas) o valor de y em x.
    uint16_t interpolate(uint16_t x) const;
};

/// Programa de variação no tempo de uma saída (tensão ou limite de corrente).
const uint8_t LIST_MAX_STEPS = 8;

struct ListStep
{
    uint16_t value; // mV ou mA
    uint16_t time;  // duração em décimos de segundo
};

struct ProgramData
{
    enum Mode : uint8_t { DC, WAVE, RAMP, LIST };
    enum Target : uint8_t { VOLTAGE, CURRENT };
    enum Shape : uint8_t { SINE, TRIANGLE, SQUARE, SAWTOOTH };

    uint8_t mode;
    uint8_t target;
    uint8_t shape;   // WAVE
    uint8_t steps;   // LIST: número de passos usados
    uint8_t repeat;  // LIST: volta ao primeiro passo no fim
    uint16_t low;    // WAVE: mínimo; RAMP: valor inicial (mV ou mA)
    uint16_t high;   // WAVE: máximo; RAMP: valor final
    uint16_t period; // WAVE: período; RAMP: duração (décimos de segundo)
    ListStep list[LIST_MAX_STEPS];
};

/// Calibração e limites da placa (menu CAL). Fica num bloco próprio da EEPROM, em duas cópias,
/// separado das configurações do usuário: uma configuração corrompida ou uma atualização do
/// firmware que mude Settings não apagam a calibração.
/// Mudar este layout exige trocar CAL_VERSION e migrar (veja Store::load()).
struct Calibration
{
    uint16_t magic;
    uint8_t version;
    uint8_t seq;                     // conta as gravações: das duas cópias válidas vale a mais nova
    uint16_t vMax;                   // limite de tensão (mV), ajustável na calibração
    uint16_t vMin;                   // tensão mínima (mV): digitar 0 no SET dá este valor
    uint16_t iMax;                   // limite de corrente (mA), ajustável na calibração
    CalTable v15[Config::CHANNELS];  // leitura do ADC -> mV (escala de 15 V)
    CalTable v50[Config::CHANNELS];  // leitura do ADC -> mV (escala de 50 V)
    CalTable cur[Config::CHANNELS];  // leitura do ADC (já sem o erro de modo comum) -> mA
    // Erro de modo comum da medida de corrente: os divisores dos dois lados do shunt nunca são
    // iguais, e sobra uma "corrente fantasma" proporcional à tensão da saída. Medido sem carga em
    // duas tensões na calibração de corrente: contagens do ADC por volt, x 256.
    int16_t curSlope[Config::CHANNELS];
    CalTable dac[Config::CHANNELS];  // mV -> duty do PWM
    uint16_t crc;
};

/// Configurações do usuário guardadas na EEPROM.
struct Settings
{
    uint16_t magic;
    uint8_t version;
    uint8_t contrast;
    uint16_t setV[Config::CHANNELS]; // mV
    uint16_t setI[Config::CHANNELS]; // mA
    ProgramData program[Config::CHANNELS];
    // Proteção de sobrecorrente: 0 = só limita (CC); 1 = desliga a saída (OCP, travada até
    // apertar POWER) quando a corrente fica no limite por mais de ocpDelay
    uint8_t ocp[Config::CHANNELS];
    uint16_t ocpDelay;               // ms
    uint16_t crc;
};

namespace Store
{
    extern Settings settings;
    extern Calibration cal;

    /// @brief Lê a EEPROM. Configurações ou calibração vazias/corrompidas voltam aos valores de
    /// fábrica, cada uma por si. Converte a EEPROM do formato antigo (versão 7, um bloco só).
    void load();
    /// @brief Agenda a gravação das configurações do usuário (não bloqueia; veja poll()).
    void save();
    /// @brief Agenda a gravação da calibração e dos limites, nas duas cópias.
    void saveCalibration();
    /// @brief Grava na EEPROM aos poucos (no máximo um byte por chamada). Chamar no loop.
    void poll();
    /// @brief Restaura as tabelas de calibração nominais (não grava).
    void resetCalibration();
    /// @brief Ajusta os limites (dentro dos tetos de config.h) e põe os valores
    /// ajustados e os programas dentro deles (não grava).
    void setLimits(uint16_t vMin, uint16_t vMax, uint16_t iMax);
}

/// Contador de horas ligado (power-on hours), em minutos.
namespace Poh
{
    void load();
    void tick(uint32_t now);
    uint32_t minutes();
}
