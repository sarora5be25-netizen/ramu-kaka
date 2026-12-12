"""Turns logged runs of OUR OWN motor into the proof table judges ask for.

Record runs with the live tool, one label per run, for example:

    python -m ramukaka.live --port COM5 --label normal --log run01_normal.csv
    python -m ramukaka.live --port COM5 --label "clay weight" --log run11_clay.csv

Then:

    python experiments/bench_proof.py logs/*.csv

What it reports, with the same detector and Watcher as the box:
  - healthy running: odd windows, Warning and Inspect events per hour
    (learned from the first half of each "normal" run, tested on the second half
    and on any normal run it never learned from)
  - each fault run: whether it reached Warning and Inspect, and how many seconds
    after the run started

Rules for honest numbers (see FIELD_TEST.md): keep the supply voltage fixed,
fix the ADXL345 to the motor body, start every fault run with the fault already
in place, and never delete a run because its result looks bad.
"""
import csv
import sys
from collections import defaultdict
import numpy as np

sys.path.insert(0, ".")
from ramukaka.detector import Baseline, Watcher  # noqa: E402


def read(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    X = np.array([[float(r["current_rms_A"]), float(r["current_change_A"]),
                   float(r["vib_rms_g"]), float(r["vib_peak_g"])] for r in rows])
    t = np.array([float(r["time"]) for r in rows])
    label = (rows[0].get("label") or "unlabelled").strip() if rows else "empty"
    return label, t, X


def run_watcher(base, X):
    w = Watcher(base)
    levels = []
    for x in X:
        w.push(x)
        levels.append(w.level())
    return levels


def events(levels, name):
    n, inside = 0, False
    for lv in levels:
        hit = lv == name or (name == "Warning" and lv == "Inspect")
        if hit and not inside:
            n += 1
        inside = hit
    return n


def first(levels, t, name):
    for lv, ti in zip(levels, t):
        if lv == name or (name == "Warning" and lv == "Inspect"):
            return ti - t[0]
    return None


def main(paths, idle_below=0.10):
    runs = defaultdict(list)
    for p in paths:
        label, t, X = read(p)
        if len(X):
            runs[label].append((p, t, X))
    normal = runs.pop("normal", [])
    if not normal:
        sys.exit("need at least one run labelled 'normal'")
    learn = np.vstack([X[: len(X) // 2] for _, _, X in normal])
    base = Baseline(idle_below=idle_below).fit(learn, min_windows=30)
    print(f"learned from {len(learn)} healthy windows (first half of {len(normal)} normal runs)\n")

    secs = odd = wn = ins = 0
    tot = 0
    for p, t, X in normal:
        Xh, th = X[len(X) // 2:], t[len(t) // 2:]
        lv = run_watcher(base, Xh)
        secs += th[-1] - th[0] if len(th) > 1 else 0
        odd += sum(base.is_odd(x) for x in Xh)
        tot += len(Xh)
        wn += events(lv, "Warning")
        ins += events(lv, "Inspect")
    hours = max(secs / 3600, 1e-9)
    print("Healthy running (held-out halves)")
    print(f"  {tot} windows, {secs / 60:.1f} minutes")
    print(f"  odd windows: {odd / max(tot, 1):.1%}")
    print(f"  Warning events: {wn} ({wn / hours:.1f} per hour), Inspect events: {ins} ({ins / hours:.1f} per hour)\n")

    print(f"{'fault':20s}{'runs':>5s}{'reached Warning':>17s}{'reached Inspect':>17s}{'median s to Warning':>21s}{'median s to Inspect':>21s}")
    for label, rs in sorted(runs.items()):
        tw, ti, cw, ci = [], [], 0, 0
        for p, t, X in rs:
            lv = run_watcher(base, X)
            a, b = first(lv, t, "Warning"), first(lv, t, "Inspect")
            if a is not None:
                cw += 1
                tw.append(a)
            if b is not None:
                ci += 1
                ti.append(b)
        mw = f"{np.median(tw):.0f}" if tw else "-"
        mi = f"{np.median(ti):.0f}" if ti else "-"
        print(f"{label:20s}{len(rs):>5d}{f'{cw}/{len(rs)}':>17s}{f'{ci}/{len(rs)}':>17s}{mw:>21s}{mi:>21s}")


if __name__ == "__main__":
    main(sys.argv[1:])
