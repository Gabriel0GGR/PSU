// Simulador do firmware da fonte, baseado no simavr.
//
// Modela o que está em volta do ATmega328P:
//   - 74HC595 (DS = PB5, SH_CP = PD4, ST_CP = PB4)
//   - LCD HD44780 16x2 em 4 bits (D4..D7 = Q4..Q7, RS = PD5, E = PD7),
//     verificando também o tempo mínimo entre comandos
//   - teclado 4x4 (linhas = Q0..Q3, colunas = PD0..PD3)
//   - relés de saída acionados por PB0 (ON)
//   - as duas saídas: PWM -> filtro -> tensão -> carga resistiva -> ADC,
//     com erros de ganho/offset/linearidade para exercitar a calibração
//
// Uso: sim <firmware.elf> [roteiro]      (sem roteiro, lê comandos do stdin)
// Comandos do roteiro: ver sim/README.md

#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "avr_adc.h"
#include "avr_eeprom.h"
#include "avr_ioport.h"
#include "sim_avr.h"
#include "sim_elf.h"

#define F_CPU 20000000UL
#define CYCLES_PER_MS (F_CPU / 1000)

static avr_t *avr;
static int failures = 0, checks = 0;
static avr_cycle_count_t cycles_before_reset = 0;
static int wdt_resets = 0;
static long adc_conversions = 0; // desde o último reset, para medir o tempo de conversão

static void adc_started(struct avr_irq_t *irq, uint32_t value, void *param)
{
    (void)irq; (void)value; (void)param;
    adc_conversions++;
}

// ---------------------------------------------------------------------------
// 74HC595 + teclado
// ---------------------------------------------------------------------------

static uint8_t sr_shift, sr_out = 0;
static int pin_ds, pin_rs;
static int key_row = -1, key_col = -1;

static const char KEYMAP[4][5] = {"123A", "456B", "789C", "*0#D"};

static void keypad_update(void)
{
    for (int c = 0; c < 4; c++)
    {
        int low = key_row >= 0 && key_col == c && !(sr_out & (1 << key_row));
        avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), c), !low);
    }
}

// ---------------------------------------------------------------------------
// LCD HD44780
// ---------------------------------------------------------------------------

static struct
{
    uint8_t ddram[0x80];
    uint8_t address;
    int four_bit, have_high;
    uint8_t high;
    int increment;
    int display_on, cursor_on, blink_on;
    int in_cgram;
    avr_cycle_count_t busy_until;
    int timing_violations;
    long writes;
} lcd;

static void lcd_reset(void)
{
    memset(&lcd, 0, sizeof(lcd));
    memset(lcd.ddram, ' ', sizeof(lcd.ddram));
    lcd.increment = 1;
}

static void lcd_advance(int direction)
{
    int a = lcd.address + direction;
    // duas linhas: 0x00..0x27 e 0x40..0x67
    if (a == 0x28) a = 0x40;
    else if (a == 0x68) a = 0x00;
    else if (a == 0x3F) a = 0x27;
    else if (a < 0) a = 0x67;
    lcd.address = a & 0x7F;
}

static void lcd_byte(uint8_t value, int rs)
{
    avr_cycle_count_t exec_us = 37;
    lcd.writes++;
    if (avr->cycle < lcd.busy_until)
        lcd.timing_violations++;

    if (rs)
    {
        if (!lcd.in_cgram)
            lcd.ddram[lcd.address] = value;
        lcd_advance(lcd.increment);
    }
    else if (value & 0x80)
    {
        lcd.address = value & 0x7F;
        lcd.in_cgram = 0;
    }
    else if (value & 0x40)
        lcd.in_cgram = 1;
    else if (value & 0x20)
        ; // function set
    else if (value & 0x10)
    {
        if (!(value & 0x08)) // desloca só o cursor
            lcd_advance(value & 0x04 ? 1 : -1);
    }
    else if (value & 0x08)
    {
        lcd.display_on = !!(value & 0x04);
        lcd.cursor_on = !!(value & 0x02);
        lcd.blink_on = !!(value & 0x01);
    }
    else if (value & 0x04)
        lcd.increment = value & 0x02 ? 1 : -1;
    else if (value & 0x02)
    {
        lcd.address = 0;
        exec_us = 1520;
    }
    else if (value & 0x01)
    {
        memset(lcd.ddram, ' ', sizeof(lcd.ddram));
        lcd.address = 0;
        lcd.increment = 1;
        exec_us = 1520;
    }
    lcd.busy_until = avr->cycle + exec_us * (F_CPU / 1000000);
}

