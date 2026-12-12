#pragma once
#include "Arduino.h"
#include "Adafruit_Sensor.h"
enum { ADXL345_RANGE_4_G }; enum { ADXL345_DATARATE_400_HZ };
struct Adafruit_ADXL345_Unified {
  Adafruit_ADXL345_Unified(int) {}
  bool begin() { return true; } void setRange(int) {} void setDataRate(int) {}
  bool getEvent(sensors_event_t* e) {
    // gravity on z plus motor shake, in m/s^2
    sim.n++;
    double s = sin(sim.n * 0.9) * sim.vib_g * 1.41 + sim.noise * simGauss();
    e->acceleration.x = (float)(0.2 * s * 9.80665);
    e->acceleration.y = (float)(0.1 * s * 9.80665);
    e->acceleration.z = (float)((1.0 + s) * 9.80665);
    return true;
  }
};
