#include "store.h"
#include <avr/eeprom.h>
#include <util/crc16.h>

// ---------------------------------------------------------------------------
// Tabelas de calibração
// ---------------------------------------------------------------------------

bool CalTable::add(uint16_t x, uint16_t y)
{
    if (n >= CAL_MAX_POINTS)
        return false;
    if (n > 0 && (x <= p[n - 1].x || y <= p[n - 1].y))
        return false;
    p[n].x = x;
    p[n].y = y;
    n++;
    return true;
}

uint16_t CalTable::interpolate(uint16_t x) const
{
    if (n < 2)
        return 0;
    uint8_t i = 0;
    while (i < n - 2 && x > p[i + 1].x)
        i++;
    int32_t x0 = p[i].x, y0 = p[i].y;
    int32_t dx = (int32_t)p[i + 1].x - x0;
    int32_t dy = (int32_t)p[i + 1].y - y0;
    if (dx <= 0)
        return (uint16_t)y0;
    // |x - x0| * |dy| cabe em 32 bits para as faixas usadas (ver config.h)
    int32_t num = ((int32_t)x - x0) * dy;
    int32_t y = y0 + (num + (num >= 0 ? dx / 2 : -dx / 2)) / dx;
    if (y < 0)
        return 0;
    if (y > 65535L)
        return 65535U;
    return (uint16_t)y;
}

// ---------------------------------------------------------------------------
// EEPROM (1 KB):
//     0  calibração, cópia A      256  calibração, cópia B
//   512  configurações do usuário 768  horas ligado (Poh)
// A calibração é gravada nas duas cópias, uma depois da outra: se a energia cair no meio de
// uma gravação, a outra cópia continua válida.
// ---------------------------------------------------------------------------

namespace Store
{
    static const uint16_t MAGIC = 0x5053;     // "PS": configurações (e o bloco único antigo)
    static const uint8_t VERSION = 8;
    static const uint16_t CAL_MAGIC = 0x4C43; // "CL": calibração
    static const uint8_t CAL_VERSION = 1;

    static const uint16_t CAL_A_ADDRESS = 0;
    static const uint16_t CAL_B_ADDRESS = 256;
    static const uint16_t SETTINGS_ADDRESS = 512;
    static_assert(sizeof(Calibration) <= 256, "Calibration não cabe no bloco");
    static_assert(sizeof(Settings) <= 256, "Settings invade a área do contador de horas");

    Settings settings;
    Calibration cal;

    static uint16_t checksum(const void *data, uint16_t size)
    {
        uint16_t crc = 0xFFFF;
        const uint8_t *bytes = (const uint8_t *)data;
        for (uint16_t i = 0; i < size - sizeof(uint16_t); i++) // o CRC é o último campo
            crc = _crc16_update(crc, bytes[i]);
        return crc;
    }

    /// CRC de um bloco direto da EEPROM (sem copiar para a RAM).
    static uint16_t checksumEeprom(uint16_t address, uint16_t size)
    {
        uint16_t crc = 0xFFFF;
        for (uint16_t i = 0; i < size - sizeof(uint16_t); i++)
            crc = _crc16_update(crc, eeprom_read_byte((const uint8_t *)(address + i)));
        return crc;
    }

    static uint16_t readWord(uint16_t address)
    {
        return eeprom_read_word((const uint16_t *)address);
    }

    // -----------------------------------------------------------------------
    // Gravação sem bloquear: cada bloco pendente é comparado com a EEPROM e só os bytes
    // diferentes são gravados, um por vez (cada um leva ~3,4 ms no chip). O conteúdo vem da
    // RAM na hora da gravação; uma nova gravação pedida no meio recomeça o bloco.
    // -----------------------------------------------------------------------

    enum Job : uint8_t { JOB_CAL_A, JOB_CAL_B, JOB_SETTINGS, JOB_POH, JOBS };

    struct Block
    {
        uint16_t address;
        const uint8_t *data;
        uint16_t size;
    };

