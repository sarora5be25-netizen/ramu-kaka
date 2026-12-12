// Ramu Kaka bench box: NodeMCU (ESP8266) or ESP32 + INA219 current sensor
// + ADXL345 vibration sensor + LEDs + DFPlayer Mini with a speaker for the
// Hindi voice + L298N driving the DC motor. These are the parts on our bench
// in the 5 Dec 2026 video. The same sketch builds for both boards.
//
// STATUS: written 13 Dec 2026, NOT yet flashed on our board. The sketch that
// ran in the video was not kept. Check the pins below against your wiring first.
//
// Libraries (Arduino Library Manager): Adafruit INA219, Adafruit ADXL345,
// Adafruit Unified Sensor, DFRobotDFPlayerMini.
//
// Wiring on the NodeMCU (as listed on our dashboard page):
//   INA219  (I2C 0x40): SDA -> D2, SCL -> D1, VCC 3.3 V, GND.
//                       VIN+ / VIN- in series with the supply to the L298N.
//   ADXL345 (I2C 0x53): same SDA/SCL. Screw or tape it to the motor body,
//                       not the breadboard, so it feels the motor shake.
//   L298N: ENA -> D5, IN1 -> D6, IN2 -> D7.
//   Yellow LED -> D0, red LED -> D8 (each with a 220 ohm resistor).
//   DFPlayer: its TX -> D3, its RX -> D4 through a 1k resistor.
// On an ESP32: SDA 21, SCL 22, ENA 14, IN1 27, IN2 26, yellow 25, red 33,
//   DFPlayer TX -> GPIO16, RX -> GPIO17.
//   SD card tracks: 0001 learning, 0002 learned, 0003 warning,
//                   0004 inspect, 0005 back to normal.
//
// Every window (about 1 second) it prints ONE line over USB serial:
//   current_rms,current_change,vib_rms,vib_peak
// in amps and g. These are the same four numbers the Python code uses, so
// `python -m ramukaka.live --port COM5` can read them and show REAL readings.
// Status lines start with '#', and the Python side skips them.
//
// The box decides by itself, with no laptop and no internet:
//   learn normal for BASELINE_WINDOWS windows, then
//   Warning (yellow) = 4 of the last 6 windows odd, Inspect (red) = all 6 odd.
#include <Wire.h>
#include <math.h>
#include <Adafruit_INA219.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_ADXL345_U.h>
#include <DFRobotDFPlayerMini.h>

#if defined(ESP8266)
  #include <SoftwareSerial.h>
  const int YELLOW_PIN = D0, RED_PIN = D8;
  const int ENA_PIN = D5, IN1_PIN = D6, IN2_PIN = D7;
  SoftwareSerial dfSerial(D3, D4);           // RX, TX
  const int MOTOR_SPEED = 800;               // PWM duty for ENA, 0 to 1023
#else
  const int YELLOW_PIN = 25, RED_PIN = 33;
  const int ENA_PIN = 14, IN1_PIN = 27, IN2_PIN = 26;
  const int DF_RX = 16, DF_TX = 17;
  HardwareSerial dfSerial(2);
  const int MOTOR_SPEED = 200;               // PWM duty for ENA, 0 to 255
#endif

const float IDLE_BELOW = 0.10;       // amps. Our bench motor draws about 0.4 A when running.
const int   BASELINE_WINDOWS = 60;   // about 1 minute of healthy running for the bench demo.
                                     // On a real machine use hours or days.
const float Z_LIMIT = 4.0;           // spreads from normal that count as odd
const int   NEED_ODD = 4, OF_LAST = 6;
const int   N = 200;                 // samples per window

Adafruit_INA219 ina219;
Adafruit_ADXL345_Unified accel(12345);
DFRobotDFPlayerMini df;
bool haveVoice = false;

float meanF[4], m2F[4];
long  seen = 0;
bool  recent[OF_LAST];
int   pos = 0, filled = 0;
float lastCur = -1;                // no window yet
int   lastLevel = -1;                // 0 normal, 1 warning, 2 inspect

void say(int track) { if (haveVoice) df.play(track); }

