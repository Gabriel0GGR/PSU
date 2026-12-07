#include "ui.h"
#include "adc.h"
#include "config.h"
#include "control.h"
#include "display.h"
#include "program.h"
#include "store.h"

namespace Ui
{
    enum State : uint8_t
    {
        SPLASH,
        MAIN,
        SET_INTRO,
        SET,
        SET_DONE,
        MENU,
        CONTRAST,
        POH,
        PROG_CHANNEL,
        PROG_MODE,
        PROG_TARGET,
        PROG_SHAPE,
        PROG_PARAMS,
        PROG_STEP,
        PROG_REPEAT,
        OCP_MODE,
        OCP_DELAY,
        OCP_TRIP,
        CAL_MENU,
        CAL_RESET,
        CAL_LIMITS,
        ADC_NOISE,
        CALV_INTRO,
        CALV_SETTLE,
        CALV_ENTRY,
        CALI_NOLOAD,
        CALI_CM,
        CALI_CONNECT,
        CALI_SETTLE,
        CALI_ENTRY,
        MESSAGE
    };

    static State state = SPLASH;
    static State afterMessage = MAIN;
    static uint32_t stateSince = 0;
    static uint32_t messageTime = 0;
    static uint32_t lastDraw = 0;
    static uint32_t nowMs = 0;

    // Tela principal: valores ajustados (SHOW) ou medidos (POWER)
    static bool showMeasured = false;
    static uint8_t contrast;

    static void enter(State next);

    // -----------------------------------------------------------------------
    // Utilidades de texto
    // -----------------------------------------------------------------------

    /// Escreve `value` com casas fixas: `intDigits` dígitos, ponto, `fracDigits` dígitos.
    static void formatFixed(char *dst, uint16_t value, uint8_t intDigits, uint8_t fracDigits)
    {
        for (uint8_t i = intDigits + fracDigits; i-- > 0;)
        {
            dst[i < intDigits ? i : i + 1] = '0' + value % 10;
            value /= 10;
        }
        dst[intDigits] = '.';
    }

    static void message_P(PGM_P line0, PGM_P line1, uint16_t milliseconds, State next)
    {
        Display::cursor(Display::CURSOR_OFF);
        Display::line_P(0, line0);
        Display::line_P(1, line1);
        afterMessage = next;
        messageTime = milliseconds;
        state = MESSAGE;
        stateSince = nowMs;
    }

    // -----------------------------------------------------------------------
    // Entrada numérica: uma sequência de dígitos em posições fixas da tela.
    // Cada posição é um endereço do LCD (0x00.. linha 0, 0x40.. linha 1).
    // -----------------------------------------------------------------------

    static const uint8_t EMPTY = 0xFF;
    static const uint8_t ENTRY_MAX = 16;
    static uint8_t entry[ENTRY_MAX];
    static uint8_t entryPos, entryCount;
    static const uint8_t *entryMap;

    static const uint8_t MAP_SET[16] PROGMEM = {
        0x03, 0x04, 0x06, 0x07, 0x0A, 0x0B, 0x0D, 0x0E,  // V +__.__ -__.__
        0x43, 0x45, 0x46, 0x47, 0x4A, 0x4C, 0x4D, 0x4E}; // I +_.___ -_.___
    // Lo__.__ Hi__.__V / T___._s      e      Lo_.___ Hi_.___A / T___._s
    static const uint8_t MAP_PARAMS_V[12] PROGMEM = {
        0x02, 0x03, 0x05, 0x06, 0x0A, 0x0B, 0x0D, 0x0E, 0x41, 0x42, 0x43, 0x45};
    static const uint8_t MAP_PARAMS_I[12] PROGMEM = {
        0x02, 0x04, 0x05, 0x06, 0x0A, 0x0C, 0x0D, 0x0E, 0x41, 0x42, 0x43, 0x45};
    // S1/8 __.__V / T___._s           e      S1/8 _.___A / T___._s
    static const uint8_t MAP_STEP_V[8] PROGMEM = {0x05, 0x06, 0x08, 0x09, 0x41, 0x42, 0x43, 0x45};
    static const uint8_t MAP_STEP_I[8] PROGMEM = {0x05, 0x07, 0x08, 0x09, 0x41, 0x42, 0x43, 0x45};
    static const uint8_t MAP_OCP_DELAY[3] PROGMEM = {0x42, 0x44, 0x45};          // T _.__ s
    static const uint8_t MAP_CAL_V[5] PROGMEM = {0x44, 0x45, 0x47, 0x48, 0x49}; // DMM:__.___V
    static const uint8_t MAP_CAL_I[4] PROGMEM = {0x45, 0x47, 0x48, 0x49};       // DMM: _.___A
    static const uint8_t MAP_LIMITS[12] PROGMEM = {
        0x01, 0x02, 0x04, 0x05,  // Vmin DD.DD   (V00.00-48.00 #ok)
        0x07, 0x08, 0x0A, 0x0B,  // Vmax DD.DD
        0x45, 0x47, 0x48, 0x49}; // Imax D.DDD A

    static void entryGoto(uint8_t index)
    {
        if (index >= entryCount)
            index = entryCount - 1;
        uint8_t address = pgm_read_byte(entryMap + index);
        Display::setCursor(address >> 6, address & 0x3F);
    }

    static void entryStart(const uint8_t *map, uint8_t count)
    {
        entryMap = map;
        entryCount = count;
        entryPos = 0;
        memset(entry, EMPTY, sizeof(entry));
        entryGoto(0);
        Display::cursor(Display::CURSOR_BLINK);
    }

    static void entryPut(uint8_t digit)
    {
        if (entryPos >= entryCount)
            return;
        entryGoto(entryPos);
        Display::write('0' + digit);
        entry[entryPos++] = digit;
        entryGoto(entryPos);
    }

    static void entryBackspace()
    {
        if (entryPos == 0)
            return;
        entry[--entryPos] = EMPTY;
        entryGoto(entryPos);
        Display::write('_');
        entryGoto(entryPos);
    }