/// Borda de descida de E: o LCD lê D7..D4 (Q7..Q4 do 74HC595).
static void lcd_strobe(void)
{
    uint8_t nibble = sr_out >> 4;
    if (!lcd.four_bit)
    {
        // Durante o reset por software só os 4 bits altos estão ligados
        if (nibble == 0x2)
            lcd.four_bit = 1;
        lcd.have_high = 0;
        return;
    }
    if (!lcd.have_high)
    {
        lcd.high = nibble;
        lcd.have_high = 1;
        return;
    }
    lcd.have_high = 0;
    lcd_byte((lcd.high << 4) | nibble, pin_rs);
}

static void lcd_row(int row, char *out)
{
    for (int i = 0; i < 16; i++)
    {
        uint8_t c = lcd.ddram[(row ? 0x40 : 0x00) + i];
        out[i] = (c >= 32 && c < 127) ? c : '?';
    }
    out[16] = 0;
}

static void lcd_print(void)
{
    char r0[17], r1[17];
    lcd_row(0, r0);
    lcd_row(1, r1);
    printf("    +----------------+\n    |%s|\n    |%s|\n    +----------------+", r0, r1);
    if (lcd.cursor_on || lcd.blink_on)
        printf("  cursor: linha %d, coluna %d", lcd.address >= 0x40, lcd.address & 0x3F);
    if (!lcd.display_on)
        printf("  (display desligado)");
    printf("\n");
}

// ---------------------------------------------------------------------------
// Pinos de saída do AVR
// ---------------------------------------------------------------------------

enum { PIN_DS, PIN_SHCP, PIN_STCP, PIN_RS, PIN_E, PIN_ON, PIN_COUNT };

static int pin_on;                       // nível de PB0
static avr_cycle_count_t relay_change;   // quando PB0 mudou pela última vez
static int relay_closed;                 // contato (segue PB0 com atraso mecânico)
static int relay_switches;               // quantas vezes o contato mudou

static void pin_changed(struct avr_irq_t *irq, uint32_t value, void *param)
{
    (void)irq;
    static int last[PIN_COUNT];
    int which = (int)(intptr_t)param;
    int rising = value && !last[which];
    int falling = !value && last[which];
    last[which] = !!value;

    switch (which)
    {
    case PIN_DS: pin_ds = !!value; break;
    case PIN_RS: pin_rs = !!value; break;
    case PIN_ON:
        pin_on = !!value;
        relay_change = avr->cycle;
        break;
    case PIN_SHCP:
        if (rising)
            sr_shift = (sr_shift << 1) | pin_ds;
        break;
    case PIN_STCP:
        if (rising)
        {
            sr_out = sr_shift;
            keypad_update();
        }
        break;
    case PIN_E:
        if (falling)
            lcd_strobe();
        break;
    }
}

// ---------------------------------------------------------------------------
// Modelo das saídas
// ---------------------------------------------------------------------------

typedef struct
{
    double full_scale; // tensão com duty de 100 %
    double offset;     // tensão residual com a saída ligada e duty zero
    double load;       // ohms
    double v, i;       // tensão interna (antes do relé) e corrente reais
    double vout;       // tensão nos bornes (depois do relé)
    double g15, g50, gi;   // erro de ganho de cada medida
    double o15, o50, oi;   // offset de cada medida, em mV na entrada do ADC
    double nonlinearity;   // termo quadrático do divisor de tensão
    double cm;             // modo comum da medida de corrente: mV no ADC por volt na saída
                           // (descasamento dos divisores dos dois lados do shunt)
} channel_t;

