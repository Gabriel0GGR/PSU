#include "display.h"

namespace Display
{
    /// @brief Inicializa o display LCD.
    void init()
    {
        delayMicroseconds(20000);
        shift(2);
        shift(-3);
        PORTD|=(1 << PORTD7);
        delayMicroseconds(10000);
        PORTD&=~(1 << PORTD7);
        PORTD|=(1 << PORTD7);
        delayMicroseconds(1000);
        PORTD&=~(1 << PORTD7);
        PORTD|=(1 << PORTD7);
        delayMicroseconds(1000);
        shift(1);
        shift(-4);
        PORTD|=(1 << PORTD7);
        delayMicroseconds(1000);
        PORTD&=~(1 << PORTD7);
        display(0x28);
        cursor(0);
        clear();
        bckln();
        delayMicroseconds(2000);
    }

    /// @brief Envia o dado ao display LCD.
    /// @param uint16_t dado.
    void display(uint16_t a)
    {
        uint8_t i=8;
        for(; i>0; i--)
        {
            shift((a & (1 << (i-1))) ? 1 : 0); //Extrai bit a bit o valor de 'a'
        }
        PORTD|=(1 << PORTD7);
        delayMicroseconds(8);
        PORTD&=~(1 << PORTD7);
        shift(-3);
        PORTD|=(1 << PORTD7);
        delayMicroseconds(8);
        PORTD&=~(1 << PORTD7);
    }

    /// @brief Imprime o texto no LCD.
    /// @param char[Display::displaySize] texto.
    void print(char strbuf[displaySize])
    {
        PORTD|=(1 << PORTD5);
        delayMicroseconds(1);
        for(char i=0; strbuf[i]!='\0'; i++)
        {
            display(strbuf[i]);
        }
    }

    /// @brief Vai para a segunda linha.
    void newln()
    {
        PORTD&=~(1 << PORTD5);
        delayMicroseconds(1);
        display(0xC0);
        delayMicroseconds(50);
    }

    /// @brief Volta para primeira linha.
    void bckln()
    {
        PORTD&=~(1 << PORTD5);
        delayMicroseconds(1);
        display(0x80);
        delayMicroseconds(50);
    }

    /// @brief Limpa o LCD.
    void clear()
    {
        PORTD&=~(1 << PORTD5);
        delayMicroseconds(1);
        display(0x01);
        delayMicroseconds(2000);
    }

    /// @brief Liga ou desliga o cursor.
    /// @param 0 desliga o cursor.
    /// @param 1 liga o cursor.
    void cursor(bool on)
    {
        PORTD&=~(1 << PORTD5);
        delayMicroseconds(1);
        switch (on)
        {
        case 0:
            display(0x0C);
            break;
        case 1:
            display(0x0E);
            break;
        default:
            break;
        }
        delayMicroseconds(50);
    }

    /// @brief Deixa o cursor piscando.
    void cursor()
    {
        PORTD&=~(1 << PORTD5);
        delayMicroseconds(1);
        display(0x0F);
        delayMicroseconds(50);
    }

    /// @brief Desloca o cursor para a direita.
    /// @param uint8_t número de vezes que o cursor será deslocado.
    void right(uint8_t a)
    {
        PORTD&=~(1 << PORTD5);
        delayMicroseconds(1);
        for(uint8_t i=0; i<a; i++)
        {
            display(0x14);
        }
    }

    /// @brief Desloca o cursor para a esquerda.
    /// @param uint8_t número de vezes que o cursor será deslocado.
    void left(uint8_t a)
    {
        PORTD&=~(1 << PORTD5);
        delayMicroseconds(1);
        for(uint8_t i=0; i<a; i++)
        {
            display(0x10);
        }
    }
}