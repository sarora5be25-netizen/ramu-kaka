#pragma once
#include <stdio.h>
struct DFRobotDFPlayerMini {
  template <class T> bool begin(T&) { return true; }
  void volume(int) {}
  void play(int t) { printf("#voice,track %d\n", t); }
};