    /// Valor de um campo de `count` dígitos a partir de `first`.
    /// Dígitos não digitados valem zero. Retorna false se o campo está vazio.
    static bool entryValue(uint8_t first, uint8_t count, uint32_t &value)
    {
        bool any = false;
        value = 0;
        for (uint8_t i = first; i < first + count; i++)
        {
            value *= 10;
            if (entry[i] != EMPTY)
            {
                value += entry[i];
                any = true;
            }
        }
        return any;
    }

    // -----------------------------------------------------------------------
    // Tela principal
    // -----------------------------------------------------------------------

    /// Modelo do SET preenchido: "V +12.00 -09.00" / "I +1.000 -0.500" (usado no SHOW e no
    /// resumo do SET).
    /// mark: 0 nada; 1 asterisco no fim da linha da tensão (CV); 2 no fim da linha da corrente (CC)
    static void drawSetLayout(const uint16_t *mv, const uint16_t *ma, uint8_t mark = 0)
    {
        char text[Display::COLS + 1];
        strcpy_P(text, PSTR("V +00.00 -00.00 "));
        formatFixed(text + 3, mv[0] / 10, 2, 2);
        formatFixed(text + 10, mv[1] / 10, 2, 2);
        if (mark == 1)
            text[15] = '*';
        Display::line(0, text);
        strcpy_P(text, PSTR("I +0.000 -0.000 "));
        formatFixed(text + 3, ma[0], 1, 3);
        formatFixed(text + 10, ma[1], 1, 3);
        if (mark == 2)
            text[15] = '*';
        Display::line(1, text);
    }

    static void drawMain()
    {
        // SHOW e POWER usam o modelo do SET: SHOW mostra o ajustado (com programa no tempo,
        // o valor do instante) e POWER o medido na saída
        uint16_t mv[Config::CHANNELS], ma[Config::CHANNELS];
        for (uint8_t c = 0; c < Config::CHANNELS; c++)
        {
            uint16_t millivolts, milliamps;
            Meter::averaged(c, millivolts, milliamps);   // média desde a última tela
            uint16_t fineMv, fineMa;
            if (Meter::fine(c, fineMv, fineMa))          // leitura de 14 bits (256 conversões)
            {
                millivolts = fineMv;
                milliamps = fineMa;
            }
            if (showMeasured)
            {
                mv[c] = min((uint32_t)millivolts + 5, (uint32_t)99990);   // arredonda em 10 mV
                ma[c] = min(milliamps, (uint16_t)9999);
            }
            else
            {
                mv[c] = Program::voltage(c);
                ma[c] = Program::current(c);
            }
        }
        // POWER: asterisco na linha V em CV, na linha I se alguma saída limita a corrente
        uint8_t mark = 0;
        if (showMeasured)
        {
            mark = 1;
            for (uint8_t c = 0; c < Config::CHANNELS; c++)
                if (Control::mode(c) == Control::CC)
                    mark = 2;
        }
        drawSetLayout(mv, ma, mark);
    }

    // -----------------------------------------------------------------------
    // Menu SET
    // -----------------------------------------------------------------------

    /// Aplica os campos digitados. Um campo vazio copia o da outra saída;
    /// se os dois estão vazios, o valor anterior é mantido.
    /// Tensão: campo não digitado copia a outra saída; as duas sem digitar dão
    /// o padrão (5,00 V). Valor digitado (inclusive 0) fica entre Vmin e Vmax,
    /// ou seja, digitar 0 dá a tensão mínima configurada na calibração.
    static void applyVoltage(uint16_t *target)
    {
        uint32_t v[2];
        bool has[2] = {entryValue(0, 4, v[0]), entryValue(4, 4, v[1])};
        for (uint8_t c = 0; c < 2; c++)
        {
            uint32_t mv;
            if (has[c])
                mv = v[c] * 10;
            else if (has[1 - c])
                mv = v[1 - c] * 10;
            else
                mv = Config::SET_DEFAULT_V_MV;
            target[c] = (uint16_t)constrain(mv, (uint32_t)Store::cal.vMin, (uint32_t)Store::cal.vMax);
        }
    }

    /// Corrente: regra do código original (storage(32)): campo não digitado vale zero;
    /// as duas saídas em zero recebem o padrão, uma só em zero copia a outra.
    static void applyPair(uint8_t first, uint16_t scale, uint16_t standard, uint16_t limit, uint16_t *target)
    {
        uint32_t v[2];
        entryValue(first, 4, v[0]);
        entryValue(first + 4, 4, v[1]);
        v[0] *= scale;
        v[1] *= scale;
        if (v[0] == 0 && v[1] == 0)
            v[0] = v[1] = standard;
        else if (v[1] == 0)
            v[1] = v[0];
        else if (v[0] == 0)
            v[0] = v[1];
        for (uint8_t c = 0; c < 2; c++)
            target[c] = (uint16_t)min(v[c], (uint32_t)limit);
    }

    /// Como no original: os valores finais aparecem no próprio modelo do SET
    /// (cursor desligado) e depois a tela vai para o SHOW.
    static void confirmSet()
    {
        Settings &st = Store::settings;
        applyVoltage(st.setV);                                         // DD.DD V -> mV
        applyPair(8, 1, Config::SET_DEFAULT_I_MA, Store::cal.iMax, st.setI);  // D.DDD A -> mA
        Store::save();
        Display::cursor(Display::CURSOR_OFF);
        drawSetLayout(st.setV, st.setI);
        showMeasured = false;
        state = SET_DONE;
        stateSince = nowMs;
    }

    static void keySet(char key)
    {
        if (key >= '0' && key <= '9')
        {
            entryPut(key - '0');
            if (entryPos == entryCount)
                confirmSet();
        }
        else if (key == '*')
            entryBackspace();
        else if (key == '#')
            confirmSet();
        else if (key == 'D') // troca de linha: tensão <-> corrente
        {
            entryPos = entryPos < 8 ? 8 : 0;
            entryGoto(entryPos);
        }
        else if (key == 'A') // A recomeça o SET (como no original)
            enter(SET_INTRO);
        else if (key == 'B') // SHOW: grava o que foi digitado e mostra
            confirmSet();
    }

