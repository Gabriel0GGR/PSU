#include "display.h"
#include "shiftreg.h"

namespace Display
{
    static void pulseEnable()
    {
        PORTD |= _BV(PORTD7);
        delayMicroseconds(1);
        PORTD &= ~_BV(PORTD7);
    }

    /// Envia os 4 bits altos de `value` para D7..D4 (linhas do teclado em repouso).
    static void nibble(uint8_t value)
    {
        ShiftReg::write((value & 0xF0) | 0x0F);
        pulseEnable();
    }

    static void send(uint8_t value, bool isData)
    {
        if (isData)
            PORTD |= _BV(PORTD5);
        else
            PORTD &= ~_BV(PORTD5);
        nibble(value);
        nibble(value << 4);
        delayMicroseconds(50); // tempo de execução do HD44780 (37 us + margem)
    }

    static void command(uint8_t value)
    {
        send(value, false);
    }

    void init()
    {
        PORTD &= ~(_BV(PORTD5) | _BV(PORTD7));
        delay(50); // estabilização da alimentação do LCD
        // Sequência de reset por software do datasheet (ainda em 8 bits)
        nibble(0x30);
        delay(5);
        nibble(0x30);
        delayMicroseconds(200);
        nibble(0x30);
        delayMicroseconds(200);
        nibble(0x20); // passa para 4 bits
        delayMicroseconds(200);
        command(0x28); // 4 bits, 2 linhas, fonte 5x8
        command(CURSOR_OFF);
        clear();
        command(0x06); // cursor avança para a direita, sem deslocar o display
    }

    void clear()
    {
        command(0x01);
        delayMicroseconds(2000);
    }

    void setCursor(uint8_t row, uint8_t col)
    {
        command(0x80 | (row ? 0x40 : 0x00) | col);
    }

    void cursor(Cursor mode)
    {
        command(mode);
    }

    void write(char c)
    {
        send((uint8_t)c, true);
    }

    void print(const char *text)
    {
        while (*text)
            write(*text++);
    }

    void print_P(PGM_P text)
    {
        char c;
        while ((c = pgm_read_byte(text++)) != 0)
            write(c);
    }

    void line_P(uint8_t row, PGM_P text)
    {
        setCursor(row, 0);
        uint8_t n = 0;
        char c;
        while (n < COLS && (c = pgm_read_byte(text++)) != 0)
        {
            write(c);
            n++;
        }
        for (; n < COLS; n++)
            write(' ');
    }

    void line(uint8_t row, const char *text)
    {
        setCursor(row, 0);
        uint8_t n = 0;
        for (; n < COLS && *text; n++)
            write(*text++);
        for (; n < COLS; n++)
            write(' ');
    }
}