    static Block blocks[JOBS] = {
        {CAL_A_ADDRESS, (const uint8_t *)&cal, sizeof(Calibration)},
        {CAL_B_ADDRESS, (const uint8_t *)&cal, sizeof(Calibration)},
        {SETTINGS_ADDRESS, (const uint8_t *)&settings, sizeof(Settings)},
        {0, nullptr, 0}, // Poh: definido a cada gravação
    };
    static uint8_t pending = 0; // bit por Job
    static uint8_t current = JOBS;
    static uint16_t position = 0;

    static void request(uint8_t mask)
    {
        pending |= mask;
        if (current < JOBS && (mask & (1 << current)))
            position = 0; // o bloco mudou: recomeça
    }

    void poll()
    {
        // vários bytes iguais por chamada, no máximo uma gravação
        for (uint8_t n = 0; n < 32 && pending; n++)
        {
            if (!eeprom_is_ready())
                return;
            if (current >= JOBS)
            {
                current = 0;
                while (!(pending & (1 << current)))
                    current++;
                position = 0;
            }
            const Block &b = blocks[current];
            if (position >= b.size)
            {
                pending &= ~(1 << current);
                current = JOBS;
                continue;
            }
            uint8_t *address = (uint8_t *)(b.address + position);
            uint8_t value = b.data[position++];
            if (eeprom_read_byte(address) != value)
            {
                eeprom_write_byte(address, value);
                return;
            }
        }
    }

    void save()
    {
        settings.crc = checksum(&settings, sizeof(settings));
        request(1 << JOB_SETTINGS);
    }

    void saveCalibration()
    {
        cal.seq++;
        cal.crc = checksum(&cal, sizeof(cal));
        request((1 << JOB_CAL_A) | (1 << JOB_CAL_B));
    }

    /// Agenda a gravação de um bloco de Poh (endereço e dados ficam válidos até gravar).
    void savePoh(uint16_t address, const void *data, uint16_t size)
    {
        blocks[JOB_POH] = {address, (const uint8_t *)data, size};
        request(1 << JOB_POH);
    }

    // -----------------------------------------------------------------------

    static void line(CalTable &table, uint16_t xFull, uint16_t yFull)
    {
        table.n = 0;
        memset(table.p, 0, sizeof(table.p));
        table.p[0].x = 0;
        table.p[0].y = 0;
        table.p[1].x = xFull;
        table.p[1].y = yFull;
        table.n = 2;
    }

    void resetCalibration()
    {
        for (uint8_t c = 0; c < Config::CHANNELS; c++)
        {
            line(cal.v15[c], Config::ADC_FULL, Config::ADC_V15_FULL_SCALE_MV);
            line(cal.v50[c], Config::ADC_FULL, Config::ADC_V50_FULL_SCALE_MV);
            line(cal.cur[c], Config::ADC_FULL, Config::ADC_I_FULL_SCALE_MA);
            cal.cur[c].p[0].x = Config::ADC_I_OFFSET; // 0 A não é leitura zero (offset)
            cal.curSlope[c] = 0;
            line(cal.dac[c], Config::PWM_FULL_SCALE_MV, Config::PWM_TOP);
        }
    }

    static void calibrationDefaults()
    {
        memset(&cal, 0, sizeof(cal));
        cal.magic = CAL_MAGIC;
        cal.version = CAL_VERSION;
        cal.vMax = Config::V_MAX_MV;
        cal.vMin = Config::DEFAULT_V_MIN_MV;
        cal.iMax = Config::I_MAX_MA;
        resetCalibration();
    }

    static void settingsDefaults()
    {
        memset(&settings, 0, sizeof(settings));
        settings.magic = MAGIC;
        settings.version = VERSION;
        settings.contrast = Config::DEFAULT_CONTRAST;
        settings.ocpDelay = Config::DEFAULT_OCP_DELAY_MS;
        for (uint8_t c = 0; c < Config::CHANNELS; c++)
        {
            settings.setV[c] = Config::DEFAULT_V_MV;
            settings.setI[c] = Config::DEFAULT_I_MA;
            settings.program[c].mode = ProgramData::DC;
            settings.program[c].high = Config::DEFAULT_V_MV;
            settings.program[c].period = 100; // 10,0 s
        }
    }

