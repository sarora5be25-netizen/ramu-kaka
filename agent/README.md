# agent/: the Lyzr maintenance agent

This folder holds the agent part of Ramu Kaka (steps 4 to 7 of the agent workflow in the main README): plan the check, ask the owner in Hindi, wait for a yes, message the mechanic, and keep the machine's history.

We built it in Lyzr Agent Studio on 7 Dec 2026 and tested it once on the alert from our bench run.

| File | What it is |
|---|---|
| `agent_config.md` | Role, goal, instructions and model we set in Lyzr. Enough to rebuild the agent |
| `demo_alert.json` | The alert we gave the agent, with the readings from our 5 Dec bench run |
| `demo_run_2026-12-07.md` | The full Playground run shown in our prototype video |

## What is not done yet

- The box and the dashboard do not send alerts to the agent on their own. In the demo we pasted the alert JSON into the Lyzr Playground by hand.
- Messages to mechanics are simulated. Nothing is sent. The mechanic names are demo data.
- The owner's replies in the demo were typed by us.
- Tested on one alert only.

Next step: when the dashboard reaches Inspect, call the agent through the Lyzr API with the same JSON, and show the owner's question on the dashboard.