void readWindow(float f[4]) {
  static float cur[N], acc[N];
  sensors_event_t e;
  for (int i = 0; i < N; i++) {
    cur[i] = fabs(ina219.getCurrent_mA()) / 1000.0;      // amps
    accel.getEvent(&e);
    float x = e.acceleration.x, y = e.acceleration.y, z = e.acceleration.z;
    acc[i] = sqrt(x * x + y * y + z * z) / 9.80665;        // g
    delayMicroseconds(4000);
    yield();                                               // keep the ESP8266 watchdog happy
  }
  float cm = 0, am = 0;
  for (int i = 0; i < N; i++) { cm += cur[i]; am += acc[i]; }
  cm /= N; am /= N;
  float cs = 0, av = 0, peak = 0;
  for (int i = 0; i < N; i++) {
    cs += cur[i] * cur[i];
    float a = acc[i] - am;                                 // take away gravity
    av += a * a;
    if (fabs(a) > peak) peak = fabs(a);
  }
  f[0] = sqrt(cs / N);               // current_rms (a DC motor: close to its mean current)
  f[1] = lastCur < 0 ? 0 : fabs(f[0] - lastCur);   // current_change since the last window
  f[2] = sqrt(av / N);               // vib_rms
  f[3] = peak;                       // vib_peak
  lastCur = f[0];
}

void showLevel(int level) {
  digitalWrite(YELLOW_PIN, level == 1);
  digitalWrite(RED_PIN, level == 2);
  if (level != lastLevel) {
    Serial.printf("#level,%s\n", level == 2 ? "Inspect" : level == 1 ? "Warning" : "Normal");
    if (level == 1) say(3);
    else if (level == 2) say(4);
    else if (lastLevel > 0) say(5);
    lastLevel = level;
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(YELLOW_PIN, OUTPUT);
  pinMode(RED_PIN, OUTPUT);
  pinMode(ENA_PIN, OUTPUT);
  pinMode(IN1_PIN, OUTPUT);
  pinMode(IN2_PIN, OUTPUT);
#if defined(ESP8266)
  Wire.begin();                       // D2 = SDA, D1 = SCL
  analogWriteRange(1023);
  dfSerial.begin(9600);
#else
  Wire.begin(21, 22);
  dfSerial.begin(9600, SERIAL_8N1, DF_RX, DF_TX);
#endif
  digitalWrite(IN1_PIN, HIGH);        // run the motor forward at a steady speed
  digitalWrite(IN2_PIN, LOW);
  analogWrite(ENA_PIN, MOTOR_SPEED);
  if (!ina219.begin()) Serial.println("#error,INA219 not found");
  if (!accel.begin()) Serial.println("#error,ADXL345 not found");
  accel.setRange(ADXL345_RANGE_4_G);
  accel.setDataRate(ADXL345_DATARATE_400_HZ);
  haveVoice = df.begin(dfSerial);
  if (haveVoice) df.volume(25); else Serial.println("#error,DFPlayer not found, no voice");
  Serial.println("#learning");
  say(1);
}

void loop() {
  float f[4];
  readWindow(f);
  Serial.printf("%.4f,%.4f,%.4f,%.4f\n", f[0], f[1], f[2], f[3]);

  if (f[0] < IDLE_BELOW) {           // motor off: do not learn, do not flag
    showLevel(0);
    return;
  }

  if (seen < BASELINE_WINDOWS) {     // still learning what normal looks like
    seen++;
    for (int k = 0; k < 4; k++) {
      float d = f[k] - meanF[k];
      meanF[k] += d / seen;
      m2F[k] += d * (f[k] - meanF[k]);
    }
    if (seen == BASELINE_WINDOWS) { Serial.println("#learned"); say(2); }
    return;
  }

  bool odd = false;
  for (int k = 0; k < 4; k++) {
    float spread = sqrt(m2F[k] / seen) + 1e-6;
    if (fabs(f[k] - meanF[k]) / spread > Z_LIMIT) odd = true;
  }
  recent[pos] = odd;
  pos = (pos + 1) % OF_LAST;
  if (filled < OF_LAST) filled++;

  int count = 0;
  for (int i = 0; i < OF_LAST; i++) count += recent[i];
  int level = (filled == OF_LAST && count == OF_LAST) ? 2 : (count >= NEED_ODD ? 1 : 0);
  showLevel(level);
}