static channel_t ch[2] = {
    {48.5, 0.03, 1e9, 0, 0, 0, 1.030, 0.980, 1.050, 6, 4, 12, 0.0004, 2.0},
    {45.8, 0.05, 1e9, 0, 0, 0, 0.972, 1.021, 0.960, 3, 8, 5, -0.0003, 1.5},
};
// Circuito corrigido: pino do PWM direto no filtro (sem inversor Q7/Q10)
static const int PWM_ACTIVE_LOW = 0;
static const double AREF_MV = 4102;
static const double RAIL = 46.0;       // tensão máxima que o estágio de potência entrega
static const double TAU = 0.020;       // constante de tempo do filtro do PWM
static const double PLANT_DT = 100e-6; // passo do modelo
static const double RELAY_DELAY = 0.005; // tempo de fechamento/abertura do relé
static int noise_on = 1;

static uint16_t reg16(int address)
{
    return avr->data[address] | (avr->data[address + 1] << 8);
}

static int duty_of(int c, int *enabled)
{
    uint8_t tccr1a = avr->data[0x80];
    *enabled = c == 0 ? !!(tccr1a & 0x80) : !!(tccr1a & 0x20);
    return reg16(c == 0 ? 0x88 : 0x8A);
}

static double noise(void)
{
    // ruído de ~1 LSB pico a pico (4,9 mV) na entrada do ADC
    return noise_on ? ((rand() % 2001) / 1000.0 - 1.0) * 2.5 : 0;
}

static uint32_t adc_mv(double mv)
{
    mv += noise();
    if (mv < 0) mv = 0;
    if (mv > AREF_MV) mv = AREF_MV;
    return (uint32_t)(mv + 0.5);
}

static avr_cycle_count_t plant_step(avr_t *a, avr_cycle_count_t when, void *param)
{
    (void)param;
    avr_irq_t *adc = avr_io_getirq(a, AVR_IOCTL_ADC_GETIRQ, 0);
    if (relay_closed != pin_on && a->cycle - relay_change >= (avr_cycle_count_t)(RELAY_DELAY * F_CPU))
    {
        relay_closed = pin_on;
        relay_switches++;
    }
    for (int c = 0; c < 2; c++)
    {
        int enabled;
        int duty = duty_of(c, &enabled);
        double target = 0;
        if (enabled)
        {
            // fast PWM: (OCR + 1) de 4096 ciclos no nível ativo
            target = ch[c].offset + ch[c].full_scale * (duty + 1) / 4096.0;
            if (target > RAIL) target = RAIL;
        }
        else
        {
            // timer desligado: o pino fica no nível de repouso de PORTB.
            // Com o inversor, nível alto = referência zero e baixo = máxima.
            int high = !!(avr->data[0x25] & (c == 0 ? 0x02 : 0x04));
            target = (high == PWM_ACTIVE_LOW) ? 0 : RAIL;
        }
        ch[c].v += (target - ch[c].v) * (PLANT_DT / TAU);
        // a tensão é medida antes do relé; a carga só existe com ele fechado
        ch[c].vout = relay_closed ? ch[c].v : 0;
        ch[c].i = ch[c].vout / ch[c].load;

        double v = ch[c].v * (1 + ch[c].nonlinearity * ch[c].v);
        // fundos de escala do circuito sem trimpots (AREF 4,10 V): corrente com offset de
        // VREF/13 e 3,42 A no fim da escala, 47,1 V e 15,63 V
        avr_raise_irq(adc + ADC_IRQ_ADC0 + c, adc_mv(AREF_MV / 13 + ch[c].i / 3.418 * (AREF_MV * 12 / 13) * ch[c].gi
                                                     + ch[c].oi + ch[c].cm * ch[c].v));
        avr_raise_irq(adc + ADC_IRQ_ADC2 + c, adc_mv(v / 47.1 * AREF_MV * ch[c].g50 + ch[c].o50));
        avr_raise_irq(adc + ADC_IRQ_ADC4 + c, adc_mv(v / 15.63 * AREF_MV * ch[c].g15 + ch[c].o15));
    }
    return when + (avr_cycle_count_t)(PLANT_DT * F_CPU);
}

