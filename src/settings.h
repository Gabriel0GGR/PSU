#pragma once
bool a=0;

void settings()
{
  display(0x01);
  delayMicroseconds(2000);
  //Imprimi o menu de configurações:
  PORTD|=(1 << PORTD5);
  display(' '); display('1'); display('-'); display('C'); display('R'); display(' '); display(' '); display(' '); display('2'); display('-'); display('C'); display('A'); display('L');
  PORTD&=~(1 << PORTD5);
  display(0xC0);
  PORTD|=(1 << PORTD5);
  display(' '); display('3'); display('-'); display('P'); display('O'); display('H'); display(' '); display(' '); display('4'); display('-'); display('E'); display('X'); display('I'); display('T');
  PORTD&=~(1 << PORTD5);
  do
  {
    /* code */
  } while (a=0);
}