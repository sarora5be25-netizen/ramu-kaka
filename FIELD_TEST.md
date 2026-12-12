# Test plan: from bench to a real workshop

Our video shows a bench DC motor and a dashboard driven by simulated numbers. This plan is how we replace both with measured results. Nothing below has been run yet. Every number we report will come from `experiments/bench_proof.py` on logs that we keep in the repo.

## Stage 1: bench motor, real readings (first)

Set-up
- Flash `firmware/ramu_kaka_bench` and check the pins against the wiring.
- Screw the motor to a wooden block and fix the ADXL345 to the motor body, not the breadboard.
- Keep the bench supply at one fixed voltage for every run. Turning the voltage knob is not a machine fault.
- Run `python -m ramukaka.live --port COM5 --label <what is happening> --log logs/<run>.csv` for every run. Each reading is saved.

Runs
| Run | How | Count | Length |
|---|---|---|---|
| Normal | Motor running, nothing touched | 10 | 10 minutes each |
| Imbalance | Clay weight stuck on the wheel | 5 | 2 minutes each |
| Loose mount | One mounting screw loosened | 5 | 2 minutes each |
| Extra load | Friction pad pressed on the shaft with a fixed weight | 5 | 2 minutes each |

Rules
- Start each fault run with the fault already in place.
- Keep every run, including ones that look bad. Note anything odd in `logs/notes.md`.
- Two team members check each label.

What we report (from `experiments/bench_proof.py`)
- Healthy running: odd windows, Warning and Inspect events per hour.
- Each fault: runs that reached Warning and Inspect, and seconds to each.
- What the box missed.

## Stage 2: one real machine in a small workshop

- With the owner's written permission, put the box on one machine (for example an atta chakki motor or a powerloom in Amritsar or Patiala). Clamp-on current sensor, vibration sensor on the motor body. No change to the machine's wiring.
- Learn normal running over the first days, covering every load the machine normally runs at. Our CWRU and KAIST checks both show that a load the box never learned causes false alarms (see `experiments/`).
- Run for at least 2 weeks. The owner or a worker writes down every real stop, repair and unusual sound, with the time.
- Compare the box's Warnings and Inspects with that diary: real problems caught, false alarms per week, problems missed.
- Ask the owner: was the Hindi message clear, did he approve the inspection, did the mechanic come.

## Stage 3: cost check

- Buy the parts for one 4-machine box at retail and list real prices next to our Rs 2,613 estimate.
- Time one install. Ask two local electricians what they would charge to install and service it.
