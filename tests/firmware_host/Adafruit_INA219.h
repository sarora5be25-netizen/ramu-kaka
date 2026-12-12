#pragma once
#include "Arduino.h"
struct Adafruit_INA219 {
  bool begin() { return true; }
  float getCurrent_mA() { return (float)(1000.0 * sim.amps * (1.0 + 0.006 * simGauss())); }
};
