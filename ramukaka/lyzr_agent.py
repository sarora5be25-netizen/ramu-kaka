"""Sends an alert from the box to our Lyzr agent, with no copy and paste.

The agent itself (role, goal, 7 steps) lives in Lyzr Agent Studio. Its
settings are copied in agent/agent_config.md. This file only talks to it
through Lyzr's chat API:

    POST https://agent-prod.studio.lyzr.ai/v3/inference/chat/
    header x-api-key: <key from Lyzr, Account > API keys>
    body   {"user_id", "agent_id", "session_id", "message"}

The API key is read from the LYZR_API_KEY environment variable and is never
written to this repo. If there is no key or no internet, the alert is kept in
an outbox file and sent later, so the box and its lights keep working offline.
"""
import json
import os
import time
import urllib.error
import urllib.request

API_URL = os.environ.get("LYZR_API_URL", "https://agent-prod.studio.lyzr.ai/v3/inference/chat/")
AGENT_ID = os.environ.get("LYZR_AGENT_ID", "6b16f4dcf3663c3553767bae")


def build_alert(machine, level, current_ma, current_normal_ma, vib_g_rms,
                vib_normal_g_rms, vib_peak_g, vib_peak_normal_g, odd_windows,
                next_idle="not known yet", worker_note="none"):
    """The alert in the same JSON shape as agent/demo_alert.json.

    The normal ranges are (low, high) pairs learned from the machine's own
    healthy running.
    """
    def rng(pair, fmt):
        return f"{fmt.format(pair[0])} to {fmt.format(pair[1])}"
    return {
        "machine": machine,
        "level": level,
        "odd_windows": f"{odd_windows[0]} of {odd_windows[1]}",
        "current_mA": round(float(current_ma)),
        "current_normal_mA": rng(current_normal_ma, "{:.0f}"),
        "vibration_g_rms": round(float(vib_g_rms), 3),
        "vibration_normal_g_rms": rng(vib_normal_g_rms, "{:.3f}"),
        "vibration_peak_g": round(float(vib_peak_g), 2),
        "vibration_peak_normal_g": rng(vib_peak_normal_g, "{:.2f}"),
        "next_idle": next_idle,
        "worker_note": worker_note,
    }


def alert_message(alert):
    return "ALERT FROM RAMU KAKA BOX: " + json.dumps(alert, ensure_ascii=False)


def _http_post(url, payload, api_key, timeout):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "x-api-key": api_key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


class LyzrAgent:
    """One conversation with the agent per machine alert.

    post: function (url, payload, api_key, timeout) -> dict. Tests pass a fake
    one so no real call is made.
    """
    def __init__(self, api_key=None, user_id=None, agent_id=AGENT_ID,
                 outbox="lyzr_outbox.jsonl", post=_http_post, timeout=60):
        self.api_key = api_key if api_key is not None else os.environ.get("LYZR_API_KEY", "")
        self.user_id = user_id or os.environ.get("LYZR_USER_ID", "ramu-kaka-box")
        self.agent_id, self.outbox, self.post, self.timeout = agent_id, outbox, post, timeout

    def new_session(self, machine):
        safe = "".join(c for c in machine if c.isalnum())[:20] or "machine"
        return f"{self.agent_id}-{safe}-{int(time.time())}"

    def send(self, message, session_id):
        """Returns the agent's reply, or None if it was queued for later."""
        payload = {"user_id": self.user_id, "agent_id": self.agent_id,
                   "session_id": session_id, "message": message}
        if not self.api_key:
            self._queue(payload, "no LYZR_API_KEY set")
            return None
        try:
            data = self.post(API_URL, payload, self.api_key, self.timeout)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            self._queue(payload, f"no connection: {e}")
            return None
        return data.get("response") if isinstance(data, dict) and "response" in data else json.dumps(data)

    def _queue(self, payload, why):
        with open(self.outbox, "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": time.time(), "why": why, "payload": payload},
                               ensure_ascii=False) + "\n")

    def flush_outbox(self):
        """Tries to send queued messages again. Returns the replies that went through."""
        if not os.path.exists(self.outbox) or not self.api_key:
            return []
        with open(self.outbox, encoding="utf-8") as f:
            items = [json.loads(l) for l in f if l.strip()]
        sent, left = [], []
        for it in items:
            try:
                data = self.post(API_URL, it["payload"], self.api_key, self.timeout)
                sent.append(data.get("response", data) if isinstance(data, dict) else data)
            except (urllib.error.URLError, TimeoutError, OSError):
                left.append(it)
        with open(self.outbox, "w", encoding="utf-8") as f:
            for it in left:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
        return sent
