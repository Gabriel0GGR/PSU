#include "control.h"
#include "adc.h"
#include "config.h"
#include "program.h"
#include "store.h"
#include <util/atomic.h>

using Config::CHANNELS;

// ---------------------------------------------------------------------------
// Medidas
// ---------------------------------------------------------------------------

namespace Meter
{
    static uint16_t volts[CHANNELS], amps[CHANNELS];
    static bool saturated[CHANNELS];
    static uint32_t sumV[CHANNELS], sumI[CHANNELS];
    static uint16_t samples[CHANNELS];

    // Leitura de 14 bits: soma das leituras brutas de ADC_FINE_FRAMES quadros
    static uint32_t fineSum[CHANNELS][3]; // V15, V50, I
    static uint8_t fineFrames = 0;
    static uint16_t fineV[CHANNELS], fineI[CHANNELS];
    static bool fineValid = false;

    /// Converte leituras brutas (mesmas unidades das tabelas) em mV e mA.
    static void convert(uint8_t c, uint16_t raw15, uint16_t raw50, uint16_t rawI, uint16_t &mv, uint16_t &ma)
    {
        const Calibration &s = Store::cal;
        if (raw15 < Config::ADC_V15_SATURATION)
            mv = s.v15[c].interpolate(raw15);
        else
            mv = s.v50[c].interpolate(raw50);
        // tira a corrente fantasma de modo comum (proporcional à tensão; veja Calibration::curSlope)
        int32_t rawCorr = (int32_t)rawI - (int32_t)s.curSlope[c] * mv / 256000L;
        ma = s.cur[c].interpolate(rawCorr < 0 ? 0 : (uint16_t)rawCorr);
    }

    static void updateFine()
    {
        for (uint8_t c = 0; c < CHANNELS; c++)
        {
            fineSum[c][0] += Adc::raw(Config::ADC_CH_V15 + c);
            fineSum[c][1] += Adc::raw(Config::ADC_CH_V50 + c);
            fineSum[c][2] += Adc::raw(Config::ADC_CH_I + c);
        }
        if (++fineFrames < Config::ADC_FINE_FRAMES)
            return;
        const uint8_t half = Config::ADC_FINE_FRAMES / 2;
        for (uint8_t c = 0; c < CHANNELS; c++)
        {
            uint16_t r[3];
            for (uint8_t k = 0; k < 3; k++)
            {
                r[k] = (fineSum[c][k] + half) / Config::ADC_FINE_FRAMES;
                fineSum[c][k] = 0;
            }
            convert(c, r[0], r[1], r[2], fineV[c], fineI[c]);
        }
        fineFrames = 0;
        fineValid = true;
    }

    bool fine(uint8_t channel, uint16_t &millivolts, uint16_t &milliamps)
    {
        millivolts = fineV[channel];
        milliamps = fineI[channel];
        return fineValid;
    }

    void update()
    {
        updateFine();
        for (uint8_t c = 0; c < CHANNELS; c++)
        {
            uint16_t rawI = Adc::raw(Config::ADC_CH_I + c);
            convert(c, Adc::raw(Config::ADC_CH_V15 + c), Adc::raw(Config::ADC_CH_V50 + c), rawI,
                    volts[c], amps[c]);
            saturated[c] = rawI >= Config::ADC_I_SATURATION;

            if (samples[c] < 0xFFFF)
            {
                sumV[c] += volts[c];
                sumI[c] += amps[c];
                samples[c]++;
            }
        }
    }

    uint16_t voltage(uint8_t channel) { return volts[channel]; }
    uint16_t current(uint8_t channel) { return amps[channel]; }
    bool currentSaturated(uint8_t channel) { return saturated[channel]; }

    void averaged(uint8_t channel, uint16_t &millivolts, uint16_t &milliamps)
    {
        if (samples[channel] == 0)
        {
            millivolts = volts[channel];
            milliamps = amps[channel];
            return;
        }
        millivolts = (sumV[channel] + samples[channel] / 2) / samples[channel];
        milliamps = (sumI[channel] + samples[channel] / 2) / samples[channel];
        sumV[channel] = sumI[channel] = 0;
        samples[channel] = 0;
    }
}

// ---------------------------------------------------------------------------
// Controle
// ---------------------------------------------------------------------------

