# Ramu Kaka

An inspection-support box and phone assistant for small workshops that run old machines. It tells the owner which machine to check and what a technician should inspect. It does not repair anything, does not name the broken part and does not give a failure date.

Team LogicXLoop (Sirjan Kaur, Gurman Gill, Avneet Sidhu, Manpreet Kaur). Idea submission for Tech4Bharat 2026, problem statement 4.3: small factories lose production to breakdowns they cannot see coming.

Status (13 Dec 2026): bench prototype. The detector, the live tool, the Lyzr agent link and the tests run. Our 5 Dec video shows a real bench motor, sensors, LEDs and speaker, but the dashboard in that video ran on simulated numbers (it says so on screen). Since then we added the code to show only real sensor readings and to send alerts to the agent by itself, but it has not yet been run on our board. We have not tested on a real workshop machine. Each section below says what is done and what is not.

## The problem

In a small powerloom shed, flour mill or machine shop the owner is also the maintenance department. He judges a machine by sound and feel, nobody records past repairs, and when something fails he calls whichever mechanic is free. India has about 24.9 lakh powerlooms in about 3.86 lakh units (2013 baseline survey), so most units are small. Monitoring systems built for big plants do not fit them.

Machine sensors already exist. Presage Insights and Banner Engineering sell vibration and temperature sensors with dashboards, priced per machine, and Presage says small and mid-size plants can now afford it. Their prices are not public and we have not compared them with ours. Ecolibrium sells energy analytics to large industries and buildings. Verdigris puts one sensor on an electrical panel, mainly for large buildings and hotels. Our aim is narrower: one low-cost box that watches up to four machines, keeps working with no internet, and gives the owner a plain "check this machine" with a technician's inspection note. We do not claim that any one of these ideas is new. The combination for the smallest workshops is what we want to test.

## Architecture

```mermaid
flowchart LR
M1["Machine 1: current clip + vibration chip"] --> MUX
M2["Machine 2"] --> MUX
M3["Machine 3"] --> MUX
M4["Machine 4"] --> MUX
MUX["Four vibration chips behind an I2C multiplexer (TCA9548A). Four current clips on separate ADC inputs"] --> ESP
ESP["ESP32 box: reads sensors, simple on-board rule"] --> LED["Lamp and buzzer: local warning"]
ESP -->|"USB serial now, wireless planned"| LAP["Laptop or small local processor: Isolation Forest, Watcher levels"]
LAP --> PH["Owner's phone: alerts and set voice prompts"]
LAP --> AS["Assistant: history, inspection note, owner approval"]
AS -.->|"only with signal and the owner's yes (simulated)"| EXT["Mechanic and part dealer"]
```

Who does what. The ESP32 reads the sensors, prints one line of numbers per window and runs a simple far-from-normal rule that drives the lamp and buzzer, so a local warning works with no laptop or phone. The full model runs on a laptop or small local processor. The phone shows alerts and talks to the owner with set voice prompts. The internet is used only for outside steps. In this repo the phone is a text interface that stands in for the app, which is not built.

## Components for a four-machine box

| Part | Qty | Price each | Role | Status |
|---|---|---|---|---|
| ESP32 board | 1 | about Rs 405 | Reads sensors, on-board warning, sends readings | Firmware written for one machine, never run on a board |
| SCT-013 clip-on current sensor | 4 | about Rs 411 | Running or idle, load, electrical trouble | Not tested |
| MPU6050 vibration chip | 4 | about Rs 141 | Looseness, imbalance, rough running | Its bandwidth is about 260 Hz, so it may miss early bearing wear |
| I2C multiplexer (for example TCA9548A) | 1 | not priced yet | The MPU6050 has only two I2C addresses, so four on one bus need it | Not built |
| ADC for four current channels | 1 | not priced yet | The ESP32's own ADC is noisy and nonlinear. Options: ADC1 pins, or an ADS1115 | Not decided |
| Lamp and buzzer | 1 | not priced yet | Local warning | In the firmware |
| Laptop or small local processor | 1 | not included | Runs the full model | A laptop in the first prototype |

The priced parts add up to about Rs 2,613 (405 + 4 x 411 + 4 x 141, hobby-shop prices). That leaves out the multiplexer, the ADC, the case, cables, power supply and the laptop. Our assumed selling price of Rs 5,000 per four-machine box is an assumption and has not been tested with owners.

## AI methodology

The detector (`ramukaka/detector.py`) learns what normal looks like for each machine and never sees a fault while learning. It works in three layers.