    // -----------------------------------------------------------------------
    // Programas no tempo (forma de onda, rampa, lista de passos)
    // O programa é montado em `edit` e só é gravado no fim.
    // -----------------------------------------------------------------------

    static uint8_t progChannel, progStep;
    static ProgramData edit;

    static bool editIsVoltage()
    {
        return edit.target == ProgramData::VOLTAGE;
    }

    /// Converte um campo de 4 dígitos (DD.DD V ou D.DDD A) para mV / mA, com limite.
    static bool entryQuantity(uint8_t first, uint16_t &result)
    {
        uint32_t value;
        if (!entryValue(first, 4, value))
            return false;
        if (editIsVoltage())
            result = (uint16_t)constrain(value * 10, (uint32_t)Store::cal.vMin, (uint32_t)Store::cal.vMax);
        else
            result = (uint16_t)min(value, (uint32_t)Store::cal.iMax);
        return true;
    }

    /// Campo de tempo SSS.S s, em décimos de segundo (mínimo 0,1 s).
    static bool entryTime(uint8_t first, uint16_t &result)
    {
        uint32_t value;
        if (!entryValue(first, 4, value))
            return false;
        result = (uint16_t)max(value, (uint32_t)1);
        return true;
    }

    static void progCommit()
    {
        Store::settings.program[progChannel] = edit;
        Store::save();
        showMeasured = Control::outputOn();
        message_P(PSTR("Program saved"), PSTR("POWER starts it"), 1500, MAIN);
    }

    static void progParamsConfirm()
    {
        // Campo vazio mantém o valor que o programa já tinha
        entryQuantity(0, edit.low);
        entryQuantity(4, edit.high);
        entryTime(8, edit.period);
        if (edit.mode == ProgramData::WAVE && edit.low > edit.high)
        {
            uint16_t swap = edit.low;
            edit.low = edit.high;
            edit.high = swap;
        }
        progCommit();
    }

    static void progStepConfirm()
    {
        uint16_t value;
        if (!entryQuantity(0, value))
        {
            // Passo vazio encerra a lista (ou cancela, se ela está vazia)
            if (progStep == 0)
                enter(MAIN);
            else
                enter(PROG_REPEAT);
            return;
        }
        uint16_t time = progStep ? edit.list[progStep - 1].time : 10;
        entryTime(4, time);
        edit.list[progStep].value = value;
        edit.list[progStep].time = time;
        edit.steps = ++progStep;
        enter(progStep < LIST_MAX_STEPS ? PROG_STEP : PROG_REPEAT);
    }

    static void keyProgram(char key)
    {
        if (key == 'B' || (key == '*' && state != PROG_PARAMS && state != PROG_STEP))
        {
            enter(MAIN); // cancela sem gravar
            return;
        }

        switch (state)
        {
        case PROG_CHANNEL:
            if (key == '1' || key == '2')
            {
                progChannel = key - '1';
                edit = Store::settings.program[progChannel];
                enter(PROG_MODE);
            }
            break;

        case PROG_MODE:
            if (key == '1')
            {
                edit.mode = ProgramData::DC;
                Store::settings.program[progChannel] = edit;
                Store::save();
                showMeasured = Control::outputOn();
                message_P(PSTR("Program off"), PSTR("fixed output"), 1500, MAIN);
            }
            else if (key >= '2' && key <= '4')
            {
                edit.mode = key - '1'; // 2 = WAVE, 3 = RAMP, 4 = LIST
                enter(PROG_TARGET);
            }
            break;

        case PROG_TARGET:
            if (key == '1' || key == '2')
            {
                uint8_t target = key - '1';
                if (target != edit.target || Store::settings.program[progChannel].mode == ProgramData::DC)
                {
                    // Ponto de partida: de zero até o valor ajustado no SET
                    edit.low = 0;
                    edit.high = target == ProgramData::VOLTAGE ? Store::settings.setV[progChannel]
                                                                : Store::settings.setI[progChannel];
                }
                edit.target = target;
                if (edit.mode == ProgramData::WAVE)
                    enter(PROG_SHAPE);
                else if (edit.mode == ProgramData::RAMP)
                    enter(PROG_PARAMS);
                else
                {
                    progStep = 0;
                    edit.steps = 0;
                    enter(PROG_STEP);
                }
            }
            break;

        case PROG_SHAPE:
            if (key >= '1' && key <= '4')
            {
                edit.shape = key - '1';
                enter(PROG_PARAMS);
            }
            break;

        case PROG_PARAMS:
        case PROG_STEP:
            if (key >= '0' && key <= '9')
            {
                entryPut(key - '0');
                if (entryPos < entryCount)
                    break;
                key = '#'; // último dígito confirma
            }
            if (key == '*')
                entryBackspace();
            else if (key == 'D') // pula para o próximo campo
            {
                entryPos = (entryPos / 4 + 1) * 4;
                if (entryPos >= entryCount)
                    entryPos = 0;
                entryGoto(entryPos);
            }
            else if (key == '#')
            {
                if (state == PROG_PARAMS)
                    progParamsConfirm();
                else
                    progStepConfirm();
            }
            break;

        case PROG_REPEAT:
            if (key == '0' || key == '1')
            {
                edit.repeat = key - '0';
                progCommit();
            }
            break;

        default:
            break;
        }
    }

    static void drawProgramEntry()
    {
        char text[Display::COLS + 1];
        if (state == PROG_PARAMS)
        {
            // Rampa vai de St (início) a En (fim); onda oscila entre Lo e Hi
            bool ramp = edit.mode == ProgramData::RAMP;
            strcpy_P(text, editIsVoltage() ? PSTR("Lo__.__ Hi__.__V") : PSTR("Lo_.___ Hi_.___A"));
            if (ramp)
            {
                text[0] = 'S';
                text[1] = 't';
                text[8] = 'E';
                text[9] = 'n';
            }
            Display::line(0, text);
            Display::line_P(1, PSTR("T___._s     #:ok"));
            entryStart(editIsVoltage() ? MAP_PARAMS_V : MAP_PARAMS_I, 12);
        }
        else
        {
            strcpy_P(text, editIsVoltage() ? PSTR("S0/0 __.__V") : PSTR("S0/0 _.___A"));
            text[1] = '1' + progStep;
            text[3] = '0' + LIST_MAX_STEPS;
            Display::line(0, text);
            Display::line_P(1, PSTR("T___._s  #:next"));
            entryStart(editIsVoltage() ? MAP_STEP_V : MAP_STEP_I, 8);
        }
    }