// ---------------------------------------------------------------------------
// Execução
// ---------------------------------------------------------------------------

static void after_reset(void);

static void run_ms(double ms)
{
    avr_cycle_count_t left = (avr_cycle_count_t)(ms * CYCLES_PER_MS);
    avr_cycle_count_t last = avr->cycle;
    while (left)
    {
        int state = avr_run(avr);
        if (state == cpu_Done || state == cpu_Crashed)
        {
            printf("ERRO: a CPU parou (estado %d) em t = %.1f ms\n", state,
                   (double)avr->cycle / CYCLES_PER_MS);
            exit(2);
        }
        if (avr->cycle < last)
        {
            // o simavr zera o contador de ciclos no reset: aqui só o watchdog reinicia o chip
            wdt_resets++;
            printf("    *** reinício por watchdog em t = %.1f ms\n",
                   (double)(cycles_before_reset + last) / CYCLES_PER_MS);
            cycles_before_reset += last;
            after_reset();
            last = 0;
        }
        avr_cycle_count_t done = avr->cycle - last;
        left = done >= left ? 0 : left - done;
        last = avr->cycle;
    }
}

static void press(char key)
{
    key_row = -1;
    for (int r = 0; r < 4; r++)
    {
        const char *p = strchr(KEYMAP[r], key);
        if (p)
        {
            key_row = r;
            key_col = (int)(p - KEYMAP[r]);
        }
    }
    if (key_row < 0)
    {
        printf("ERRO: tecla desconhecida '%c'\n", key);
        failures++;
        return;
    }
    keypad_update();
    run_ms(60);
    key_row = -1;
    keypad_update();
    run_ms(60);
}

static void type(const char *keys)
{
    for (; *keys; keys++)
        if (!isspace((unsigned char)*keys))
            press(*keys);
}

static void check(int ok, const char *what)
{
    checks++;
    if (!ok)
        failures++;
    printf("  [%s] %s\n", ok ? " OK " : "FALHA", what);
}

// Depois de um reset do chip (comando reset ou watchdog): o simavr apaga os temporizadores,
// então religa o modelo das saídas; o LCD volta ao estado de ligado
static void after_reset(void)
{
    int violations = lcd.timing_violations;
    long writes = lcd.writes;
    lcd_reset();
    lcd.timing_violations = violations;
    lcd.writes = writes;
    avr_cycle_timer_cancel(avr, plant_step, NULL);
    avr_cycle_timer_register(avr, (avr_cycle_count_t)(PLANT_DT * F_CPU), plant_step, NULL);
    sr_shift = sr_out = 0;
    key_row = -1;
    keypad_update();
    adc_conversions = 0;
}

static void reset_mcu(void)
{
    cycles_before_reset += avr->cycle;
    avr_reset(avr);
    after_reset();
}

// EEPROM do chip (1 KB): eeprom save <arquivo> | eeprom load <arquivo> | eeprom poke <endereço> <valor>
// (o load vale a partir do próximo reset; o firmware só lê a EEPROM ao iniciar)
static void eeprom_command(char *rest)
{
    char op[16] = "", path[200] = "";
    unsigned addr, value;
    uint8_t data[1024];
    avr_eeprom_desc_t desc = {.ee = data, .offset = 0, .size = sizeof(data)};

    if (sscanf(rest, "%15s", op) != 1)
        op[0] = 0;
    if (!strcmp(op, "save") && sscanf(rest, "%*s %199s", path) == 1)
    {
        FILE *f = fopen(path, "wb");
        avr_ioctl(avr, AVR_IOCTL_EEPROM_GET, &desc);
        if (!f || fwrite(data, 1, sizeof(data), f) != sizeof(data))
        {
            printf("ERRO: não consegui gravar %s\n", path);
            failures++;
        }
        if (f)
            fclose(f);
    }
    else if (!strcmp(op, "load") && sscanf(rest, "%*s %199s", path) == 1)
    {
        FILE *f = fopen(path, "rb");
        if (!f || fread(data, 1, sizeof(data), f) != sizeof(data))
        {
            printf("ERRO: não consegui ler %s\n", path);
            failures++;
        }
        else
            avr_ioctl(avr, AVR_IOCTL_EEPROM_SET, &desc);
        if (f)
            fclose(f);
    }
    else if (!strcmp(op, "poke") && sscanf(rest, "%*s %i %i", &addr, &value) == 2 && addr < sizeof(data))
    {
        avr_ioctl(avr, AVR_IOCTL_EEPROM_GET, &desc);
        data[addr] = (uint8_t)value;
        avr_ioctl(avr, AVR_IOCTL_EEPROM_SET, &desc);
    }
    else
    {
        printf("ERRO: comando eeprom inválido:%s", rest);
        failures++;
    }
}

