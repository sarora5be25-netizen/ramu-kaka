// Runs the real firmware code (ramu_kaka_bench.ino) on a PC with a simulated
// motor: healthy, then loaded (more current and shake), then healthy again.
// Prints exactly what the board would print over USB.
#include <stdlib.h>
#include <random>
#include "Arduino.h"
#include "Wire.h"
SerialT Serial; TwoWire Wire; int pinState[64]; SimMachine sim = {0.41, 0.044, 0.004, 0};
static std::mt19937 rng(1); static std::normal_distribution<double> nd(0.0, 1.0);
double simGauss() { return nd(rng); }
void setup(); void loop();
int main(int argc, char** argv) {
  int healthy = argc > 1 ? atoi(argv[1]) : 90, fault = argc > 2 ? atoi(argv[2]) : 12, after = argc > 3 ? atoi(argv[3]) : 20;
  setup();
  for (int i = 0; i < healthy; i++) loop();
  sim.amps = 0.607; sim.vib_g = 0.206;            // the motor loaded by hand
  for (int i = 0; i < fault; i++) loop();
  printf("#leds,yellow=%d,red=%d\n", pinState[D0], pinState[D8]);
  sim.amps = 0.41; sim.vib_g = 0.044;
  for (int i = 0; i < after; i++) loop();
  printf("#leds,yellow=%d,red=%d\n", pinState[D0], pinState[D8]);
  return 0;
}
