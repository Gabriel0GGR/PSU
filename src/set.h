#pragma once
#include <show.h>
#include <power.h>
#include <storage.h>

void set() //Menu SET
{
  using Display::display;
  using Display::clear;
  using Display::print;
  using Display::newln;
  char a=0, i=0;
  clear();
  print(" SET VOLTAGE + -");
  newln();
  print(" SET CURRENT + -");
  delay(100000);
  clear();
  print("V +__.__ -__.__");
  newln();
  print("I +_.___ -_.___");
  Display::bckln();
  Display::right(3);
  Display::cursor();
  PORTD|=(1 << PORTD5);
  storage(16, 0);
  storage(63, 0);
  loop:
  shift(3);
  shift(0);
  delayMicroseconds(2000);
  if((!(PIND&(1 << PIND0)))|(!(PIND&(1 << PIND1)))|(!(PIND&(1 << PIND2)))|(!(PIND&(1 << PIND3))))
  {
    if(!(PIND&(1 << PIND0)))
    {
      display('1');
      storage(i, 1);
      a=1;
    }
    else if(!(PIND&(1 << PIND1)))
    {
      display('2');
      storage(i, 2);
      a=2;
    }
    else if(!(PIND&(1 << PIND2)))
    {
      display('3');
      storage(i, 3);
      a=3;
    }
    else if(!(PIND&(1 << PIND3)))
    {
      set();
    }
    wait0:
    delayMicroseconds(2000);
    if((!(PIND&(1 << PIND0)))|(!(PIND&(1 << PIND1)))|(!(PIND&(1 << PIND2)))|(!(PIND&(1 << PIND3))))
      goto wait0;
  }
  else
  {
    shift(0);
    if((!(PIND&(1 << PIND0)))|(!(PIND&(1 << PIND1)))|(!(PIND&(1 << PIND2)))|(!(PIND&(1 << PIND3))))
    {
      if(!(PIND&(1 << PIND0)))
      {
        display('4');
        storage(i, 4);
        a=4;
      }
      else if(!(PIND&(1 << PIND1)))
      {
        display('5');
        storage(i, 5);
        a=5;
      }
      else if(!(PIND&(1 << PIND2)))
      {
        display('6');
        storage(i, 6);
        a=6;
      }
      else if(!(PIND&(1 << PIND3)))
      {
        show();
      }
      wait1:
      delayMicroseconds(2000);
      if((!(PIND&(1 << PIND0)))|(!(PIND&(1 << PIND1)))|(!(PIND&(1 << PIND2)))|(!(PIND&(1 << PIND3))))
        goto wait1;
    }
    else
    {
      shift(0);
      if((!(PIND&(1 << PIND0)))|(!(PIND&(1 << PIND1)))|(!(PIND&(1 << PIND2)))|(!(PIND&(1 << PIND3))))
      {
        if(!(PIND&(1 << PIND0)))
        {
          display('7');
          storage(i, 7);
          a=7;
        }
        else if(!(PIND&(1 << PIND1)))
        {
          display('8');
          storage(i, 8);
          a=8;
        }
        else if(!(PIND&(1 << PIND2)))
        {
          display('9');
          storage(i, 9);
          a=9;
        }
        else if(!(PIND&(1 << PIND3)))
        {
          power();
        }
        wait2:
        delayMicroseconds(2000);
        if((!(PIND&(1 << PIND0)))|(!(PIND&(1 << PIND1)))|(!(PIND&(1 << PIND2)))|(!(PIND&(1 << PIND3))))
          goto wait2;
      }
      else
      {
        shift(0);
        if((!(PIND&(1 << PIND0)))|(!(PIND&(1 << PIND1)))|(!(PIND&(1 << PIND2)))|(!(PIND&(1 << PIND3))))
        {
          if(!(PIND&(1 << PIND0)))
          {
            if((a!=-1)&(i!=0))
            {
              switch (i)
              {
                case 2:
                  PORTD&=~(1 << PORTD5);
                  display(0x10);
                  PORTD|=(1 << PORTD5);
                break;
                case 4:
                  PORTD&=~(1 << PORTD5);
                  display(0x10);
                  display(0x10);
                  PORTD|=(1 << PORTD5);
                break;
                case 6:
                  PORTD&=~(1 << PORTD5);
                  display(0x10);
                  PORTD|=(1 << PORTD5);
                break;
                case 8:
                  PORTD&=~(1 << PORTD5);
                  Display::bckln();
                  Display::right(14);
                  PORTD|=(1 << PORTD5);
                break;
                case 9:
                  PORTD&=~(1 << PORTD5);
                  display(0x10);
                  PORTD|=(1 << PORTD5);
                break;
                case 12:
                  PORTD&=~(1 << PORTD5);
                  display(0x10);
                  display(0x10);
                  PORTD|=(1 << PORTD5);
                break;
                case 13:
                  PORTD&=~(1 << PORTD5);
                  display(0x10);
                  PORTD|=(1 << PORTD5);
                break;
              }
              PORTD&=~(1 << PORTD5);
              display(0x10);
              PORTD|=(1 << PORTD5);
              i-=1;
              storage(i, -a);
            }
            a=-1;
            goto loop;
          }
          else if(!(PIND&(1 << PIND1)))
          {
            display('0');
            storage(i, 0);
            a=0;
          }
          else if(!(PIND&(1 << PIND2)))
          {
            i=15;
          }
          else if(!(PIND&(1 << PIND3)))
          {
            if(i<8)
            {
              PORTD&=~(1 << PORTD5);
              display(0xC0);
              display(0x14);
              display(0x14);
              display(0x14);
              PORTD|=(1 << PORTD5);
              i=7;
            }
            else
            {
              PORTD&=~(1 << PORTD5);
              display(0x80);
              display(0x14);
              display(0x14);
              display(0x14);
              PORTD|=(1 << PORTD5);
              i=-1;
            }
            storage(64, 0);
          }
          wait3:
          delayMicroseconds(2000);
          if((!(PIND&(1 << PIND0)))|(!(PIND&(1 << PIND1)))|(!(PIND&(1 << PIND2)))|(!(PIND&(1 << PIND3))))
            goto wait3;
        }
        else
        {
          goto loop;
        }
      }
    }
  }
  i++;
  switch (i)
  {
    case 2:
      PORTD&=~(1 << PORTD5);
      display(0x14);
      PORTD|=(1 << PORTD5);
    break;
    case 4:
      PORTD&=~(1 << PORTD5);
      display(0x14);
      display(0x14);
      PORTD|=(1 << PORTD5);
    break;
    case 6:
      PORTD&=~(1 << PORTD5);
      display(0x14);
      PORTD|=(1 << PORTD5);
    break;
    case 8:
      PORTD&=~(1 << PORTD5);
      display(0xC0);
      display(0x14);
      display(0x14);
      display(0x14);
      PORTD|=(1 << PORTD5);
    break;
    case 9:
      PORTD&=~(1 << PORTD5);
      display(0x14);
      PORTD|=(1 << PORTD5);
    break;
    case 12:
      PORTD&=~(1 << PORTD5);
      display(0x14);
      display(0x14);
      PORTD|=(1 << PORTD5);
    break;
    case 13:
      PORTD&=~(1 << PORTD5);
      display(0x14);
      PORTD|=(1 << PORTD5);
    break;
    case 16:
      i=0;
      storage(32, 0);
    break;
  }
  goto loop;
}