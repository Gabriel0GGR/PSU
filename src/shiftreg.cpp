#include "shiftreg.h"

namespace ShiftReg
{
    void write(uint8_t value)
    {
        for (uint8_t mask = 0x80; mask; mask >>= 1)
        {
            if (value & mask)
                PORTB |= _BV(PORTB5);
            else
                PORTB &= ~_BV(PORTB5);
            PORTD |= _BV(PORTD4);
            PORTD &= ~_BV(PORTD4);
        }
        PORTB |= _BV(PORTB4);
        PORTB &= ~_BV(PORTB4);
    }
}