namespace Control
{
    enum Drive : uint8_t
    {
        DRIVE_OFF,
        DRIVE_REGULATE,     // malha CV/CC normal
        DRIVE_VOLTAGE_ONLY, // malha de tensão sem limite de corrente (calibração)
        DRIVE_OPEN_LOOP     // duty fixo (calibração)
    };

    static const int32_t DUTY_ONE = 256; // dutyQ8 = duty * 256
    static Drive drive[CHANNELS];
    static int32_t dutyQ8[CHANNELS];
    static int32_t lastExpected[CHANNELS];
    static Mode modes[CHANNELS];

    // OCP: tempo (ms) que cada saída está no limite de corrente, e o desarme
    static uint16_t limitTime[CHANNELS];
    static uint8_t tripMask = 0, tripSteps[CHANNELS];
    static bool tripNew = false;

    // Relés de saída: contagens regressivas em passos da malha
    static bool relayClosed = false;
    static uint8_t closeFrames = 0, openFrames = 0;

    static void relay(bool closed)
    {
        relayClosed = closed;
        if (closed == Config::RELAY_ACTIVE_HIGH)
            PORTB |= _BV(PORTB0);
        else
            PORTB &= ~_BV(PORTB0);
    }

    // Dither do PWM: parte inteira e fração (PWM_DITHER_BITS) do duty de cada canal, lidas pela
    // interrupção de overflow do Timer 1 (uma vez por período).
    static const uint8_t DITHER_STEPS = 1 << Config::PWM_DITHER_BITS;
    static volatile uint16_t pwmBase[CHANNELS];
    static volatile uint8_t pwmFrac[CHANNELS];

    /// Liga ou desliga o pino do PWM e escreve o duty.
    /// Desligado, o timer solta o pino e ele fica no nível de repouso de
    /// PORTB (OCR = 0 em fast PWM ainda geraria um pulso de um ciclo).
    static void apply(uint8_t channel)
    {
        const uint8_t normal = channel == 0 ? _BV(COM1A1) : _BV(COM1B1);
        const uint8_t inverted = channel == 0 ? _BV(COM1A0) : _BV(COM1B0);
        uint16_t value = (uint16_t)(dutyQ8[channel] / DUTY_ONE);
        uint8_t frac = (uint8_t)((dutyQ8[channel] % DUTY_ONE) >> (8 - Config::PWM_DITHER_BITS));
        if (value >= Config::PWM_TOP)
            frac = 0;
        // Quem escreve o OCR1x é a interrupção de overflow (uma vez por período): o modo 14 copia
        // o OCR1x na BOTTOM, e uma escrita daqui no meio do período apagaria o +1 do dither
        ATOMIC_BLOCK(ATOMIC_RESTORESTATE)
        {
            pwmBase[channel] = value;
            pwmFrac[channel] = frac;
        }

        // Enquanto o relé está fechando, o PWM continua parado
        if (drive[channel] != DRIVE_OFF && closeFrames == 0)
            TCCR1A |= Config::PWM_ACTIVE_LOW ? (normal | inverted) : normal;
        else
        {
            TCCR1A &= ~(normal | inverted);
            // Repõe o nível de repouso (tensão zero). No chip o PORTB já está nele, mas o
            // simavr copia o último nível do PWM para o PORTB, e um desligamento no meio de um
            // pulso alto deixaria a referência no máximo.
            const uint8_t pin = channel == 0 ? _BV(PORTB1) : _BV(PORTB2);
            if (Config::PWM_ACTIVE_LOW)
                PORTB |= pin;
            else
                PORTB &= ~pin;
        }
    }

    static void setDrive(uint8_t channel, Drive d, uint16_t startDuty)
    {
        drive[channel] = d;
        dutyQ8[channel] = (int32_t)startDuty * DUTY_ONE;
        modes[channel] = (d == DRIVE_OFF) ? OFF : CV;
        lastExpected[channel] = Store::cal.dac[channel].interpolate(Program::voltage(channel));

        if (d != DRIVE_OFF)
        {
            openFrames = 0;
            if (!relayClosed)
            {
                relay(true);
                closeFrames = Config::RELAY_CLOSE_STEPS;
            }
        }
        else if (relayClosed && drive[0] == DRIVE_OFF && drive[1] == DRIVE_OFF)
            openFrames = Config::RELAY_OPEN_STEPS;
        apply(channel);
    }