    // -----------------------------------------------------------------------
    // Proteção de sobrecorrente: cada saída só limita (CC) ou desliga (OCP).
    // O desarme fica travado até apertar POWER de novo.
    // -----------------------------------------------------------------------

    static uint8_t ocpEdit[Config::CHANNELS];

    static void drawOcpMode()
    {
        char text[Display::COLS + 1];
        strcpy_P(text, PSTR("+:     -:       "));
        for (uint8_t c = 0; c < Config::CHANNELS; c++)
            strcpy_P(text + 2 + 7 * c, ocpEdit[c] ? PSTR("OCP") : PSTR("CC "));
        text[5] = ' ';
        Display::line(0, text);
    }

    static void drawOcpDelay()
    {
        char text[Display::COLS + 1];
        strcpy_P(text, PSTR("OCP delay 0.00s"));
        formatFixed(text + 10, Store::settings.ocpDelay / 10, 1, 2);
        Display::line(0, text);
        Display::line_P(1, PSTR("T _.__s  #:save"));
        entryStart(MAP_OCP_DELAY, 3);
    }

    static void confirmOcp()
    {
        Settings &st = Store::settings;
        uint32_t value;
        if (entryValue(0, 3, value))
            st.ocpDelay = (uint16_t)min(value * 10, (uint32_t)Config::OCP_DELAY_MAX_MS);
        for (uint8_t c = 0; c < Config::CHANNELS; c++)
            st.ocp[c] = ocpEdit[c];
        Store::save();
        message_P(PSTR("Protection"), PSTR("saved"), 1500, MENU);
    }

    static void keyOcp(char key)
    {
        if (state == OCP_MODE)
        {
            if (key == '1' || key == '2')
            {
                ocpEdit[key - '1'] ^= 1;
                drawOcpMode();
            }
            else if (key == '#')
                enter(OCP_DELAY);
            else if (key == '*' || key == 'B' || key == 'D')
                enter(MENU); // sem gravar
            return;
        }
        // OCP_DELAY
        if (key >= '0' && key <= '9')
        {
            entryPut(key - '0');
            if (entryPos == entryCount)
                confirmOcp();
        }
        else if (key == '#')
            confirmOcp();
        else if (key == '*')
        {
            if (entryPos == 0)
                enter(OCP_MODE);
            else
                entryBackspace();
        }
        else if (key == 'B' || key == 'D')
            enter(MENU);
    }

    /// "OCP trip: + -" / "step 3   C:on" (passo da lista em que desarmou)
    static void drawOcpTrip()
    {
        char text[Display::COLS + 1];
        uint8_t mask = Control::tripped();
        strcpy_P(text, PSTR("OCP trip:      "));
        if (mask & 1)
            text[10] = '+';
        if (mask & 2)
            text[12] = '-';
        Display::line(0, text);
        uint8_t step = 0;
        for (uint8_t c = 0; c < Config::CHANNELS; c++)
            if ((mask >> c) & 1 && Control::tripStep(c))
                step = Control::tripStep(c);
        if (step)
        {
            strcpy_P(text, PSTR("step 0   C:on"));
            text[5] = '0' + step;
            Display::line(1, text);
        }
        else
            Display::line_P(1, PSTR("C:power on again"));
    }

    // -----------------------------------------------------------------------
    // Contraste e horas ligado
    // -----------------------------------------------------------------------

    static void drawContrast()
    {
        char text[Display::COLS + 1] = "Contrast     ";
        text[13] = '0' + contrast / 100;
        text[14] = '0' + (contrast / 10) % 10;
        text[15] = '0' + contrast % 10;
        text[16] = 0;
        Display::line(0, text);
    }

    static void keyContrast(char key)
    {
        int16_t value = contrast;
        switch (key)
        {
        case '1': value -= 1; break;
        case '3': value += 1; break;
        case '4': value -= 10; break;
        case '6': value += 10; break;
        case '#':
            Store::settings.contrast = contrast;
            Store::save();
            enter(MENU);
            return;
        case '*':
        case 'D':
            contrast = Store::settings.contrast;
            OCR2A = contrast;
            enter(MENU);
            return;
        default:
            return;
        }
        contrast = (uint8_t)constrain(value, 0, 255);
        OCR2A = contrast; // mostra o efeito na hora; só grava com '#'
        drawContrast();
    }

    static void drawPoh()
    {
        uint32_t minutes = Poh::minutes();
        char number[11];
        ultoa(minutes / 60, number, 10);
        char text[Display::COLS + 1];
        memset(text, ' ', Display::COLS);
        text[Display::COLS] = 0;
        uint8_t length = strlen(number);
        memcpy(text + 11 - length, number, length);
        text[11] = '.';
        text[12] = '0' + (minutes % 60) / 6;
        text[14] = 'h';
        Display::line_P(0, PSTR("Power-on hours"));
        Display::line(1, text);
    }

    // -----------------------------------------------------------------------
    // Calibração
    //
    // Tensão: a saída é levada em malha aberta a CAL_POINTS tensões. Em cada
    // uma o usuário digita o valor lido num multímetro; o firmware guarda a
    // média das duas escalas do ADC e o duty usado. O resultado são tabelas
    // interpoladas por trechos, que corrigem ganho, offset e não linearidade.
    //
    // Corrente: primeiro SEM carga, a saída vai a ~5 V e ~40 V e mede a "corrente
    // fantasma" de modo comum (descasamento dos divisores dos dois lados do shunt),
    // que cresce com a tensão: dá o zero e a inclinação (Calibration::curSlope). Depois
    // COM carga, um ponto lido num amperímetro em série dá o ganho.
    // -----------------------------------------------------------------------

