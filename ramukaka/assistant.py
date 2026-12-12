"""The assistant side.

Mechanic, dealer and payment steps are simulated. Nothing here calls a real
phone number or moves real money. The owner's yes is required before any
step that spends money or stops production.
"""
import json
import numpy as np
from datetime import datetime


class History:
    """Machine history: flags, voice notes and repairs."""
    def __init__(self, path=None):
        self.path, self.events = path, []

    def add(self, machine, kind, text):
        self.events.append({"time": datetime.now().isoformat(timespec="seconds"),
                            "machine": machine, "kind": kind, "text": text})
        if self.path:
            with open(self.path, "w") as f:
                json.dump(self.events, f, indent=2)

    def of(self, machine):
        return [e for e in self.events if e["machine"] == machine]


def learn_idle_hours(hourly_current, idle_below=0.5, share=0.9):
    """Hours of the day when the machine is almost always idle.

    hourly_current: dict hour(0-23) -> list of current readings seen in that hour.
    Those hours are the safe quiet windows to fix things.
    """
    return sorted(h for h, v in hourly_current.items()
                  if len(v) and np.mean(np.array(v) < idle_below) >= share)


def voice_note(machine, text, history):
    """Stores a worker's note. Speech-to-text is not built; text goes in here."""
    history.add(machine, "voice_note", text)


def call_in_order(contacts, simulate_answers):
    """Tries mechanics, then dealers, in the owner's order (simulated calls)."""
    for who in contacts:
        if simulate_answers.get(who, False):
            return who
    return None


def handle_flag(machine, history, contacts, idle_hours, owner_says_yes,
                simulate_answers):
    """What the assistant does after the box flags a machine."""
    log = [f"Check {machine}: it is not running like its normal."]
    history.add(machine, "flag", "box flagged unusual running")
    if idle_hours:
        log.append(f"Quiet hours learned for {machine}: {idle_hours[0]}:00 to "
                   f"{idle_hours[-1]}:00. Suggest fixing then.")
    if not owner_says_yes:
        log.append("Waiting for the owner's yes before calling anyone.")
        return log
    who = call_in_order(contacts, simulate_answers)
    if who:
        log.append(f"[simulated] {who} accepted. Visit planned in a quiet hour.")
        history.add(machine, "call", f"{who} accepted (simulated)")
    else:
        log.append("[simulated] nobody answered. Added to the technician's weekly list.")
    return log


# ---- Contacting the mechanic for real, with no paid API ----
# A WhatsApp "click to chat" link opens WhatsApp on the owner's phone with the
# message already typed for the mechanic. The owner presses send, so nothing
# goes out without the owner. It costs nothing and needs no business account.
import re
from urllib.parse import quote


def whatsapp_link(phone, text):
    """https://wa.me/<number>?text=<message>. phone in any format, with country code."""
    digits = re.sub(r"\D", "", str(phone))
    if len(digits) == 10:          # an Indian mobile number written without +91
        digits = "91" + digits
    if len(digits) < 11:
        raise ValueError(f"phone number looks too short: {phone!r}")
    return f"https://wa.me/{digits}?text={quote(text)}"


def mechanic_message_from_agent(reply):
    """Pulls the mechanic message out of the agent's STEP 6 reply.

    The agent writes the message under STEP 6, after a [SIMULATED - not sent]
    line, and STEP 7 follows. Returns None if there is no STEP 6.
    """
    m = re.search(r"STEP 6[^\n]*\n(.*?)(?:\n\s*STEP 7|\Z)", reply or "", re.S)
    if not m:
        return None
    body = re.sub(r"\[SIMULATED - not sent\]", "", m.group(1)).strip()
    return body or None


def mechanic_links(contacts, text):
    """One link per mechanic, in the owner's order. contacts: list of {"name", "phone"}."""
    return [(c["name"], whatsapp_link(c["phone"], text)) for c in contacts]