    void init()
    {
        // Timer 1: fast PWM de 12 bits (modo 14), sem prescaler -> F_CPU / 4096
        ICR1 = Config::PWM_TOP;
        TCCR1A = _BV(WGM11);
        TCCR1B = _BV(WGM13) | _BV(WGM12) | _BV(CS10);
        TIMSK1 = _BV(TOIE1); // dither: um passo por período
        // Nível de repouso dos pinos de PWM: o que dá tensão zero na saída
        if (Config::PWM_ACTIVE_LOW)
            PORTB |= _BV(PORTB1) | _BV(PORTB2);
        else
            PORTB &= ~(_BV(PORTB1) | _BV(PORTB2));
        relay(false);
        for (uint8_t c = 0; c < CHANNELS; c++)
            setDrive(c, DRIVE_OFF, 0);
    }

    void setOutput(bool on)
    {
        if (on)
        {
            tripMask = 0;
            tripNew = false;
            Program::start(millis());
        }
        else
            Program::stop();
        // Sempre parte de duty zero: a malha sobe a tensão em rampa
        for (uint8_t c = 0; c < CHANNELS; c++)
        {
            limitTime[c] = 0;
            setDrive(c, on ? DRIVE_REGULATE : DRIVE_OFF, 0);
        }
    }

    uint8_t tripped() { return tripMask; }
    uint8_t tripStep(uint8_t channel) { return tripSteps[channel]; }

    uint8_t takeTrip()
    {
        if (!tripNew)
            return 0;
        tripNew = false;
        return tripMask;
    }

    /// OCP: a saída desarma se a corrente ficar no limite por mais de Settings::ocpDelay.
    /// Enquanto isso a malha (e o limite analógico) continua segurando a corrente.
    /// O relé é um só para as duas saídas, então as duas desligam.
    /// @return true se desarmou.
    static bool checkOcp(uint8_t c, uint16_t setI, uint16_t elapsed)
    {
        const Settings &s = Store::settings;
        // "no limite": a corrente chegou ao ajuste (3 %, mínimo 20 mA) ou à saturação.
        // Não usa o aviso CC, que também acende quando a malha de corrente só freia a subida.
        uint16_t amps = Meter::current(c);
        bool atLimit = Meter::currentSaturated(c) ||
                       (int32_t)amps >= (int32_t)setI - max((int32_t)setI / 32, (int32_t)20);
        if (!s.ocp[c] || !atLimit)
        {
            limitTime[c] = 0;
            return false;
        }
        if (limitTime[c] < 0xFFFF - elapsed)
            limitTime[c] += elapsed;
        if (limitTime[c] <= s.ocpDelay)
            return false;
        for (uint8_t k = 0; k < CHANNELS; k++)
            tripSteps[k] = Program::step(k);
        setOutput(false);
        tripMask |= 1 << c;
        tripNew = true;
        return true;
    }

    bool outputOn()
    {
        return drive[0] == DRIVE_REGULATE || drive[1] == DRIVE_REGULATE;
    }

    Mode mode(uint8_t channel) { return modes[channel]; }
    uint16_t duty(uint8_t channel) { return (uint16_t)(dutyQ8[channel] / DUTY_ONE); }

    void calOpenLoop(uint8_t channel, uint16_t dutyValue)
    {
        Program::stop();
        for (uint8_t c = 0; c < CHANNELS; c++)
        {
            if (c == channel)
                setDrive(c, DRIVE_OPEN_LOOP, min(dutyValue, Config::PWM_TOP));
            else
                setDrive(c, DRIVE_OFF, 0);
        }
    }

    void calVoltageOnly(uint8_t channel)
    {
        Program::stop();
        for (uint8_t c = 0; c < CHANNELS; c++)
            setDrive(c, c == channel ? DRIVE_VOLTAGE_ONLY : DRIVE_OFF, 0);
    }

