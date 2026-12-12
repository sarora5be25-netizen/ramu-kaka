"""Live mode: real readings from the box, a live dashboard, and the agent.

    python -m ramukaka.live --port COM5            # the ESP32 on USB (Windows)
    python -m ramukaka.live --port /dev/ttyUSB0    # Linux
    python -m ramukaka.live --replay readings.csv  # play back a saved run

Then open http://localhost:8765 in a browser. It is the same Ramu Kaka page as
in our video, but in live mode: no slider, no buttons that fake a fault.

What it does:
1. Reads one line per window from the box: current_rms,current_change,vib_rms,vib_peak.
2. Learns the machine's normal from the first --learn running windows.
3. Runs the same detector and Watcher as the rest of this repo: Normal,
   Warning (4 of the last 6 windows odd), Inspect (all 6 odd).
4. On Inspect it sends the alert to our Lyzr agent by itself (set the
   LYZR_API_KEY environment variable). No copy and paste.
5. The owner answers yes or no on the dashboard. After a yes, the dashboard
   shows a WhatsApp button per mechanic with the agent's message typed in.
   The owner presses send in WhatsApp.

Every number on the dashboard comes from the box. There is no slider and no
"make it abnormal" button. Each reading is also saved to a CSV log.
"""
import argparse
import csv
import json
import os
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

from .detector import Baseline, Watcher
from .lyzr_agent import LyzrAgent, build_alert, alert_message
from .assistant import mechanic_message_from_agent, mechanic_links

HERE = os.path.dirname(__file__)


def parse_line(line):
    """Four numbers from one serial line, or None for status lines and noise."""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = line.split(",")
    if len(parts) != 4:
        return None
    try:
        return [float(p) for p in parts]
    except ValueError:
        return None


def serial_lines(port, baud=115200):
    import serial  # pyserial, only needed with a real board
    with serial.Serial(port, baud, timeout=2) as s:
        while True:
            raw = s.readline()
            if raw:
                yield raw.decode("utf-8", "replace")


def replay_lines(path, speed=1.0):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if speed > 0:
                time.sleep(1.0 / speed)
            yield line


class Live:
    def __init__(self, machine="Motor 1", learn=60, idle_below=0.10,
                 next_idle="not known yet", agent=None, contacts=(),
                 log_path="ramu_kaka_log.csv", label=""):
        self.machine, self.learn, self.idle_below = machine, learn, idle_below
        self.next_idle, self.agent, self.contacts = next_idle, agent, list(contacts)
        self.log_path, self.label = log_path, label
        self.train, self.base, self.watch = [], None, None
        self.history = deque(maxlen=180)
        self.n = 0
        self.base_stats = None
        self.level, self.odd = "Learning", 0
        self.session = None
        self.agent_replies = []
        self.links = []
        self.lock = threading.Lock()
        self._alerted = False
        self.alerts = 0

    # ---- readings ----
    def push(self, x):
        t = time.time()
        with self.lock:
            self._log(t, x)
            self.n += 1
            running = x[0] >= self.idle_below
            odd = scored = False
            if self.base is None:
                if running:
                    self.train.append(x)
                if len(self.train) >= self.learn:
                    T = np.array(self.train)
                    self.base = Baseline(idle_below=self.idle_below).fit(T, min_windows=min(50, self.learn))
                    self.watch = Watcher(self.base)
                    lo, hi = np.percentile(T, 1, axis=0), np.percentile(T, 99, axis=0)
                    self.normal = list(zip(lo, hi))
                    m, sd = T.mean(axis=0), T.std(axis=0) + 1e-9
                    self.base_stats = {"mean": {"cur": m[0] * 1000, "vrms": m[2]},
                                       "std": {"cur": sd[0] * 1000, "vrms": sd[2]}}
                    self.level = "Normal"
            else:
                self.watch.push(x)
                odd, scored = bool(self.watch.recent[-1]), True
                self.odd = int(sum(self.watch.recent))
                self.level = self.watch.level() if running else "Idle"
            self.history.append({"n": self.n, "t": t, "cur": x[0] * 1000, "chg": x[1] * 1000,
                                 "vrms": x[2], "vpk": x[3], "odd": odd, "scored": scored})
            fire = self.level == "Inspect" and not self._alerted
            if self.level in ("Normal", "Idle"):
                self._alerted = False
            if fire:
                self._alerted = True
        if fire:
            self._send_alert(x)

    def _log(self, t, x):
        new = not os.path.exists(self.log_path)
        with open(self.log_path, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["time", "label", "current_rms_A", "current_change_A", "vib_rms_g", "vib_peak_g"])
            w.writerow([f"{t:.2f}", self.label] + [f"{v:.5f}" for v in x])

    # ---- agent ----
    def _send_alert(self, x):
        n = self.normal
        alert = build_alert(self.machine, "Inspect", x[0] * 1000,
                            (n[0][0] * 1000, n[0][1] * 1000), x[2], n[2], x[3], n[3],
                            (self.odd, self.watch.window), self.next_idle)
        self.session = self.agent.new_session(self.machine) if self.agent else None
        reply = self.agent.send(alert_message(alert), self.session) if self.agent else None
        with self.lock:
            self.alerts += 1
            self.next_contact = 0
            self.links = []
            self.agent_replies = [{"who": "box", "text": alert_message(alert)},
                                  {"who": "agent", "text": reply or
                                   "No reply yet: no internet or no LYZR_API_KEY. The alert is saved "
                                   "in lyzr_outbox.jsonl and will be sent later. The lights already warned."}]
        print(f"[Inspect] alert sent to the agent. Reply:\n{reply}\n")

    def owner_answer(self, text):
        if not (self.agent and self.session):
            return
        reply = self.agent.send(text, self.session)
        with self.lock:
            self.agent_replies += [{"who": "owner", "text": text},
                                   {"who": "agent", "text": reply or "(queued, no connection)"}]
            msg = mechanic_message_from_agent(reply or "")
            if msg and self.contacts:
                # The agent writes to one mechanic at a time, in the owner's order.
                # If that one does not pick up, the owner says so and the next one gets a message.
                i = min(getattr(self, "next_contact", 0), len(self.contacts) - 1)
                self.next_contact = i + 1
                self.links = [{"name": n, "url": u} for n, u in mechanic_links([self.contacts[i]], msg)]

    def state(self):
        with self.lock:
            return {"machine": self.machine, "level": self.level, "odd": self.odd, "n": self.n,
                    "learned": min(len(self.train), self.learn), "learn": self.learn,
                    "base": self.base_stats, "readings": list(self.history),
                    "agent": self.agent_replies, "links": self.links, "alerts": self.alerts}


