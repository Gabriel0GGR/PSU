#pragma once
#include <Arduino.h>

/// LCD HD44780 16x2 em modo de 4 bits, ligado através do 74HC595.
namespace Display
{
    const uint8_t COLS = 16;

    enum Cursor : uint8_t
    {
        CURSOR_OFF = 0x0C,
        CURSOR_ON = 0x0E,
        CURSOR_BLINK = 0x0F
    };

    void init();
    void clear();
    void setCursor(uint8_t row, uint8_t col);
    void cursor(Cursor mode);
    void write(char c);
    /// @brief Imprime um texto que está na RAM.
    void print(const char *text);
    /// @brief Imprime um texto que está na flash (use com PSTR("...")).
    void print_P(PGM_P text);
    /// @brief Escreve uma linha inteira (texto na flash), completando com espaços.
    void line_P(uint8_t row, PGM_P text);
    /// @brief Escreve uma linha inteira (texto na RAM), completando com espaços.
    void line(uint8_t row, const char *text);
}
