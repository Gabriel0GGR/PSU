#pragma once
#include <Arduino.h>

/// Registrador de deslocamento 74HC595 (DS = PB5, SH_CP = PD4, ST_CP = PB4).
/// Q0..Q3 acionam as linhas do teclado e Q4..Q7 os dados D4..D7 do LCD.
namespace ShiftReg
{
    /// @brief Coloca `value` nas saídas: bit 7 em Q7 ... bit 0 em Q0.
    void write(uint8_t value);
}