    static const uint8_t CAL_POINTS = 6;
    static const uint16_t CAL_TARGETS_MV[CAL_POINTS] PROGMEM = {1000, 5000, 10000, 13500, 25000, 40000};
    static const uint16_t CAL_SETTLE_MS = 1500;
    static const uint8_t CAL_BLOCK_FRAMES = 64; // ~0,5 s de média

    static uint8_t calChannel, calStep;
    static uint16_t calRaw15[CAL_POINTS], calRaw50[CAL_POINTS], calMv[CAL_POINTS], calDuty[CAL_POINTS];
    static bool calUsed[CAL_POINTS];
    static uint16_t calZero;                 // leitura de corrente zero, já sem o modo comum
    static int16_t calSlope;                 // contagens por volt x 256
    static const uint16_t CAL_CM_MV[2] PROGMEM = {5000, 40000};
    static uint16_t calCmRaw[2], calCmMv[2];
    static bool calSettled;

    // Média em blocos das leituras do canal em calibração: V15, V50, I
    static uint32_t accum[3];
    static uint8_t accumCount;
    static uint16_t block[3];
    static bool blockValid;

    static void restartAveraging()
    {
        accum[0] = accum[1] = accum[2] = 0;
        accumCount = 0;
        blockValid = false;
    }

    void onFrame()
    {
        if (state < CALV_SETTLE || state > CALI_ENTRY)
            return;
        accum[0] += Adc::raw(Config::ADC_CH_V15 + calChannel);
        accum[1] += Adc::raw(Config::ADC_CH_V50 + calChannel);
        accum[2] += Adc::raw(Config::ADC_CH_I + calChannel);
        if (++accumCount == CAL_BLOCK_FRAMES)
        {
            for (uint8_t i = 0; i < 3; i++)
                block[i] = (accum[i] + CAL_BLOCK_FRAMES / 2) / CAL_BLOCK_FRAMES;
            accum[0] = accum[1] = accum[2] = 0;
            accumCount = 0;
            blockValid = true;
        }
    }

    static char calSign()
    {
        return calChannel == 0 ? '+' : '-';
    }

    static void calAbort()
    {
        Control::setOutput(false);
        enter(CAL_MENU);
    }

    static void calVoltageStep(uint8_t step)
    {
        calStep = step;
        uint16_t target = pgm_read_word(&CAL_TARGETS_MV[step]);
        calDuty[step] = Store::cal.dac[calChannel].interpolate(target);
        Control::calOpenLoop(calChannel, calDuty[step]);
        enter(CALV_SETTLE);
    }

    static void calVoltageFinish()
    {
        Control::setOutput(false);
        CalTable v15, v50, dac;
        v15.n = v50.n = dac.n = 0;
        memset(v15.p, 0, sizeof(v15.p));
        memset(v50.p, 0, sizeof(v50.p));
        memset(dac.p, 0, sizeof(dac.p));
        for (uint8_t i = 0; i < CAL_POINTS; i++)
        {
            if (!calUsed[i])
                continue;
            if (calRaw15[i] < Config::ADC_V15_SATURATION)
                v15.add(calRaw15[i], calMv[i]);
            v50.add(calRaw50[i], calMv[i]);
            dac.add(calMv[i], calDuty[i]);
        }
        if (v15.n < 2 || v50.n < 2 || dac.n < 2)
        {
            message_P(PSTR("Cal failed"), PSTR("nothing saved"), 2500, CAL_MENU);
            return;
        }
        Store::cal.v15[calChannel] = v15;
        Store::cal.v50[calChannel] = v50;
        Store::cal.dac[calChannel] = dac;
        Store::saveCalibration();
        message_P(PSTR("Voltage cal"), PSTR("saved"), 2000, CAL_MENU);
    }

    static void keyCalVoltageEntry(char key)
    {
        if (key >= '0' && key <= '9')
            entryPut(key - '0');
        else if (key == '*')
            entryBackspace();
        else if (key == '#')
        {
            uint32_t millivolts;
            calUsed[calStep] = false;
            if (entryValue(0, 5, millivolts)) // vazio = pula este ponto
            {
                if (millivolts > 60000UL)
                {
                    enter(CALV_ENTRY); // valor absurdo: digita de novo
                    return;
                }
                calUsed[calStep] = true;
                calRaw15[calStep] = block[0];
                calRaw50[calStep] = block[1];
                calMv[calStep] = (uint16_t)millivolts;
            }
            if (calStep + 1 < CAL_POINTS)
                calVoltageStep(calStep + 1);
            else
                calVoltageFinish();
        }
        else if (key == 'D' || key == 'C')
            calAbort();
    }

    static void calCmStep(uint8_t step)
    {
        calStep = step;
        uint16_t target = pgm_read_word(&CAL_CM_MV[step]);
        if (target > Store::cal.vMax)
            target = Store::cal.vMax;
        Control::calOpenLoop(calChannel, Store::cal.dac[calChannel].interpolate(target));
        enter(CALI_CM);
    }

    static int32_t cmCorrection(int16_t slope, uint16_t millivolts)
    {
        return (int32_t)slope * millivolts / 256000L;
    }

    /// Fim da parte sem carga: zero e inclinação do modo comum; segue para a carga.
    static void calCmFinish()
    {
        Control::setOutput(false);
        if (calCmRaw[0] == 0 || calCmRaw[1] == 0)
        {
            // ADC em zero: o offset de C+/C- (R84/R85) não cobriu o erro de modo comum. Não há
            // trimpot: é defeito (offset ausente ou rede do shunt fora da tolerância)
            message_P(PSTR("I zero below 0"), PSTR("check R84/R85"), 3000, CAL_MENU);
            return;
        }
        int32_t dv = (int32_t)calCmMv[1] - calCmMv[0];
        if (dv < 5000)
        {
            message_P(PSTR("Cal failed"), PSTR("Vmax too low"), 2500, CAL_MENU);
            return;
        }
        int32_t slope = ((int32_t)calCmRaw[1] - calCmRaw[0]) * 256000L / dv;
        slope = constrain(slope, -32767L, 32767L);
        calSlope = (int16_t)slope;
        int32_t zero = (int32_t)calCmRaw[0] - cmCorrection(calSlope, calCmMv[0]);
        calZero = zero < 0 ? 0 : (uint16_t)zero;
        enter(CALI_CONNECT);
    }

