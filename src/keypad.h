#pragma once
#include <Arduino.h>

/// Teclado matricial 4x4. Linhas em Q0..Q3 do 74HC595, colunas em PD0..PD3.
///
///   1 2 3 A      A = SET
///   4 5 6 B      B = SHOW
///   7 8 9 C      C = POWER
///   * 0 # D      D = SETTINGS
namespace Keypad
{
    /// @brief Varre o teclado uma vez, sem debounce.
    /// @return A tecla pressionada ou 0.
    char scan();

    /// @brief Chamar no loop principal. Faz a varredura a cada 5 ms com debounce.
    /// @return A tecla, uma única vez por pressionamento, ou 0.
    char poll(uint32_t now);
}