| Layer | What it does |
|---|---|
| 1. State | The current tells idle from running (below 0.5 A counts as idle). A heavy-load state is planned and not built. |
| 2. Compare with the baseline | Each machine has its own model for each state. A window is odd if an Isolation Forest (200 trees, contamination 0.01) finds it unusual, or if any one scaled number is more than 4 spreads from normal. The four numbers per window are current RMS, change in current, vibration RMS and vibration peak. |
| 3. Persistence | An alert comes only if the oddness lasts across several windows, so one noisy reading does nothing. |

The `Watcher` turns the last 6 windows into one of three levels.

| Level | Rule | Meaning |
|---|---|---|
| Normal | Fewer than 4 odd windows | Readings are within the baseline |
| Warning | 4 or more odd windows | Persistent deviation, keep watching |
| Inspect | All 6 windows odd | Sustained anomaly, a technician should check |

The limits 4 of 6 and 6 of 6 are our starting values. They have not been tested on a real machine and will be tuned in the prototype. The alert never names a broken part. It says which machine to check and what to look at, for example the mounting, alignment and bearings.

Calibration has two stages. Stage 1 is a lab motor: healthy readings under several operating conditions train a first baseline, then we apply controlled changes such as extra load or a loose mount. Stage 2 is real deployment: weeks of normal running, with the baseline updated only after verification and compared with a technician's observations. The Python code never retrains on its own and never learns from data flagged as suspicious. One more point: the firmware learns its own simple baseline from the first 2000 windows after power-up, about half an hour, so it must be started while the machine is healthy.

## Agent workflow

| Step | What happens | Needs signal | Owner's yes |
|---|---|---|---|
| 1. Detect | The model raises Warning or Inspect for one machine | No | No |
| 2. Alert | Lamp and buzzer on the box, message on the phone | Phone link only | No |
| 3. Add context | A worker's voice note is attached to the machine's history. The first prototype uses set prompts. | No | No |
| 4. Plan | The assistant picks a quiet hour from the idle windows and writes an inspection note | No | No |
| 5. Ask | It asks the owner before anything that costs money or stops production | No | Yes |
| 6. Contact | After the yes, it calls mechanics and dealers in order and moves to the next if one does not answer. Simulated in this repo. | Yes. Waits in a queue until signal returns | Already given |
| 7. Record | The outcome goes into the machine's history | No | No |

Offline mode covers sensor monitoring, local alerts, machine history and basic inspection suggestions. Connected mode adds mechanic contact, parts inquiries and notifications. Nothing goes out without the owner's yes.

Steps 4 to 7 are built as an agent in Lyzr Agent Studio (model: OpenAI gpt-6-astra). We tested it on 7 Dec 2026 with an alert carrying the numbers shown on our demo dashboard. In that demo we pasted the alert into the Lyzr Playground by hand. Since 13 Dec, `ramukaka/live.py` sends the alert to the agent through Lyzr's API by itself when a machine reaches Inspect (tested against a stand-in server, not yet with the board). Mechanics are contacted through a WhatsApp link that opens with the agent's message typed in; the owner presses send. The agent's instructions, the alert and the full demo run are in `agent/`.

## Evidence so far

`experiments/cwru_validation.py` runs the same two checks as the detector (Isolation Forest plus the far-from-normal check) on the Case Western Reserve University bearing data, which is real vibration recorded on a lab test rig. It is a separate script. It uses three vibration numbers per window (RMS, peak and kurtosis, 2048 samples at 12 kHz), not the four numbers of the full detector, and it counts odd windows one by one, without the 4-of-6 rule. The output is saved in `experiments/cwru_results.txt`.

Set-up: the four normal recordings (motor loads 0 to 3) are each split in time. The first 70% of every recording trains the model and the last 30% is held out. Faulty recordings are never shown to the model. The Isolation Forest uses 300 trees, contamination 0.01 and random_state 0.

| Test | Result |
|---|---|
| Held-out normal windows flagged by mistake | 2.0% |
| Fault windows flagged (ball, inner race, outer race, all sizes in the data) | 100% |
| One motor load left out of the learning, normal windows flagged by mistake | 28.6% (load 0), 1.7% (load 1), 1.7% (load 2), 0.8% (load 3) |

Do not read this as the accuracy we will get. The faults in that data were cut into the bearings on purpose and shake 2 to 10 times harder than a healthy bearing. Early wear in a workshop will be much harder to see. The rig has no current sensor, so only vibration was used. The 29% result is a real limit: if a machine runs at a load the box never saw while learning, it can raise false alarms, so the baseline has to cover the loads we expect. A 2025 low-cost ESP32 study reached about 73%, and we expect to land nearer that than to 100%.

