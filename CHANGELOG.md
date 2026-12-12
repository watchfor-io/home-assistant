# Changelog

All notable changes to WatchFor for Home Assistant. Versions follow
[Semantic Versioning](https://semver.org/); the version in
`custom_components/watchfor/manifest.json` always equals the release tag.

## Unreleased

### Fixed

- **Flash lights blueprint:** two automations made from it (say, one per
  room) that fire at the same time no longer overwrite each other's snapshot,
  so every room's lights go back to how they were — before, one room could
  stay off. Each automation now keeps its own snapshot and deletes it
  afterwards. **Imported it before? Import it again** with the same button
  and choose to overwrite: imported blueprints don't update by themselves,
  and your automations keep their settings.

## 0.2.1 — 2026-12-12

### Fixed

- **Tiles show their whole area.** The *Monitors* tile showed only monitors
  with problems — with everything fine it said "Nothing matches" in every
  panel. Every tile now shows all of its items (problems first) with a plain
  count ("37 monitors · all up"); panels outside the tile hide the way Home
  Assistant's own cards do (no gaps) instead of showing "Nothing matches".
  Esc, *Clear filter* or a second click go back.
- **Certificates & domains was empty.** A tile filter left on in the overview
  also applied to the *Certificates & domains* view, where it isn't shown, and
  the panel then said no expiries were known. The view now always lists every
  known certificate and domain, sorted by days left, with expiry date, kind
  and a summary ("3 certificates · 1 domain · 1 expires within 30 days");
  ≤ 7 days red, ≤ 30 amber. Right after Home Assistant starts it says the
  dates are still being read (a few monitors a minute) instead of "none";
  the empty state appears only when there are none, says what to add, and
  links to it.
- The response-time preview on a monitor tile disappears when the pointer
  leaves, on blur, when a dialog opens or a filter changes, and never on touch.
- A tile clicked on the WatchFor dashboard no longer hides panels you placed
  on your own dashboards: leaving the page clears it. Esc clears it only while
  you are in the dashboard, never inside a dialog.
- Lithuanian: "acknowledge" is "perimti" everywhere, as in WatchFor.

### New

- **Open incidents** panel: WatchFor's title, where it comes from ("Home
  health › Device health watch"), what is wrong, since when, acknowledged or
  not, Acknowledge (admins) and *Open in WatchFor*. Every item with an open
  incident carries an *Incident open* badge. A monitor can have several open
  incidents (one per alert rule): each button acts on its own incident, and a
  monitor counts as acknowledged only when all of them are.
- **Resolve** (admins) next to Acknowledge — in Open incidents, Needs
  attention and the detail dialog, which now lists every open incident of the
  item. It asks first and says what happens next: resolving resets the alert
  rule's failure count, so a check that is still failing opens a new incident
  when the rule fires again.
- **The headline names the problem** ("1 problem: Device health — 4 low
  batteries · incident open, acknowledged"; an incident on a monitor this
  dashboard doesn't show is named too) and shows WatchFor's live status
  pulse (red, amber, blue, green, grey). CSS only; still under *reduce motion*,
  while the page is hidden and while it is scrolled away (also the pulses on
  open-incident rows).
- Tiles say something useful ("all 37 monitors up", "35 up · 1 needs
  attention", "Device health · acknowledged", "last ping 20 s ago"); panels
  say whether they come from Home Assistant or WatchFor.
- The card payload adds `entries[].incidents` (every open incident),
  `entries[].expiry_pending` and, per watch, `last_ping_at`, `ping_every_s`
  and `alert_after_s`.

## 0.2.0 — 2026-12-12

### New

- **WatchFor in the sidebar**: after setup a WatchFor dashboard appears in the
  sidebar by itself. Turn it off at setup or under *Configure › Monitors shown
  in Home Assistant*. A WatchFor dashboard you already made is kept as it is
  (no second one), and removing the integration removes only the dashboard it
  added.
- **Dashboard v2**: one clear overview. A status headline with KPI tiles
  (Home Assistant online, home health, monitors, servers, open incidents,
  expiring soon) that filter everything below; *Needs attention* lists each
  problem once ("23 devices offline · 3 low batteries", every device with
  "since …"); *Home health* with icons; all monitors in a dense grid grouped
  by type (websites & APIs, certificates & domains, DNS & mail, heartbeats,
  network, games); servers; a full *Certificates & domains* view; a detail
  dialog with 24-hour response time, 30-day uptime, certificate/domain days,
  recent incidents and Check now / Pause (admins). Smart search (`/`) finds
  monitors, servers, watches and the devices behind a failing watch, and
  understands `down`, `ssl<14`, `tag:` and Lithuanian words. Pins per user.
  New card `custom:watchfor-panel-card`; saved 0.1 dashboards keep working.
- **Zigbee coordinator** watch: one clear alert when the Zigbee2MQTT bridge is
  offline (or MQTT isn't running) for 2 minutes, or ZHA stops or reports a
  repair. Suggested at setup when a coordinator is found. While the
  coordinator is down, device health doesn't list every Zigbee device.
- **Device health scope** (*Configure › Device health and Zigbee*, and at
  setup under *Advanced*): pick the integrations whose devices are watched,
  with a device count for each. Devices of integrations that are disabled,
  not loaded or removed (e.g. leftovers of an old ZHA) no longer count as
  offline. Saving re-checks right away and resolves the incident when the
  rest is fine.
- **Structured reports**: every watch ping now sends a small JSON report
  (`watchfor.report/v1`, ≤ 10 KB): the summary line first, counts, and a row
  per watched sensor or device (problems first; healthy rows optional under
  *Advanced settings › Include healthy sensors in reports*, on by default),
  with icons, areas and integrations, so WatchFor can show a table of what is
  wrong. People, phones and location sensors get no details; attributes are
  never sent.
- **Expiry and status sensors on by default**: certificate days left for
  https websites/APIs and SSL monitors (plus the expiry date for SSL), domain
  days left and expiry date for domain monitors — on every plan — and the
  monitor status. 30-day uptime is on with the Pro plan and changes at most
  hourly. Response time, last check and server CPU/RAM/disk stay off by
  default. Sensors 0.1.0 had turned off are switched on once when you update
  (not ones you turned off yourself).

### Fixed

- An organization called "WatchFor" no longer shows as "WatchFor WatchFor":
  the organization device is "WatchFor · <organization>", or just the name
  when it already says WatchFor (also in the logbook).
- Device models show friendly, translated monitor types ("Page integrity",
  "Svetainė (HTTP)") instead of raw type ids like "INTEGRITY".
- The dashboard no longer shows the same problem under both "Problems now"
  and "Open incidents".
- The *Home health* tile and the *Home health* panel now count the same
  watches (the tile said "2 of 2 OK" while the panel said "3 of 3 OK").
- Lithuanian dashboard and card editor use Home Assistant's terms
  ("subjektas", "prietaisas").

### For dashboards and automations

- The card payload carries each monitor's `category` (website, api, ssl, dns,
  mail, heartbeat, network, game, other), `ssl_days_left`, `ssl_expires_at`,
  `domain_days_left`, `domain_expires_at` and `tags`; each watch an `icon`
  (`mdi:*`), an `icon_hint` (ha, backup, devices, system, zigbee, leak, smoke,
  door, temperature, battery, schedule, custom), `problems` and up to 100
  `items` (its current problems); each organization the summary's `expiring` list;
  `watchfor/history` adds `recent_incidents`.

## 0.1.0 — 2026-12-12

First public release (beta). Requires Home Assistant 2026.12 or newer.

### Home Assistant → WatchFor

- **This Home Assistant is online**: a heartbeat every minute from the first
  second of setup; WatchFor alerts after 5 minutes of silence (power, internet
  or Home Assistant down). Planned restarts open a short maintenance window and
  never alert; a restart that never comes back still does.
- **Backups**, **Device health** (devices offline for 15 minutes, batteries
  below 20 %) and **System health** (updates waiting for 2 weeks, open repairs,
  integrations that fail to load).
- **Smart suggestions** found at setup: water leak, smoke/gas/CO, freezer or
  fridge too warm, door/window/garage left open, appliance problems.
- **Your own watches** on entities, devices, areas, floors, labels or a whole
  integration: above/below, state is/is not, unavailable for N minutes,
  stopped reporting, attributes, and "must happen by 07:00 every day".
- Optional, opt-in check whether Home Assistant is reachable from the
  internet, with HTTPS and certificate monitors from the nearest probe region.

### WatchFor → Home Assistant

- A device per WatchFor monitor and server: status problem sensor, incident
  event, pause/resume switch, check-now button; an organization device with
  overall status, open incidents, monitors down, health score and a read-only
  maintenance calendar.
- The `watchfor_incident` bus event and admin actions: acknowledge, resolve,
  pause, resume, check now, start and end maintenance.
- WatchFor status card, monitor tile and a one-click WatchFor dashboard.
- Assist tools for AI conversation agents (what's down, is my website up;
  admins can acknowledge, start maintenance and set up WatchFor after
  confirming).
- Three blueprints: phone notification with Acknowledge, flashing lights,
  speaker announcement.

### Setup and privacy

- Sign in with WatchFor (OAuth 2.1 with PKCE, or create a free account) or an
  API key; organization picker for accounts in several organizations.
- Only what you pick leaves your home, as a short reason when something is
  wrong; no Home Assistant token is needed. Ping URLs and keys never reach
  entities, the card, Assist or diagnostics.
- English and Lithuanian.
