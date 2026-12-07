#include "keypad.h"
#include "shiftreg.h"

namespace Keypad
{
    static const char KEYMAP[4][4] PROGMEM = {
        {'1', '2', '3', 'A'},
        {'4', '5', '6', 'B'},
        {'7', '8', '9', 'C'},
        {'*', '0', '#', 'D'}};

    static const uint8_t SCAN_PERIOD_MS = 5;
    static const uint8_t DEBOUNCE_SCANS = 4; // 20 ms estável

    char scan()
    {
        char found = 0;
        for (uint8_t row = 0; row < 4; row++)
        {
            ShiftReg::write(0x0F & ~(1 << row)); // só a linha `row` em nível baixo
            delayMicroseconds(10);
            uint8_t columns = ~PIND & 0x0F;
            if (columns && !found)
            {
                uint8_t col = 0;
                while (!(columns & (1 << col)))
                    col++;
                found = pgm_read_byte(&KEYMAP[row][col]);
            }
        }
        ShiftReg::write(0x0F);
        return found;
    }

    char poll(uint32_t now)
    {
        static uint32_t lastScan = 0;
        static char candidate = 0, stable = 0;
        static uint8_t count = 0;

        if (now - lastScan < SCAN_PERIOD_MS)
            return 0;
        lastScan = now;

        char key = scan();
        if (key != candidate)
        {
            candidate = key;
            count = 0;
            return 0;
        }
        if (count < DEBOUNCE_SCANS && ++count == DEBOUNCE_SCANS && key != stable)
        {
            stable = key;
            return key; // 0 quando a tecla foi solta
        }
        return 0;
    }
}