To reproduce, download the CWRU data from the Case Western Reserve University Bearing Data Center (or clone a copy such as `XiongMeijing/CWRU-1`). The script expects a `Normal` folder and a `12k_DE` folder of `.mat` files inside the folder you point it at. We did not copy the data into this repo. We last ran it with numpy 2.5, scipy 1.18 and scikit-learn 1.9.

### Follow-up on the 28.6% (13 Dec 2026)

`experiments/cwru_load_check.py` counts what the owner would actually see (Warning and Inspect events from the 4-of-6 rule) and tries shape features that change less with load: crest factor and kurtosis, plus a check for very large vibration jumps. Output in `experiments/cwru_load_check_results.txt`.

| One motor load left out of learning | Current features | Shape features + jump check |
|---|---|---|
| Healthy windows of that load flagged (load 0) | 28.6%, 2 Warning and 1 Inspect events in 20 s | 1.7%, no events |
| Fault recordings at the unseen load reaching Inspect | 60 of 60 | 60 of 60 |

We chose the shape features and the jump limit after seeing these same recordings, so this is a promising second look, not a fresh test. The box does not use them yet: the firmware would have to send kurtosis too.

`experiments/frozen_check.py` then tested the same settings, unchanged, on data they were not chosen on (output in `experiments/frozen_check_results.txt`):
- CWRU's normal recordings are at 48 kHz, but our earlier scripts compared them with 12 kHz fault recordings, so part of the difference could be the sample rate. With 24 fault recordings at 48 kHz that we had never used, both the current features and the shape features catch 24 of 24, also at a load left out of learning.
- On the KAIST motor (a different machine) we could test only part of the idea, crest factor without kurtosis. A load it never learned gave 0 Warnings instead of 30 per hour, and bearing faults were still caught 4 of 4. But misalignment dropped to 1 of 4 and unbalance to 0 of 4. So the shape idea cuts false alarms on two machines, at a cost on faults that change the current or the shake without changing its shape. The false-alarm number on a new load has still not been checked on healthy data from a third machine.

### Real motor with current and vibration (KAIST data)

`experiments/kaist_check.py` runs the repo's own detector on 720 one-second windows we cut from the KAIST rotating-machine dataset (lab motor, one phase of current, vibration reduced to about 1 kHz, 2 Nm and 4 Nm load). Output in `experiments/kaist_check_results.txt`.

| Learned | Healthy, false Warnings | Bearing outer and inner race | Misalignment | Unbalance |
|---|---|---|---|---|
| 2 Nm only | 0 at 2 Nm; 30 per hour at 4 Nm, which it never learned | 4/4 rounds, Warning in 4 s, Inspect in 6 s | 4/4, Inspect in 6 s | 2 Nm: Warning 3/4 after about 27 s, no Inspect |
| 2 Nm and 4 Nm | 0 at both loads | 4/4, 4 s and 6 s | 1/4 | 0/4 |

We also tested a "load guard" that uses the current to say "new load, learning" instead of alarming. It removed the false alarms but hid real faults that change the current, so we do not use it. The fix that works on both datasets is to learn every load the machine runs at, and mild unbalance stays hard to catch. One recording per condition, so the 4 rounds are repeats, not independent trials.

## What works and what does not