    void update(uint32_t now)
    {
        // tempo desde o último passo (~8 ms), para a espera do OCP
        static uint32_t last = 0;
        uint16_t elapsed = (uint16_t)min(now - last, (uint32_t)Config::CONTROL_PERIOD_MS * 4);
        last = now;

        if (closeFrames)
        {
            // Relé ainda fechando: só solta os PWMs quando o tempo acabar
            if (--closeFrames == 0)
                for (uint8_t c = 0; c < CHANNELS; c++)
                    apply(c);
            return;
        }
        if (openFrames && --openFrames == 0)
            relay(false);

        const Settings &s = Store::settings;
        for (uint8_t c = 0; c < CHANNELS; c++)
        {
            if (drive[c] != DRIVE_REGULATE && drive[c] != DRIVE_VOLTAGE_ONLY)
                continue;

            bool regulate = drive[c] == DRIVE_REGULATE;
            uint16_t setV = regulate ? Program::voltage(c) : s.setV[c];
            uint16_t setI = Program::current(c);
            int32_t errorV = (int32_t)setV - Meter::voltage(c);
            int32_t errorI = (int32_t)setI - Meter::current(c);
            int32_t stepV = errorV * Config::CONTROL_KV;
            int32_t stepI = errorI * (errorI < 0 ? Config::CONTROL_KI_OVER : Config::CONTROL_KI);

            // A malha de corrente só assume perto do limite (ou acima dele).
            // Longe do limite a tensão sobe na rampa normal.
            bool nearLimit = errorI < max((int32_t)setI / 4, (int32_t)50);

            int32_t step = stepV;
            modes[c] = CV;
            if (regulate && nearLimit && stepI < stepV)
            {
                step = stepI;
                // a malha de corrente já freia a subida perto do limite, mas o aviso CC só
                // aparece quando ela segura a tensão abaixo do pedido (2 %, mínimo 50 mV)
                // ou quando a corrente chega mesmo ao limite (3 %, mínimo 20 mA)
                if (errorV > max((int32_t)setV / 50, (int32_t)50) ||
                    errorI <= max((int32_t)setI / 32, (int32_t)20))
                    modes[c] = CC;
            }
            step = constrain(step, -Config::CONTROL_MAX_STEP, Config::CONTROL_MAX_STEP);
            int32_t next = dutyQ8[c] + step;

            // Antecipação: quando a tensão pedida muda (SET ou programa no
            // tempo), o duty acompanha na hora pela tabela mV -> duty da
            // calibração; a malha só corrige o que sobrar.
            int32_t expected = Store::cal.dac[c].interpolate(setV);
            if (regulate)
                next += (expected - lastExpected[c]) * DUTY_ONE;
            lastExpected[c] = expected;

            // Sobrecorrente grande (curto na saída) ou medida de corrente no
            // fim da escala: recua rápido, 1/4 do duty por passo
            if (Meter::currentSaturated(c) ||
                (regulate && Meter::current(c) > (uint32_t)setI + setI / 2 + 100))
            {
                next = dutyQ8[c] - dutyQ8[c] / 4;
                modes[c] = CC;
            }

            // Teto do duty: um pouco acima do necessário para a tensão pedida.
            // Se a realimentação falhar, a saída não dispara até o fundo de escala.
            int32_t ceiling = expected + expected / 8 + 60;
            if (ceiling > Config::PWM_TOP)
                ceiling = Config::PWM_TOP;
            if (setV == 0)
                ceiling = 0;

            dutyQ8[c] = constrain(next, 0L, ceiling * DUTY_ONE);
            apply(c);

            if (regulate && checkOcp(c, setI, elapsed))
                return;
        }
    }
}

// Dither do PWM (sigma-delta de 1ª ordem): a fração acumula a cada período; quando passa de um
// passo inteiro, o período usa N+1. No modo 14 o TOV1 acontece no TOP e o OCR1x é copiado do
// buffer na BOTTOM (datasheet, tabela 15-5): o valor escrito aqui vale para um período inteiro,
// sem pulso pela metade (com um período de atraso, que não importa).
ISR(TIMER1_OVF_vect)
{
    static uint8_t acc[Config::CHANNELS];
    uint16_t value[Config::CHANNELS];
    for (uint8_t c = 0; c < Config::CHANNELS; c++)
    {
        value[c] = Control::pwmBase[c];
        acc[c] += Control::pwmFrac[c];
        if (acc[c] >= Control::DITHER_STEPS)
        {
            acc[c] -= Control::DITHER_STEPS;
            if (value[c] < Config::PWM_TOP)
                value[c]++;
        }
    }
    OCR1A = value[0];
    OCR1B = value[1];
}
