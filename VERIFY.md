# What is verified, and how to verify the rest

## Verified on a computer (13 Dec 2026)

| Item | How | Where |
|---|---|---|
| Bench firmware builds for the NodeMCU | Compiled with the ESP8266 Arduino core 3.1.2 and the Adafruit INA219, ADXL345, Unified Sensor, BusIO and DFRobotDFPlayerMini libraries. No errors, no warnings. Uses 38% of RAM and 24% of flash | `firmware/ramu_kaka_bench` |
| Firmware logic | The firmware's own code runs on a PC with a simulated motor: it learns, goes Warning then Inspect when the motor is loaded, turns the red LED on, plays the Hindi warning track, and goes back to Normal | `tests/test_firmware_host.py` |
| Firmware to live mode to agent | What that firmware prints is fed into live mode: it learns, reaches Inspect, and sends one alert to the agent by itself | same test |
| Live dashboard | Opened in a real browser: live mode shows only box readings, the agent's replies, and the WhatsApp button after Approve | checked with screenshots, not an automated test |
| Lyzr call code | Sends the right request (key header, agent id, session, message) to a local stand-in for Lyzr's API | `tests/test_live.py` |

Not verified yet: the real sensors and wiring, the real Lyzr API with our key, a message actually reaching a mechanic, and any workshop machine.

## Check the real Lyzr agent and WhatsApp (about 10 minutes, no board needed)

1. Install Python 3 on the laptop, then in this folder run `pip install -r requirements.txt`.
2. In Lyzr Studio: Account, API keys, create a key. In PowerShell: `$env:LYZR_API_KEY = "<the key>"`. Do not save it in any file in this repo.
3. Copy `contacts.example.json` to `contacts.json` and put your own WhatsApp number first, so the test message comes to you.
4. Run `python -m ramukaka.live --replay experiments/sample_run_firmware_sim.csv --speed 4 --next-idle "today 1 pm to 2 pm, lunch break"` and open http://localhost:8765.

   The readings in this file come from our firmware running on a PC with a simulated motor, so the dashboard numbers are not sensor readings in this check. The point is the agent and WhatsApp.
5. After about 25 seconds it reaches Inspect. The box's alert and the real agent's reply appear under "Kaka's agent (Lyzr)".
6. Press "Approve inspection". When the agent's mechanic message appears, press the WhatsApp button. WhatsApp opens with the message typed in. Send it to yourself.
7. Take a screenshot of each step.

## Check the board and sensors (about 20 minutes, at the bench)

1. Flash `firmware/ramu_kaka_bench/ramu_kaka_bench.ino` from the Arduino IDE (board: NodeMCU 1.0). Check the pins at the top of the file against the wiring first.
2. Fix the ADXL345 to the motor body. Keep the supply voltage fixed.
3. Open the Serial Monitor at 115200 baud: you should see `#learning`, then one line of four numbers per second. Close the Serial Monitor.
4. Run `python -m ramukaka.live --port COM5 --label normal --log logs/run01_normal.csv` (use your COM port) and open http://localhost:8765.
5. Let the motor run untouched for 1 minute (learning), then 5 more minutes. Then stop, start a new run with `--label "clay weight"`, put a clay weight on the wheel and run 2 minutes. Keep every log.
6. Film the dashboard and the motor together, then run `python experiments/bench_proof.py logs/*.csv` for the results table.