static char *unquote(char *s)
{
    while (isspace((unsigned char)*s)) s++;
    size_t n = strlen(s);
    while (n && isspace((unsigned char)s[n - 1])) s[--n] = 0;
    if (n >= 2 && s[0] == '"' && s[n - 1] == '"')
    {
        s[n - 1] = 0;
        s++;
    }
    return s;
}

static void command(char *line)
{
    char name[32] = "", text[160];
    int c;
    double a, b;

    if (sscanf(line, "%31s", name) != 1 || name[0] == '#')
        return;
    char *rest = line + (strstr(line, name) - line) + strlen(name);

    if (!strcmp(name, "run") && sscanf(rest, "%lf", &a) == 1)
        run_ms(a);
    else if (!strcmp(name, "key") || !strcmp(name, "keys"))
        type(rest);
    else if (!strcmp(name, "lcd"))
        lcd_print();
    else if (!strcmp(name, "echo"))
        printf("%s\n", unquote(rest));
    else if (!strcmp(name, "reset"))
        reset_mcu();
    else if (!strcmp(name, "noise") && sscanf(rest, "%d", &c) == 1)
        noise_on = c;
    else if (!strcmp(name, "cm") && sscanf(rest, "%d %lf", &c, &a) == 2)
        ch[c & 1].cm = a;                  // erro de modo comum da corrente (mV no ADC por volt)
    else if (!strcmp(name, "load") && sscanf(rest, "%d %lf", &c, &a) == 2)
        ch[c & 1].load = a;
    else if (!strcmp(name, "state"))
    {
        for (c = 0; c < 2; c++)
        {
            int enabled, duty = duty_of(c, &enabled);
            printf("    CH%d: Vsaída = %7.3f V  Ireal = %6.3f A  duty = %4d/4095 (%s)  carga = %g ohm\n",
                   c + 1, ch[c].vout, ch[c].i, duty, enabled ? "ligado" : "desligado", ch[c].load);
        }
        printf("    relé de saída: %s    contraste (OCR2A) = %d\n", relay_closed ? "fechado" : "aberto", avr->data[0xB3]);
        if (adc_conversions)
            printf("    ADC: %.1f us por conversão, quadro de 96 conversões = %.2f ms\n",
                   (double)avr->cycle / adc_conversions / (F_CPU / 1e6),
                   (double)avr->cycle / adc_conversions * 96 / CYCLES_PER_MS);
    }
    else if (!strcmp(name, "expect"))
    {
        char r0[17], r1[17];
        char *want = unquote(rest);
        lcd_row(0, r0);
        lcd_row(1, r1);
        snprintf(text, sizeof(text), "LCD contém \"%s\"", want);
        int ok = strstr(r0, want) || strstr(r1, want);
        check(ok, text);
        if (!ok)
            lcd_print();
    }
    else if (!strcmp(name, "expectnot"))
    {
        char r0[17], r1[17];
        char *want = unquote(rest);
        lcd_row(0, r0);
        lcd_row(1, r1);
        snprintf(text, sizeof(text), "LCD não contém \"%s\"", want);
        int ok = !strstr(r0, want) && !strstr(r1, want);
        check(ok, text);
        if (!ok)
            lcd_print();
    }
    else if (!strcmp(name, "expectv") && sscanf(rest, "%d %lf %lf", &c, &a, &b) == 3)
    {
        snprintf(text, sizeof(text), "CH%d: tensão real %.3f V, esperado %.3f +/- %.3f V", c + 1, ch[c].vout, a, b);
        check(fabs(ch[c].vout - a) <= b, text);
    }
    else if (!strcmp(name, "expecti") && sscanf(rest, "%d %lf %lf", &c, &a, &b) == 3)
    {
        snprintf(text, sizeof(text), "CH%d: corrente real %.3f A, esperado %.3f +/- %.3f A", c + 1, ch[c].i, a, b);
        check(fabs(ch[c].i - a) <= b, text);
    }
    else if (!strcmp(name, "expectmeas") && sscanf(rest, "%d %lf %lf", &c, &a, &b) == 3)
    {
        // compara o que o display mostra com os valores reais
        // tela no modelo do SET: "V +12.00 -09.00" / "I +1.000 -0.500"; saída c na coluna 3 ou 10
        char rv[17], ri[17];
        double v = -1, i = -1;
        lcd_row(0, rv);
        lcd_row(1, ri);
        int parsed = (rv[0] == 'V' && sscanf(rv + (c ? 10 : 3), "%lf", &v) == 1) +
                     (ri[0] == 'I' && sscanf(ri + (c ? 10 : 3), "%lf", &i) == 1);
        snprintf(text, sizeof(text),
                 "CH%d: display %.2f V / %.3f A, real %.3f V / %.3f A (tol. %.2f V / %.3f A)",
                 c + 1, v, i, ch[c].vout, ch[c].i, a, b);
        check(parsed == 2 && fabs(v - ch[c].vout) <= a && fabs(i - ch[c].i) <= b, text);
    }
    else if (!strcmp(name, "expectmark") && sscanf(rest, "%d", &c) == 1)
    {
        // asterisco do POWER na última coluna: linha 1 = CV, linha 2 = CC
        char r0[17], r1[17];
        lcd_row(0, r0);
        lcd_row(1, r1);
        snprintf(text, sizeof(text), "marca %s (linha 1 '%c', linha 2 '%c')",
                 c == 1 ? "CV" : "CC", r0[15], r1[15]);
        check(c == 1 ? (r0[15] == '*' && r1[15] != '*') : (r1[15] == '*' && r0[15] != '*'), text);
    }
    else if (!strcmp(name, "expectduty") && sscanf(rest, "%d %lf", &c, &a) == 2)
    {
        int enabled, duty = duty_of(c, &enabled);
        snprintf(text, sizeof(text), "CH%d: PWM %s", c + 1, enabled ? "ligado" : "desligado");
        (void)duty;
        check(enabled == (int)a, text);
    }
    else if (!strcmp(name, "expectrelay") && sscanf(rest, "%d", &c) == 1)
    {
        snprintf(text, sizeof(text), "relé de saída %s", relay_closed ? "fechado" : "aberto");
        check(relay_closed == c, text);
    }
    else if (!strcmp(name, "trace") && sscanf(rest, "%lf %lf", &a, &b) == 2)
    {
        // imprime as saídas ao longo do tempo: trace <duração ms> <passo ms>
        printf("    t(s)     V+      I+      V-      I-\n");
        for (double t = 0; t <= a + 1e-9; t += b)
        {
            printf("  %6.2f %7.3f %7.3f %7.3f %7.3f\n", t / 1000, ch[0].vout, ch[0].i, ch[1].vout, ch[1].i);
            run_ms(b);
        }
    }
    else if (!strcmp(name, "expectpp") && sscanf(rest, "%d %lf %lf", &c, &a, &b) == 3)
    {
        // variação lenta da saída real: expectpp <canal> <duração ms> <máximo mV pico a pico>
        // (amostra a cada 10 ms; mede também a média)
        double lo = 1e9, hi = -1e9, sum = 0;
        int n = 0;
        for (double t = 0; t <= a + 1e-9; t += 10)
        {
            double v = ch[c].vout;
            lo = v < lo ? v : lo;
            hi = v > hi ? v : hi;
            sum += v;
            n++;
            run_ms(10);
        }
        snprintf(text, sizeof(text), "CH%d: média %.4f V, %.1f mV pico a pico em %.0f ms (máximo %.1f)",
                 c + 1, sum / n, (hi - lo) * 1000, a, b);
        check((hi - lo) * 1000 <= b, text);
    }
    else if (!strcmp(name, "eeprom"))
        eeprom_command(rest);
    else if (!strcmp(name, "expectwdt") && sscanf(rest, "%d", &c) == 1)
    {
        // watchdog armado (WDE em WDTCSR) e quantas vezes ele reiniciou o chip (padrão: nenhuma)
        int resets = 0;
        sscanf(rest, "%*d %d", &resets);
        int armed = !!(avr->data[0x60] & 0x08);
        snprintf(text, sizeof(text), "watchdog %s, %d reinício(s) por watchdog (esperado %d)",
                 armed ? "armado" : "desarmado", wdt_resets, resets);
        check(armed == c && wdt_resets == resets, text);
    }
    else if (!strcmp(name, "adcstop"))
        avr->data[0x7A] &= ~0x80; // desliga o ADC (ADEN em ADCSRA): param os quadros de medidas
    else if (!strcmp(name, "dmm") && sscanf(rest, "%d", &c) == 1)
    {
        // o "usuário" lê o multímetro e digita o valor: DD.DDD V
        snprintf(text, sizeof(text), "%05ld#", lround(ch[c].vout * 1000));
        printf("    multímetro CH%d: %.3f V -> digita %s\n", c + 1, ch[c].vout, text);
        type(text);
    }
    else if (!strcmp(name, "amm") && sscanf(rest, "%d", &c) == 1)
    {
        // idem para o amperímetro: D.DDD A
        snprintf(text, sizeof(text), "%04ld#", lround(ch[c].i * 1000));
        printf("    amperímetro CH%d: %.3f A -> digita %s\n", c + 1, ch[c].i, text);
        type(text);
    }
    else
    {
        printf("ERRO: comando inválido: %s", line);
        failures++;
    }
}