    static uint16_t clampU(uint16_t v, uint16_t lo, uint16_t hi)
    {
        return v < lo ? lo : (v > hi ? hi : v);
    }

    void setLimits(uint16_t vMin, uint16_t vMax, uint16_t iMax)
    {
        cal.vMax = clampU(vMax, Config::V_LIMIT_MIN_MV, Config::V_MAX_MV);
        cal.vMin = min(vMin, (uint16_t)(cal.vMax - Config::V_LIMIT_MIN_MV));
        cal.iMax = clampU(iMax, Config::I_LIMIT_MIN_MA, Config::I_MAX_MA);
        for (uint8_t c = 0; c < Config::CHANNELS; c++)
        {
            settings.setV[c] = clampU(settings.setV[c], cal.vMin, cal.vMax);
            settings.setI[c] = min(settings.setI[c], cal.iMax);
            ProgramData &p = settings.program[c];
            bool volts = p.target == ProgramData::VOLTAGE;
            uint16_t lo = volts ? cal.vMin : 0;
            uint16_t hi = volts ? cal.vMax : cal.iMax;
            p.low = clampU(p.low, lo, hi);
            p.high = clampU(p.high, lo, hi);
            for (uint8_t i = 0; i < LIST_MAX_STEPS; i++)
                p.list[i].value = clampU(p.list[i].value, lo, hi);
        }
    }

    // -----------------------------------------------------------------------
    // Formato antigo (versão 7): tudo num bloco só no endereço 0. Só é lido para converter.
    // -----------------------------------------------------------------------

    struct SettingsV7
    {
        uint16_t magic;
        uint8_t version;
        uint8_t contrast;
        uint16_t setV[Config::CHANNELS];
        uint16_t setI[Config::CHANNELS];
        uint16_t vMax;
        uint16_t vMin;
        uint16_t iMax;
        CalTable v15[Config::CHANNELS];
        CalTable v50[Config::CHANNELS];
        CalTable cur[Config::CHANNELS];
        int16_t curSlope[Config::CHANNELS];
        CalTable dac[Config::CHANNELS];
        ProgramData program[Config::CHANNELS];
        uint8_t ocp[Config::CHANNELS];
        uint16_t ocpDelay;
        uint16_t crc;
    };
    static_assert(sizeof(SettingsV7) <= CAL_B_ADDRESS + 256 && sizeof(SettingsV7) <= SETTINGS_ADDRESS,
                  "o bloco antigo não pode alcançar as configurações novas");

#define V7_READ(field, dest) eeprom_read_block(&(dest), (const void *)offsetof(SettingsV7, field), sizeof(dest))

    /// Copia o bloco antigo, se for válido, para cal e settings. @return true se converteu.
    static bool loadV7()
    {
        if (readWord(offsetof(SettingsV7, magic)) != MAGIC ||
            eeprom_read_byte((const uint8_t *)offsetof(SettingsV7, version)) != 7 ||
            readWord(offsetof(SettingsV7, crc)) != checksumEeprom(0, sizeof(SettingsV7)))
            return false;
        calibrationDefaults();
        V7_READ(vMax, cal.vMax);
        V7_READ(vMin, cal.vMin);
        V7_READ(iMax, cal.iMax);
        V7_READ(v15, cal.v15);
        V7_READ(v50, cal.v50);
        V7_READ(cur, cal.cur);
        V7_READ(curSlope, cal.curSlope);
        V7_READ(dac, cal.dac);
        settingsDefaults();
        V7_READ(contrast, settings.contrast);
        V7_READ(setV, settings.setV);
        V7_READ(setI, settings.setI);
        V7_READ(program, settings.program);
        V7_READ(ocp, settings.ocp);
        V7_READ(ocpDelay, settings.ocpDelay);
        return true;
    }

