#pragma once
#include <Arduino.h>

/// Medidas calibradas de tensão e corrente das duas saídas.
namespace Meter
{
    /// @brief Converte o último quadro do ADC. Chamar a cada quadro novo.
    void update();
    uint16_t voltage(uint8_t channel); // mV, valor instantâneo
    uint16_t current(uint8_t channel); // mA, valor instantâneo
    /// @brief A medida de corrente chegou ao fim da escala do ADC.
    bool currentSaturated(uint8_t channel);
    /// @brief Média das medidas desde a última chamada.
    void averaged(uint8_t channel, uint16_t &millivolts, uint16_t &milliamps);
    /// @brief Medida de 14 bits (média de 256 conversões por canal, nova a cada ~128 ms).
    /// @return false enquanto o primeiro bloco não terminou.
    bool fine(uint8_t channel, uint16_t &millivolts, uint16_t &milliamps);
}

/// Geração dos PWMs e malha de tensão constante / corrente constante.
namespace Control
{
    enum Mode : uint8_t
    {
        OFF,
        CV, // tensão constante
        CC  // limitando a corrente
    };

    void init();
    /// @brief Executa um passo da malha: a cada Config::CONTROL_PERIOD_MS, só com quadro novo do ADC.
    void update(uint32_t now);

    void setOutput(bool on);
    bool outputOn();
    Mode mode(uint8_t channel);

    /// @brief Saídas que desarmaram por OCP desde o último POWER (bit 0 = +, bit 1 = -).
    uint8_t tripped();
    /// @brief Como tripped(), mas só uma vez por desarme (para a interface avisar).
    uint8_t takeTrip();
    /// @brief Passo da lista em que a saída desarmou (0 se não rodava uma lista).
    uint8_t tripStep(uint8_t channel);

    // --- Usado apenas pela calibração ---
    /// @brief Liga só o canal `channel` em malha aberta, com o duty informado.
    void calOpenLoop(uint8_t channel, uint16_t duty);
    /// @brief Liga só o canal `channel` em malha de tensão, sem limite de corrente.
    void calVoltageOnly(uint8_t channel);
    uint16_t duty(uint8_t channel);
}
