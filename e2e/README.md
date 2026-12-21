# e2e: the panel in a real Home Assistant

A smoke suite that clicks through the WatchFor panel in a real Home Assistant (container) against a mock WatchFor
server, offline. Every step checks what you see and what happened behind it: the config entry's options as Home
Assistant stored them, the integration's websocket answer, or the request WatchFor received (the mock's request
log). The harness in `frontend/harness/` covers the card against a mock hass; this suite covers the real thing.

```bash
PYTHON=/path/to/venv/bin/python e2e/run.sh                     # up, test, down; prints the summary
e2e/run.sh up                                                   # only start (then open http://127.0.0.1:18392)
e2e/run.sh test                                                 # run the suite against a running pod
e2e/run.sh down                                                 # remove the pod
E2E_KEEP=1 e2e/run.sh                                           # keep the pod after the run
E2E_ONLY='Batteries|Settings' e2e/run.sh test                   # only the groups matching (a regex)
E2E_COMPONENT=/path/to/watchfor e2e/run.sh                      # mount another copy of the integration
```

`PYTHON` is a Python with aiohttp (for the onboarding and fake Zigbee2MQTT scripts); without it the runner tries
`.venv/bin/python`, then `python3`. A `test` run on a pod that already ran once starts from what the earlier run
left (a sensor already gone, the incident acknowledged): use `all` (or `up` first) for a clean run.