    static void keyCalCurrentEntry(char key)
    {
        if (key >= '0' && key <= '9')
            entryPut(key - '0');
        else if (key == '*')
            entryBackspace();
        else if (key == '#')
        {
            uint32_t milliamps;
            bool ok = entryValue(0, 4, milliamps);
            uint16_t millivolts = Store::cal.v50[calChannel].interpolate(block[1]);
            int32_t corrected = (int32_t)block[2] - cmCorrection(calSlope, millivolts);
            uint16_t raw = corrected < 0 ? 0 : (uint16_t)corrected;
            Control::setOutput(false);
            CalTable table;
            table.n = 0;
            memset(table.p, 0, sizeof(table.p));
            // Exige um ponto de carga bem acima do zero para o ganho ser confiável
            if (ok && milliamps >= 100 && raw >= calZero + 160U)
            {
                table.add(calZero, 0);
                table.add(raw, (uint16_t)milliamps);
            }
            if (table.n < 2)
            {
                message_P(PSTR("Cal failed"), PSTR("nothing saved"), 2500, CAL_MENU);
                return;
            }
            Store::cal.cur[calChannel] = table;
            Store::cal.curSlope[calChannel] = calSlope;
            Store::saveCalibration();
            message_P(PSTR("Current cal"), PSTR("saved"), 2000, CAL_MENU);
        }
        else if (key == 'D' || key == 'C')
            calAbort();
    }

    static void calHeader(PGM_P rest)
    {
        // "V+ ..." ou "I- ...": o primeiro caractere vem de `rest`
        Display::line_P(0, rest);
        Display::setCursor(0, 1);
        Display::write(calSign());
    }

    static void drawCalVoltageStep()
    {
        // "V+ 3/6   ~10.0V"
        char text[Display::COLS + 1] = "V  0/0   ~00.0V";
        uint16_t target = pgm_read_word(&CAL_TARGETS_MV[calStep]);
        text[1] = calSign();
        text[3] = '1' + calStep;
        text[5] = '0' + CAL_POINTS;
        formatFixed(text + 10, target / 100, 2, 1);
        if (text[10] == '0')
            text[10] = ' ';
        Display::line(0, text);
    }

    // -----------------------------------------------------------------------
    // Limites (CAL -> 6): tensão e corrente máximas aceitas no SET e nos programas
    // -----------------------------------------------------------------------

    static void drawLimits()
    {
        // V00.00-48.00 #ok  ->  Vmin-Vmax ;  Imax 2.800A *esc
        char text[Display::COLS + 1];
        strcpy_P(text, PSTR("V00.00-00.00 #ok"));
        formatFixed(text + 1, Store::cal.vMin / 10, 2, 2);
        formatFixed(text + 7, Store::cal.vMax / 10, 2, 2);
        Display::line(0, text);
        strcpy_P(text, PSTR("Imax 0.000A *esc"));
        formatFixed(text + 5, Store::cal.iMax, 1, 3);
        Display::line(1, text);
        entryStart(MAP_LIMITS, 12);
    }

    static void confirmLimits()
    {
        // campo vazio mantém o valor atual
        uint32_t lo, hi, i;
        if (!entryValue(0, 4, lo))
            lo = Store::cal.vMin / 10;
        if (!entryValue(4, 4, hi))
            hi = Store::cal.vMax / 10;
        if (!entryValue(8, 4, i))
            i = Store::cal.iMax;
        Store::setLimits((uint16_t)(lo * 10), (uint16_t)min(hi * 10, 65535UL), (uint16_t)min(i, 65535UL));
        Store::saveCalibration(); // limites
        Store::save();            // valores ajustados e programas, postos dentro dos limites
        char text[Display::COLS + 1];
        strcpy_P(text, PSTR("Saved  I<0.000A"));
        formatFixed(text + 9, Store::cal.iMax, 1, 3);
        Display::cursor(Display::CURSOR_OFF);
        Display::line(0, text);
        strcpy_P(text, PSTR("V 00.00 a 00.00"));
        formatFixed(text + 2, Store::cal.vMin / 10, 2, 2);
        formatFixed(text + 10, Store::cal.vMax / 10, 2, 2);
        Display::line(1, text);
        afterMessage = CAL_MENU;
        messageTime = 2000;
        state = MESSAGE;
        stateSince = nowMs;
    }

    static void keyLimits(char key)
    {
        if (key >= '0' && key <= '9')
        {
            entryPut(key - '0');
            if (entryPos == entryCount)
                confirmLimits();
        }
        else if (key == '*')
        {
            if (entryPos == 0)
                enter(CAL_MENU);
            else
                entryBackspace();
        }
        else if (key == '#')
            confirmLimits();
        else if (key == 'D') // troca de linha: tensões <-> corrente
        {
            entryPos = entryPos < 8 ? 8 : 0;
            entryGoto(entryPos);
        }
        else if (key == 'B')
            enter(CAL_MENU);
    }

    // -----------------------------------------------------------------------
    // Diagnóstico do ruído do ADC (CAL -> 7): quantos códigos cada entrada varia em ~1 s
    // (maior - menor conversão de 10 bits). Com o sinal parado: 0 = leitura presa, a média de
    // 256 conversões não ganha bits; 1 = pouco (pode ser só a saída cruzando uma transição);
    // 2 ou mais = o ruído natural já serve de dither.
    //   C+1 C-1 A+2 A-1      C = corrente (ADC0/1), A = escala alta (ADC2/3)
    //   B+0 B-0   *:esc      B = escala baixa (ADC4/5)
    // -----------------------------------------------------------------------

