#ifndef DISPLAY_H
#define DISPLAY_H

#include <avr/io.h>
#include <avr/interrupt.h>
#include <Arduino.h>
#include <EEPROM.h>

#include "shift.h"

namespace Display
{
    static const uint8_t displaySize=16;
    void init();
    void display(unsigned int);
    void print(char []);
    void newln();
    void bckln();
    void clear();
    void cursor(bool);
    void cursor();
    void right(uint8_t);
}

#endif