    /// A cópia da calibração em `address` é válida? Devolve o seq dela em `seq`.
    static bool calValid(uint16_t address, uint8_t &seq)
    {
        if (readWord(address + offsetof(Calibration, magic)) != CAL_MAGIC ||
            eeprom_read_byte((const uint8_t *)(address + offsetof(Calibration, version))) != CAL_VERSION ||
            readWord(address + offsetof(Calibration, crc)) != checksumEeprom(address, sizeof(Calibration)))
            return false;
        seq = eeprom_read_byte((const uint8_t *)(address + offsetof(Calibration, seq)));
        return true;
    }

    static bool loadSettings()
    {
        eeprom_read_block(&settings, (const void *)SETTINGS_ADDRESS, sizeof(settings));
        return settings.magic == MAGIC && settings.version == VERSION &&
               settings.crc == checksum(&settings, sizeof(settings));
    }

    void load()
    {
        uint8_t seqA = 0, seqB = 0;
        bool validA = calValid(CAL_A_ADDRESS, seqA);
        bool validB = calValid(CAL_B_ADDRESS, seqB);
        bool validSettings = loadSettings();

        if (validA || validB)
        {
            // das duas válidas, a gravada por último (seq maior, contando a volta do contador)
            bool useB = validB && (!validA || (int8_t)(seqB - seqA) > 0);
            eeprom_read_block(&cal, (const void *)(useB ? CAL_B_ADDRESS : CAL_A_ADDRESS), sizeof(cal));
            if (!validA || !validB)
                request(validA ? (1 << JOB_CAL_B) : (1 << JOB_CAL_A)); // refaz a cópia estragada
        }
        else if (!validSettings && loadV7())
        {
            // primeira partida depois da atualização: grava no formato novo (a cópia A da
            // calibração primeiro, depois a B e as configurações). Só no primeiro segundo, até a
            // cópia A ficar pronta, uma queda de energia perderia a calibração.
            saveCalibration();
            save();
            return;
        }
        else
            calibrationDefaults();

        if (!validSettings)
            settingsDefaults();
    }
}

// ---------------------------------------------------------------------------
// Horas ligado. O contador é gravado em rodízio em SLOTS posições da EEPROM
// para dividir o desgaste (uma gravação a cada SAVE_PERIOD_MIN minutos).
// ---------------------------------------------------------------------------

namespace Store
{
    void savePoh(uint16_t address, const void *data, uint16_t size);
}

namespace Poh
{
    struct Slot
    {
        uint32_t minutes;
        uint8_t check; // soma dos bytes de `minutes`, invertida
    };

    static const uint8_t SLOTS = 8;
    static const uint8_t SAVE_PERIOD_MIN = 15;
    static const uint16_t EEPROM_ADDRESS = 768;

    static uint32_t total = 0;
    static uint8_t nextSlot = 0;
    static uint32_t lastMinute = 0;
    static Slot saving; // o que está sendo gravado (Store::poll lê daqui)

    static uint8_t check(uint32_t value)
    {
        uint8_t sum = 0;
        for (uint8_t i = 0; i < 4; i++)
            sum += (uint8_t)(value >> (8 * i));
        return ~sum;
    }

    void load()
    {
        total = 0;
        nextSlot = 0;
        for (uint8_t i = 0; i < SLOTS; i++)
        {
            Slot slot;
            eeprom_read_block(&slot, (const void *)(EEPROM_ADDRESS + i * sizeof(Slot)), sizeof(slot));
            if (slot.check == check(slot.minutes) && slot.minutes >= total)
            {
                total = slot.minutes;
                nextSlot = (i + 1) % SLOTS;
            }
        }
    }

    void tick(uint32_t now)
    {
        if (now - lastMinute < 60000UL)
            return;
        lastMinute += 60000UL;
        total++;
        if (total % SAVE_PERIOD_MIN == 0)
        {
            saving = {total, check(total)};
            Store::savePoh(EEPROM_ADDRESS + nextSlot * sizeof(Slot), &saving, sizeof(saving));
            nextSlot = (nextSlot + 1) % SLOTS;
        }
    }

    uint32_t minutes()
    {
        return total;
    }
}
