// Host stand-in for the Arduino API, only to run the firmware's logic on a PC.
#pragma once
#include <stdint.h>
#include <math.h>
#include <stdio.h>
#include <stdarg.h>
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define SERIAL_8N1 0
#define D0 16
#define D1 5
#define D2 4
#define D3 0
#define D4 2
#define D5 14
#define D6 12
#define D7 13
#define D8 15
struct SerialT {
  void begin(long) {}
  int printf(const char* f, ...) { va_list a; va_start(a, f); int n = vprintf(f, a); va_end(a); return n; }
  void println(const char* s) { ::printf("%s\n", s); }
};
extern SerialT Serial;
extern int pinState[64];
inline void pinMode(int, int) {}
inline void digitalWrite(int p, int v) { pinState[p] = v; }
inline void analogWrite(int p, int v) { pinState[p] = v; }
inline void analogWriteRange(int) {}
inline void delayMicroseconds(unsigned) {}
inline void yield() {}
// the simulated machine, set by the test driver
struct SimMachine { double amps, vib_g, noise; unsigned long n; };
extern SimMachine sim;
double simGauss();
