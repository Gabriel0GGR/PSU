#pragma once
#include <Arduino.h>

/// Leitura contínua dos 6 canais do ADC por interrupção, com sobreamostragem.
namespace Adc
{
    const uint8_t CHANNELS = 6;

    void init();

    /// @brief Indica que um novo quadro (todos os canais) está disponível.
    /// A indicação é apagada pela chamada.
    bool frameReady();

    /// @brief Última leitura do canal: soma de Config::ADC_OVERSAMPLE conversões
    /// (0 .. Config::ADC_FULL).
    uint16_t raw(uint8_t channel);

    /// @brief Diagnóstico do ruído: maior menos menor conversão individual (10 bits) do canal
    /// desde spreadReset(). Para a leitura de 14 bits funcionar sem dither externo, cada entrada
    /// precisa variar ~1 passo sozinha (2 códigos ou mais com o sinal parado).
    uint16_t spread(uint8_t channel);
    void spreadReset();
}
