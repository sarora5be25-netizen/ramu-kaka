import json
import numpy as np
from ramukaka.live import Live, parse_line
from ramukaka.lyzr_agent import LyzrAgent, build_alert
from ramukaka.assistant import whatsapp_link, mechanic_message_from_agent


def bench(n, amps, g, seed):
    """Windows shaped like our bench DC motor: about 0.41 A and 0.044 g RMS."""
    r = np.random.default_rng(seed)
    out = []
    last = amps
    for _ in range(n):
        a = amps * r.normal(1, 0.006)
        v = g * r.normal(1, 0.05)
        out.append([a, abs(a - last), v, v * r.normal(3.6, 0.2)])
        last = a
    return out


class FakeAgent:
    def __init__(self):
        self.sent = []

    def new_session(self, machine):
        return "s1"

    def send(self, message, session):
        self.sent.append((message, session))
        if message.startswith("ALERT"):
            return "STEP 1 - UNDERSTAND\n...\nSTEP 5 - WAIT"
        return ("STEP 6 - CONTACT (SIMULATED)\n[SIMULATED - not sent]\n"
                "गुरदीप मोटर वर्क्स जी, आज एक बजे आइए।\n\nSTEP 7 - RECORD\n2026-12-13 | Motor 1")


def test_parse_line():
    assert parse_line("0.4100,0.0020,0.0440,0.1600\n") == [0.41, 0.002, 0.044, 0.16]
    assert parse_line("#learned") is None
    assert parse_line("garbage") is None


def test_inspect_sends_alert_to_agent_by_itself(tmp_path):
    agent = FakeAgent()
    live = Live(learn=60, agent=agent, log_path=str(tmp_path / "log.csv"),
                contacts=[{"name": "Gurdeep Motor Works", "phone": "9876543210"},
                          {"name": "Sharma Electricals", "phone": "9876500000"}])
    for x in bench(60, 0.41, 0.044, 0):
        live.push(x)
    assert live.level == "Normal"
    for x in bench(20, 0.41, 0.044, 1):
        live.push(x)
    assert agent.sent == []                      # healthy running: nothing sent
    for x in bench(6, 0.607, 0.206, 2):          # loaded motor, like the demo
        live.push(x)
    assert live.level == "Inspect"
    assert len(agent.sent) == 1                  # sent once, with no copy and paste
    msg = agent.sent[0][0]
    alert = json.loads(msg.split(": ", 1)[1])
    assert alert["level"] == "Inspect" and alert["current_mA"] > 550
    for x in bench(3, 0.607, 0.206, 3):          # still Inspect: no second alert
        live.push(x)
    assert len(agent.sent) == 1
    live.owner_answer("हाँ, बुला दो")
    assert [l["name"] for l in live.links] == ["Gurdeep Motor Works"]
    assert live.links[0]["url"].startswith("https://wa.me/919876543210?text=")
    live.owner_answer("गुरदीप ने फ़ोन नहीं उठाया")      # first mechanic did not pick up
    assert [l["name"] for l in live.links] == ["Sharma Electricals"]
    rows = open(tmp_path / "log.csv").read().splitlines()
    assert len(rows) == 1 + 60 + 20 + 6 + 3      # every real reading is logged


def test_no_key_means_queued_not_lost(tmp_path):
    a = LyzrAgent(api_key="", outbox=str(tmp_path / "out.jsonl"))
    assert a.send("hello", "s") is None
    assert json.loads(open(tmp_path / "out.jsonl").readline())["payload"]["message"] == "hello"


def test_agent_reply_is_read(tmp_path):
    seen = {}

    def post(url, payload, key, timeout):
        seen.update(payload)
        return {"response": "STEP 1 - UNDERSTAND"}
    a = LyzrAgent(api_key="k", user_id="u", outbox=str(tmp_path / "o"), post=post)
    assert a.send("hi", "s9") == "STEP 1 - UNDERSTAND"
    assert seen["session_id"] == "s9" and seen["agent_id"]


def test_alert_shape_matches_demo_alert():
    al = build_alert("Motor 1", "Inspect", 607, (405, 415), 0.206, (0.040, 0.048),
                     0.71, (0.14, 0.18), (6, 6), "today 1 pm to 2 pm, lunch break")
    demo = json.load(open("agent/demo_alert.json", encoding="utf-8"))
    assert set(al) == set(demo)
    assert al["current_normal_mA"] == demo["current_normal_mA"]


def test_whatsapp_link_and_message():
    assert whatsapp_link("+91 98765-43210", "a b") == "https://wa.me/919876543210?text=a%20b"
    reply = "STEP 6 - CONTACT\n[SIMULATED - not sent]\nnamaste\n\nSTEP 7 - RECORD\nx"
    assert mechanic_message_from_agent(reply) == "namaste"


def test_real_http_call_to_a_standin_server(tmp_path, monkeypatch):
    """The real HTTP code path, against a local stand-in for Lyzr's API."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    import ramukaka.lyzr_agent as la
    got = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            got["key"] = self.headers["x-api-key"]
            got["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            b = json.dumps({"response": "STEP 1 - UNDERSTAND"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.handle_request, daemon=True).start()
    monkeypatch.setattr(la, "API_URL", f"http://127.0.0.1:{srv.server_port}/v3/inference/chat/")
    a = la.LyzrAgent(api_key="test-key", outbox=str(tmp_path / "o"))
    assert a.send("ALERT FROM RAMU KAKA BOX: {}", "s1") == "STEP 1 - UNDERSTAND"
    assert got["key"] == "test-key" and got["body"]["message"].startswith("ALERT")
    srv.server_close()