def serve(live, port=8765):
    page = open(os.path.join(HERE, "..", "dashboard", "ramu_kaka_dashboard.html"), encoding="utf-8").read()

    class H(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype):
            b = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path.startswith("/state"):
                self._send(200, json.dumps(live.state(), ensure_ascii=False), "application/json; charset=utf-8")
            else:
                self._send(200, page, "text/html; charset=utf-8")

        def do_POST(self):
            if self.path.startswith("/owner"):
                n = int(self.headers.get("Content-Length", 0))
                ans = json.loads(self.rfile.read(n) or b"{}").get("answer", "")
                threading.Thread(target=live.owner_answer, args=(ans,), daemon=True).start()
                self._send(200, "{}", "application/json")
            else:
                self._send(404, "{}", "application/json")

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"Live dashboard: http://localhost:{port}")
    srv.serve_forever()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--port", help="serial port of the ESP32, e.g. COM5 or /dev/ttyUSB0")
    src.add_argument("--replay", help="CSV of saved lines to play back")
    ap.add_argument("--speed", type=float, default=1.0, help="replay speed, windows per second")
    ap.add_argument("--machine", default="Motor 1")
    ap.add_argument("--learn", type=int, default=60, help="running windows to learn normal from")
    ap.add_argument("--idle-below", type=float, default=0.10, help="amps; below this the machine is off")
    ap.add_argument("--next-idle", default="not known yet", help='e.g. "today 1 pm to 2 pm, lunch break"')
    ap.add_argument("--contacts", default="contacts.json", help="list of {name, phone}, in the owner's order")
    ap.add_argument("--http-port", type=int, default=8765)
    ap.add_argument("--label", default="", help='what is happening in this run, saved in the log: e.g. "normal", "clay weight", "loose mount"')
    ap.add_argument("--log", default="ramu_kaka_log.csv", help="CSV file that keeps every reading")
    a = ap.parse_args()

    contacts = json.load(open(a.contacts, encoding="utf-8")) if os.path.exists(a.contacts) else []
    live = Live(a.machine, a.learn, a.idle_below, a.next_idle, LyzrAgent(), contacts, a.log, a.label)
    lines = serial_lines(a.port) if a.port else replay_lines(a.replay, a.speed)

    def reader():
        for line in lines:
            x = parse_line(line)
            if x:
                live.push(x)
        print("input ended")

    threading.Thread(target=reader, daemon=True).start()
    serve(live, a.http_port)


if __name__ == "__main__":
    main()