| Item | Status |
|---|---|
| Detector, simulator, assistant steps, alert levels | Work. 7 tests pass |
| CWRU real-data check | Done, with the caveats above |
| Real motor test | Our bench motor and sensors are real, but we have no measured results from them yet. `python -m ramukaka.demo` uses made-up data, so its numbers only show that the code runs. Lab data checks: CWRU and KAIST, below |
| Firmware for the 4-machine design (SCT-013, MPU6050) | `firmware/ramu_kaka`, written for one machine, never run on a board |
| Four machines on one board | Needs the multiplexer. Not built and not in the price estimate |
| Wireless link from box to laptop | Not built. The firmware prints over USB serial |
| Phone app and voice prompts | Not built. A text interface stands in |
| Speech recognition in Indian languages | Not built. A 2026 benchmark by Josh Talks and AI4Bharat reported high error for some global models on Indian speech |
| Dashboard in the 5 Dec video | Simulated numbers, labelled on screen. Kept as the demo mode of `dashboard/ramu_kaka_dashboard.html` |
| Live dashboard with real readings | The same page in live mode, fed by the box over USB. No slider, no fake fault button. Tested with the firmware's own output from a PC run, not yet with our board. See `VERIFY.md` |
| Firmware for our bench parts (INA219, ADXL345, LEDs, DFPlayer, L298N) | Compiles for the NodeMCU (ESP8266 core 3.1.2, no errors or warnings). Its logic runs on a PC with a simulated motor and its output drives live mode to Inspect (`tests/test_firmware_host.py`). Not yet flashed on our board. ESP32 build not checked. The sketch used in the video was not kept |
| Lyzr agent (plan, owner's yes, mechanic, history) | Built in Lyzr Agent Studio and tested on one alert. `live.py` now calls it by itself at Inspect, through the API. Tested with a stand-in server, not yet live. See `agent/` |
| Contacting mechanics | WhatsApp link with the agent's message; the owner presses send. Free, no paid API. Next mechanic if the first does not pick up |
| Payment, dealers | Not built |
| Offline | Lights and voice on the box need no internet. Alerts for the agent wait in an outbox file until the internet is back |
| Testing plan (recall, false-alarm rate, alert delay, uptime) | Not run yet. Precision and F1 need properly labelled data we do not have |
| Running cost of the assistant | Unknown |

## Implementation roadmap

| Phase | Work | Output |
|---|---|---|
| 1. Prototype on one small motor (23 Nov to 15 Dec 2026, if shortlisted) | Wire one box. Record normal running, then extra load and a loose mount. Replace the USB cable with a wireless link | Recall, false-alarm rate, alert delay and uptime measured and reported, including what the box misses |
| 2. Four-machine build | Add the multiplexer and four current channels. Check the Rs 2,613 estimate against real prices | Working four-machine box and a full cost list |
| 3. Phone and voice | Phone app with set voice prompts, and a queue for outside actions. Later, test an Indian-language speech model | Owner can see alerts and answer yes or no by voice |
| 4. Real workshop | With the owner's permission, weeks of normal running on one real machine. Update the baseline only after verification, tune the limits, talk to owners about price | Stage 2 calibration results and a tested price |

## Run it

```
pip install -r requirements.txt
python -m ramukaka.demo
python -m pytest
```

### Live mode with the box

1. Flash `firmware/ramu_kaka_bench/ramu_kaka_bench.ino` (check the pins first).
2. Optional, for the agent: set `LYZR_API_KEY` to your key from Lyzr (Account, API keys). Never commit it. Copy `contacts.example.json` to `contacts.json` and put in your mechanics' numbers.
3. Run `python -m ramukaka.live --port COM5` (Windows) or `--port /dev/ttyUSB0` (Linux), and open http://localhost:8765.
4. Keep the motor running normally for the first minute while Kaka learns. Every reading is saved to `ramu_kaka_log.csv`.

To try it without a board: `python -m ramukaka.live --replay experiments/sample_run_firmware_sim.csv` (output of our firmware running on a PC with a simulated motor). What is verified and the steps to verify the rest are in `VERIFY.md`. The plan for real tests is in `FIELD_TEST.md`, and `experiments/bench_proof.py` turns logged runs into the results table.

## References

| Source | Used for | Link |
|---|---|---|
| Low-cost ESP32 anomaly detection with Isolation Forest (MDPI Sensors, 2025) | Same chip class and method, about 73% in a lab | https://www.mdpi.com/1424-8220/25/21/6610 |
| Low-cost stator current sensing with ESP32 | Current sensing on an ESP32 | https://pmc.ncbi.nlm.nih.gov/articles/PMC6719952 |
| Vibration versus stator current for bearing faults | Why we add vibration to current | https://scispace.com/pdf/comparison-between-vibration-and-stator-current-analysis-for-28len2750p.pdf |
| Electric motor failure statistics (Reliability magazine) | Bearings cause 41% to 60% of failures in surveys of large motors | https://reliamag.com/topics/guides/electric-motor-failure-statistics |
| MIMII machine sound dataset | Why we use contact sensing, not a microphone. External research, not our result | https://github.com/BA-HanseML/NF_Prj_MIMII_Dataset |
| Voice of India speech benchmark | Speech risk on Indian languages | https://analyticsindiamag.com/ai-news/ai4bharat-josh-talks-benchmark-flags-55-error-rate-for-openai-in-indian-speech |
| Single-point fault detection on ships (MIT) | Later research idea, not promised | https://emsg.mit.edu/wp-content/uploads/2024/12/Dashboard_Nonintrusive_Electromechanical_Fault_Detection_and_Diagnostics.pdf |
| Load disaggregation for textile motors | Later research idea, not promised | https://arxiv.org/html/2601.01616v1 |
| CWRU Bearing Data Center | Real-data check | https://engineering.case.edu/bearingdatacenter |
| KAIST rotating-machine dataset (CC BY 4.0) | Real motor current and vibration check | https://data.mendeley.com/datasets/ztmf3m7h5x |

## Credits and licence

The reference photos in our deck are from Akul Verma's motor test bench on ElectronicWings (Apache-2.0). Licence for this repo: MIT.
