// Fonte de bancada simétrica - firmware do ATmega328P.
//
// O loop principal nunca bloqueia: o ADC roda por interrupção e entrega um
// quadro de medidas a cada ~8 ms; a malha de controle roda a cada 8 ms, sempre
// com um quadro novo; a EEPROM é gravada aos poucos; o teclado é varrido por
// tempo e a interface é uma máquina de estados (ui.cpp).
//
// Watchdog: se o loop travar ou o ADC parar de entregar quadros, o chip reinicia
// e a saída desliga (setup() abre o relé e solta os PWMs).

#include <Arduino.h>
#include <avr/wdt.h>

#include "adc.h"
#include "config.h"
#include "control.h"
#include "display.h"
#include "keypad.h"
#include "program.h"
#include "store.h"
#include "ui.h"

// Depois de um reinício pelo watchdog ele continua ligado, com o menor tempo (16 ms): desliga
// antes de tudo, senão o chip reiniciaria de novo durante a partida (sem bootloader que o faça)
void wdtOff() __attribute__((naked, used, section(".init3")));
void wdtOff()
{
    MCUSR = 0;
    wdt_disable();
}

// Sem quadro novo do ADC por mais que isto, o watchdog deixa de ser alimentado
static const uint16_t FRAME_TIMEOUT_MS = 100;
static uint32_t lastFrame = 0;

void setup()
{
    DDRB = 0b00111111;  // PB0..PB5 saídas (PWMs, contraste, 74HC595)
    DDRC = 0;           // entradas analógicas
    DDRD = 0b11110000;  // PD4..PD7 saídas, PD0..PD3 colunas do teclado
    PORTB = 0;
    PORTC = 0;
    PORTD = 0b00001111; // pull-up nas colunas do teclado

    Store::load();
    Poh::load();

    // Segurar '*' ao ligar restaura o contraste de fábrica (caso um valor
    // gravado tenha deixado o display ilegível).
    if (Keypad::scan() == '*')
    {
        Store::settings.contrast = Config::DEFAULT_CONTRAST;
        Store::save();
    }

    // Timer 2: PWM do contraste do LCD em OC2A, saída invertida, em fase correta (39 kHz). O
    // período de 510 ciclos não divide os 1664 ciclos de uma conversão do ADC: as conversões caem
    // em 255 pontos da onda e ela serve de dither para a leitura de 14 bits (config.h)
    OCR2A = Store::settings.contrast;
    TCCR2A = _BV(COM2A1) | _BV(COM2A0) | _BV(WGM20);
    TCCR2B = _BV(CS20);

    Control::init();
    Program::update(0);
    Display::init();
    Adc::init();
    Ui::init(millis());

    lastFrame = millis();
    wdt_enable(WDTO_250MS);
}

void loop()
{
    static uint32_t lastControl = 0;
    static bool fresh = false;
    uint32_t now = millis();

    if (Adc::frameReady())
    {
        lastFrame = now;
        fresh = true;
        Meter::update();
        Ui::onFrame();
    }

    // A malha roda a cada CONTROL_PERIOD_MS, mas só com um quadro novo do ADC: nunca corrige
    // duas vezes a mesma medida (o que dobraria o ganho naquele passo). No chip o quadro leva
    // ~8 ms e a malha roda uma vez por quadro; no simavr, que converte mais rápido, o passo de
    // 8 ms mantém o mesmo ritmo da placa.
    if (fresh && now - lastControl >= Config::CONTROL_PERIOD_MS)
    {
        lastControl = now;
        fresh = false;
        Program::update(now);
        Control::update(now);
    }
    if (now - lastFrame < FRAME_TIMEOUT_MS)
        wdt_reset();

    Store::poll();

    Ui::onKey(Keypad::poll(now), now);
    Ui::tick(now);
    Poh::tick(now);
}
