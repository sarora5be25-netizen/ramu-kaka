"""A check of the shape-feature idea on recordings it was NOT tuned on.

cwru_load_check.py picked set C (crest factor and kurtosis, plus an RMS
big-jump check at 6 spreads) after looking at the 12 kHz fault recordings.
Here every setting is frozen as it was, and we test on data that played no
part in choosing it.

Part 1. CWRU 48 kHz fault recordings (folder 48k_DE, never used before).
  CWRU recorded its normal runs at 48 kHz. Our earlier scripts compared those
  with 12 kHz fault recordings, so part of the difference they saw could come
  from the sample rate, not the fault. Here normal and faulty are both 48 kHz.
  Question: are the faults still caught, also at a load the box never learned?

Part 2. KAIST real motor (a different machine). Our per-second KAIST windows
  have RMS and peak but no kurtosis, so only part of the idea can be tested:
  crest factor (peak / RMS) and the current change, plus the same RMS
  big-jump check. Question: does a load it never learned still cause false
  alarms, and what does it miss?

Run: python experiments/frozen_check.py /path/to/CWRU/Data
"""
import glob
import os
import re
import sys
import numpy as np
from scipy.io import loadmat

sys.path.insert(0, os.path.dirname(__file__))
from cwru_load_check import feats, Model, watcher, load_de  # noqa: E402
import kaist_check as K  # noqa: E402
from sklearn.ensemble import IsolationForest  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402


def load_de_48k(path):
    """48k files in this copy of the data hold more than one variable; take the
    drive-end signal that belongs to the file's main recording."""
    m = loadmat(path)
    keys = [k for k in m if not k.startswith("__")]
    main = [k for k in keys if re.fullmatch(r"X\d+", k)]
    if main and main[0] + "_DE_time" in m:
        return m[main[0] + "_DE_time"].ravel().astype(float)
    return m[[k for k in keys if k.endswith("_DE_time")][0]].ravel().astype(float)


def part1(data_dir):
    rn = {os.path.basename(p)[:-4]: load_de(p) for p in sorted(glob.glob(os.path.join(data_dir, "Normal", "*.mat")))}
    rf = {os.path.basename(p)[:-4]: load_de_48k(p) for p in sorted(glob.glob(os.path.join(data_dir, "48k_DE", "*.mat")))}
    names = list(rn)
    print(f"Part 1: CWRU, {len(rf)} fault recordings at 48 kHz, settings frozen")
    for which in "AC":
        J = which == "C"
        nw = {n: feats(s, which) for n, s in rn.items()}
        fw = {n: feats(s, which) for n, s in rf.items()}
        m = Model(np.vstack([v[: int(len(v) * 0.7)] for v in nw.values()]), J)
        ci = sum(watcher(m.odd(X))[1] > 0 for X in fw.values())
        per = []
        for k, h in enumerate(names):
            m2 = Model(np.vstack([nw[n] for n in names if n != h]), J)
            fl = [X for n, X in fw.items() if n.endswith(f"_{k}")]
            per.append(f"load {k}: {sum(watcher(m2.odd(X))[1] > 0 for X in fl)}/{len(fl)}")
        label = "current box (rms, peak, kurtosis)" if which == "A" else "set C (shape + RMS jump)"
        print(f"  {label}: all loads learned, faults reaching Inspect {ci}/{len(fw)}; "
              f"load left out of learning, its faults reaching Inspect: {', '.join(per)}")


class CrestModel:
    def __init__(self, T):
        F = np.c_[T[:, 3] / T[:, 2], T[:, 1]]
        self.sc = StandardScaler().fit(F)
        self.f = IsolationForest(n_estimators=200, contamination=0.01, random_state=0).fit(self.sc.transform(F))
        self.m, self.sd = T[:, 2].mean(), T[:, 2].std() + 1e-9

    def judge(self, x, guard=False):
        z = self.sc.transform([[x[3] / x[2], x[1]]])
        odd = (self.f.predict(z)[0] == -1 or np.abs(z).max() > 4.0
               or abs(x[2] - self.m) / self.sd > 6.0)
        return "odd" if odd else "ok"


def part2():
    d = K.load()
    faults = [("bearing_outer_race", 2), ("bearing_inner_race", 2), ("misalignment_03", 2),
              ("unbalance_1751mg", 2), ("unbalance_1751mg", 4)]
    print("\nPart 2: KAIST real motor, crest factor + current change + RMS jump (no kurtosis in our windows)")
    for learned in ([2], [2, 4]):
        warn, secs, res = {2: 0, 4: 0}, {2: 0, 4: 0}, {f: 0 for f in faults}
        for rnd in range(4):
            tr, held = [], {}
            for l in learned:
                h = d[("healthy", l)]
                mk = np.ones(len(h), bool)
                mk[rnd * 30:(rnd + 1) * 30] = False
                tr.append(h[mk])
                held[l] = h[~mk]
            m = CrestModel(np.vstack(tr))
            for l in (2, 4):
                X = held[l] if l in learned else d[("healthy", l)]
                warn[l] += K.stream(m, X, False)[2]
                secs[l] += len(X)
            for f in faults:
                res[f] += K.stream(m, d[f], False)[1] is not None
        print(f"  learned {' and '.join(f'{l} Nm' for l in learned)}: "
              + "; ".join(f"healthy {l} Nm{'' if l in learned else ' (never learned)'} {warn[l]} Warnings in {secs[l]} s" for l in (2, 4))
              + "; Inspect reached: " + ", ".join(f"{f[0]} {f[1]} Nm {res[f]}/4" for f in faults))


if __name__ == "__main__":
    part1(sys.argv[1])
    part2()