int main(int argc, char **argv)
{
    if (argc < 2)
    {
        fprintf(stderr, "uso: %s <firmware.elf> [roteiro]\n", argv[0]);
        return 1;
    }
    setvbuf(stdout, NULL, _IOLBF, 0);

    elf_firmware_t firmware;
    memset(&firmware, 0, sizeof(firmware));
    if (elf_read_firmware(argv[1], &firmware))
    {
        fprintf(stderr, "não consegui ler %s\n", argv[1]);
        return 1;
    }
    avr = avr_make_mcu_by_name("atmega328p");
    avr_init(avr);
    firmware.frequency = F_CPU;
    avr_load_firmware(avr, &firmware);
    avr->frequency = F_CPU;
    avr->vcc = 5000;
    avr->avcc = avr->aref = (uint32_t)AREF_MV;
    avr->log = LOG_ERROR;

    lcd_reset();
    srand(getenv("SIM_SEED") ? (unsigned)atoi(getenv("SIM_SEED")) : 1); // semente do ruído

    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('B'), 5), pin_changed, (void *)PIN_DS);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), 4), pin_changed, (void *)PIN_SHCP);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('B'), 4), pin_changed, (void *)PIN_STCP);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), 5), pin_changed, (void *)PIN_RS);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), 7), pin_changed, (void *)PIN_E);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('B'), 0), pin_changed, (void *)PIN_ON);
    avr_cycle_timer_register(avr, (avr_cycle_count_t)(PLANT_DT * F_CPU), plant_step, NULL);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_ADC_GETIRQ, ADC_IRQ_OUT_TRIGGER), adc_started, NULL);
    keypad_update();

    FILE *script = argc > 2 ? fopen(argv[2], "r") : stdin;
    if (!script)
    {
        perror(argv[2]);
        return 1;
    }
    char line[256];
    while (fgets(line, sizeof(line), script))
        command(line);

    printf("\nTempo simulado: %.1f s. Escritas no LCD: %ld, violações de tempo do LCD: %d.\n",
           (double)(cycles_before_reset + avr->cycle) / F_CPU, lcd.writes, lcd.timing_violations);
    if (lcd.timing_violations)
        failures++;
    printf("%d verificações, %d falhas.\n", checks, failures);
    return failures ? 1 : 0;
}
