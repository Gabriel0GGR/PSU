#include "adc.h"
#include "config.h"
#include <util/atomic.h>

namespace Adc
{
    static volatile uint16_t latest[CHANNELS];
    static volatile bool ready = false;
    static volatile uint16_t lowest[CHANNELS], highest[CHANNELS];

    void init()
    {
        DIDR0 = 0x3F;                                                    // desliga as entradas digitais de PC0..PC5
        ADMUX = 0;                                                       // referência em AREF, canal 0
        ADCSRB = 0;
        ADCSRA = _BV(ADEN) | _BV(ADIE) | _BV(ADPS2) | _BV(ADPS1) | _BV(ADPS0); // clock / 128
        ADCSRA |= _BV(ADSC);
    }

    bool frameReady()
    {
        bool result;
        ATOMIC_BLOCK(ATOMIC_RESTORESTATE)
        {
            result = ready;
            ready = false;
        }
        return result;
    }

    uint16_t raw(uint8_t channel)
    {
        uint16_t value;
        ATOMIC_BLOCK(ATOMIC_RESTORESTATE)
        {
            value = latest[channel];
        }
        return value;
    }

    uint16_t spread(uint8_t channel)
    {
        uint16_t lo, hi;
        ATOMIC_BLOCK(ATOMIC_RESTORESTATE)
        {
            lo = lowest[channel];
            hi = highest[channel];
        }
        return hi >= lo ? hi - lo : 0;
    }

    void spreadReset()
    {
        ATOMIC_BLOCK(ATOMIC_RESTORESTATE)
        {
            for (uint8_t i = 0; i < CHANNELS; i++)
            {
                lowest[i] = 0xFFFF;
                highest[i] = 0;
            }
        }
    }

    static inline void onConversion()
    {
        static uint16_t sum[CHANNELS];
        static uint8_t channel = 0, samples = 0;

        uint16_t value = ADC;
        sum[channel] += value;
        if (value < lowest[channel])
            lowest[channel] = value;
        if (value > highest[channel])
            highest[channel] = value;
        if (++channel == CHANNELS)
        {
            channel = 0;
            if (++samples == Config::ADC_OVERSAMPLE)
            {
                samples = 0;
                for (uint8_t i = 0; i < CHANNELS; i++)
                {
                    latest[i] = sum[i];
                    sum[i] = 0;
                }
                ready = true;
            }
        }
        ADMUX = channel;
        ADCSRA |= _BV(ADSC);
    }
}

ISR(ADC_vect)
{
    Adc::onConversion();
}