    static void drawAdcNoise()
    {
        static const char NAMES[] PROGMEM = "CCAABB";
        char text[Display::COLS + 1];
        for (uint8_t row = 0; row < 2; row++)
        {
            memset(text, ' ', Display::COLS);
            text[Display::COLS] = 0;
            uint8_t first = row ? 4 : 0, count = row ? 2 : 4;
            for (uint8_t k = 0; k < count; k++)
            {
                uint8_t ch = first + k;
                uint16_t s = Adc::spread(ch);
                text[4 * k] = pgm_read_byte(&NAMES[ch]);
                text[4 * k + 1] = (ch & 1) ? '-' : '+';
                text[4 * k + 2] = s > 9 ? '>' : '0' + s;
            }
            if (row)
                memcpy_P(text + 10, PSTR("*:esc"), 5);
            Display::line(row, text);
        }
        Adc::spreadReset();
    }

    // -----------------------------------------------------------------------
    // Máquina de estados
    // -----------------------------------------------------------------------

    static void enter(State next)
    {
        state = next;
        stateSince = nowMs;
        lastDraw = nowMs;
        Display::cursor(Display::CURSOR_OFF);

        switch (next)
        {
        case SPLASH:
            Display::line_P(0, PSTR("  Power Supply"));
            Display::line_P(1, PSTR("Gabriel Devices"));
            break;
        case MAIN:
            drawMain();
            break;
        case SET_INTRO:
            Display::line_P(0, PSTR(" SET VOLTAGE + -"));
            Display::line_P(1, PSTR(" SET CURRENT + -"));
            break;
        case SET_DONE:
            break;
        case SET:
            Display::line_P(0, PSTR("V +__.__ -__.__"));
            Display::line_P(1, PSTR("I +_.___ -_.___"));
            entryStart(MAP_SET, 16);
            break;
        case MENU:
            Display::line_P(0, PSTR("1-CR 2-CAL 3-POH"));
            Display::line_P(1, PSTR("4-PROG 5-OCP *EX"));
            break;
        case PROG_CHANNEL:
            Display::line_P(0, PSTR("Program output"));
            Display::line_P(1, PSTR("1:+  2:-   *:esc"));
            break;
        case PROG_MODE:
            Display::line_P(0, PSTR("1:DC    2:WAVE"));
            Display::line_P(1, PSTR("3:RAMP  4:LIST"));
            break;
        case PROG_TARGET:
            Display::line_P(0, PSTR("Vary what?"));
            Display::line_P(1, PSTR("1:volts  2:amps"));
            break;
        case PROG_SHAPE:
            Display::line_P(0, PSTR("1:SINE  2:TRIANG"));
            Display::line_P(1, PSTR("3:SQUARE 4:SAW"));
            break;
        case PROG_PARAMS:
        case PROG_STEP:
            drawProgramEntry();
            break;
        case PROG_REPEAT:
            Display::line_P(0, PSTR("Repeat the list?"));
            Display::line_P(1, PSTR("1:yes  0:no"));
            break;
        case OCP_MODE:
            drawOcpMode();
            Display::line_P(1, PSTR("1/2:chg  #:next"));
            break;
        case OCP_DELAY:
            drawOcpDelay();
            break;
        case OCP_TRIP:
            drawOcpTrip();
            break;
        case CONTRAST:
            contrast = Store::settings.contrast;
            drawContrast();
            Display::line_P(1, PSTR("4<  >6  #OK *ESC"));
            break;
        case POH:
            drawPoh();
            break;
        case CAL_MENU:
            Display::line_P(0, PSTR("1V+ 2V- 3I+ 4I-"));
            Display::line_P(1, PSTR("5RST 6LIM 7ADC *"));
            break;
        case CAL_LIMITS:
            drawLimits();
            break;
        case ADC_NOISE:
            Adc::spreadReset();
            Display::line_P(0, PSTR("ADC noise, wait"));
            Display::line_P(1, PSTR("(codes)    *:esc"));
            break;
        case CAL_RESET:
            Display::line_P(0, PSTR("Reset all cal?"));
            Display::line_P(1, PSTR("#:yes  *:no"));
            break;
        case CALV_INTRO:
            calHeader(PSTR("V  cal: no load!"));
            Display::line_P(1, PSTR("#:start  *:esc"));
            break;
        case CALV_SETTLE:
            calSettled = false;
            drawCalVoltageStep();
            Display::line_P(1, PSTR("measuring..."));
            break;
        case CALV_ENTRY:
            drawCalVoltageStep();
            Display::line_P(1, PSTR("DMM:__.___V #:ok"));
            entryStart(MAP_CAL_V, 5);
            break;
        case CALI_NOLOAD:
            Control::setOutput(false);
            calHeader(PSTR("I  cal: no load!"));
            Display::line_P(1, PSTR("#:start  *:esc"));
            break;
        case CALI_CM:
        {
            // "I+ no load ~40V"
            calSettled = false;
            char text[Display::COLS + 1];
            strcpy_P(text, PSTR("I  no load ~00V"));
            text[1] = calSign();
            uint16_t target = pgm_read_word(&CAL_CM_MV[calStep]);
            if (target > Store::cal.vMax)
                target = Store::cal.vMax;
            formatFixed(text + 12, target / 1000, 2, 0);
            text[14] = 'V';
            Display::line(0, text);
            Display::line_P(1, PSTR("measuring..."));
            break;
        }
        case CALI_CONNECT:
            calHeader(PSTR("I  load+ammeter"));
            Display::line_P(1, PSTR("#:start  *:esc"));
            break;
        case CALI_SETTLE:
            Control::calVoltageOnly(calChannel);
            calSettled = false;
            calHeader(PSTR("I  cal: load on"));
            Display::line_P(1, PSTR("measuring..."));
            break;
        case CALI_ENTRY:
            calHeader(PSTR("I  cal: load on"));
            Display::line_P(1, PSTR("DMM: _.___A #:ok"));
            entryStart(MAP_CAL_I, 4);
            break;
        case MESSAGE:
            break;
        }
    }

    void init(uint32_t now)
    {
        nowMs = now;
        enter(SPLASH);
    }

