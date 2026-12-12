"""Follow-up to cwru_validation.py: the 28.6% false-alarm problem.

cwru_validation.py found that when one motor load is left out of learning,
28.6% of that load's healthy windows (load 0) are flagged. This script asks
two questions on the same CWRU data:

1. What does the owner actually see? The box does not alarm on one odd
   window. It uses the Watcher: Warning when 4 of the last 6 windows are odd,
   Inspect when all 6 are. So we count Warning and Inspect EVENTS on healthy
   running, and how many windows a fault takes to reach them.

2. Does a load-robust feature set help? RMS and peak grow with load. Crest
   factor (peak / RMS) and kurtosis describe the SHAPE of the vibration, which
   bearing faults change (sharp impacts) and load changes much less.

Feature sets compared:
  A  rms, peak, kurtosis          (what cwru_validation.py and the box use now)
  B  crest factor, kurtosis       (shape only)
  C  B, plus a "big jump" check: also odd when RMS is more than RMS_JUMP
     spreads from normal (a fault that shakes much harder without changing
     the shape is still caught)

Same model as the rest of the repo: StandardScaler + Isolation Forest (300
trees, contamination 0.01, random_state 0) + the far-from-normal check
(any feature more than 4 spreads away). Faults are never shown while learning.

Honest notes:
  - We chose sets B and C after seeing set A fail on load 0, and we picked
    RMS_JUMP = 6 on this same data (8 and 10 also tested: 58/60 and 57/60
    faults reach Inspect). So B and C are a second look at the same data,
    not a fresh test. They need checking on new data, ideally our own motor.
  - Windows are 2048 samples (0.17 s at 12 kHz), as in cwru_validation.py.
    The box uses about 1 s windows, so "6 windows" here is about 1 second.
  - CWRU faults were cut into the bearings on purpose. Real early wear is
    much harder to see. This is still lab data.

Run: python experiments/cwru_load_check.py /path/to/Data
"""
import glob
import os
import sys
import numpy as np
from scipy.io import loadmat
from scipy.stats import kurtosis
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

WIN = 2048
FS = 12000
RMS_JUMP = 6.0


def load_de(path):
    m = loadmat(path)
    key = [k for k in m if k.endswith("_DE_time")][0]
    return m[key].ravel().astype(float)


def feats(sig, which):
    out = []
    for i in range(0, len(sig) - WIN + 1, WIN):
        w = sig[i:i + WIN] - sig[i:i + WIN].mean()
        rms = np.sqrt(np.mean(w ** 2))
        peak = np.abs(w).max()
        k = kurtosis(w)
        out.append([rms, peak, k] if which == "A" else
                   [peak / rms, k] if which == "B" else [peak / rms, k, rms])
    return np.array(out)


class Model:
    """Set C passes [crest, kurtosis, rms]: the forest and the 4-spread check
    see only the shape (first two columns), RMS gets the big-jump check."""
    def __init__(self, X, jump=False):
        self.jump = jump
        S = X[:, :2] if jump else X
        self.sc = StandardScaler().fit(S)
        self.f = IsolationForest(n_estimators=300, contamination=0.01,
                                 random_state=0).fit(self.sc.transform(S))
        if jump:
            self.rms_mean, self.rms_sd = X[:, 2].mean(), X[:, 2].std() + 1e-12

    def odd(self, X):
        z = self.sc.transform(X[:, :2] if self.jump else X)
        o = (self.f.predict(z) == -1) | (np.abs(z).max(axis=1) > 4.0)
        if self.jump:
            o |= np.abs(X[:, 2] - self.rms_mean) / self.rms_sd > RMS_JUMP
        return o


def watcher(odd, window=6, need=4):
    """Counts Warning and Inspect events, the way ramukaka.detector.Watcher raises them.
    An event starts when the level rises to it and ends when it drops below it."""
    warn = insp = 0
    in_w = in_i = False
    first_w = first_i = None
    for t in range(len(odd)):
        recent = odd[max(0, t - window + 1):t + 1]
        n = int(recent.sum())
        w = n >= need
        i = len(recent) == window and n == window
        if w and not in_w:
            warn += 1
            first_w = t + 1 if first_w is None else first_w
        if i and not in_i:
            insp += 1
            first_i = t + 1 if first_i is None else first_i
        in_w, in_i = w, i
    return warn, insp, first_w, first_i


def main(data_dir):
    normal = sorted(glob.glob(os.path.join(data_dir, "Normal", "*.mat")))
    faults = sorted(glob.glob(os.path.join(data_dir, "12k_DE", "*.mat")))
    raw_n = {os.path.basename(p)[:-4]: load_de(p) for p in normal}
    raw_f = {os.path.basename(p)[:-4]: load_de(p) for p in faults}
    names = list(raw_n)
    win_s = WIN / FS

    for which, label in (("A", "rms, peak, kurtosis (current box)"),
                         ("B", "crest factor, kurtosis (shape only)"),
                         ("C", f"shape, plus RMS big-jump check at {RMS_JUMP:g} spreads")):
        J = which == "C"
        nw = {n: feats(s, which) for n, s in raw_n.items()}
        fw = {n: feats(s, which) for n, s in raw_f.items()}
        print(f"\n=== Feature set {which}: {label} ===")

        # learn all four loads (first 70% of each), test held-out 30% and faults
        m = Model(np.vstack([v[: int(len(v) * 0.7)] for v in nw.values()]), J)
        held = [v[int(len(v) * 0.7):] for v in nw.values()]
        hw = sum(len(h) for h in held)
        ow = sum(int(m.odd(h).sum()) for h in held)
        ev = [watcher(m.odd(h)) for h in held]
        hours = hw * win_s / 3600
        print(f"all loads learned. held-out healthy: {ow}/{hw} windows odd ({ow / hw:.1%}), "
              f"Warning events {sum(e[0] for e in ev)}, Inspect events {sum(e[1] for e in ev)} "
              f"in {hw * win_s:.0f} s of running")
        caught_w = caught_i = 0
        tw, ti = [], []
        for n, X in fw.items():
            w, i, fw_, fi = watcher(m.odd(X))
            caught_w += w > 0
            caught_i += i > 0
            if fw_:
                tw.append(fw_)
            if fi:
                ti.append(fi)
        print(f"  fault recordings reaching Warning: {caught_w}/{len(fw)}, Inspect: {caught_i}/{len(fw)}; "
              f"median windows to Warning {np.median(tw):.0f}, to Inspect {np.median(ti):.0f}")

        print("one load left out of learning (healthy windows of that load):")
        for k, held_name in enumerate(names):
            tr = np.vstack([nw[n] for n in names if n != held_name])
            m2 = Model(tr, J)
            o = m2.odd(nw[held_name])
            w, i, _, _ = watcher(o)
            secs = len(o) * win_s
            # faults at the unseen load (file suffix _k is motor load k)
            fl = [X for n, X in fw.items() if n.endswith(f"_{k}")]
            fc = sum(watcher(m2.odd(X))[1] > 0 for X in fl)
            print(f"  load {k}: {o.mean():6.1%} windows odd, {w:3d} Warning and {i:3d} Inspect events "
                  f"in {secs:.0f} s; faults at this load reaching Inspect: {fc}/{len(fl)}")


if __name__ == "__main__":
    main(sys.argv[1])
