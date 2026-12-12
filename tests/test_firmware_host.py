"""Runs the real bench firmware code on this computer with a simulated motor,
then feeds what it prints into live mode, the way the USB cable would.

This checks the firmware's maths, learning, levels, LEDs, voice tracks and
output format, and that ramukaka.live understands it. It does NOT check the
real sensors, wiring or board: that needs the bench test in FIELD_TEST.md.
Skipped if there is no C++ compiler.
"""
import os
import shutil
import subprocess
import pytest
from ramukaka.live import Live, parse_line

HERE = os.path.dirname(__file__)
ROOT = os.path.join(HERE, "..")


@pytest.fixture(scope="module")
def firmware_output(tmp_path_factory):
    if not shutil.which("g++"):
        pytest.skip("no g++ on this computer")
    d = tmp_path_factory.mktemp("fw")
    src = open(os.path.join(ROOT, "firmware", "ramu_kaka_bench", "ramu_kaka_bench.ino")).read()
    main = d / "fw_main.cpp"
    main.write_text('#include "Arduino.h"\nvoid say(int); void readWindow(float*); void showLevel(int);\n' + src)
    exe = d / "fwhost"
    host = os.path.join(HERE, "firmware_host")
    subprocess.run(["g++", "-std=c++17", "-DESP8266", "-I", host, "-o", str(exe), str(main),
                    os.path.join(host, "driver.cpp")], check=True)
    out = subprocess.run([str(exe), "90", "12", "20"], capture_output=True, text=True, check=True).stdout
    return out.splitlines()


def test_firmware_learns_then_warns_on_the_box(firmware_output):
    lines = firmware_output
    status = [l for l in lines if l.startswith("#")]
    assert status[0] == "#learning" and "#learned" in status
    assert status.index("#level,Inspect") > status.index("#level,Warning")
    assert "#leds,yellow=0,red=1" in status          # red LED on during the fault
    assert status[-1] == "#leds,yellow=0,red=0"      # off again after it
    assert "#voice,track 4" in status                # Hindi inspect warning played


def test_live_mode_reads_the_firmware_and_reaches_inspect(firmware_output, tmp_path):
    class Agent:
        sent = []
        def new_session(self, m):
            return "s"
        def send(self, msg, s):
            self.sent.append(msg)
            return "STEP 5 - WAIT"
    agent = Agent()
    live = Live(learn=60, agent=agent, log_path=str(tmp_path / "log.csv"))
    levels = []
    for line in firmware_output:
        x = parse_line(line)
        if x:
            live.push(x)
            levels.append(live.level)
    assert levels.count("Learning") >= 59 and "Inspect" in levels
    assert levels[-1] == "Normal"
    assert len(agent.sent) == 1 and '"level": "Inspect"' in agent.sent[0]
