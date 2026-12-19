# e2e report: the WatchFor panel in a real Home Assistant

- Home Assistant 2026.12.2 (container), this integration mounted as-is, the WatchFor mock (offline).
- Run on 2026-12-19: **87/87 steps passed**.
- How: `e2e/run.sh` (e2e/README.md). Screenshots: one per step, `.run/shots/NNN.png` beside this file after a
  run (the run's artifact, not committed).

| Group | Steps | Passed |
|---|---|---|
| Setup › where alerts go (config flow) | 12 | 12 |
| Panel | 4 | 4 |
| Tiles and their dialogs | 17 | 17 |
| Servers: charts | 6 | 6 |
| Home Assistant host: dialog and limits | 6 | 6 |
| Edit this watch (0.7.1) | 7 | 7 |
| Ignore and Undo (Device health) | 4 | 4 |
| Batteries view | 12 | 12 |
| Settings dialog | 5 | 5 |
| Incidents | 2 | 2 |
| Zigbee2MQTT availability (Repairs and the panel) | 9 | 9 |
| Repairs: a watched sensor gone (15 minutes) | 3 | 3 |

## Every step

### Setup › where alerts go (config flow)

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | the menu offers a test alert, the app and Telegram (an API key: no email) | — | — |
| PASS | …and says who is told now (the masked address WatchFor gave) | — | — |
| PASS | Send a test alert: WatchFor is asked once (POST …/test-alert) | — | — |
| PASS | …and the step says where it went | — | — |
| PASS | The WatchFor app: a form with the Play link | — | — |
| PASS | …no QR code from a plain-http WatchFor (none read, none shown) | — | — |
| PASS | …WatchFor was asked for the app route (POST …/alert-route kind app) | — | — |
| PASS | …Done goes back to the menu | — | — |
| PASS | Telegram: it waits for the pairing, with the bot's link | — | — |
| PASS | …paired (the mock adds Telegram after 10 s): back at the menu, 'Telegram is connected' | — | — |
| PASS | …WatchFor was asked to start it, then polled until it was there | — | — |
| PASS | …the menu now names Telegram among who is told | — | — |

### Panel

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | the WatchFor dashboard opens with its five cards | 2.1 s | `.run/shots/001.png` |
| PASS | the hero says what needs attention (the down monitor first) | 0.0 s | `.run/shots/002.png` |
| PASS | …the same as the integration's status (a monitor down, an incident open) | 0.0 s | `.run/shots/003.png` |
| PASS | no page errors in the panel | — | — |

### Tiles and their dialogs

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | watch tile "Home Assistant online" opens its dialog, Close closes it | 1.0 s | `.run/shots/004.png` |
| PASS | watch tile "Backups" opens its dialog, Close closes it | 1.0 s | `.run/shots/005.png` |
| PASS | watch tile "Device health" opens its dialog, Close closes it | 1.0 s | `.run/shots/006.png` |
| PASS | watch tile "System health" opens its dialog, Close closes it | 0.9 s | `.run/shots/007.png` |
| PASS | watch tile "Zigbee coordinator" opens its dialog, Close closes it | 0.9 s | `.run/shots/008.png` |
| PASS | watch tile "Water leak" opens its dialog, Close closes it | 0.9 s | `.run/shots/009.png` |
| PASS | watch tile "Freezer too warm" opens its dialog, Close closes it | 0.9 s | `.run/shots/010.png` |
| PASS | watch tile "Door or window left open" opens its dialog, Close closes it | 0.9 s | `.run/shots/011.png` |
| PASS | every watch of your own carries the status id (watch_<12 hex>) on its tile | 0.0 s | `.run/shots/012.png` |
| PASS | monitor tile 1/6 opens its dialog with its history, Close closes it | 1.9 s | `.run/shots/013.png` |
| PASS | monitor tile 2/6 opens its dialog with its history, Close closes it | 1.9 s | `.run/shots/014.png` |
| PASS | monitor tile 3/6 opens its dialog with its history, Close closes it | 1.9 s | `.run/shots/015.png` |
| PASS | monitor tile 4/6 opens its dialog with its history, Close closes it | 1.9 s | `.run/shots/016.png` |
| PASS | monitor tile 5/6 opens its dialog with its history, Close closes it | 1.9 s | `.run/shots/017.png` |
| PASS | monitor tile 6/6 opens its dialog with its history, Close closes it | 1.9 s | `.run/shots/018.png` |
| PASS | a monitor's history: WatchFor was asked for its uptime (period=24h, series) | 0.0 s | `.run/shots/019.png` |
| PASS | a monitor's latest check: WatchFor was asked for the monitor (GET /monitors/{id}) | 0.0 s | `.run/shots/020.png` |

### Servers: charts

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | a server's row opens its dialog with the charts (24 h) | 2.1 s | `.run/shots/021.png` |
| PASS | …WatchFor was asked for 24 h (GET /hosts/{id}/metrics?range=24h, per_core=false) | 0.0 s | `.run/shots/022.png` |
| PASS | 7 d: the heading follows and WatchFor is asked for 7 d | 2.0 s | `.run/shots/023.png` |
| PASS | 24 h again: the heading goes back (kept while open) | 0.8 s | `.run/shots/024.png` |
| PASS | the charts' websocket answer has data (watchfor/host/metrics) | 0.0 s | `.run/shots/025.png` |
| PASS | Close closes the server's dialog | 0.3 s | `.run/shots/026.png` |

### Home Assistant host: dialog and limits

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | the host tile opens its dialog (CPU, memory, disk) | 1.6 s | `.run/shots/027.png` |
| PASS | × closes the host dialog (and the tile opens it again) | 1.2 s | `.run/shots/028.png` |
| PASS | Change limits → Settings › Host limits; CPU 85 % → Save | 2.4 s | `.run/shots/029.png` |
| PASS | …stored: the entry's host limits say CPU 85 % | 0.0 s | `.run/shots/030.png` |
| PASS | …and the integration's status follows (host.limits.cpu_pct) | 0.0 s | `.run/shots/031.png` |
| PASS | put back to what it was (Save again) | 4.8 s | `.run/shots/032.png` |

### Edit this watch (0.7.1)

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | the watch's dialog → Edit this watch opens its editor (not 'This watch no longer exists') | 4.1 s | `.run/shots/033.png` |
| PASS | …the integration finds the watch by the id the card has (watchfor/watches/get, watch_<id>) | 0.0 s | `.run/shots/034.png` |
| PASS | How urgent: WatchFor's words, no choice here; Open in WatchFor → the home's Alerting page (a new tab) | 0.1 s | `.run/shots/035.png` |
| PASS | ‹ goes back to the watch's dialog, Close closes it | 1.0 s | `.run/shots/036.png` |
| PASS | a new name → Save: the dialog stays, with 'Saved' and Undo (the panel isn't rebuilt under it) | 5.6 s | `.run/shots/037.png` |
| PASS | …stored: the entry's watch has the new name; the tile follows | 0.0 s | `.run/shots/038.png` |
| PASS | Undo after the rename: 'Undone', the name before is stored back and the tile follows | 1.3 s | `.run/shots/039.png` |

### Ignore and Undo (Device health)

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | Device health's row expands to its lines: the low battery "Hallway motion" | 2.3 s | `.run/shots/040.png` |
| PASS | Ignore → 'Until the battery is replaced': the line goes, with Undo; stored (snoozed_batteries) | 1.6 s | `.run/shots/041.png` |
| PASS | …the integration's Device health no longer lists it | 0.0 s | `.run/shots/042.png` |
| PASS | Undo (within its 8 s): the options are exactly as before, Device health lists it again | 1.0 s | `.run/shots/043.png` |

### Batteries view

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | Device health's 'N batteries · see all' opens the Batteries view | 2.6 s | `.run/shots/044.png` |
| PASS | …the batteries the integration lists, lowest first | 0.0 s | `.run/shots/045.png` |
| PASS | filter "All 3": its count of rows | 0.3 s | `.run/shots/046.png` |
| PASS | filter "Low 1": its count of rows | 0.3 s | `.run/shots/047.png` |
| PASS | filter "Offline": its count of rows | 0.3 s | `.run/shots/048.png` |
| PASS | filter "Ignored": its count of rows | 0.4 s | `.run/shots/049.png` |
| PASS | search 'freezer' → only the freezer's battery; clearing it shows all | 0.7 s | `.run/shots/050.png` |
| PASS | a battery's name opens its device page in Home Assistant; Back returns | 3.6 s | `.run/shots/051.png` |
| PASS | Ignore on the low battery → Until replaced → an Undo line; stored (snoozed_batteries) | 2.1 s | `.run/shots/052.png` |
| PASS | …Undo on that line (within its 8 s): the options are exactly as before | 1.0 s | `.run/shots/053.png` |
| PASS | × closes the Batteries view | 0.4 s | `.run/shots/054.png` |
| PASS | a click outside closes it too | 1.0 s | `.run/shots/055.png` |

### Settings dialog

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | the gear opens the settings menu (watches, device health, system health, monitors, host, all) | 2.7 s | `.run/shots/056.png` |
| PASS | Add or edit watches: the watches list (every watch the integration has) | 0.8 s | `.run/shots/057.png` |
| PASS | Change: System health → its page; ‹ back to the list | 1.4 s | `.run/shots/058.png` |
| PASS | Device health: the low-battery threshold +5 → Save → stored | 2.3 s | `.run/shots/059.png` |
| PASS | …and back (Save) → stored as before | 4.3 s | `.run/shots/060.png` |

### Incidents

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | Acknowledge on the open incident → WatchFor is told (POST /incidents/{id}/acknowledge) | 4.2 s | `.run/shots/061.png` |
| PASS | …the row says someone's on it (after the next refresh) | 1.7 s | `.run/shots/062.png` |

### Zigbee2MQTT availability (Repairs and the panel)

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | Availability off: the integration raises it in Repairs | 0.0 s | `.run/shots/063.png` |
| PASS | …Home Assistant's Repairs page lists it | 3.0 s | `.run/shots/064.png` |
| PASS | Fix: a menu (turn on, in Zigbee2MQTT, not now) → Turn on → Zigbee2MQTT is asked (bridge/request/options) | 0.1 s | `.run/shots/065.png` |
| PASS | …the integration's status: restart pending; the panel's tip offers Restart now | 1.8 s | `.run/shots/066.png` |
| PASS | Restart now (the panel) → Zigbee2MQTT is asked to restart; Availability then reads on, the tip goes | 2.2 s | `.run/shots/067.png` |
| PASS | Availability off again: the panel's tip → Turn on → a confirm → Turn on → Zigbee2MQTT is asked | 2.7 s | `.run/shots/068.png` |
| PASS | …Later: the tip closes (here), Zigbee2MQTT is not asked to restart | 1.1 s | `.run/shots/069.png` |
| PASS | Availability turned off in Zigbee2MQTT, the panel open: its tip (Turn on / Not now) appears within seconds | 1.9 s | `.run/shots/070.png` |
| PASS | …Not now → dismissed (watchfor/z2m/availability), the tip goes | 0.1 s | `.run/shots/071.png` |

### Repairs: a watched sensor gone (15 minutes)

| | Step | Took | Screenshot |
|---|---|---|---|
| PASS | 'Water leak: sensors gone' is raised after the grace (up to 17 min after the sensor left) | 820.5 s | `.run/shots/072.png` |
| PASS | …the panel shows the watch's gone sensor (Water leak) | 2.0 s | `.run/shots/073.png` |
| PASS | Fix: the flow offers what to do; 'stop watching it' takes it out of the watch (stored) | 1.3 s | `.run/shots/074.png` |

## Not clicked here, and why

61 of the 0.7.0 and 0.7.1 controls (e2e/COVERAGE.md part (a)) are not clicked by this run. Each has a
real-HA QA step in e2e/COVERAGE.md (what to click, what to check, one shot).

**They need a state this offline run doesn't make:**

- `hero.other-homes.link` (Open WatchFor (external, new tab)): another home in the organization with a problem (the mock serves one home)
- `att.waiting.links` (Free a slot / plans links (external)): a home waiting for a free slot (the mock doesn't model plan limits)
- `att.z2m.in-z2m` (I'll do it in Zigbee2MQTT): Zigbee2MQTT's own frontend to open (the e2e broker has none)
- `hh.note.open-repairs` (Open Repairs (admin; home blocked / removed)): a home blocked or removed in WatchFor (the mock doesn't model it)
- `ed.readonly` (read-only view (no controls)): a second Home Assistant user who isn't an administrator (the run logs in as the owner)
- `alerts-off.turn-on` (Turn on in WatchFor (Needs attention row and the watch's dialog; admins)): a check turned off in WatchFor's Alerting (the mock has no GET /homes/{id}/alerting)
- `bat.name.non-admin` (<name> for someone who isn't an administrator (more-info, no device page)): a second Home Assistant user who isn't an administrator (the run logs in as the owner)

**They could be clicked here; no step yet** (the next ones to add, in the groups they belong to):

- `hero.search.input`: Search monitors, servers, watches, devices… (aria "Search WatchFor")
- `hero.search.result-click`: result li (mouse)
- `hero.search.batteries-result`: Batteries (result row "N batteries · N low")
- `kpi.<id> (ids: ha, health, monitors, hosts, incidents, expiring)`: Home Assistant / Home health / Monitors / Servers / Open incidents / Expiring soon
- `att.ack`: Acknowledge (attention row)
- `att.folded-cert`: <cert monitor name> (aria "Details: <name>")
- `att.entry.ha-says`: HA says: … (expand button; outside the detail dialog only)
- `att.host.row`: Home Assistant host row (att-hit)
- `att.host.details`: Details (icon)
- `att.cant.choose`: Choose sensors (aria "Choose sensors: <watch>")
- `att.cant.row`: row (att-hit: opens a single watch, else expands)
- `att.cant.details`: Details (icon)
- `att.cant.watch-link`: <watch name> (button.link in the expanded list)
- `att.cant.ignore`: Ignore -> Until it's back / For 24 hours / For good (sensor)
- `extras.row`: Coming up / Recently row
- `hh.host-wtile`: Home Assistant host tile (Home health)
- `hh.note.more-names`: +N more (tooltip toggle)
- `sil.row.count-again`: Count it again
- `bat.stop-ignoring`: Stop ignoring (aria "Stop ignoring: <name>")
- `cert.row`: certificate row (.crow)
- `det.open-in-watchfor`: Open in WatchFor (footer link)
- `det.entry-row`: failing integration line (whole text)
- `gone.candidate`: <candidate sensor> (button.cand)
- `gone.replace`: Replace…
- `ign.sensor_back / sensor_24h / sensor_good`: the same three (sensors)
- `set.escape/backdrop`: Escape / click outside
- `set.unsaved.save`: Save (unsaved bar)
- `set.menu.host`: Host limits
- `set.host.add-system-monitor`: Add System Monitor
- `set.host.enabled`: Alert when a limit is crossed (checkbox)
- `set.host.db-on`: Alert above (database checkbox)
- `set.w.choose-sensors`: Choose sensors: <name>
- `set.w.change.custom`: Change: <name> (data-wid)
- `set.ew.all`: All settings in Home Assistant (edit_watch, error state)
- `ed.sensor.remove`: Remove <name> (chip x)
- `ed.sensor.add`: Add a sensor / Add an automation (combobox #we-add)
- `ed.sensor.option`: list option
- `ed.condition`: Alert when (#we-condition)
- `ed.attribute`: Attribute (#we-attribute)
- `ed.value`: Below / Above / Value (#we-value text)
- `ed.value.state`: State / State to reach (select, with "Other value…")
- `ed.value.other`: Other value text (#we-value-other)
- `ed.stale-hours`: Silent for more than (#we-stale_hours)
- `ed.stale-basis`: Count as a sign of life (#we-stale_basis select)
- `ed.deadline`: By this time, every day (#we-deadline)
- `ed.trigger`: What has to happen (#we-trigger)
- `ed.event-type`: Event type (#we-event_type)
- `ed.for-minutes`: Lasts at least / Grace after that time (#we-for_minutes)
- `ed.gone-action`: If all its sensors are removed from Home Assistant (#we-gone_action)
- `ed.all-settings`: All settings in Home Assistant (admins)
- `host.open-ha`: Open in Home Assistant
- `charts.retry`: Try again
- `charts.plot`: chart line (role=slider: pointer, tap, keys ArrowLeft/Right, Home, End)
- `bat.filter.no-reading`: No reading (shown when a battery reads 'nan')

Also outside this run: the app's QR code (the mock is plain http; the integration reads the QR only over
https) and email routing (a login-auth connection only). The Python tests cover both.
