# agent/: the Lyzr maintenance agent

This folder holds the agent part of Ramu Kaka (steps 4 to 7 of the agent workflow in the main README): plan the check, ask the owner in Hindi, wait for a yes, message the mechanic, and keep the machine's history.

We built it in Lyzr Agent Studio on 7 Dec 2026 and tested it once, on an alert carrying the numbers shown on our demo dashboard (those numbers were simulated).

| File | What it is |
|---|---|
| `agent_config.md` | Role, goal, instructions and model we set in Lyzr. Enough to rebuild the agent |
| `demo_alert.json` | The alert we gave the agent, with the numbers from our demo dashboard |
| `demo_run_2026-12-07.md` | The full Playground run shown in our prototype video |

## What changed on 13 Dec 2026

- `ramukaka/live.py` now sends the alert to this agent by itself through Lyzr's API when a machine reaches Inspect, and passes the owner's answer back. The key comes from the `LYZR_API_KEY` environment variable and is never stored in the repo. With no internet, the alert waits in `lyzr_outbox.jsonl`.
- The agent's message for the mechanic becomes a WhatsApp link. The owner presses send.
- Tested with fake agents and a local stand-in for the Lyzr API (`tests/test_live.py`), not yet with the board and the real API.

## What is not done yet

- The demo in our video used the Lyzr Playground, with the alert pasted by hand.
- The agent's text still says [SIMULATED - not sent] above the mechanic message, because its instructions were written before the WhatsApp link existed.
- The mechanic names are demo data.
- The owner's replies in the demo were typed by us.
- Tested on one alert only.