    void onKey(char key, uint32_t now)
    {
        nowMs = now;
        if (!key)
            return;

        // POWER funciona em qualquer tela fora da calibração
        if (key == 'C' && state < CALV_INTRO)
        {
            // POWER: liga e passa a mostrar as medidas; desliga e volta aos ajustes
            Control::setOutput(!Control::outputOn());
            showMeasured = Control::outputOn();
            if (state == SPLASH || state == OCP_TRIP)
                enter(MAIN);
            else if (state == MAIN)
                drawMain();
            return;
        }

        switch (state)
        {
        case MESSAGE:
        case SET_DONE:
            break;

        case SET_INTRO:
            // tecla durante a apresentação já vale no modelo
            enter(SET);
            if (key != 'A')
                keySet(key);
            break;

        case SPLASH: // a abertura fica até a primeira tecla (como no original)
        case MAIN:
            if (key == 'A')
                enter(SET_INTRO);
            else if (key == 'B')
            {
                // SHOW: valores ajustados. Com a saída ligada, alterna com as medidas
                showMeasured = state == MAIN && Control::outputOn() && !showMeasured;
                if (state == SPLASH)
                    enter(MAIN);
                else
                    drawMain();
            }
            else if (key == 'D')
                enter(MENU);
            break;

        case SET:
            keySet(key);
            break;

        case MENU:
            if (key == '1')
                enter(CONTRAST);
            else if (key == '2')
                enter(CAL_MENU);
            else if (key == '3')
                enter(POH);
            else if (key == '4')
                enter(PROG_CHANNEL);
            else if (key == '5')
            {
                for (uint8_t c = 0; c < Config::CHANNELS; c++)
                    ocpEdit[c] = Store::settings.ocp[c];
                enter(OCP_MODE);
            }
            else if (key == 'D' || key == '*' || key == 'B')
                enter(MAIN);
            else if (key == 'A')
                enter(SET_INTRO);
            break;

        case CONTRAST:
            keyContrast(key);
            break;

        case PROG_CHANNEL:
        case PROG_MODE:
        case PROG_TARGET:
        case PROG_SHAPE:
        case PROG_PARAMS:
        case PROG_STEP:
        case PROG_REPEAT:
            keyProgram(key);
            break;

        case POH:
            enter(MENU);
            break;

        case OCP_MODE:
        case OCP_DELAY:
            keyOcp(key);
            break;

        case OCP_TRIP: // qualquer tecla tira o aviso; a saída continua desligada
            enter(MAIN);
            break;

        case CAL_MENU:
            if (key >= '1' && key <= '4')
            {
                Control::setOutput(false);
                calChannel = (key == '2' || key == '4') ? 1 : 0;
                enter(key <= '2' ? CALV_INTRO : CALI_NOLOAD);
            }
            else if (key == '5')
                enter(CAL_RESET);
            else if (key == '6')
                enter(CAL_LIMITS);
            else if (key == '7')
                enter(ADC_NOISE);
            else if (key == '*' || key == 'D')
                enter(MENU);
            break;

        case CAL_LIMITS:
            keyLimits(key);
            break;

        case ADC_NOISE:
            if (key == '*' || key == 'D' || key == 'B')
                enter(CAL_MENU);
            break;

        case CAL_RESET:
            if (key == '#')
            {
                Store::resetCalibration();
                Store::saveCalibration();
                message_P(PSTR("Calibration"), PSTR("reset"), 2000, CAL_MENU);
            }
            else if (key == '*' || key == 'D')
                enter(CAL_MENU);
            break;

        case CALV_INTRO:
            if (key == '#')
                calVoltageStep(0);
            else if (key == '*' || key == 'D' || key == 'C')
                calAbort();
            break;

        case CALV_SETTLE:
        case CALI_CM:
        case CALI_SETTLE:
            if (key == '*' || key == 'D' || key == 'C')
                calAbort();
            break;

        case CALI_NOLOAD:
            if (key == '#')
                calCmStep(0);
            else if (key == '*' || key == 'D' || key == 'C')
                calAbort();
            break;

        case CALV_ENTRY:
            keyCalVoltageEntry(key);
            break;

        case CALI_CONNECT:
            if (key == '#')
                enter(CALI_SETTLE);
            else if (key == '*' || key == 'D' || key == 'C')
                calAbort();
            break;

        case CALI_ENTRY:
            keyCalCurrentEntry(key);
            break;
        }
    }

    /// Espera a saída estabilizar e depois um bloco completo de médias.
    static bool measurementReady()
    {
        if (!calSettled)
        {
            if (nowMs - stateSince < CAL_SETTLE_MS)
                return false;
            calSettled = true;
            restartAveraging();
        }
        return blockValid;
    }

    void tick(uint32_t now)
    {
        nowMs = now;
        // Desarme do OCP: o aviso aparece em qualquer tela fora da calibração
        // (que não usa a malha normal e por isso nunca desarma)
        if (state < CALV_INTRO && Control::takeTrip())
        {
            showMeasured = false;
            enter(OCP_TRIP);
        }
        switch (state)
        {
        case SET_INTRO:
            if (now - stateSince >= 1000)
                enter(SET);
            break;
        case SET_DONE:
            if (now - stateSince >= 2000)
                enter(MAIN);
            break;
        case MAIN:
            if (now - lastDraw >= 250)
            {
                lastDraw = now;
                drawMain();
            }
            break;
        case POH:
            if (now - lastDraw >= 1000)
            {
                lastDraw = now;
                drawPoh();
            }
            break;
        case ADC_NOISE:
            if (now - lastDraw >= 1000)
            {
                lastDraw = now;
                drawAdcNoise();
            }
            break;
        case MESSAGE:
            if (now - stateSince >= messageTime)
                enter(afterMessage);
            break;
        case CALV_SETTLE:
            if (measurementReady())
                enter(CALV_ENTRY);
            break;
        case CALI_CM:
            if (measurementReady())
            {
                calCmRaw[calStep] = block[2];
                calCmMv[calStep] = Store::cal.v50[calChannel].interpolate(block[1]);
                if (calStep == 0)
                    calCmStep(1);
                else
                    calCmFinish();
            }
            break;
        case CALI_SETTLE:
            if (measurementReady())
                enter(CALI_ENTRY);
            break;
        default:
            break;
        }
    }
}
