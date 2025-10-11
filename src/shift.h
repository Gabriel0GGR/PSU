#pragma once
extern "C"

/// @brief Função de controle do registrador de deslocamento.
/// @param int se o int for positivo, desloca o 1 int vezes.
/// @param int se o int for igual a zero, desloca o 0 uma vez.
/// @param int se o int for negativo, desloca o 0 int vezes.
inline void shift(int a)
{
  int i=0;
  if(a>0) //Desloca o um ou uns
  {
    PORTB|=(1 << PORTB5);
    for(i; i<a; i++)
    {
      PORTD|=(1 << PORTD4);
      PORTD&=~(1 << PORTD4);
    }
    PORTB|=(1 << PORTB4);
    PORTB&=~(1 << PORTB4);
  }
  else if(a<0) //Desloca zeros
  {
    PORTB&=~(1 << PORTB5);
    for(i; i>=a; i--)
    {
      PORTD|=(1 << PORTD4);
      PORTD&=~(1 << PORTD4);
    }
    PORTB|=(1 << PORTB4);
    PORTB&=~(1 << PORTB4);
  }
  else //Desloca o zero
  {
    PORTB&=~(1 << PORTB5);
    PORTD|=(1 << PORTD4);
    PORTD&=~(1 << PORTD4);
    PORTB|=(1 << PORTB4);
    PORTB&=~(1 << PORTB4);
  }
  a=0;
  i=0;
}