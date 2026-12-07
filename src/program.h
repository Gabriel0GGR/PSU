#pragma once
#include <Arduino.h>

/// Variação da tensão ou do limite de corrente no tempo: formas de onda,
/// rampa e lista de passos (ProgramData, em store.h). Cada saída tem o seu
/// programa; ele começa quando a saída é ligada.
namespace Program
{
    /// @brief Marca o instante zero dos programas (saída acabou de ligar).
    void start(uint32_t now);
    /// @brief Para os programas: os valores voltam ao ponto inicial.
    void stop();
    /// @brief Recalcula os valores instantâneos. Chamar antes de Control::update().
    void update(uint32_t now);

    /// @brief Tensão pedida agora para a saída, em mV.
    uint16_t voltage(uint8_t channel);
    /// @brief Passo da lista em execução (1 a 8), ou 0 se a saída não roda uma lista.
    uint8_t step(uint8_t channel);
    /// @brief Limite de corrente pedido agora para a saída, em mA.
    uint16_t current(uint8_t channel);
}