It takes about 20 minutes: the "sensors gone" Repairs issue appears only after the integration's 15-minute grace.
The summary is printed at the end and written to `e2e/.run/summary.txt` (each step is also a line in
`e2e/.run/results.jsonl`, with how long it took and its screenshot, `e2e/.run/shots/NNN.png`). The exit code is
the number of failed steps, capped at 1. `node e2e/report.mjs > e2e/e2e-report.md` turns the run into the report
(every step, its time and screenshot, and what the run doesn't click and why).

## What runs

One podman pod, `wf-e2e`, with three containers:

| Container | Image | What |
|---|---|---|
| `wf-e2e-ha` | `homeassistant/home-assistant:2026.12.2` | Home Assistant, with `custom_components/watchfor` mounted read-only and its config in `e2e/.run/ha-config` |
| `wf-e2e-mock` | the same image (its Python and aiohttp) | `e2e/mock/e2e_mock.py`: the load-test mock (`scripts/mock_watchfor.py`) with payloads shaped from `e2e/mock/recorded/` (real WatchFor answers, scrubbed), host metrics, monitor uptime, incidents, the app QR and a request log |
| `wf-e2e-mosq` | `eclipse-mosquitto:2.0.22` | the MQTT broker for the fake Zigbee2MQTT devices (`scripts/fake_z2m.py`) and the Zigbee2MQTT bridge |

Ports, on 127.0.0.1 only: 18392 Home Assistant, 18393 the mock (`/e2e/requests?since=N`, `POST /e2e/clear`).
Override with `E2E_PORT`, `E2E_MOCK_PORT`, `E2E_POD`; `E2E_RUN_DIR` moves the run directory; `E2E_ORG_NAME` names
the organization (default "Load test"; the README's screenshots use a demo name).

`up` onboards Home Assistant (`scripts/ha_onboard.py`; the owner's credentials go to `e2e/.run/ha-test.env`),
adds MQTT and five Zigbee2MQTT devices with areas, then `e2e/setup-watchfor.mjs` adds WatchFor through the config
flow (an API key, the mock as the server), clicks the alert-route steps that work offline (test alert, the app,
Telegram pairing; checks the mock received each), turns on the suggested watches and adds three of your own
(Water leak, Freezer too warm, Door or window left open), then adds the WatchFor dashboard at `/dashboard-watchfor`
as *Settings › Dashboards › Add dashboard › WatchFor* does (0.7.3: the integration no longer adds one itself).

## The steps (`e2e/panel.e2e.mjs`)

- **Panel**: the dashboard opens with five cards; the hero matches the integration's status; no page errors.
- **Tiles and their dialogs**: every watch tile and every monitor tile opens its dialog and closes; custom
  watches carry the status id `watch_<12 hex>`; the mock was asked for each monitor's uptime (period=24h, series)
  and its latest check.
- **Servers: charts**: a server row opens the charts (24 h), 7 d and back; the mock was asked for each range; the
  websocket answer has the series.
- **Home Assistant host**: the host tile's dialog, Change limits, CPU 85 % → Save → the entry's options and the
  status follow; then set back.
- **Edit this watch (0.7.1)**: the watch's dialog → Edit this watch (found by `watch_<id>`) → How urgent is
  WatchFor's words with no choice, and its Open in WatchFor opens the home's Alerting page (stubbed) in a new tab
  → ‹ back to the watch's dialog; then a new name → Save → the dialog stays with "Saved" and Undo (no panel card
  re-created) → stored, the tile follows → Undo → "Undone", the name before stored back, the tile follows.
- **Ignore and Undo**: Device health's row expands → the low battery → Ignore → "Until the battery is replaced" →
  stored (`snoozed_batteries`), Device health drops it → Undo within its 8 seconds → the options exactly as before
  and the line back.
- **Batteries view**: opens from Device health; the rows are the integration's, lowest first; every filter's
  count; search; a name opens the device page and Back returns; Ignore → Until replaced → stored → Undo → as
  before; × and a click outside close it.
- **Settings dialog**: the gear's six items; the watches list has every watch; Change: System health and ‹;
  Device health's low-battery threshold → Save → stored, and back.
- **Incidents**: Acknowledge → the mock received `POST /incidents/{id}/acknowledge`; the integration and the
  panel say acknowledged.
- **Zigbee2MQTT availability**: Availability off (retained `bridge/info`) → the Repairs issue; Home Assistant's
  Repairs page lists it; the fix flow (turn on → Zigbee2MQTT asked on `bridge/request/options` → Later keeps the
  issue); the panel's Restart now (`bridge/request/restart`; the issue and the tip go); off again → the panel's Turn
  on → its confirm → asked again → Later; then, with the panel open, Availability turned off in Zigbee2MQTT → the
  tip (Turn on / Not now) appears without a reload → Not now → dismissed. A shell loop in the broker container
  answers the requests the way Zigbee2MQTT does. The panel's tip must follow within 10 seconds either way (the
  steps say how long it took, waiting up to 90).
- **Repairs: a watched sensor gone**: the leak sensor's MQTT discovery is removed at the start; after the
  15-minute grace "Water leak: sensors gone" is raised, the panel shows it, and its fix flow takes the sensor out
  of the watch (the entry's options checked).

`e2e/COVERAGE.md` lists every control in the panel and which test clicks it: (a) every 0.7.0 and 0.7.1 control,
clicked by one of these steps or by a real-HA QA step written beside it; (b) the older ones nothing clicks yet,
with the plan.

## What it found at ae837d1

Each has a fix on the 0.7.1 line (in brackets); the next e2e run confirms them in a real Home Assistant.

- Edit this watch opens "This watch no longer exists" for every watch of your own: the card asks
  `watchfor/watches/get` with the status id `watch_<id>`; the integration matches only the bare option id.
  [f29145d: the editor's commands take either id and answer with `watch_<id>`]
- A rename saved in the editor rebuilds the whole panel under the open dialog: the watch's entity is renamed, the
  entity registry changes, and the dashboard strategy (`registryDependencies: ["entities"]`, `src/strategy.ts`) is
  generated again, so all five panel cards are re-created and "Saved" and Undo vanish. A save that doesn't rename
  (How urgent) keeps the dialog. Found with the id fix applied to a copy of the integration
  (`E2E_COMPONENT=…`), since at ae837d1 the editor doesn't open. [287f319: the dashboard is generated again
  only when the language or its layout would change (shouldRegenerate)]
- The panel's Zigbee2MQTT tip doesn't follow its state: `z2m.py` never sends `SIGNAL_STATUS_UPDATED` when
  `bridge/info` changes or after Turn on / Restart, so after Turn on the tip keeps "Turn on" (no Restart now /
  Later), and after Restart now it keeps "Restart now", until the next WatchFor poll pushes the status (57 s in
  the run). [1c41a75: the tip updates at once]
- After a rename, ‹ back to the Watches list still shows the old name: `settings.ts` `_watchSaved` matches the
  saved watch by `x.id === w.id`, but the list holds status ids (`watch_<id>`) and the update answers with the bare
  option id. The harness caught it once its mock used the real ids (`interactions-071-editor.mjs`, "‹ → back to the
  Watches list, the new name in it"). [f29145d: the update answers with `watch_<id>`]

## What CI would need

- podman (rootless is fine) or docker with a pod/network equivalent; about 2 GB for the Home Assistant image
  and 1 GB of RAM while it runs. Pull `homeassistant/home-assistant:2026.12.2` and `eclipse-mosquitto:2.0.22`
  ahead (cache them): the suite itself needs no network.
- Node 24 with the frontend's dependencies (`cd frontend && npm ci`) and Playwright's Chromium
  (`npx playwright install chromium`; the suite loads Playwright from `frontend/node_modules`).
- Python 3 with aiohttp on the host for `scripts/ha_onboard.py` and `scripts/fake_z2m.py` (`PYTHON=…` picks it).
- 25 minutes of job time (the 15-minute grace). A faster path would need a test-only grace setting in the
  integration, which it doesn't have.
- Keep `e2e/.run/` as the job's artifact (Home Assistant's log is `e2e/.run/ha-config/home-assistant.log`).

## Re-recording the mock's shapes

`e2e/mock/record_rest.py` reads the REST answers the mock is shaped from (home, monitors, hosts, metrics,
incidents) from a WatchFor organization with an API key, scrubs them and writes `e2e/mock/recorded/`. Run it
against a test organization only, with the key in the environment (never on the command line), and read the
files before committing them.
