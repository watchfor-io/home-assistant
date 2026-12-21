# Panel coverage: every control and the test that clicks it

WatchFor Home Assistant integration 0.7.1 (the 0.7.1 line at a7aff42). Two parts:

- **(a) What 0.7.0 and 0.7.1 added or changed.** Every control is clicked in a real Home Assistant: by an e2e
  step (`e2e/panel.e2e.mjs`, run by `e2e/run.sh`, which also checks the effect behind it), or by the real-HA QA
  step written beside it, done by hand with one screenshot each (`qa-071/<control>.png`).
- **(b) Older controls** that nothing clicks yet, by panel, with the plan for them.

The full inventory follows (every control, with the harness, vitest, pytest and e2e checks that touch it).

## 0.7.4: 9 new controls, 6 clicked by e2e

| Control | What | e2e step (clicked, effect checked) | Harness |
|---|---|---|---|
| `hero.help` | How it works (aria "How it works"; first-visit ring) | How it works › between the search and the gear on one centre line, with its ring | interactions-074-ux |
| `help.esc` | Esc closes How WatchFor works, focus back on the button | How it works › opens…; Esc closes it and focus is back | interactions-074-ux |
| `help.seen` | frontend/set_user_data `watchfor_help_seen` | How it works › seen is stored for this user: no ring after a reload | interactions-074-ux (mock user data) |
| `help.edit` | Edit watches (admins) | How it works › its Edit watches opens the Watches settings | interactions-074-ux |
| `help.close / help.backdrop / help.ok` | ×, a click outside, Got it | — | interactions-074-ux |
| `help.open` | Open WatchFor (new tab) | — | interactions-074-ux (href, target) |
| `bat.more` | ⋯ (aria "More actions: <name>") → Don't watch this battery | Batteries view › ⋯ on an OK battery → Don't watch (exclude_entities stored) | interactions-074-ux, a11y v2batteriesmore |
| `bat.watch-again` | Watch again under Ignored (aria "Watch again: <name>") | Batteries view › Watch again: the options exactly as before | interactions-074-ux |
| `bat.undo` | Undo on the line at the foot of the list | (Ignore's Undo: Batteries view › Undo on that line) | interactions-074-ux |

## (a) 0.7.0 and 0.7.1: 93 controls, 32 clicked by e2e, 61 by a real-HA QA step

A real-HA step runs on a throwaway Home Assistant connected to a WatchFor test organization, as an administrator
unless it says otherwise. Put back whatever a step changes.

| Control | What | Since | e2e step (clicked, effect checked) | Real-HA QA step (click → check; one shot) |
|---|---|---|---|---|
| `hero.search.input` | Search monitors, servers, watches, devices… (aria "Search WatchFor") | CHANGED (0.7.1 adds the batteries result) | — | Type `/`, then `ssl<14` → only the expiring certificates stay; Esc clears it. |
| `hero.search.result-click` | result li (mouse) | NEW for the battery result | — | Search a battery's name, click its result → the Batteries view opens on that battery. |
| `hero.search.batteries-result` | Batteries (result row "N batteries · N low") | NEW | — | Search `batteries`, Enter → the Batteries view with every battery; Esc closes it. |
| `kpi.<id> (ids: ha, health, monitors, hosts, incidents, expiring)` | Home Assistant / Home health / Monitors / Servers / Open incidents / Expiring soon | CHANGED (tones via section-tone; hosts sub gains warn; click unchanged) | — | Click each KPI tile → pressed, the panels keep only its items; click again → everything back. |
| `kpi.host-tile` | Home Assistant host (aria from hs.tileLabel) | 0.7.0 | Home Assistant host › the host tile opens its dialog | — |
| `hero.other-homes.link` | Open WatchFor (external, new tab) | 0.7.0 | — | Another home in the organization with a problem: the hero's Open WatchFor → the Homes page, a new tab. |
| `att.row-hit` | row (button.att-hit) | CHANGED (rows wrap; wide-screen layout) | Ignore and Undo › Device health's row expands to its lines | — |
| `att.ack` | Acknowledge (attention row) | 0.7.0 | — | Needs attention: Acknowledge on the home's own incident → WatchFor shows it acknowledged; the row says someone's on it. |
| `att.folded-cert` | <cert monitor name> (aria "Details: <name>") | NEW (5f5f428 one hero rule / folding) | — | A site with its certificate monitor folded into its row: click the certificate's name → that monitor's dialog (Open in WatchFor there). |
| `att.entry.ha-says` | HA says: … (expand button; outside the detail dialog only) | CHANGED (in the detail dialog it is now plain text, `whole`) | — | A failing integration's row: click `HA says: …` → the whole text; in its detail dialog it is plain text. |
| `att.host.row` | Home Assistant host row (att-hit) | 0.7.0 | — | Set CPU's limit below today's use (Host limits) → the host row in Needs attention; click it → the host dialog. Put it back. |
| `att.host.details` | Details (icon) | 0.7.0 | — | The same row's Details icon → the host dialog. |
| `att.cant.choose` | Choose sensors (aria "Choose sensors: <watch>") | 0.7.0 | — | Unplug a watched sensor's device (offline): Needs attention › Choose sensors → the watch's picker; pick another → stored; put it back. |
| `att.cant.row` | row (att-hit: opens a single watch, else expands) | 0.7.0 | — | The same can't-check row → folds and opens; with one watch it opens the watch's dialog. |
| `att.cant.details` | Details (icon) | 0.7.0 | — | The same row's Details icon → the watch's dialog. |
| `att.cant.watch-link` | <watch name> (button.link in the expanded list) | 0.7.0 | — | A sensor in several watches: its expanded list › a watch's name → that watch's dialog. |
| `att.cant.ignore` | Ignore -> Until it's back / For 24 hours / For good (sensor) | 0.7.0 | — | The same row › Ignore → Until it's back / For 24 hours / For good → the line goes with Undo; Undo brings it back. |
| `att.waiting.links` | Free a slot / plans links (external) | 0.7.0 | — | Over the plan's home limit (a second home): Free a slot → WatchFor's Homes page; the plans link → the plans page. |
| `att.z2m.restart` | Restart now | CHANGED (1c41a75: the tip follows Zigbee2MQTT at once) | Zigbee2MQTT › Restart now → bridge/request/restart; the tip goes within seconds | — |
| `att.z2m.later` | Later | CHANGED (1c41a75: the tip follows Zigbee2MQTT at once) | Zigbee2MQTT › …Later: the tip closes, no restart asked | — |
| `att.z2m.enable` | Turn on | CHANGED (1c41a75: the tip follows Zigbee2MQTT at once) | Zigbee2MQTT › the panel's tip → Turn on → a confirm → Turn on → bridge/request/options | — |
| `att.z2m.in-z2m` | I'll do it in Zigbee2MQTT | CHANGED (1c41a75: the tip follows Zigbee2MQTT at once) | — | Zigbee2MQTT's availability off: the tip's I'll do it in Zigbee2MQTT → Zigbee2MQTT's own page in a new tab. |
| `att.z2m.dismiss` | Not now | CHANGED (1c41a75: the tip follows Zigbee2MQTT at once) | Zigbee2MQTT › the tip appears within seconds (pushed); …Not now → dismissed | — |
| `extras.row` | Coming up / Recently row | CHANGED (wide-screen layout) | — | Click a Coming up / Recently row → its dialog (certificate, domain or update). |
| `hh.wtile` | watch tile (e.g. Water leak, Device health, System health, Backups, Home Assistant online) | CHANGED (li -> wcell layout; restart/held words) | Tiles and their dialogs › watch tile … (all 8) | — |
| `hh.host-wtile` | Home Assistant host tile (Home health) | 0.7.0 | — | Home health › the Home Assistant host tile → the host dialog. |
| `hh.batteries-link` | "<N> batteries · see all" | NEW | Batteries view › 'N batteries · see all' opens it | — |
| `hh.note.open-repairs` | Open Repairs (admin; home blocked / removed) | 0.7.0 | — | A home blocked or removed in WatchFor: Open Repairs → Home Assistant's Repairs, in the same tab. |
| `hh.note.more-names` | +N more (tooltip toggle) | 0.7.0 | — | More watches than fit the note: `+N more` → the other names; Esc closes. |
| `sil.row.count-again` | Count it again | 0.7.0 | — | Ignore a sensor For good, then Review › Count it again → counted; the row goes. |
| `bat.close` | Close (x) | NEW | Batteries view › × closes it | — |
| `bat.backdrop` | click outside | NEW | Batteries view › a click outside closes it | — |
| `bat.filter.all / .low / .offline / .ignored` | All / Low / Offline / Ignored (aria-pressed; group "Show") | NEW | Batteries view › filter All/Low/Offline/Ignored (counts) | — |
| `bat.search` | Search batteries | NEW | Batteries view › search 'freezer' | — |
| `bat.name` | <name> (aria "Open <name> in Home Assistant") | NEW | Batteries view › a battery's name opens its device page; Back returns | — |
| `bat.stop-ignoring` | Stop ignoring (aria "Stop ignoring: <name>") | NEW | — | Batteries › Ignored: Stop ignoring on a battery ignored until replaced → it is back under Low; Ignored & paused no longer lists it. |
| `bat.ignore` | Ignore on a low/critical battery: below N% / Until replaced (0.7.4: Don't watch is the ⋯ beside it) | NEW | Batteries view › Ignore on the low battery → Until replaced (stored) | — |
| `bat.undo` | Undo (ghost line) | NEW | Batteries view › …Undo on that line (options as before) | — |
| `srv.row` | server row (button.hrow) | CHANGED (b2b65d6) | Servers: charts › a server's row opens its dialog with the charts | — |
| `cert.row` | certificate row (.crow) | 0.7.0 | — | Certificates & domains: click a row → its monitor's dialog. |
| `det.open-in-watchfor` | Open in WatchFor (footer link) | 0.7.0 | — | A server's dialog footer: Open in WatchFor → the server's page, a new tab; Close closes the dialog. |
| `det.edit-watch.custom` | Edit this watch (admin) / See its settings (non-admin) | NEW (6a12c2c) | Edit this watch › the watch's dialog → Edit this watch opens its editor | — |
| `det.entry-row` | failing integration line (whole text) | CHANGED (f242225) | — | A failing integration's detail dialog → Home Assistant's words whole, wrapped. |
| `gone.candidate` | <candidate sensor> (button.cand) | 0.7.0 | — | A watched sensor removed from Home Assistant: its dialog › a suggested sensor → replaces it (Configure shows it). |
| `gone.replace` | Replace… | 0.7.0 | — | The same: Replace… → the sensor picker; pick one → stored. |
| `ign.button` | Ignore (aria "Ignore: <name>") | CHANGED (0.7.1: optimistic, the real inverse as Undo) | Ignore and Undo › Ignore | — |
| `ign.replaced` | Until replaced | CHANGED (0.7.1: optimistic, the real inverse as Undo) | Batteries view › Ignore … Until replaced | — |
| `ign.sensor_back / sensor_24h / sensor_good` | the same three (sensors) | CHANGED (0.7.1: optimistic, the real inverse as Undo) | — | A can't-check sensor's Ignore → each of the three → stored (Review lists it), Undo brings it back. |
| `ign.undo` | Undo (ghost) | CHANGED (0.7.1: optimistic, the real inverse as Undo) | Ignore and Undo › Undo (options as before, the line back) | — |
| `set.back` | Back (‹) | CHANGED (editor) | Settings dialog › Change: System health → ‹ back | — |
| `set.escape/backdrop` | Escape / click outside | CHANGED (Escape closes the editor's sensor list first) | — | Edit a watch, open its sensor list, Esc → only the list closes; Esc again → the unsaved bar (or the editor closes). |
| `set.unsaved.save` | Save (unsaved bar) | CHANGED | — | Change a watch's name, Esc → the unsaved bar; Save → stored (Configure shows it) and the dialog closes. |
| `set.menu.host` | Host limits | 0.7.0 | — | Gear › Host limits → the host limits page. |
| `set.host.number` | CPU / Memory / Disk / Database number fields | 0.7.0 | Home Assistant host › CPU 85 % → Save → stored | — |
| `set.host.add-system-monitor` | Add System Monitor | 0.7.0 | — | Without System Monitor: Host limits › Add System Monitor → Home Assistant's Add integration for it. |
| `set.host.enabled` | Alert when a limit is crossed (checkbox) | 0.7.0 | — | Host limits: untick Alert when a limit is crossed → Save → stored, no host incident; tick it back. |
| `set.host.db-on` | Alert above (database checkbox) | 0.7.0 | — | Host limits: tick the database's Alert above → 2 GB → Save → stored; put it back. |
| `set.host.save` | Save | 0.7.0 | Home Assistant host › Save → stored, status follows | — |
| `set.w.choose-sensors` | Choose sensors: <name> | 0.7.0 | — | Gear › Add or edit watches › Choose sensors on a watch that can't check → its picker. |
| `set.w.change.custom` | Change: <name> (data-wid) | NEW | — | Gear › Add or edit watches › Change on a watch of your own → its editor, one step in. |
| `set.ew.all` | All settings in Home Assistant (edit_watch, error state) | NEW | — | Unload the WatchFor entry with the panel open, then Change on a watch → 'can't be read' with All settings in Home Assistant → the integration's options. |
| `ed.name` | Name (#we-name) | NEW | Edit this watch › a new name → Save → stored; the tile follows | — |
| `ed.sensor.remove` | Remove <name> (chip x) | NEW | — | Editor: × on a sensor chip → it goes, focus stays in the list; Save → Configure shows the watch without it; Undo. |
| `ed.sensor.add` | Add a sensor / Add an automation (combobox #we-add) | NEW | — | Editor: Add a sensor, type part of a name → matching sensors; ArrowDown, Enter → added as a chip. |
| `ed.sensor.option` | list option | NEW | — | Editor: click a sensor in the list → a chip, the list closes. |
| `ed.condition` | Alert when (#we-condition) | NEW | — | Editor: Alert when → each of below / above / is / isn't / attribute / silent / happens by → its own fields; Save one, check Configure; Undo. |
| `ed.attribute` | Attribute (#we-attribute) | NEW | — | Editor: Alert when › attribute is → an attribute name; Save → stored; a private one (`latitude`) → said under Attribute. |
| `ed.value` | Below / Above / Value (#we-value text) | NEW | — | Editor: Below `-12,5` → Save → stored as −12.5; `lots` → 'Enter a number'. |
| `ed.value.state` | State / State to reach (select, with "Other value…") | NEW | — | Editor: a door sensor, State → Open → Save → the raw `on` is stored; the tile words it as Open. |
| `ed.value.other` | Other value text (#we-value-other) | NEW | — | Editor: State › Other value…, type `moist` → Save → stored as typed. |
| `ed.stale-hours` | Silent for more than (#we-stale_hours) | NEW | — | Editor: Alert when › silent for more than → 3 hours → Save → stored; Undo. |
| `ed.stale-basis` | Count as a sign of life (#we-stale_basis select) | NEW | — | Editor: Count as a sign of life → each choice → Save → stored; Undo. |
| `ed.deadline` | By this time, every day (#we-deadline) | NEW | — | Editor: Alert when › happens by → 07:30 → Save → stored; Undo. |
| `ed.trigger` | What has to happen (#we-trigger) | NEW | — | Editor: What has to happen → event / automation / state → their fields; Save one; Undo. |
| `ed.event-type` | Event type (#we-event_type) | NEW | — | Editor: happens by + a custom event: type `my_event` → Save → stored; empty → 'Enter the event type.' |
| `ed.for-minutes` | Lasts at least / Grace after that time (#we-for_minutes) | NEW | — | Editor: Lasts at least `2000` → 'From 0 to 1440 minutes.'; `10` → Save → stored. |
| `ed.severity` | How urgent: WatchFor's words, read-only (.field.urgency), was a select (#we-severity) | NEW, read-only since d07273b | Edit this watch › How urgent: WatchFor's words, no choice here | — |
| `ed.urgency.open` | Open in WatchFor (the home's Alerting page; admins) | NEW (d07273b) | Edit this watch › … Open in WatchFor → the home's Alerting page (a new tab) | — |
| `ed.gone-action` | If all its sensors are removed from Home Assistant (#we-gone_action) | NEW | — | Editor: If all its sensors are removed → each choice → Save → stored; Undo. |
| `ed.all-settings` | All settings in Home Assistant (admins) | NEW | — | Editor (admin): All settings in Home Assistant → the integration's options flow for that watch. |
| `ed.undo` | Undo (after Saved) | NEW | Edit this watch › Undo after the rename: 'Undone', stored back, the tile follows | — |
| `ed.save` | Save (#we-save) | NEW | Edit this watch › a new name → Save: the dialog stays, 'Saved' and Undo | — |
| `ed.readonly` | read-only view (no controls) | NEW | — | As a user who isn't an administrator: the watch's dialog › See its settings → read-only, no fields, no Save. |
| `host.close` | Close (x) | 0.7.0 | Home Assistant host › × closes the host dialog | — |
| `host.change-limits` | Change limits (admin) | 0.7.0 | Home Assistant host › Change limits → Settings › Host limits | — |
| `host.open-ha` | Open in Home Assistant | 0.7.0 | — | The host dialog › Open in Home Assistant → Settings › System › Hardware. |
| `charts.range` | 24 h / 7 d (group "Time range") | NEW | Servers: charts › 7 d / 24 h (heading + GET /hosts/{id}/metrics?range=7d) | — |
| `charts.retry` | Try again | NEW | — | Server charts: block the WatchFor address for a minute (firewall), open a server → 'couldn't read' with Try again; unblock, Try again → the charts. |
| `charts.plot` | chart line (role=slider: pointer, tap, keys ArrowLeft/Right, Home, End) | NEW | — | Server charts: hover / tap the line → the bucket's time and values; ArrowLeft/Right, Home, End move it. |
| `charts.dialog-close` | Escape / x / outside (server detail) | NEW context | Servers: charts › Close closes the server's dialog | — |
| `alerts-off.turn-on` | Turn on in WatchFor (Needs attention row and the watch's dialog; admins) | NEW (146b956) | — | In WatchFor › the home › Alerting, turn off the leak watch's check; wet the leak sensor. Within 5 minutes (or at the next incident event) the tile stays red with 'Alerts off in WatchFor'; Needs attention › Turn on in WatchFor → the home's Alerting page, a new tab; the watch's dialog says the same. A user who isn't an administrator sees no link. Turn it back on. |
| `bat.filter.no-reading` | No reading (shown when a battery reads 'nan') | NEW (7a595c9) | — | Developer tools › States: set a battery sensor's state to `nan`. The Batteries view's No reading filter appears with its count; click → only it, its status No reading, never Offline. Its next report puts it back. |
| `bat.name.non-admin` | <name> for someone who isn't an administrator (more-info, no device page) | NEW (QA 0.7.1) | — | As a user who isn't an administrator: Batteries › a battery's name → Home Assistant's more-info of its battery sensor (no device page); no Ignore column. |

## (b) Older controls nothing clicks yet: 69, and the plan

They predate 0.7.0, and the harness or the Python tests cover what they send; nothing clicks them in a real Home
Assistant yet. The plan, in this order:

1. **Links that leave the panel** (Open in WatchFor, Open in Home Assistant, the other homes' and plans links):
   one e2e step per link checks the address the new tab opens, with the page stubbed as the editor's
   Open in WatchFor step does. Cheap, and a wrong address is the likeliest break.
2. **Detail dialog actions** (Acknowledge, Resolve, Pause, Resume, Pin, the incident links): e2e steps against
   the mock's request log, like the Incidents group's Acknowledge.
3. **Sensors gone** (Replace…, Use it, Wait, Stop watching, Show all): one e2e group after the 15-minute grace,
   which the Repairs group already waits for.
4. **Settings pages** (Device health's checkboxes and quick picks, monitor scope and tags, All settings): e2e
   steps that save, check the stored options, and put them back.
5. **Status and monitor cards**: a second dashboard in the e2e Home Assistant with both cards, then their
   buttons.

**HERO (headline, search, KPI tiles)**

- `hero.clear-filter` — Clear filter (not clicked)
- `hero.search.open-in-watchfor` — Ctrl/Cmd/Shift+Enter (MISSING)

**OPEN INCIDENTS PANEL**

- `inc.details` — Details (icon button) (MISSING)
- `inc.open-in-watchfor` — Open in WatchFor (external icon link) (MISSING)

**NEEDS ATTENTION PANEL**

- `att.details` — Details (icon) (MISSING)
- `att.open-in-watchfor` — Open in WatchFor (icon link) (MISSING)
- `att.dev.member` — device name (button.link inside a group) (MISSING)
- `att.dev.line` — device name (button.link) (MISSING)
- `att.reminder.review` — Review (not clicked)
- `att.reminder.dismiss` — Hide until something changes (x; admin) (MISSING)
- `extras.tip.choose-batteries` — Choose batteries (MISSING)
- `extras.tip.dismiss` — Don't show this tip again (x) (MISSING)

**IGNORED & PAUSED (Review dialog; rows from _silenced :1485)**

- `sil.close` — Close (x) (not clicked)
- `sil.show-all` — Show all N / Show less (MISSING)

**MONITORS PANEL**

- `mon.group.show-all` — Show all N / Show less (MISSING)
- `mon.go` — Open <name> in WatchFor (a.go, external) (not clicked)

**SERVERS PANEL**

- `srv.go` — Open <name> in WatchFor (a.go) (not clicked)

**CERTIFICATES & DOMAINS PANEL**

- `cert.add-monitor` — Add a monitor in WatchFor (external) (MISSING)
- `cert.view-all` — All certificates & domains (N) (not clicked)
- `cert.name` — c-name button (not clicked)

**DETAIL DIALOG (watchfor-detail, detail.ts)**

- `det.ack` — Acknowledge (not clicked)
- `det.resolve` — Resolve (not clicked)
- `det.automate.device-page` — All triggers, conditions and actions… (not clicked)
- `det.pin` — Pin to dashboard / Unpin (not clicked)
- `det.resume` — Resume (not clicked)
- `det.pause` — Pause (MISSING)
- `det.open-in-ha` — Open in Home Assistant (footer) (MISSING)
- `det.edit-watch.ha` — Edit this watch (Backups and other non-custom "ha" watches) (MISSING)
- `det.scope.chip` — Ignored: N · Not counted: N (chip link) (not clicked)
- `det.item.name` — device/item name button (MISSING)
- `det.group` — group details (MISSING)
- `det.incident.link` — Open in WatchFor (incident row icon) (not clicked)
- `det.all-incidents` — All incidents (not clicked)

**GONE / CAN'T-REPORT SENSORS BLOCK (watchfor-gone, gone.ts; in the detail dialog and compact in Needs attention)**

- `gone.show-all` — Show all of this kind (MISSING)
- `gone.cancel` — Cancel (picker) (MISSING)
- `gone.use-it` — Use it (suggestion) (MISSING)
- `gone.remove` — Remove from this watch (MISSING)
- `gone.wait` — Wait for a sensor (MISSING)
- `gone.pick-sensor` — Pick a sensor… (waiting watch) (not clicked)
- `gone.stop-watching` — Stop watching it (sensor turned off) (MISSING)

**IGNORE MENU (watchfor-ignore, ignore.ts) – the choices themselves**

- `ign.integration` — Ignore all of <integration> (MISSING)
- `ign.below` — Low below N% (not clicked)
- `ign.battery` — Stop checking this battery (MISSING)

**SETTINGS DIALOG (watchfor-settings, settings.ts)**

- `set.menu.monitors` — Monitors and servers shown (not clicked)
- `set.menu.all` — All settings in Home Assistant (MISSING)
- `set.dh.integration-checkbox` — per-integration checkboxes (devices, batteries) (not clicked)
- `set.dh.quick-none` — None (MISSING)
- `set.dh.quick-all` — All (MISSING)
- `set.dh.offline-after` — Count as offline after (select) (not clicked)
- `set.dh.media` — Don't count TVs, speakers and consoles as offline (they are often switched off) (not clicked)
- `set.dh.row.count-anyway` — Count it anyway (not clicked)
- `set.dh.row.dont-count` — Don't count it (MISSING)
- `set.dh.all` — All settings in Home Assistant (MISSING)
- `set.mon.scope` — All monitors / Only monitors with these tags / No monitors (radios) (not clicked)
- `set.mon.tag-remove` — Remove <tag> (chip x) (MISSING)
- `set.mon.hosts` — Show servers (MISSING)
- `set.mon.all` — All settings in Home Assistant (MISSING)
- `set.sys.all` — All settings in Home Assistant (MISSING)
- `set.host.all` — All settings in Home Assistant (MISSING)

**CONFIRM DIALOG (watchfor-confirm, confirm.ts)**

- `confirm.escape/backdrop` — Escape / click outside (not clicked)

**STATUS CARD (watchfor-status-card, status-card.ts)**

- `sc.brand` — organization brand link (MISSING)
- `sc.search` — search (show_search) (not clicked)
- `sc.open` — Open in WatchFor (row icon) (MISSING)
- `sc.open-watchfor` — Open WatchFor (footer) (MISSING)
- `sc.tile-hit` — tile (tiles layout) (MISSING)
- `sc.tile-ack` — Acknowledge (tile) (MISSING)
- `sc.action` — empty-state action link (MISSING)
- `sc.add-integration` — Add integration (not clicked)

**MONITOR CARD (watchfor-monitor-card, monitor-card.ts)**

- `mc.ack` — Acknowledge (not clicked)

## Every control (the inventory)

Harness: `frontend/harness/` scripts (abbreviations: i=interactions.mjs, v2=interactions-v2.mjs,
065/066/067=interactions-06x.mjs, 070=interactions-070.mjs, 070cc=-070-cantcheck, 070hi=-070-homeinc,
070host=-070-host, 070qa1=-070-qa1, 071bat=-071-batteries, 071ed=-071-editor, 071hosts=-071-hosts,
071inc=-071-incrows, 071rs=-071-restart, ovf=overflow.mjs, a11y=a11y.mjs). Vitest: `frontend/test/`. Python:
`tests/`. Status: covered = clicked and its effect checked; e2e only = only the real-HA suite clicks it; not
clicked = only its presence (or href) is checked; MISSING = nothing touches it.

| Control | What | Source | 0.7.x | Harness | Vitest | Python | e2e | Status |
|---|---|---|---|---|---|---|---|---|
| `panel.add-integration` | Add integration | panel-card.ts:660 | no | 065 leaves "Add integration" (3 checks), "not set up: the panel offers Add integration" | NONE | n/a (local) |  | covered |
| `hero.settings-gear` | WatchFor settings (admin) | panel-card.ts:1029 | no | v2 "headline gear opens the settings menu (watches, device health, system health, monitors, all)", "no settings commands -> the integration's page", "non-admins see no settings entry points"; 066 "Settings menu: opens / an outside click closes it / Escape closes it"; a11y v2settings | NONE | test_settings.py::test_get, test_admin_only | Settings dialog › the gear opens the settings menu | covered |
| `hero.clear-filter` | Clear filter | panel-card.ts:1039 | no | v2 clicks it, but no check follows it ("Escape resets a tile filter" covers the same reset another way) | overview.test.ts "KPI filters and search combine" | n/a |  | not clicked |
| `hero.search.input` | Search monitors, servers, watches, devices… (aria "Search WatchFor") | panel-card.ts:1103 (@input _onInput :606), :1104 (@keydown _onSearchKey :611); global "/" and Escape via _globalKey :569 | CHANGED (0.7.1 adds the batteries result) | v2 "'/' focuses the search box", "'ssl<14' leaves the two expiring monitors", "search suggests the offline HA device", "matches are highlighted", "arrow keys move the active suggestion", "Escape clears the search"; 070cc "a search keeps only the matching watch in the line"; ovf placeholder/panel/<lang>/<width> | search.test.ts (all 14), placeholder.test.ts | n/a |  | covered |
| `hero.search.enter-device` | Enter on a device result | panel-card.ts:611 -> _openResult :632 | no | v2 "Enter on a device result opens its more-info" | search.test.ts "finds the HA devices behind a watch and maps them to the watch" | n/a |  | covered |
| `hero.search.result-click` | result li (mouse) | panel-card.ts:1125 -> _openResult :632 | NEW for the battery result | 071bat "a battery's name: the view opens on it ('garden therm')". Non-battery result by mouse: NONE | batteries.test.ts "search finds the view: …" | n/a |  | not clicked |
| `hero.search.batteries-result` | Batteries (result row "N batteries · N low") | panel-card.ts:594 _batResult, opened via :611/:1125 | NEW | 071bat "search 'batteries': the Batteries view first ('11 batteries · 4 low')", "…Enter opens it (every battery)", "…Esc closes it", "lt: 'baterij' finds 'Baterijos'" | batteries.test.ts "search finds the view…" | n/a |  | covered |
| `hero.search.open-in-watchfor` | Ctrl/Cmd/Shift+Enter | panel-card.ts:611/:632 | no | NONE | NONE | n/a |  | MISSING |
| `kpi.<id> (ids: ha, health, monitors, hosts, incidents, expiring)` | Home Assistant / Home health / Monitors / Servers / Open incidents / Expiring soon | panel-card.ts:1261 -> _setFilter :559 | CHANGED (tones via section-tone; hosts sub gains warn; click unchanged) | v2 "KPI pressed", "second click clears the filter", "tile <name> shows its <n> item(s)" (Servers, Home health, Home Assistant, Open incidents), "tile 'Expiring soon' shows every certificate and domain", "Escape resets a tile filter", "panels outside the tile hide like HA cards (no gaps)", "…and come back", "after reload: no tile pressed and every monitor shown"; 070cc "a Monitors filter hides it"; 070qa1 clicks Monitors to reach the folded cert | overview.test.ts "KPIs", "KPI filters and search combine", "every tile keeps its own panels and hides the rest", "tile filters stay on the page that set them"; section-tone.test.ts (tones) | n/a |  | covered |
| `kpi.host-tile` | Home Assistant host (aria from hs.tileLabel) | host.ts:210, opened via panel-card.ts:497 _openHost | 0.7.0 | 070host "a click opens the Home Assistant host dialog", "Enter on the tile opens the dialog"; 070qa1 "host dialog: the database over its limit…"; a11y v2hostdialog / v2hostlimits | host.test.ts "the numbers", "verdicts and words" | test_v070_host.py (payload; recorder is HA core) | Home Assistant host › the host tile opens its dialog | covered |
| `hero.other-homes.link` | Open WatchFor (external, new tab) | other-homes.ts:57 | 0.7.0 | 070hi "…linking to the Homes page in WatchFor, in a new tab" (presence) | homeinc.test.ts "other homes in the organization" | test_v070_other_homes.py |  | not clicked |
| `inc.ack` | Acknowledge (aria "Acknowledge: <title>"; admin with write access) | panel-card.ts:1387 -> _ack :508 | no | v2 "busy state on the clicked row only", "Acknowledge sends that row's incident id (not the monitor's current one)", "the unacknowledged row has Acknowledge; the acknowledged one doesn't", "non-admins see no Acknowledge or Resolve"; v2 "only this home: no Acknowledge or Resolve anywhere", "read-only: no Acknowledge or Resolve" | overview.test.ts "counts all of them and acts on the one nobody acknowledged"; access.test.ts "acknowledge, resolve, pause and check now only with full access, per entry" | test_services.py::test_incident_by_monitor_and_device, test_incident_from_monitor_row, test_incident_lookup_in_watchfor, test_incident_validation, test_incident_errors | Incidents › Acknowledge → POST /incidents/{id}/acknowledge; the row says acknowledged | covered |
| `inc.resolve` | Resolve (aria "Resolve: <title>") | panel-card.ts:1390 -> _resolve :525 (confirm first) | no | v2 "Resolve asks for confirmation", "…naming the incident and that a still-failing check opens a new one", "Cancel resolves nothing", "Resolve sends that row's incident id", "…and the row goes away"; 066 "Confirm: opens", "Confirm: Escape cancels it"; a11y v2resolve | overview.test.ts "one incident: Resolve targets it…", "knows whether the check is still failing (for the Resolve warning)" | test_services.py::test_incident_by_monitor_and_device, test_incident_validation, test_incident_errors |  | covered |
| `inc.details` | Details (icon button) | panel-card.ts:1392 | no | NONE | NONE | n/a |  | MISSING |
| `inc.open-in-watchfor` | Open in WatchFor (external icon link) | panel-card.ts:1393 | no | NONE | NONE | n/a |  | MISSING |
| `att.row-hit` | row (button.att-hit) | panel-card.ts:1900 | CHANGED (rows wrap; wide-screen layout) | v2 "Device health starts expanded", "…and collapses"; 065 "System health's row opens and lists the integration"; 071wide "<label>: … rows end inside the … px line" (layout) | groups.test.ts "grouped devices…" | n/a | Ignore and Undo › Device health's row expands to its lines | covered |
| `att.ack` | Acknowledge (attention row) | panel-card.ts:1912 -> _ack | 0.7.0 | 070hi "Acknowledge acts on the home's incident", "lt: …and acknowledging it acts on that incident" | overview.test.ts (several open incidents on one monitor) | test_services.py (as inc.ack) |  | covered |
| `att.resolve` | Resolve (attention row) | panel-card.ts:1915 -> _resolve | no | v2 "(setup) confirm open in the attention row", "a card with an open confirmation stays visible", "…and hides once it is answered", "…and the page is never left inert", "a confirmation about an incident that went away closes itself", "…and one removed while asking settles as a cancel" | overview.test.ts | test_services.py (as inc.resolve) |  | covered |
| `att.details` | Details (icon) | panel-card.ts:1917 | no | NONE | NONE | n/a |  | MISSING |
| `att.open-in-watchfor` | Open in WatchFor (icon link) | panel-card.ts:1918 | no | NONE | NONE | n/a |  | MISSING |
| `att.folded-cert` | <cert monitor name> (aria "Details: <name>") | panel-card.ts:1855 | NEW (5f5f428 one hero rule / folding) | 070qa1 "…its name opens the certificate monitor's own dialog (Open in WatchFor there)" | overview.test.ts (foldedInto via KPI tests) | n/a |  | covered |
| `att.dev.group` | "<N> devices offline" (summary/details) | panel-card.ts:2474 (native details) | no | v2 "the 23 devices are one row", "…that expands to the device list" | groups.test.ts "grouped devices (an integration that went offline together)" | n/a |  | covered |
| `att.dev.member` | device name (button.link inside a group) | panel-card.ts:2476 | no | NONE | NONE | n/a |  | MISSING |
| `att.dev.line` | device name (button.link) | panel-card.ts:2490 | no | NONE | NONE | n/a |  | MISSING |
| `att.dev.ignore` | Ignore (aria "Ignore: <name>"); see section 13 | panel-card.ts:2493 -> ignore.ts:380 | no | v2 "Enter opens the menu", "…arrows move", "Esc closes it and focus goes back to the button", "the TV menu leads with TVs and speakers", "…no confirmation: the change is sent", "Undo puts it back", "snooze and battery choices send their changes", "on touch Ignore is always visible", "…with a 44 px target", "not an admin: no Ignore" | ignore.test.ts (all) | see section 13 | Ignore and Undo › Ignore → a choice (options stored, status follows) | covered |
| `att.entry.name` | integration name link (a.nm) | entry-row.ts:105 | no | 065 leaves "the integration's name" | v065.test.ts "Open device: its one device, else the integration with this entry picked" | n/a |  | covered |
| `att.entry.ha-says` | HA says: … (expand button; outside the detail dialog only) | entry-row.ts:111-112 | CHANGED (in the detail dialog it is now plain text, `whole`) | 065 "…Home Assistant's words: one muted line, cut with …", "…the whole text on hover", "…and on tap"; 071inc "<label>: Home Assistant's words whole, wrapped (n)" | v065.test.ts "says what is wrong in plain words…" | n/a |  | covered |
| `att.entry.open` | Open device / Open integration (aria "Open device: <name>") | entry-row.ts:118 | no | 065 leaves "Open device (failing integration)" -> /config/devices/device/dev-hue; leaves "Open device (unreachable plug)" | v065.test.ts "Open device…" | n/a |  | covered |
| `att.entry.ignore` | Ignore -> Until it's back / For 24 hours / For good | entry-row via ignore.ts (entry_back/entry_24h/entry_good) | no | 065 "Ignore offers until it's back / 24 hours / for good", "…Until it's back mutes this integration", "…the line says so, with Undo", "…Undo counts it again". For 24 hours and For good (entry) are NOT clicked | v065.test.ts "Ignore: until it's back, 24 hours, for good — in any watch, admins only" | test_v065_ws.py::test_ignore_an_integration_every_way_with_undo |  | covered |
| `att.host.row` | Home Assistant host row (att-hit) | host.ts:232 | 0.7.0 | 070host "the line opens the dialog" | host.test.ts "verdicts and words" | n/a |  | covered |
| `att.host.details` | Details (icon) | host.ts:240 | 0.7.0 | NONE | NONE | n/a |  | MISSING |
| `att.cant.choose` | Choose sensors (aria "Choose sensors: <watch>") | cant-check.ts:166 (c.choose -> _detail().focusPicker) | 0.7.0 | 070cc "Choose sensors opens Water leak's dialog", "…a pick replaces the sensor"; a11y v2cantpick | cantcheck.test.ts "a watch that can't check" | test_v050_flows.py::test_dashboard_commands (sensors/candidates, sensors/fix) |  | covered |
| `att.cant.row` | row (att-hit: opens a single watch, else expands) | cant-check.ts:170 | 0.7.0 | 070cc "the line folds", "…and opens again", "the line opens the watch's dialog" | cantcheck.test.ts | n/a |  | covered |
| `att.cant.details` | Details (icon) | cant-check.ts:183 | 0.7.0 | NONE | NONE | n/a |  | MISSING |
| `att.cant.watch-link` | <watch name> (button.link in the expanded list) | cant-check.ts:194 | 0.7.0 | presence only (070cc "…three watches below, in the same order") | NONE | n/a |  | not clicked |
| `att.cant.ignore` | Ignore -> Until it's back / For 24 hours / For good (sensor) | ignore.ts:95-97 | 0.7.0 | 070cc "Until it's back: its unavailable sensors aren't counted until they report", "Undo counts it again", "For 24 hours: both its sensors, for a day", "For good: not counted any more (Ignored & paused brings it back)"; 070qa1 "after For good: 'Garage freezer temperature ignored — …'", "ignored for good: both count one fewer (2 can't check)"; a11y v2cantignore | cantcheck.test.ts "Ignore and Ignored & paused", "Ignore for a sensor other watches check too" | test_v070_cant_check.py::test_ignore_until_back_for_a_day_or_for_good, test_count_again_with_undo_and_odd_entries |  | covered |
| `att.waiting.links` | Free a slot / plans links (external) | home-watch.ts:~154 | 0.7.0 | 070qa1 "…links built by the integration: the Homes page and the plans" (presence) | v070.test.ts "QA final: Home Assistant online while the home waits for a slot" | test_v070_qa1.py |  | not clicked |
| `att.longoff.open` | Open device / Open integration | panel-card.ts:1595 | no | 065 leaves "Open device (long offline)" -> /config/devices/device/dev-tam | NONE | n/a |  | covered |
| `att.longoff.ignore` | Ignore for good | panel-card.ts:1602 -> _loIgnore | no | 065 "…Ignore for good leaves it out", "…with an Undo in place" | NONE | test_v065_ws.py::test_ignore_an_integration_every_way_with_undo |  | covered |
| `att.longoff.undo` | Undo | panel-card.ts:1610 -> _loUndo | no | 065 "…Undo counts it again" | NONE | test_v065_ws.py (same) |  | covered |
| `att.reminder.review` | Review | panel-card.ts:1654 | no | NONE (only the Home health footer Review is clicked) | silenced.test.ts "shows the reminder until it's closed here; the next set shows again" | n/a |  | not clicked |
| `att.reminder.dismiss` | Hide until something changes (x; admin) | panel-card.ts:1656 -> _silDismiss | no | NONE | silenced.test.ts (same) | test_v050_flows.py::test_dashboard_commands |  | MISSING |
| `att.z2m.restart` | Restart now | panel-card.ts:1700 | CHANGED (1c41a75: the tip follows Zigbee2MQTT at once) | NONE | NONE | test_v050_flows.py::test_dashboard_commands, test_z2m_errors_and_not_now | Zigbee2MQTT › Restart now → bridge/request/restart; the tip goes within seconds | e2e only |
| `att.z2m.later` | Later | panel-card.ts:1701 | CHANGED (1c41a75: the tip follows Zigbee2MQTT at once) | NONE | NONE | n/a | Zigbee2MQTT › …Later: the tip closes, no restart asked | e2e only |
| `att.z2m.enable` | Turn on | panel-card.ts:1702 | CHANGED (1c41a75: the tip follows Zigbee2MQTT at once) | NONE | NONE | test_v050_flows.py::test_dashboard_commands, test_z2m_errors_and_not_now | Zigbee2MQTT › the panel's tip → Turn on → a confirm → Turn on → bridge/request/options | e2e only |
| `att.z2m.in-z2m` | I'll do it in Zigbee2MQTT | panel-card.ts:1703 | CHANGED (1c41a75: the tip follows Zigbee2MQTT at once) | NONE | NONE | n/a |  | MISSING |
| `att.z2m.dismiss` | Not now | panel-card.ts:1704 | CHANGED (1c41a75: the tip follows Zigbee2MQTT at once) | NONE | NONE | test_v050_flows.py::test_z2m_errors_and_not_now | Zigbee2MQTT › the tip appears within seconds (pushed); …Not now → dismissed | e2e only |
| `extras.row` | Coming up / Recently row | panel-card.ts:1755 (button -> _detail), :1758 (external link when there is no item) | CHANGED (wide-screen layout) | 071wide "<label>: <n> Coming up / Recently rows end inside the … px line", "…a row's time sits after its words…" (layout only, no click) | extras.test.ts "coming up", "recently" | test_dashboard_extras.py::test_payload_extras_and_dismiss (payload) |  | not clicked |
| `extras.tip.choose-batteries` | Choose batteries | panel-card.ts:1808 | no | NONE | extras.test.ts "offers the first one that is news…" | n/a |  | MISSING |
| `extras.tip.automate` | Automate… | panel-card.ts:1809 -> _blueprintTip | no | 065 "tip, blueprint imported: a new automation from it", "the automation tip shows", "tip, not imported: Home Assistant's import page", "…with a history entry that names the panel"; a11y v2allclear (state only) | extras.test.ts "reads what Home Assistant has and what the integration says", "imports our blueprints through Home Assistant's own page, from this release's tag"; v065.test.ts "the automation tip finds our blueprint once imported" | test_shipped_blueprints.py, test_blueprints.py (the blueprints themselves) |  | covered |
| `extras.tip.dismiss` | Don't show this tip again (x) | panel-card.ts:1813 -> _dismissTip | no | NONE | extras.test.ts "offers the first one that is news, never a dismissed or used one…" | test_dashboard_extras.py::test_payload_extras_and_dismiss |  | MISSING |
| `hh.wtile` | watch tile (e.g. Water leak, Device health, System health, Backups, Home Assistant online) | panel-card.ts:2016 | CHANGED (li -> wcell layout; restart/held words) | v2 / 065 / 066 / 070 open dialogs through it; 070 "its dialog says why"; 070qa1 "…its dialog: 'Failing · sensor offline'…", "the dialog says 'Can't check · sensor offline'…"; 071rs "<lang>: the dialog says it is judged once they are back…"; 071inc layout checks; 071wide "Home health: more tile columns at 2560 than at 1440" | model.test.ts, restart.test.ts, hero-dot.test.ts, section-tone.test.ts | test_v071_restart.py, test_v071_alarm_words.py (payload words) | Tiles and their dialogs › watch tile … (all 8) | covered |
| `hh.host-wtile` | Home Assistant host tile (Home health) | panel-card.ts:1954 | 0.7.0 | 070host "…and opens the host dialog" | host.test.ts | n/a |  | covered |
| `hh.batteries-link` | "<N> batteries · see all" | panel-card.ts:2021 -> _batOpen | NEW | 071bat "…opens the Batteries view (a centered dialog): 'Batteries 11'", "Enter on the tile's link opens the view", "Esc closes; focus goes back to the tile's link"; a11y v2batteries | batteries.test.ts "takes every battery of Device health, keyed to its watch…" | test_v071_batteries.py::test_every_battery_lowest_first, test_offline_keeps_its_last_known_level, test_a_disabled_device_is_left_out (payload) | Batteries view › 'N batteries · see all' opens it | covered |
| `hh.note.open-repairs` | Open Repairs (admin; home blocked / removed) | panel-card.ts:2047, :2053 | 0.7.0 | 070 "…inside Home Assistant (no new tab)" | v070.test.ts "0.7 review: a home removed in WatchFor" | test_v070_r35.py |  | covered |
| `hh.note.more-names` | +N more (tooltip toggle) | panel-card.ts:2068 (click), :2072 (keydown) | 0.7.0 | 070 "Tab reaches +2 more", "Enter keeps it open (aria-expanded)", "Escape closes it", "hover shows it too", "a click from the mouse: no focus ring"; a11y v2moretip | access.test.ts "0.7: watches over the home's check limit" | n/a |  | covered |
| `hh.note.edit-watches` | Edit watches (over the limit) | panel-card.ts:2081 | no | v2 "…Edit watches opens the watches list" | NONE | test_v065_ws.py::test_add_a_watch_from_the_dashboard (watches/catalog) |  | covered |
| `hh.abandoned.stop` | Stop watching <integration> | panel-card.ts:2125 | no | v2 "Stop watching asks first", "…Cancel changes nothing", "…confirmed, it leaves device health" | NONE | test_abandoned.py::test_dashboard_answers, test_answers_are_checked_and_undone, test_fix_flow_stop_watching |  | covered |
| `hh.abandoned.open` | Open <integration> | panel-card.ts:2129 | no | v2 "Open goes to the integration in Home Assistant" | NONE | n/a |  | covered |
| `hh.abandoned.keep` | Keep watching | panel-card.ts:2133 | no | v2 "Keep watching remembers the answer" | NONE | test_abandoned.py::test_dashboard_answers, test_fix_flow_keep_watching_is_remembered |  | covered |
| `hh.foot.change` | Change (device-health scope) | panel-card.ts:2149 | no | v2 "…Change opens the device health settings"; 066 "Device health settings: opens / …outside… / Escape closes it", "footer Change: no ‹ (came from the panel)"; a11y v2unsaved | NONE | test_settings.py::test_get |  | covered |
| `hh.foot.add-watch` | Add a watch | panel-card.ts:2152 | no | v2 "…Add a watch opens the card's own Add a watch (stays in the panel)"; 065 "Add a watch -> found sensors and built-in checks, in one click"; 066 "Add a watch: no ‹", "Add a watch: opens / Escape closes it" | NONE | test_v065_ws.py::test_add_a_watch_from_the_dashboard |  | covered |
| `hh.foot.edit-watches` | Edit watches | panel-card.ts:2153 | no | 065 "Edit watches -> the card's own list (stays in the panel)"; 066 "Watches: opens…"; 071ed "Change -> its editor, one step further"; a11y v2watches | NONE | test_v065_ws.py::test_add_a_watch_from_the_dashboard |  | covered |
| `hh.foot.review` | Review (Ignored & paused line) | panel-card.ts:2167 -> _silOpen | no | 065 "Ignored & paused: an integration ignored for good -> Count it again"; 066 "Ignored & paused: opens / an outside click closes it / Escape closes it"; 070cc; a11y v2review | silenced.test.ts "0.6.4: Ignored & paused in Home health's footer" | n/a |  | covered |
| `sil.close` | Close (x) | panel-card.ts:2341 | no | NONE (066 covers outside click and Escape only) | NONE | n/a |  | not clicked |
| `sil.backdrop` | click outside | panel-card.ts:2335 | no | 066 "Ignored & paused: an outside click closes it" | NONE | n/a |  | covered |
| `sil.show-all` | Show all N / Show less | panel-card.ts:1504 | no | NONE | NONE | n/a |  | MISSING |
| `sil.row.choose` | Choose sensors | panel-card.ts:1546 -> _silAct :1551 | no | 065 "Choose sensors -> the watch's sensor picker, open" | silenced.test.ts "each row keeps its action: choose sensors, count it again, stop ignoring" | test_v050_flows.py::test_dashboard_commands (candidates) |  | covered |
| `sil.row.count-again` | Count it again | panel-card.ts:1546 | 0.7.0 | 065 "Ignored & paused: an integration ignored for good -> Count it again"; 070cc "…Count it again sends it" (unignore_sensor) | silenced.test.ts (same); v065.test.ts "Ignored & paused: integration rows have their buttons" | test_v065_ws.py::test_ignore_an_integration_every_way_with_undo; test_v070_cant_check.py::test_count_again_with_undo_and_odd_entries; test_v050_flows.py::test_silenced_groups_stale_and_reminder |  | covered |
| `sil.row.stop-ignoring` | Stop ignoring | panel-card.ts:1546 | no | 065 "…one muted until it's back says so -> Stop ignoring", "…Stop ignoring sends it" | silenced.test.ts | test_v065_ws.py; test_v050_flows.py::test_silenced_groups_stale_and_reminder; test_count_anyway.py::test_include_again_has_an_undo |  | covered |
| `bat.close` | Close (x) | panel-card.ts:2278 | NEW | presence only, via Tab: 071bat "Tab: close, All, Low, Offline, Ignored, the search box, then the rows" | NONE | n/a | Batteries view › × closes it | e2e only |
| `bat.backdrop` | click outside | panel-card.ts:2272 | NEW | NONE (Escape covered: 071bat "Esc closes; focus goes back to the tile's link") | NONE | n/a | Batteries view › a click outside closes it | e2e only |
| `bat.filter.all / .low / .offline / .ignored` | All / Low / Offline / Ignored (aria-pressed; group "Show") | panel-card.ts:2283 | NEW | 071bat "Low: the four low or critical ones (pressed)", "Ignored: until replaced, and not checked", "Offline: the garden thermometer", "…Enter: only the low ones (14)"; All is clicked as a reset without its own check | batteries.test.ts "filters: All, Low (low and critical), Offline, Ignored…; counts" | n/a | Batteries view › filter All/Low/Offline/Ignored (counts) | covered |
| `bat.search` | Search batteries | panel-card.ts:2287 | NEW | 071bat "the search box: 'hallway' -> the three in the hallway", "…nothing: 'No batteries match'" | batteries.test.ts "search finds the view…" | n/a | Batteries view › search 'freezer' | covered |
| `bat.name` | <name> (aria "Open <name> in Home Assistant") | batteries.ts:365 -> _batGo panel-card.ts:2208 | NEW | 071bat "a name opens its device page in Home Assistant (with where it came from), the dialog closes" | NONE | n/a | Batteries view › a battery's name opens its device page; Back returns | covered |
| `bat.stop-ignoring` | Stop ignoring (aria "Stop ignoring: <name>") | panel-card.ts:2220 -> _batUnsnooze | NEW | 071bat "Stop ignoring: the same change as Ignored & paused (unsnooze_battery)" | NONE | test_count_anyway.py::test_include_again_has_an_undo; test_v032.py::test_ignore_through_settings_with_undo; test_v050_flows.py::test_silenced_groups_stale_and_reminder |  | covered |
| `bat.ignore` | Ignore on a low/critical battery: below N% / Until replaced / Stop checking this battery | panel-card.ts:2237 -> ignore.ts | NEW | 071bat "Ignore on a low battery: the same menu as Device health's (until replaced …)", "…sends snooze_battery for it, and an Undo line shows", "…no Ignore on an OK, offline or not-checked battery"; a11y v2batteriesmenu. Only "replaced" is clicked | ignore.test.ts "a low battery: a lower threshold when it helps, until replaced, stop" | test_v032.py::test_ignore_through_settings_with_undo; test_count_anyway.py::test_include_again_has_an_undo | Batteries view › Ignore on the low battery → Until replaced (stored) | covered |
| `bat.undo` | Undo (ghost line) | ignore.ts:272 undoGhost | NEW | NONE (only shown) | ignore.test.ts "Undo after a later change" | test_v032.py::test_ignore_through_settings_with_undo | Batteries view › …Undo on that line (options as before) | e2e only |
| `mon.choose-shown` | Choose what's shown (admin; in the Monitors and Servers headers) | panel-card.ts:747 | no | v2 "Monitors: choose what's shown -> tags saved", "Servers panel has the same entry" (presence for Servers) | NONE | test_settings.py::test_set_scope_threshold_monitors |  | covered |
| `mon.tile` | monitor tile (button.mtile; sparkline on hover) | panel-card.ts:2438 | no | v2 "hover shows the sparkline", "…and it goes on mouse leave", "click -> close -> mouse away: nothing sticks", "tile opens the detail dialog", "touch: a tap opens the dialog", "touch: no sparkline after closing"; a11y v2dialog / v2automate | model.test.ts | n/a | Tiles and their dialogs › monitor tile 1..6 (uptime + latest asked) | covered |
| `mon.group.show-all` | Show all N / Show less | panel-card.ts:2401 | no | NONE | model.test.ts "sections (folding + paging)" (logic) | n/a |  | MISSING |
| `mon.pin` | pinned monitor (watchfor-monitor-card in .pins) | panel-card.ts pins area (watchfor-monitor-details event) | no | 065 "a pinned monitor opens its Details", "…not Home Assistant's more-info", "a pinned monitor is shown"; v2 "pinned monitor shows as a large tile" | NONE | n/a |  | covered |
| `mon.go` | Open <name> in WatchFor (a.go, external) | panel-card.ts:2514 | no | v2 "tile link hidden until hover", "…shown on hover, named, new tab", "…and on keyboard focus" (presence; not clicked) | NONE | n/a |  | not clicked |
| `srv.row` | server row (button.hrow) | panel-card.ts:2547 | CHANGED (b2b65d6) | 071hosts "a click opens the server's dialog", "…one read: 24 hours of this server", "Enter on a server opens its dialog, focus inside", "the Servers section lists 5 servers", "…nothing is read until a server is opened"; v2 automate host case | v071-servers.test.ts | test_v071_server_charts.py::test_read_on_open_cached_for_a_minute and others | Servers: charts › a server's row opens its dialog with the charts | covered |
| `srv.go` | Open <name> in WatchFor (a.go) | panel-card.ts:~2560 (same pattern as :2514) | no | v2 "server rows too" (presence) | NONE | n/a |  | not clicked |
| `cert.add-monitor` | Add a monitor in WatchFor (external) | panel-card.ts:2620 | no | NONE | NONE | n/a |  | MISSING |
| `cert.view-all` | All certificates & domains (N) | panel-card.ts:2623 | no | v2 "certificates panel links to the certificates view" (href only) | groups.test.ts "certificates & domains" | n/a |  | not clicked |
| `cert.row` | certificate row (.crow) | panel-card.ts:2643 | 0.7.0 | v2 "clicking the row still opens the details"; 070qa1 "…and opens its own dialog (details, Open in WatchFor)" | groups.test.ts | n/a |  | covered |
| `cert.name` | c-name button | panel-card.ts:2646 | no | NONE (row click covered) | NONE | n/a |  | not clicked |
| `cert.go` | Open <name> in WatchFor (icon link, stopPropagation) | panel-card.ts:2656 | no | v2 "every certificate row has an Open in WatchFor link", "…named for the row, opening a new tab", "…and the link doesn't open the detail dialog", "…the link stays visible on a phone" | NONE | n/a |  | covered |
| `det.open` | (any opener) | detail.ts show() | no | v2 "dialog shows 30-day uptime bars"; 065 "a home's watch lists its own incidents (warnings too)"… | data.test.ts "history cache", "charts" | test_v066_watch_incidents.py::test_system_health_lists_its_own_warnings_newest_first, test_a_watch_keeps_its_gone_rule_and_the_read_is_shared, test_private_names_match_too, test_errors_budget_and_legacy, test_not_a_home; test_websocket.py::test_history, test_history_incident_titles, test_history_errors_and_budget, test_history_unknown_monitor_with_two_entries; test_latest.py::test_latest_command, test_latest_shares_the_fetch_budget; test_v067_visibility.py::test_history_latest_and_watch_incidents | Tiles and their dialogs (every tile) | covered |
| `det.close` | Close (x) | detail.ts:894 | no | NONE (x itself; Escape and outside are covered) | NONE | n/a | Tiles and their dialogs › … Close closes it | e2e only |
| `det.escape/backdrop` | Escape / click outside | detail.ts:836 | no | v2 "Escape closes the dialog"; 066 "Details: opens", "Details: an outside click closes it", "Details: Escape closes it" | NONE | n/a |  | covered |
| `det.ack` | Acknowledge | detail.ts:909-910 | no | NONE (detail-level click; panel rows covered) | access.test.ts | test_services.py (as inc.ack) |  | not clicked |
| `det.resolve` | Resolve | detail.ts:913-914 -> _resolve :282 | no | v2 "detail shows the open incident with Resolve" (presence) | overview.test.ts | test_services.py (as inc.resolve) |  | not clicked |
| `det.automate` | Automate… (toggle) | detail.ts:929 | no | v2 "Automate… lists the monitor's triggers", "…with focus on the first one", "Esc closes the menu, not the dialog", "non-admins see no Automate…"; a11y v2automate | NONE | test_websocket.py::test_automate_offers_only_enabled_entities; test_device_automation.py::test_lists_per_device, test_actions |  | covered |
| `det.automate.item` | <trigger> (menuitem) | detail.ts:275 | no | v2 "opens Home Assistant's automation editor with the device trigger", "…and closes the dialog", "servers offer offline / online / disk" | NONE | test_device_automation.py |  | covered |
| `det.automate.device-page` | All triggers, conditions and actions… | detail.ts:277 | no | v2 "without the editor event it falls back to the device page" (fallback path; the item itself is not clicked) | NONE | n/a |  | not clicked |
| `det.pin` | Pin to dashboard / Unpin | detail.ts:933 -> togglePin (viewstate.ts:105) | no | v2 "pinned monitor shows as a large tile", "pin stored in HA user data", "…Pin and Open in WatchFor stay". Unpin: NONE | NONE | NONE (HA core) |  | not clicked |
| `det.check-now` | Check now | detail.ts:942-943 | no | v2 "Check now calls watchfor.check_now", "…a monitor's Details: no Check now or Pause, the reason in their place" | access.test.ts | test_services.py::test_monitor_actions, test_entry_selection, test_actions_are_admin_only |  | covered |
| `det.resume` | Resume | detail.ts:945 | no | 065 "no per-watch monitor to resume (one mode)" (absence only) | access.test.ts | test_services.py::test_monitor_actions; test_entities.py::test_switch |  | not clicked |
| `det.pause` | Pause | detail.ts:946 | no | NONE | access.test.ts | test_services.py::test_monitor_actions; test_entities.py::test_switch, test_switch_error |  | MISSING |
| `det.open-in-ha` | Open in Home Assistant (footer) | detail.ts:949 | no | NONE | NONE | n/a |  | MISSING |
| `det.open-in-watchfor` | Open in WatchFor (footer link) | detail.ts:955 | 0.7.0 | 071hosts "Open in WatchFor: the server's page, a new tab" (href); 070qa1 (presence) | NONE | n/a |  | not clicked |
| `det.edit-watch.custom` | Edit this watch (admin) / See its settings (non-admin) | detail.ts:972 | NEW (6a12c2c) | 071ed "Edit this watch (a watch of your own) -> its editor, in the panel", "…read with watchfor/watches/get", "not an administrator: 'See its settings' opens it read-only"; 065 "Edit this watch (a watch of your own) -> its editor here"; 070 "…Edit this watch -> its editor, still in the panel"; a11y v2editor* | watch-edit.test.ts "why it's read-only" | test_v071_editor.py::test_the_editor_reads_and_saves_a_watch, test_only_administrators_save | Edit this watch › the watch's dialog → Edit this watch opens its editor | covered |
| `det.edit-watch.ha` | Edit this watch (Backups and other non-custom "ha" watches) | detail.ts:980 | no | NONE | v065.test.ts "Edit this watch: built-in checks here, your own in Configure, nothing for Home Assistant online" (mapping only) | n/a |  | MISSING |
| `det.edit-watch.builtin` | Edit this watch (Device health / System health) | detail.ts:990 | no | v2 "detail: Edit this watch (Device health) -> its own settings here"; 065 "Edit this watch (System health) -> its own settings here"; 066 "Details › Edit this watch: System health's page", "…‹ returns to System health's Details"; a11y v2system | v065.test.ts (same) | test_settings.py::test_get; test_v065_ws.py |  | covered |
| `det.scope.change` | Change (scope line) | detail.ts:1036 | no | v2 "…Change opens the device health settings"; 066 "Details › Change: Device health's page", "…‹ returns to Device health's Details" | NONE | test_settings.py::test_get |  | covered |
| `det.scope.chip` | Ignored: N · Not counted: N (chip link) | detail.ts:1039 | no | a11y v2leftout (setup click only) | leftout.test.ts "the chip shows only the parts that aren't zero" | test_count_anyway.py::test_chip_counts_equal_the_list |  | not clicked |
| `det.item.name` | device/item name button | detail.ts:1128 | no | NONE | NONE | n/a |  | MISSING |
| `det.item.open-ha` | Open in Home Assistant: <name> (icon link; admin) | detail.ts:1135-1136 | no | 065 leaves "a device line's Open in Home Assistant"; v2 "detail: each device opens in Home Assistant" | NONE | n/a |  | covered |
| `det.item.ignore` | Ignore (detail line) | detail.ts:1142 | no | v2 "detail: Ignore -> stop checking a device", "detail: …the line offers Undo in place" | ignore.test.ts | test_settings.py::test_exclude_and_include; test_v032.py |  | covered |
| `det.entry-row` | failing integration line (whole text) | detail.ts:1111 (entry-row with whole) | CHANGED (f242225) | 071inc "<label>: Home Assistant's words whole, wrapped (n)" | NONE | n/a |  | covered |
| `det.group` | group details | detail.ts:1103 | no | NONE | groups.test.ts | n/a |  | MISSING |
| `det.incident.link` | Open in WatchFor (incident row icon) | detail.ts:1224 | no | 065 "…each links to its WatchFor incident" (href) | NONE | n/a |  | not clicked |
| `det.all-incidents` | All incidents | detail.ts:1250 | no | 066 "…and All incidents opens the home's list" (href) | NONE | n/a |  | not clicked |
| `gone.candidate` | <candidate sensor> (button.cand) | gone.ts:146 | 0.7.0 | 070cc "…a pick replaces the sensor" | NONE | test_v050_flows.py::test_dashboard_commands |  | covered |
| `gone.show-all` | Show all of this kind | gone.ts:153 | no | NONE | NONE | test_v050_flows.py::test_dashboard_commands |  | MISSING |
| `gone.cancel` | Cancel (picker) | gone.ts:154 | no | NONE | NONE | n/a |  | MISSING |
| `gone.use-it` | Use it (suggestion) | gone.ts:170 | no | NONE | silenced.test.ts "sensors gone (texts and facts)" (texts only) | test_v050_flows.py::test_dashboard_commands |  | MISSING |
| `gone.replace` | Replace… | gone.ts:175 (gone sensor), :222 (can't-report sensor) | 0.7.0 | 070 "gone sensors: the sensor picker, in its dialog" (:175). :222: NONE | NONE | test_v050_flows.py::test_dashboard_commands |  | not clicked |
| `gone.remove` | Remove from this watch | gone.ts:177 | no | NONE | NONE | test_v050_flows.py::test_dashboard_commands; test_v050_delta.py::test_removing_a_sensor_of_an_emptied_area_beside_a_named_one |  | MISSING |
| `gone.wait` | Wait for a sensor | gone.ts:178 | no | NONE | NONE | test_v050_flows.py::test_dashboard_commands |  | MISSING |
| `gone.pick-sensor` | Pick a sensor… (waiting watch) | gone.ts:200 | no | NONE (reached indirectly by Choose sensors -> pickFirst) | NONE | test_v050_flows.py::test_dashboard_commands |  | not clicked |
| `gone.stop-watching` | Stop watching it (sensor turned off) | gone.ts:211 | no | NONE | NONE | test_v050_flows.py::test_dashboard_commands |  | MISSING |
| `gone.repairs` | The same choices are in Settings › Repairs. | gone.ts:229 | no | 065 "'The same choices are in Settings › Repairs' is a link", leaves "Repairs hint", "…and the dialog closed on the way" | v065.test.ts "Repairs: the watch's own repair when it is a Home Assistant page, else the list" | n/a |  | covered |
| `ign.button` | Ignore (aria "Ignore: <name>") | ignore.ts:380 | CHANGED (0.7.1: optimistic, the real inverse as Undo) | v2 "Enter opens the menu", "…arrows move", "Esc closes it and focus goes back to the button"; 070qa1 "Ignore names the sensor ('Ignore: Garage freezer temperature')"; a11y v2sysmenu | ignore.test.ts | n/a | Ignore and Undo › Ignore | covered |
| `ign.media` | Don't count TVs, speakers and consoles | ignore.ts:121 | no | v2 "the TV menu leads with TVs and speakers", "…no confirmation: the change is sent" | ignore.test.ts "a TV that is probably switched off leads with TVs and speakers…" | test_v032.py::test_snoozes_and_media, test_ignore_through_settings_with_undo; test_v033.py |  | covered |
| `ign.only` | Stop checking only this TV/speaker | ignore.ts:122 | no | v2 "snooze and battery choices send their changes" | ignore.test.ts | test_settings.py::test_exclude_and_include |  | covered |
| `ign.device` | Stop checking this device | ignore.ts:124 | no | v2 "detail: Ignore -> stop checking a device" | ignore.test.ts "an offline device: stop…" | test_settings.py::test_exclude_and_include; test_v032.py |  | covered |
| `ign.snooze` | Until it's back online | ignore.ts:126 | no | v2 "snooze and battery choices send their changes" | ignore.test.ts | test_v032.py; test_count_anyway.py::test_include_again_has_an_undo |  | covered |
| `ign.integration` | Ignore all of <integration> | ignore.ts:129 | no | NONE | ignore.test.ts "…all of its integration when it has more" | test_v032.py::test_ignore_through_settings_with_undo |  | MISSING |
| `ign.below` | Low below N% | ignore.ts:110 | no | NONE (_ign.mjs clicks it for screenshots only) | ignore.test.ts "battery steps…" | test_settings.py::test_set_scope_threshold_monitors |  | not clicked |
| `ign.replaced` | Until replaced | ignore.ts:111 | CHANGED (0.7.1: optimistic, the real inverse as Undo) | v2 "snooze and battery choices send their changes"; 071bat "…sends snooze_battery for it…" | ignore.test.ts | test_v032.py; test_count_anyway.py | Batteries view › Ignore … Until replaced | covered |
| `ign.battery` | Stop checking this battery | ignore.ts:112 | no | NONE | ignore.test.ts "Stop checking a battery leaves only the battery (0.3.1 bug)", "battery -> its entity, never the whole device" | test_settings.py::test_exclude_and_include |  | MISSING |
| `ign.entry_back / entry_24h / entry_good` | Until it's back / For 24 hours / For good (integration) | ignore.ts:81-83 | no | entry_back: 065 (see att.entry.ignore). entry_24h and entry_good: NONE | v065.test.ts | test_v065_ws.py::test_ignore_an_integration_every_way_with_undo |  | covered |
| `ign.sensor_back / sensor_24h / sensor_good` | the same three (sensors) | ignore.ts:95-97 | CHANGED (0.7.1: optimistic, the real inverse as Undo) | all three clicked: 070cc / 070qa1 (see att.cant.ignore) | cantcheck.test.ts | test_v070_cant_check.py |  | covered |
| `ign.undo` | Undo (ghost) | ignore.ts:272 | CHANGED (0.7.1: optimistic, the real inverse as Undo) | v2 "Undo puts it back" (MOCK SHAPE: restore_token, see key findings); 065 "…Undo counts it again"; 070cc "Undo counts it again" | ignore.test.ts "stays in place, offers Undo…", "says so when a setting changed since" | test_v032.py::test_ignore_through_settings_with_undo; test_v065_ws.py; test_v070_cant_check.py | Ignore and Undo › Undo (options as before, the line back) | covered |
| `set.back` | Back (‹) | settings.ts:907 -> _leave("back") | CHANGED (editor) | 065 "…Back returns to the Watches list"; 066 "Edit watches › System health: its page", "…‹ returns to Watches (not the settings menu)", "Edit watches › Device health › ‹ returns to Watches", "gear › System health › ‹ returns to the menu", "gear › watches › System health › ‹ -> watches", "…‹ again -> the menu"; 071ed "‹ (nothing unsaved) -> back to the watch's dialog", "‹ -> back to the Watches list, the new name in it"; 070host "‹ with an unsaved edit asks first" | NONE | n/a | Settings dialog › Change: System health → ‹ back | covered |
| `set.close` | Close (x) | settings.ts:910 | no | 066 "closing closes the whole stack (it opens at the menu again)"; 071ed "× with an edit: asks"; v2 clicks it | NONE | n/a |  | covered |
| `set.escape/backdrop` | Escape / click outside | settings.ts:487 _escape, :480 backdrop | CHANGED (Escape closes the editor's sensor list first) | 066 "<name>: an outside click closes it / Escape closes it" (Watches, Add a watch, Device health settings, Settings menu), "unsaved edits + <how>: stays open and asks" (Escape, outside, ×, ‹), "Device health: changed + outside click asks"; 071ed "…Escape closes the list, not the dialog", "a click outside with an edit: asks too" | NONE | n/a |  | covered |
| `set.unsaved.discard` | Discard | settings.ts:916 | no | 066 "…Discard closes without saving"; 070host "…Discard: back to the host dialog", "…nothing sent"; 071ed "…Discard closes, nothing saved", "…Discard -> back to the watch's dialog" | NONE | n/a |  | covered |
| `set.unsaved.save` | Save (unsaved bar) | settings.ts:922 | CHANGED | 066 "…Save saves it and closes"; 071ed "…Save saves, then closes", "…Save with a wrong field: stays, the field marked" | NONE | test_settings.py / test_v071_editor.py |  | covered |
| `set.menu.watches` | Add or edit watches | settings.ts:879 | no | 066 gear › watches cases | NONE | test_v065_ws.py::test_add_a_watch_from_the_dashboard | Settings dialog › Add or edit watches (every watch listed) | covered |
| `set.menu.device-health` | Device health: what's watched | settings.ts:880 | no | v2 "…Device health: two lists, every integration"; a11y v2settings | NONE | test_settings.py::test_get | Settings dialog › Device health: threshold +5 → Save | covered |
| `set.menu.system-health` | System health: what's counted | settings.ts:881 | no | 066 "gear › System health › ‹ returns to the menu" | NONE | test_v065_ws.py |  | covered |
| `set.menu.host` | Host limits | settings.ts:882 | 0.7.0 | 070host "Settings › Host limits says why"; a11y v2hostnone | host.test.ts | test_v070_host.py::test_settings_host_limits_and_undo |  | covered |
| `set.menu.monitors` | Monitors and servers shown | settings.ts:883 | no | NONE (the section is reached through panel "Choose what's shown") | NONE | test_settings.py::test_set_scope_threshold_monitors |  | not clicked |
| `set.menu.all` | All settings in Home Assistant | settings.ts:884 -> _all | no | NONE | NONE | n/a |  | MISSING |
| `set.dh.integration-checkbox` | per-integration checkboxes (devices, batteries) | settings.ts:604 | no | presence only (v2 "…Device health: two lists, every integration", "…phones are not in the battery list") | NONE | test_settings.py::test_set_scope_threshold_monitors |  | not clicked |
| `set.dh.quick-mqtt` | Only MQTT | settings.ts:612 | no | v2 "…Only MQTT + Save sends both lists and the threshold"; a11y v2unsaved | NONE | test_settings.py::test_set_scope_threshold_monitors (quick); test_v022.py::test_battery_scope |  | covered |
| `set.dh.quick-none` | None | settings.ts:613 | no | NONE | NONE | test_settings.py (quick) |  | MISSING |
| `set.dh.quick-all` | All | settings.ts:614 | no | NONE | NONE | test_settings.py (quick) |  | MISSING |
| `set.dh.threshold` | A battery is low below (%) | settings.ts:623 | no | NONE (only sent unchanged in the Only MQTT save) | NONE | test_settings.py::test_set_scope_threshold_monitors | Settings dialog › Device health: threshold +5 → Save → stored, and back | e2e only |
| `set.dh.offline-after` | Count as offline after (select) | settings.ts:628 | no | presence (v2 "…with Count as offline after and TVs and speakers") | NONE | test_v032.py::test_ignore_through_settings_with_undo |  | not clicked |
| `set.dh.media` | Don't count TVs, speakers and consoles as offline (they are often switched off) | settings.ts:637 | no | presence (same v2 check) | ignore.test.ts "Settings: the TVs-and-speakers box (0.3.3: on unless turned off)" | test_v033.py::test_tvs_not_counted_by_default, test_explicit_off_is_respected |  | not clicked |
| `set.dh.row.include-again` | Include again | settings.ts:546 -> _rowAction | no | v2 "…an excluded device can be included again", "…and can be checked again" | leftout.test.ts "says why each one is left out and what its button does" | test_count_anyway.py::test_include_again_has_an_undo; test_settings.py::test_exclude_and_include |  | covered |
| `set.dh.row.count-anyway` | Count it anyway | settings.ts:546 | no | NONE (a11y v2leftout clicks one for the axe scan only) | leftout.test.ts | test_count_anyway.py::test_count_it_anyway |  | not clicked |
| `set.dh.row.dont-count` | Don't count it | settings.ts:546 | no | NONE | leftout.test.ts "lists what is counted anyway, with the way back" | test_count_anyway.py::test_count_it_anyway |  | MISSING |
| `set.dh.row.ask-again` | Ask again | settings.ts:546 | no | v2 "…a kept integration can be suggested again", "…the dialog stays open and the line offers Undo" | NONE | test_abandoned.py::test_answers_are_checked_and_undone |  | covered |
| `set.dh.row.undo` | Undo | settings.ts:545 -> _undoRow | no | v2 "…Undo keeps watching it again", "…Undo excludes it again", "…and the line is back" | NONE | test_count_anyway.py::test_include_again_has_an_undo; test_abandoned.py::test_answers_are_checked_and_undone |  | covered |
| `set.dh.all` | All settings in Home Assistant | settings.ts:661 | no | NONE | NONE | n/a |  | MISSING |
| `set.dh.save` | Save | settings.ts:663-664 | no | v2 "…Only MQTT + Save sends both lists and the threshold", "…and closes" | NONE | test_settings.py::test_set_scope_threshold_monitors | Settings dialog › Device health … Save → stored | covered |
| `set.mon.scope` | All monitors / Only monitors with these tags / No monitors (radios) | settings.ts:682 | no | v2 "Monitors: choose what's shown -> tags saved" (only "Only monitors with these tags") | NONE | test_settings.py::test_set_scope_threshold_monitors |  | not clicked |
| `set.mon.tag-remove` | Remove <tag> (chip x) | settings.ts:691 | no | NONE | NONE | n/a |  | MISSING |
| `set.mon.tag-input` | Tags (Enter or blur adds) | settings.ts:694-695 | no | v2 (same check) | NONE | test_settings.py |  | covered |
| `set.mon.hosts` | Show servers | settings.ts:704 | no | NONE | NONE | test_settings.py::test_set_scope_threshold_monitors |  | MISSING |
| `set.mon.all` | All settings in Home Assistant | settings.ts:706 | no | NONE | NONE | n/a |  | MISSING |
| `set.mon.save` | Save | settings.ts:708 | no | v2 "Monitors: choose what's shown -> tags saved" | NONE | test_settings.py::test_set_scope_threshold_monitors |  | covered |
| `set.sys.update-days` | Count an update after (days) | settings.ts:783 | no | 065 "…after how many days an update counts", "…Save sends the days"; 066 (unsaved cases) | NONE | test_v065_ws.py::test_ignore_an_integration_every_way_with_undo |  | covered |
| `set.sys.row` | Count it again / Stop ignoring (include_config_entry / unsnooze_config_entry) | settings.ts:546 | no | 065 "…Count it again", "…with Undo" | v065.test.ts "System health's left-out integrations…" | test_v065_ws.py::test_ignore_an_integration_every_way_with_undo |  | covered |
| `set.sys.all` | All settings in Home Assistant | settings.ts:792 | no | NONE | NONE | n/a |  | MISSING |
| `set.sys.save` | Save | settings.ts:794 | no | 065 "…Save sends the days" | NONE | test_v065_ws.py |  | covered |
| `set.host.number` | CPU / Memory / Disk / Database number fields | host-settings.ts:109-111 | 0.7.0 | 070host "…every field has a name (CPU: Alert at (%))", "…the disk's free space in GB", "an impossible value can't be saved", "…the edit is gone" | host.test.ts "Settings › Host limits: a draft, its checks and the change it sends" | test_v070_host.py::test_settings_host_limits_and_undo | Home Assistant host › CPU 85 % → Save → stored | covered |
| `set.host.add-system-monitor` | Add System Monitor | host-settings.ts:125 | 0.7.0 | 070host "…Add System Monitor -> Home Assistant's Add integration" | NONE | n/a |  | covered |
| `set.host.enabled` | Alert when a limit is crossed (checkbox) | host-settings.ts:130 | 0.7.0 | NONE (only sent as true) | host.test.ts | test_v070_host.py::test_switched_off_is_paused |  | not clicked |
| `set.host.db-on` | Alert above (database checkbox) | host-settings.ts:147 | 0.7.0 | 070host "…the database limit off, today's size beside it", then checked as part of "Save sends the limits in %, min and GB" | host.test.ts | test_v070_host.py::test_settings_host_limits_and_undo |  | covered |
| `set.host.all` | All settings in Home Assistant | settings.ts:765 | no | NONE | NONE | n/a |  | MISSING |
| `set.host.save` | Save | settings.ts:767 | 0.7.0 | 070host "Save sends the limits in %, min and GB", "…and the dialog closes", "the dialog shows the new limits" | host.test.ts | test_v070_host.py::test_settings_host_limits_and_undo (and the other CONF_HOST tests) | Home Assistant host › Save → stored, status follows | covered |
| `set.w.choose-sensors` | Choose sensors: <name> | settings.ts:829 (edit_watch rows), :838 (ha rows) | 0.7.0 | 070 "…its Choose sensors -> the watch's sensor picker" | NONE | test_v050_flows.py::test_dashboard_commands |  | covered |
| `set.w.change.custom` | Change: <name> (data-wid) | settings.ts:833 -> _openEditor | NEW | 071ed "Change -> its editor, one step further", "keyboard: Enter on Change opens it…"; ovf editor/* | NONE | test_v071_editor.py::test_the_editor_reads_and_saves_a_watch |  | covered |
| `set.w.change.builtin` | Change: <built-in> | settings.ts:844 -> _go(section) | no | 065 "…a built-in check's Change opens its section"; 066 "Edit watches › System health: its page" | NONE | n/a | Settings dialog › Change: System health | covered |
| `set.w.add` | Add: <label> / Turn on: <label> | settings.ts:816-817 -> _add | preset} | no | 065 "…Add sends it", "…and the row says it's added", "…Turn on a built-in check" | NONE |  | covered |
| `set.w.something-else` | Open in Home Assistant (Something else) | settings.ts:867 | no | 065 leaves "Something else"; 071ed "…only Something else goes to Home Assistant" | NONE | n/a |  | covered |
| `set.ew.all` | All settings in Home Assistant (edit_watch, error state) | settings.ts:735 | NEW | 071ed "can't be read: says so, with All settings" (presence) | NONE | n/a |  | not clicked |
| `ed.name` | Name (#we-name) | watch-editor.ts:422 (_text) | NEW | 071ed "no name: 'Give it a name.' under the field"; ovf editor/* | watch-edit.test.ts "a name and something to watch" | test_v071_editor.py::test_one_set_of_checks | Edit this watch › a new name → Save → stored; the tile follows | covered |
| `ed.sensor.remove` | Remove <name> (chip x) | watch-editor.ts:454 | NEW | 071ed "removing a sensor keeps the focus in the list" | watch-edit.test.ts "the draft" | n/a |  | covered |
| `ed.sensor.add` | Add a sensor / Add an automation (combobox #we-add) | watch-editor.ts:461-471 (input, keydown) | NEW | 071ed "Add a sensor: Home Assistant's sensors that match", "…ArrowDown moves through the list…", "…Enter adds it…", "a sensor added -> watchfor/watches/states with the sensors and the area", "…an automation has to run: the sensors field asks for automations"; a11y v2editorlist | watch-edit.test.ts "Add a sensor" (5 tests) | test_v071_editor.py::test_the_states_to_pick_from |  | covered |
| `ed.sensor.option` | list option | watch-editor.ts:476 | NEW | 071ed "…a click adds it as a chip (and the list closes)"; a11y v2editornone | watch-edit.test.ts | n/a |  | covered |
| `ed.condition` | Alert when (#we-condition) | watch-editor.ts:540 / :430 | NEW | 071ed (below / above / attribute_is / stale / happens_by); ovf editor/* (every condition) | watch-edit.test.ts "which fields a condition uses", "a new condition clears a value that would mean something else" | test_v071_editor.py::test_kept_as_the_options_flow_keeps_it |  | covered |
| `ed.attribute` | Attribute (#we-attribute) | watch-editor.ts:545 | NEW | 071ed "the integration says no (attribute_private) -> said under Attribute", "…the focus on it" | watch-edit.test.ts "a state, an attribute, the time, the event" | test_v071_editor.py::test_one_set_of_checks |  | covered |
| `ed.value` | Below / Above / Value (#we-value text) | watch-editor.ts:547/551 | NEW | 071ed "…'lots': 'Enter a number…'" (also -12,5 / 54.6 / viel) | watch-edit.test.ts "numbers", "numbers as people type them" | test_v071_editor.py |  | covered |
| `ed.value.state` | State / State to reach (select, with "Other value…") | watch-editor.ts:511-512 | NEW | 071ed "pick 'Dry' and save: the raw value is sent", "'Other value…' shows a text field, focused"; a11y v2editorother | watch-edit.test.ts "is built from the states the sensors share…", "'Other value…' shows the text", "a stored value none of the states has…" | test_v071_editor.py::test_states_in_home_assistants_language, test_a_kept_state_without_a_state |  | covered |
| `ed.value.other` | Other value text (#we-value-other) | watch-editor.ts:522-524 | NEW | 071ed "…typed 'moist' and saved: sent as typed" | watch-edit.test.ts | test_v071_editor.py |  | covered |
| `ed.stale-hours` | Silent for more than (#we-stale_hours) | watch-editor.ts:554 | NEW | presence only (071ed "it stops reporting: hours and what counts, no 'lasts at least'") | watch-edit.test.ts "stale: hours and what counts…" | test_v071_editor.py::test_one_set_of_checks |  | not clicked |
| `ed.stale-basis` | Count as a sign of life (#we-stale_basis select) | watch-editor.ts:555 | NEW | presence only (same check) | watch-edit.test.ts | test_v071_editor.py |  | not clicked |
| `ed.deadline` | By this time, every day (#we-deadline) | watch-editor.ts:557 | NEW | presence only (071ed "must happen by + a custom event: time, event type, grace; no sensors") | watch-edit.test.ts "happens_by: …" | test_v071_editor.py |  | not clicked |
| `ed.trigger` | What has to happen (#we-trigger) | watch-editor.ts:558 | NEW | 071ed (event / automation / state) | watch-edit.test.ts | test_v071_editor.py |  | covered |
| `ed.event-type` | Event type (#we-event_type) | watch-editor.ts:559 | NEW | 071ed "…no event type: 'Enter the event type.'" (left empty only) | watch-edit.test.ts | test_v071_editor.py |  | not clicked |
| `ed.for-minutes` | Lasts at least / Grace after that time (#we-for_minutes) | watch-editor.ts:562 | NEW | 071ed "…2000 minutes: 'From 0 to 1440 minutes.'"; a11y v2editorsaved; ovf | watch-edit.test.ts "numbers" | test_v071_editor.py::test_one_set_of_checks |  | covered |
| `ed.severity` | How urgent: WatchFor's words, read-only (.field.urgency), was a select (#we-severity) | watch-editor.ts:564 | NEW, read-only since d07273b | 071ed 'How urgent Set in WatchFor: …' (the words, a named group) | NONE | test_v071_editor.py::test_configure_says_where_urgency_is_set; urgency in watches/get | Edit this watch › How urgent: WatchFor's words, no choice here | covered |
| `ed.urgency.open` | Open in WatchFor (the home's Alerting page; admins) | watch-editor.ts _urgency | NEW (d07273b) | 071ed '…Open in WatchFor: the home's Alerting tab, in a new tab' (href) | NONE | test_v071_editor.py (urgency.url, admins only) | Edit this watch › … Open in WatchFor → the home's Alerting page (a new tab) | covered |
| `ed.gone-action` | If all its sensors are removed from Home Assistant (#we-gone_action) | watch-editor.ts:565 | NEW | presence only (071ed "…how urgent, and if its sensors are removed") | watch-edit.test.ts "every choice the integration offers has words" | test_v071_editor.py |  | not clicked |
| `ed.all-settings` | All settings in Home Assistant (admins) | watch-editor.ts:570 (onAll) | NEW | presence only (071ed "…no field, no Save", "can't be read: says so, with All settings") | NONE | n/a |  | not clicked |
| `ed.undo` | Undo (after Saved) | watch-editor.ts:576 -> _undoSave | NEW | 071ed "Undo saves the values before it back"; a11y v2editorsaved | watch-edit.test.ts "the draft" | test_v071_editor.py::test_the_editor_reads_and_saves_a_watch | Edit this watch › Undo after the rename: 'Undone', stored back, the tile follows | covered |
| `ed.save` | Save (#we-save) | watch-editor.ts:578 -> save() | NEW | 071ed "Save -> watchfor/watches/update with every field", "a click on Save: no focus ring", "…nothing to save: 'Nothing changed', nothing sent"; ovf editor/*; a11y v2editorerr | watch-edit.test.ts "sends every editable field…", "is dirty only when something that's saved changes", "the checks before sending", "the error messages" | test_v071_editor.py::test_the_editor_reads_and_saves_a_watch, test_only_administrators_save, test_configure_says_the_same_as_the_editor | Edit this watch › a new name → Save: the dialog stays, 'Saved' and Undo | covered |
| `ed.readonly` | read-only view (no controls) | watch-editor.ts:585 | NEW | 071ed "not an administrator: 'See its settings' opens it read-only", "a read-only connection: …"; a11y v2editorro | watch-edit.test.ts "why it's read-only" | test_v071_editor.py::test_only_administrators_save |  | covered |
| `host.close` | Close (x) | host-dialog.ts:209 | 0.7.0 | NONE for the HA host dialog's x (070host covers Escape and outside: "Escape closes it", "a click outside closes it") | NONE | n/a | Home Assistant host › × closes the host dialog | e2e only |
| `host.change-limits` | Change limits (admin) | host-dialog.ts:219 (_limits) | 0.7.0 | 070host "Change limits opens Settings › Host limits", "…the host dialog closed", "Change limits (an admin) and Open in Home Assistant"; a11y v2hostlimits | host.test.ts | test_v070_host.py::test_settings_host_limits_and_undo | Home Assistant host › Change limits → Settings › Host limits | covered |
| `host.open-ha` | Open in Home Assistant | host-dialog.ts:220 (_hardware) | 0.7.0 | 070host "Open in Home Assistant -> Settings › System › Hardware", "Open in Home Assistant shows Home Assistant's icon, not a new-tab one", "Container: no Hardware page to open" | NONE | test_v070_host_source.py (hardware_page) |  | covered |
| `charts.range` | 24 h / 7 d (group "Time range") | server-charts.ts:520 -> _pick | NEW | 071hosts "24 h is on", "…a named group", "7 d reads 7 days (once)", "…the heading and the captions follow", "…7 d is on", "back to 24 h: kept while open (no read)", "DE: Letzte 7 Tage", "LT: the heading, the toggle" | v071-servers.test.ts "the range: WatchFor's from, else 24 hours (or 7 days)…" | test_v071_server_charts.py::test_read_on_open_cached_for_a_minute, test_only_a_listed_server_and_a_known_range, test_errors_and_the_budget, test_who_sees_servers, test_not_loaded; api/test_host_metrics.py (client: 13 tests) | Servers: charts › 7 d / 24 h (heading + GET /hosts/{id}/metrics?range=7d) | covered |
| `charts.retry` | Try again | server-charts.ts:530 -> _retry | NEW | 071hosts "a failed read: said calmly, with Try again", "Try again reads it again: the charts", "…the numbers' bars step aside"; a11y v2servererror | NONE | test_v071_server_charts.py::test_errors_and_the_budget |  | covered |
| `charts.plot` | chart line (role=slider: pointer, tap, keys ArrowLeft/Right, Home, End) | server-charts.ts:423-437 | NEW | 071hosts "hovering the burst shows its bucket: …", "…the mouse leaving hides it", "the line takes focus as a slider (the last bucket)", "…← moves one bucket back", "…Home: the first bucket", "…End: the last", "…leaving it hides the tooltip", "a tap shows the bucket's tooltip, and it stays", "…a tap elsewhere hides it", "a 12-hour user sees 12-hour times (tooltip and peak)"; a11y v2serverdialog | v071-servers.test.ts "a tooltip finds the nearest bucket" | n/a |  | covered |
| `charts.dialog-close` | Escape / x / outside (server detail) | detail.ts | NEW context | 071hosts "Escape closes it (from the chart too)", "a click outside closes it", "× closes it" | NONE | n/a | Servers: charts › Close closes the server's dialog | covered |
| `confirm.cancel` | Cancel | confirm.ts:82 | no | v2 "Cancel resolves nothing"; v2 abandoned "…Cancel changes nothing" | NONE | n/a |  | covered |
| `confirm.ok` | Resolve / Stop watching / Turn on | confirm.ts:83 | no | v2 "Resolve sends that row's incident id", "…confirmed, it leaves device health". Turn on (z2m): NONE | NONE | n/a | Zigbee2MQTT › …a confirm → Turn on | covered |
| `confirm.escape/backdrop` | Escape / click outside | confirm.ts:75 | no | 066 "Confirm: opens", "Confirm: Escape cancels it". Backdrop: NONE | NONE | n/a |  | not clicked |
| `sc.brand` | organization brand link | status-card.ts:405 | no | NONE | NONE | n/a |  | MISSING |
| `sc.search` | search (show_search) | status-card.ts:466-467 | no | ovf placeholder/card/<lang>/<width> (fit only) | search.test.ts | n/a |  | not clicked |
| `sc.row` | row (row-main) | status-card.ts:683, :709 -> _activate | no | i "tap opens more-info for the monitor entity", "keyboard Enter on a row opens more-info", "visible focus ring for keyboard focus" | NONE | n/a |  | covered |
| `sc.ack` | Acknowledge (list) | status-card.ts:647 | no | i "acknowledge button on the home's row", "calls watchfor.acknowledge_incident with incident + entry", "success toast", "button replaced by 'Acknowledged'", "no acknowledge for non-admins", "<access>: no Acknowledge on the status card", "<access>: one line says why" | access.test.ts | test_services.py (as inc.ack) |  | covered |
| `sc.open` | Open in WatchFor (row icon) | status-card.ts:657 | no | NONE | NONE | n/a |  | MISSING |
| `sc.fold` | "<N> more up · N paused" (fold) | status-card.ts:533 | no | i "healthy items folded", "fold collapsed (aria-expanded=false)", "expand renders a page of 50", "fold expanded (aria-expanded=true)", "collapse returns to problems only" | model.test.ts "sections (folding + paging)" | n/a |  | covered |
| `sc.show-more` | Show 50 more | status-card.ts:511 | no | i "'Show 50 more' adds 50 rows" | model.test.ts | n/a |  | covered |
| `sc.open-watchfor` | Open WatchFor (footer) | status-card.ts:520 | no | NONE | NONE | n/a |  | MISSING |
| `sc.tile-hit` | tile (tiles layout) | status-card.ts:748 | no | NONE | NONE | n/a |  | MISSING |
| `sc.tile-ack` | Acknowledge (tile) | status-card.ts:742 | no | NONE | NONE | test_services.py |  | MISSING |
| `sc.action` | empty-state action link | status-card.ts:771 | no | NONE | NONE | n/a |  | MISSING |
| `sc.add-integration` | Add integration | status-card.ts:783 | no | NONE (the panel's link is covered) | NONE | n/a |  | not clicked |
| `mc.main` | tile | monitor-card.ts:554 -> _activate | no | i "tile tap opens more-info"; 065 "a pinned monitor opens its Details" | NONE | n/a |  | covered |
| `mc.open` | Open in WatchFor | monitor-card.ts:557 | no | i "tile links to the monitor in WatchFor" (href) | NONE | n/a |  | covered |
| `mc.ack` | Acknowledge | monitor-card.ts:609 | no | presence only: i "full access tile: Acknowledge as before", "limited tile: no Acknowledge" | access.test.ts | test_services.py |  | not clicked |
| `alerts-off.turn-on` | Turn on in WatchFor (Needs attention row and the watch's dialog; admins) | alerts-off.ts | NEW (146b956) | 071-headers 'Turn on in WatchFor' opens the home's Alerting page (href; admins only) | alerts-off.test.ts | test_v071_alerts_off.py |  | not clicked |
| `bat.filter.no-reading` | No reading (shown when a battery reads 'nan') | batteries.ts BATTERY_FILTERS | NEW (7a595c9) | NONE (071rs checks the watch tile's 'no reading since') | batteries.test.ts (counts, the 'No reading' level) | test_v071_battery_no_reading.py |  | not clicked |
| `bat.name.non-admin` | <name> for someone who isn't an administrator (more-info, no device page) | batteries.ts | NEW (QA 0.7.1) | 071bat 'not an administrator: a name opens the battery's dialog in Home Assistant' | batteries.test.ts | n/a |  | covered |

## Outside the panel (real Home Assistant only)

| Flow | Step | e2e | Python | Status |
|---|---|---|---|---|
| Config flow, "where alerts go" | menu: test alert, app, Telegram (no email with an API key) | setup › the menu offers … | test_onboarding.py, test_v070_qa1.py | covered |
| | Send a test alert (POST …/test-alert; the step says where it went) | setup › Send a test alert … | test_onboarding.py | covered |
| | The WatchFor app (form, Play link, POST alert-route kind app, Done) | setup › The WatchFor app … | test_onboarding.py | covered |
| | The app's QR code shown inline | — (the mock is plain http; the integration reads the QR only from https) | test_onboarding.py, test_v070_qa1.py | python only |
| | Telegram (progress with the bot link, polling, "Telegram is connected") | setup › Telegram … | test_onboarding.py | covered |
| | Email (a login-auth connection only) | — | test_onboarding.py | python only |
| Repairs: Zigbee2MQTT availability | the issue raised; listed on /config/repairs | Zigbee2MQTT › Availability off … | test_v050_flows.py | covered |
| | Fix → Turn on → bridge/request/options → Later (abort, the issue stays) | Zigbee2MQTT › Fix: a menu … | test_v050_flows.py | covered |
| | Fix → Restart now (in Repairs) | — (the panel's Restart now is clicked instead) | test_v050_flows.py | python only |
| | Fix → I'll do it in Zigbee2MQTT / Not now | — | test_v050_flows.py, test_z2m_errors_and_not_now | python only |
| Repairs: a watched sensor gone | raised after 15 minutes; the fix flow removes the sensor from the watch | Repairs: a watched sensor gone › … | test_v050_gone.py, test_v050_flows.py | covered |
| Repairs: abandoned integration, home blocked | — | — | test_abandoned.py, test_v061_review.py | python only |

## Contracts (new in 0.7.1 QA)

- `frontend/contract/ws-contract.json`: every `watchfor/*` command's answer (and the status event), its keys,
  types and optionality, and the ids the editor's commands must accept.
- `frontend/test/ws-contract.test.ts` (vitest): the card's TypeScript types against the contract (both ways, via
  tsc) and every real payload in `frontend/harness/fixtures/real/` (`satisfies`); the id forms
  (`watch_<id>` from the status, accepted by watches/get, watches/update, watch/incidents, sensors/candidates).
- `frontend/test/harness-mock.test.ts` (vitest): the harness mock's every scenario and variant against the same
  contract, its ids and its Ignore/Undo shape.
- `tests/ws_contract_plugin.py` (pytest, every test): every `watchfor/*` answer and every payload builder's
  return value is checked against the contract while the suite runs; at the end every contract field must have
  been seen (or be listed as `$rare`). `tests/test_v071_ws_contract.py`: the commands, the real payloads, the id
  forms (the editor's commands take `watch_<id>`; they didn't at ae837d1).
- Drift the contract shows, and what the user sees of it:
  - The card's `HistoryPayload` still declares `response_time`, `uptime_30d`, `days` and `incidents` (an earlier
    proposal). The backend never sends them, and nothing shows from them: each is only a fallback after a field
    the backend does send (`points`, the 30-day `uptime_pct`, `bars`), and without those the card shows no
    number or bar either way. Listed as `$card_only` with that reason.
  - The backend sends fields the card doesn't read (history `generated_at`, `avg_response_ms`,
    `incident_count`; a point's `max_ms`, `checks`, `failed`; a monitor's `category`, a watch's `icon_hint` …):
    `$backend_only`, kept for other clients.
- The real fixtures were captured from the e2e pod at a7aff42 (Home Assistant 2026.12.2 with this integration;
  WatchFor = the offline e2e mock): `frontend/harness/fixtures/real/README.md`.

## Websocket commands and services the card sends → Python tests


**watchfor/settings/get**

- test_settings.py::test_get, test_set_scope_threshold_monitors, test_admin_only
- test_abandoned.py::test_answers_are_checked_and_undone
- test_count_anyway.py::test_chip_counts_equal_the_list, test_count_it_anyway
- test_v032.py::test_ignore_through_settings_with_undo
- test_v033.py::test_tvs_not_counted_by_default, test_explicit_off_is_respected
- test_v065_ws.py::test_ignore_an_integration_every_way_with_undo
- test_v070_host.py::test_settings_host_limits_and_undo


**watchfor/settings/set, by change key:**

- exclude_device / include_device: test_settings.py::test_exclude_and_include; test_count_anyway.py::test_include_again_has_an_undo; test_v032.py::test_ignore_through_settings_with_undo; test_v050_flows.py::test_silenced_groups_stale_and_reminder
- exclude_entity / include_entity: test_settings.py::test_exclude_and_include; test_count_anyway.py::test_include_again_has_an_undo; test_v032.py::test_ignore_through_settings_with_undo
- snooze_device / unsnooze_device: test_v032.py::test_ignore_through_settings_with_undo; test_count_anyway.py::test_include_again_has_an_undo; (unsnooze) test_v050_flows.py::test_silenced_groups_stale_and_reminder
- snooze_battery / unsnooze_battery: test_v032.py::test_ignore_through_settings_with_undo; test_count_anyway.py::test_include_again_has_an_undo; (unsnooze) test_v050_flows.py::test_silenced_groups_stale_and_reminder
- exclude_device_integration: test_v032.py::test_ignore_through_settings_with_undo
- count_media_device / uncount_media_device: test_count_anyway.py::test_count_it_anyway; test_v050_edges.py::test_silenced_media_and_forgetting
- ignore_media_devices: test_v032.py::test_snoozes_and_media, test_ignore_through_settings_with_undo, test_ignore_facts_in_the_payload; test_v033.py (3 tests); test_v065.py::test_a_tv_speaker_or_radio_not_counted
- stop_watching / keep_watching / unkeep: test_abandoned.py::test_dashboard_answers, test_answers_are_checked_and_undone, test_fix_flow_stop_watching, test_fix_flow_keep_watching_is_remembered, test_fix_flow_entry_gone; test_v061_review.py::test_a_stuck_integration_says_what_to_do
- exclude_config_entry / include_config_entry / snooze_config_entry / unsnooze_config_entry: test_v065_ws.py::test_ignore_an_integration_every_way_with_undo
- snooze_sensor / unsnooze_sensor / ignore_sensor / unignore_sensor / snooze_hours: test_v070_cant_check.py::test_ignore_until_back_for_a_day_or_for_good, test_count_again_with_undo_and_odd_entries
- device_integrations / battery_integrations / quick / battery_threshold / monitor_scope / monitor_tags / show_hosts: test_settings.py::test_set_scope_threshold_monitors; also test_settings.py::test_exclude_and_include, test_not_loaded; test_v022.py::test_battery_scope
- unavailable_minutes: test_v032.py::test_ignore_through_settings_with_undo, test_ignore_facts_in_the_payload
- update_days: test_v065_ws.py::test_ignore_an_integration_every_way_with_undo
- host_resources (CONF_HOST): test_v070_host.py::test_settings_host_limits_and_undo, test_switched_off_is_paused, test_limits_options_and_words, test_odd_corners
- Undo via restore_if: test_v032.py::test_ignore_through_settings_with_undo; test_v070_host.py::test_settings_host_limits_and_undo
- Settings Save reloads quietly: test_v071_quiet.py::test_an_options_save_never_flaps_the_entities, test_what_does_not_come_back_says_so, test_only_a_quiet_reload_carries_anything


**Watches:**

- watchfor/watches/catalog: test_v065_ws.py::test_add_a_watch_from_the_dashboard
- watchfor/watches/add: test_v065_ws.py::test_add_a_watch_from_the_dashboard
- watchfor/watches/get: test_v071_editor.py::test_the_editor_reads_and_saves_a_watch, test_only_administrators_save, test_states_in_home_assistants_language
- watchfor/watches/update: test_v071_editor.py::test_the_editor_reads_and_saves_a_watch, test_only_administrators_save, test_states_in_home_assistants_language (validation: test_one_set_of_checks, test_kept_as_the_options_flow_keeps_it, test_a_kept_state_without_a_state, test_configure_says_the_same_as_the_editor)
- watchfor/watches/states: test_v071_editor.py::test_the_states_to_pick_from


**Sensors, reminders, tips, Zigbee2MQTT:**

- watchfor/sensors/candidates: test_v050_flows.py::test_dashboard_commands
- watchfor/sensors/fix: test_v050_flows.py::test_dashboard_commands; test_v050_delta.py::test_removing_a_sensor_of_an_emptied_area_beside_a_named_one
- watchfor/silenced/dismiss: test_v050_flows.py::test_dashboard_commands
- watchfor/tips/dismiss: test_dashboard_extras.py::test_payload_extras_and_dismiss
- watchfor/z2m/availability: test_v050_flows.py::test_dashboard_commands, test_z2m_errors_and_not_now


**Detail and server reads:**

- watchfor/watch/incidents: test_v066_watch_incidents.py::test_system_health_lists_its_own_warnings_newest_first, test_a_watch_keeps_its_gone_rule_and_the_read_is_shared, test_private_names_match_too, test_errors_budget_and_legacy, test_not_a_home; test_v067_visibility.py::test_history_latest_and_watch_incidents
- watchfor/host/metrics: test_v071_server_charts.py::test_read_on_open_cached_for_a_minute, test_errors_and_the_budget, test_only_a_listed_server_and_a_known_range, test_who_sees_servers, test_not_loaded (plus payload tests in the same file); api/test_host_metrics.py (13 client tests)
- watchfor/history: test_websocket.py::test_history, test_history_incident_titles, test_history_errors_and_budget, test_history_unknown_monitor_with_two_entries; test_v065_home_incidents.py::test_the_home_monitors_history_and_rule_names; test_v067_visibility.py::test_history_latest_and_watch_incidents, test_home_monitors_stay_everyones
- watchfor/latest: test_latest.py::test_latest_command, test_latest_shares_the_fetch_budget; test_v065_home_incidents.py; test_v067_visibility.py::test_history_latest_and_watch_incidents, test_home_monitors_stay_everyones, test_not_loaded_stays_not_found


**Card data, sent on load rather than by a click:**

- watchfor/status: test_websocket.py::test_status_payload, test_automate_offers_only_enabled_entities; test_security.py::test_card_payloads; test_v067_visibility.py::test_status_and_subscription; test_v070_host.py::test_a_home_reports_its_host; test_v070_other_homes.py::test_left_out_everywhere; test_v070_rule_name.py; test_v071_batteries.py (batteries payload)
- watchfor/subscribe_status: test_websocket.py::test_subscribe_status, test_subscription_survives_reload, test_subscription_quiet_while_entry_unloaded; test_security.py::test_card_payloads; test_v067_visibility.py::test_status_and_subscription


**Services:**

- watchfor.acknowledge_incident: test_services.py::test_incident_by_monitor_and_device, test_incident_from_monitor_row, test_incident_lookup_in_watchfor, test_incident_validation, test_incident_errors; test_device_automation.py::test_actions; api/test_client.py::test_incident_and_maintenance_actions
- watchfor.resolve_incident: test_services.py::test_incident_by_monitor_and_device, test_incident_validation, test_incident_errors; test_v050_gone.py::test_waiting_watch_is_paused_in_the_home
- watchfor.check_now: test_services.py::test_monitor_actions, test_entry_selection, test_actions_are_admin_only; test_entities.py::test_button; test_v070_one_mode.py::test_a_home_only_key_at_runtime
- watchfor.pause_monitor / watchfor.resume_monitor: test_services.py::test_monitor_actions; test_entities.py::test_switch (and test_switch_error for pause); test_device_automation.py::test_actions


**Home Assistant core commands (no Python tests in this repo):**

- frontend/set_user_data (Pin)
- blueprint/list (tip Automate…)
- recorder/statistics_during_period (HA host dialog)
- media_source/resolve_media (monitor-card image)
