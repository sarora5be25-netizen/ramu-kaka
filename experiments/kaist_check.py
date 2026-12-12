"""Real motor check with CURRENT and vibration (KAIST data), using the repo's
own detector and Watcher.

Data: experiments/kaist_windows.csv, 720 one-second windows we cut on 2 Dec 2026
from the KAIST rotating-machine dataset (Mendeley Data, ztmf3m7h5x, CC BY 4.0):
one phase of motor current, housing-A vibration reduced to about 1 kHz (what a
cheap MEMS accelerometer gives), the same four numbers per window as the box.
Lab motor, three-phase, 2 Nm and 4 Nm load. Not a workshop machine.

Two questions:
1. Does the box's detector catch real faults on a real motor, and how fast?
2. A load the box never learned caused false alarms (CWRU and KAIST both).
   The box has a current sensor, and current tells the load. Fix tested here,
   the LOAD GUARD: if the current is far outside every load the box learned,
   the box says "new load, learning" instead of raising an alarm. A very large
   vibration jump (RMS more than 6 spreads) still alarms.

Protocol (same as 2 Dec): learn 90 s of healthy running per learned load,
4 rounds each holding out a different 30 s healthy block, then stream each
recording through the Watcher. Warning = 4 of the last 6 windows odd,
Inspect = all 6. Faults are never shown while learning.

Result (kaist_check_results.txt): the load guard stops the false alarms at an
unlearned load, but it also hides real faults that change the current
(misalignment, and bearings once two loads are learned). We do NOT use it in
the box. Learning every load the machine runs at is still the fix.

Limits: one 120 s (bearing: 60 s) recording per condition, so the 4 rounds are
repeats on the same recordings, not independent trials. One fault size each.

Run: python experiments/kaist_check.py
"""
import csv
import os
import sys
from collections import defaultdict
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ramukaka.detector import Baseline  # noqa: E402

HERE = os.path.dirname(__file__)
GUARD_Z = 4.0      # current this many spreads outside every learned load = new load
RMS_JUMP = 6.0     # vibration this far out still alarms, even at a new load


def load():
    data = defaultdict(list)
    with open(os.path.join(HERE, "kaist_windows.csv")) as f:
        for r in csv.DictReader(f):
            data[(r["condition"], int(r["load_Nm"]))].append(
                [float(r["current_rms_A"]), float(r["current_change_A"]),
                 float(r["vib_rms_g"]), float(r["vib_peak_g"])])
    return {k: np.array(v) for k, v in data.items()}


class Guarded:
    """Baseline per learned load + the load guard."""
    def __init__(self, train_by_load):
        allx = np.vstack(list(train_by_load.values()))
        self.base = Baseline(idle_below=0.5).fit(allx, min_windows=30)
        self.loads = [(x[:, 0].mean(), x[:, 0].std() + 1e-9) for x in train_by_load.values()]
        self.vib = (allx[:, 2].mean(), allx[:, 2].std() + 1e-9)

    def new_load(self, x):
        return all(abs(x[0] - m) / s > GUARD_Z for m, s in self.loads)

    def judge(self, x, guard):
        """'odd', 'ok' or 'new load'."""
        if guard and self.new_load(x):
            big = abs(x[2] - self.vib[0]) / self.vib[1] > RMS_JUMP
            return "odd" if big else "new load"
        return "odd" if self.base.is_odd(x) else "ok"


def stream(model, X, guard):
    """Watcher rule on the judged windows. Returns first second of Warning and
    Inspect, number of Warning events, and how many windows said 'new load'."""
    recent, fw, fi, warn, inside, newl = [], None, None, 0, False, 0
    for t, x in enumerate(X):
        j = model.judge(x, guard)
        newl += j == "new load"
        recent = (recent + [j == "odd"])[-6:]
        n = sum(recent)
        w = n >= 4
        if w and not inside:
            warn += 1
        inside = w
        if w and fw is None:
            fw = t + 1
        if len(recent) == 6 and n == 6 and fi is None:
            fi = t + 1
    return fw, fi, warn, newl


def main():
    d = load()
    faults = [("bearing_outer_race", 2), ("bearing_inner_race", 2), ("misalignment_03", 2),
              ("unbalance_1751mg", 2), ("unbalance_1751mg", 4)]
    for learned in ([2], [2, 4]):
        for guard in (False, True):
            name = f"learned {' and '.join(f'{l} Nm' for l in learned)}, load guard {'ON' if guard else 'off'}"
            print(f"\n=== {name} ===")
            res = defaultdict(list)
            for rnd in range(4):
                train, held = {}, {}
                for l in learned:
                    h = d[("healthy", l)]
                    mask = np.ones(len(h), bool)
                    mask[rnd * 30:(rnd + 1) * 30] = False
                    train[l], held[l] = h[mask], h[~mask]
                m = Guarded(train)
                for l in (2, 4):
                    X = held[l] if l in learned else d[("healthy", l)]
                    fw, fi, warn, newl = stream(m, X, guard)
                    res[("healthy", l)].append((warn, len(X), newl))
                for f in faults:
                    res[f].append(stream(m, d[f], guard))
            for l in (2, 4):
                r = res[("healthy", l)]
                w = sum(x[0] for x in r)
                secs = sum(x[1] for x in r)
                nl = sum(x[2] for x in r)
                seen = "learned" if l in learned else "NEVER learned"
                print(f"  healthy {l} Nm ({seen}): {w} Warning events in {secs} s "
                      f"({w / secs * 3600:.0f} per hour); windows marked 'new load': {nl}/{secs}")
            for f in faults:
                r = res[f]
                cw = sum(x[0] is not None for x in r)
                ci = sum(x[1] is not None for x in r)
                tw = [x[0] for x in r if x[0] is not None]
                ti = [x[1] for x in r if x[1] is not None]
                nl = sum(x[3] for x in r)
                print(f"  {f[0]:20s} {f[1]} Nm: Warning {cw}/4"
                      + (f" (median {np.median(tw):.0f} s)" if tw else "")
                      + f", Inspect {ci}/4" + (f" (median {np.median(ti):.0f} s)" if ti else "")
                      + (f", 'new load' windows {nl}" if guard else ""))


if __name__ == "__main__":
    main()
