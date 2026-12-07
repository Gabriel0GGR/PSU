#include "program.h"
#include "store.h"

namespace Program
{
    static const uint16_t FULL = 4095; // fase e amplitude usam 12 bits

    static bool running = false;
    static uint32_t startTime = 0;
    static uint16_t value[Config::CHANNELS];
    static uint8_t listStep[Config::CHANNELS];

    // Um quarto de senoide: 4095 * sin(i * 90° / 16)
    static const uint16_t QUARTER_SINE[17] PROGMEM = {
        0, 401, 799, 1189, 1567, 1930, 2275, 2598, 2896,
        3165, 3405, 3611, 3783, 3919, 4016, 4075, 4095};

    /// Senoide de 0 a FULL, começando no meio e subindo.
    static uint16_t sine(uint16_t phase)
    {
        uint8_t quadrant = phase >> 10;
        uint16_t x = phase & 1023;
        if (quadrant & 1)
            x = 1024 - x;
        uint8_t index = x >> 6, fraction = x & 63;
        uint16_t a = pgm_read_word(&QUARTER_SINE[index]);
        if (fraction)
        {
            uint16_t b = pgm_read_word(&QUARTER_SINE[index + 1]);
            a += (uint16_t)((uint32_t)(b - a) * fraction / 64);
        }
        return quadrant < 2 ? 2048 + a / 2 : 2047 - a / 2;
    }

    /// Valor da forma de onda (0 a FULL) para uma fase de 0 a FULL.
    static uint16_t shapeValue(uint8_t shape, uint16_t phase)
    {
        switch (shape)
        {
        case ProgramData::SINE:
            return sine(phase);
        case ProgramData::TRIANGLE:
            return phase < 2048 ? phase * 2 : (FULL - phase) * 2 + 1;
        case ProgramData::SQUARE:
            return phase < 2048 ? FULL : 0;
        default: // dente de serra
            return phase;
        }
    }

    /// Ponto entre `from` (fraction = 0) e `to` (fraction = FULL).
    static uint16_t blend(uint16_t from, uint16_t to, uint16_t fraction)
    {
        int32_t span = (int32_t)to - (int32_t)from;
        return (uint16_t)((int32_t)from + span * fraction / FULL);
    }

    static uint16_t compute(const ProgramData &p, uint32_t elapsed, uint8_t &step)
    {
        step = 0;
        uint32_t period = (uint32_t)p.period * 100; // ms, menor que 2^20
        if (period == 0)
            period = 100;

        switch (p.mode)
        {
        case ProgramData::WAVE:
        {
            uint32_t t = elapsed % period;
            return blend(p.low, p.high, shapeValue(p.shape, (uint16_t)((t << 12) / period)));
        }
        case ProgramData::RAMP:
            if (elapsed >= period)
                return p.high;
            return blend(p.low, p.high, (uint16_t)((elapsed << 12) / period));
        case ProgramData::LIST:
        {
            if (p.steps == 0)
                return 0;
            uint32_t total = 0;
            for (uint8_t i = 0; i < p.steps; i++)
                total += (uint32_t)p.list[i].time * 100;
            step = p.steps;
            if (total == 0 || (!p.repeat && elapsed >= total))
                return p.list[p.steps - 1].value;
            uint32_t t = elapsed % total;
            for (uint8_t i = 0; i < p.steps; i++)
            {
                uint32_t duration = (uint32_t)p.list[i].time * 100;
                if (t < duration)
                {
                    step = i + 1;
                    return p.list[i].value;
                }
                t -= duration;
            }
            return p.list[p.steps - 1].value;
        }
        default:
            return 0;
        }
    }

    void start(uint32_t now)
    {
        running = true;
        startTime = now;
        update(now);
    }

    void stop()
    {
        running = false;
    }

    void update(uint32_t now)
    {
        uint32_t elapsed = running ? now - startTime : 0;
        for (uint8_t c = 0; c < Config::CHANNELS; c++)
        {
            const ProgramData &p = Store::settings.program[c];
            listStep[c] = 0;
            if (p.mode != ProgramData::DC)
                value[c] = compute(p, elapsed, listStep[c]);
        }
    }

    uint8_t step(uint8_t channel)
    {
        return running ? listStep[channel] : 0;
    }

    uint16_t voltage(uint8_t channel)
    {
        const ProgramData &p = Store::settings.program[channel];
        if (p.mode != ProgramData::DC && p.target == ProgramData::VOLTAGE)
            return constrain(value[channel], Store::cal.vMin, Store::cal.vMax);
        return Store::settings.setV[channel];
    }

    uint16_t current(uint8_t channel)
    {
        const ProgramData &p = Store::settings.program[channel];
        if (p.mode != ProgramData::DC && p.target == ProgramData::CURRENT)
            return min(value[channel], Store::cal.iMax);
        return Store::settings.setI[channel];
    }
}
