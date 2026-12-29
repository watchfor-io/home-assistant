# Changelog

All notable changes to WatchFor for Home Assistant. Versions follow
[Semantic Versioning](https://semver.org/); the version in
`custom_components/watchfor/manifest.json` always equals the release tag.

## 0.7.7 — 2026-12-29

### Fixed

- **A diagnostics file no longer names the sensors you ignored or paused.**
  0.7.6 already left out the devices and batteries; the same two lists of
  sensors under "Can't check" still showed their entity ids.

### Changed

- **WatchFor is in the Marketplace catalog.** Search for WatchFor under
  Settings › Marketplace; adding it from a link is no longer needed.

## 0.7.6 — 2026-12-29

### Fixed

- **A diagnostics file no longer says whose home it is.** It is made to be
  attached to a public issue, but it still showed the organization's id and
  name, the ids of the home and its monitors, the home's address in WatchFor,
  the names of your watches, tags and left-out devices, and the monitors
  whose certificate or domain expires soon with their addresses. All of that
  is redacted now; of what expires soon only the number is left. If you
  attached a file from an earlier version to a public issue, you may want to
  remove it there.

## 0.7.5 — 2026-12-22

### Changed

- **Needs attention is one block, with the open incidents in it.** The
  dashboard's "Open incidents" and "Needs attention" cards are now one
  full-width "Needs attention", with Home health full width under it. Each
  row is one incident or one problem without an incident:
  - the first line says what and what is wrong ("Garage plug offline",
    "2 devices offline", "2 batteries low");
  - the second line starts with "Incident · Warning" (or "Critical"), or
    "Warning" for a problem with no incident, then where it comes from and
    for how long ("Device health · open for 8 h 32 min").
  - An incident's buttons are right on its row: Acknowledge, Resolve,
    Ignore (when it's about one device), Open in WatchFor, and › for the
    details. Once acknowledged, the button reads "✓ Acknowledged" and the
    row turns calm, with a blue edge.
  - Device health's checks are rows of their own: devices offline, low
    batteries, critical batteries. With more than one device, each device
    is a line under the row, with its value and Ignore (shown on hover on a
    computer, always on a phone). With one device, the device is the row.
  - Low batteries go in WatchFor's daily digest, not as an alert: their
    row has no Acknowledge or Resolve and reads like a problem ("2 batteries
    low", "Low batteries · low for 2 d"), after the other problems. The
    Open incidents tile and the header's count leave them out.
  - Order: incidents nobody acknowledged (critical first), then
    acknowledged ones, then problems without an incident. The header counts
    them and sums them up ("1 incident · 1 more").
  - Nothing is lost: "can't check", the Home Assistant host over a limit,
    a home waiting for a slot, the lines just ignored with Undo, Ignored &
    paused, the tips.
- The headline at the top says "Needs attention" with the same count as
  the block's badge, e.g. "Needs attention 3", instead of "1 problem" or
  "Degraded". With nothing to look at it still says "All good".
- The count and the status dot share one colour: red while something
  critical is unacknowledged, amber while anything else is waiting (low
  batteries can't be acknowledged, so they keep it amber), and blue once
  every incident in the block is acknowledged.
- On a phone an incident's buttons are under its words: Acknowledge,
  Resolve and ⋯, which holds Ignore and Open in WatchFor. A device's value
  is under its name. Home health is one column.
- Home health's tiles no longer carry a "Not acknowledged" badge: the row
  in Needs attention says it.
- With nothing wrong, Needs attention is one calm line: "All clear".

### Fixed

- A dashboard left open kept the time it was opened: "Updated 3 min ago ·
  last ping 5 min ago" while Home Assistant pinged WatchFor every minute.
  The card now hears the latest alive ping and WatchFor's latest poll at
  least every 30 seconds, without a reload.
- Acknowledge pressed from the keyboard left the focus nowhere (the button
  is replaced by "✓ Acknowledged"): it now stays on that incident's Resolve.
- How it works: the colour chips' names were too light to read well on
  their tint (green 4.2:1, amber 2.8:1). They now use the colours of
  Needs attention's words.

### Dashboards and cards you set up yourself

- The WatchFor dashboard's "Sections" keep their meaning. "Needs
  attention" shows the block. Turning "Open incidents" off leaves the
  incidents out of it. "Open incidents" without "Needs attention" shows a
  block of the open incidents only. A dashboard made before 0.7.5 updates
  by itself.
- A dashboard you took control of keeps working. Its "Open incidents" card
  hides itself while a "Needs attention" card on the page lists the
  incidents. A row card with Needs attention and Home health shows them
  one under the other.
- `custom:watchfor-panel-card` with `part: attention` now lists the open
  incidents too. Add `show_incidents: false` to leave them out.
  `part: incidents` shows only the incidents, as before.
- The Open incidents tile at the top shows Needs attention with only its
  incidents.
- The status card (`custom:watchfor-status-card`) and its `status_filter`
  are unchanged.

## 0.7.4 — 2026-12-22

### Added

- **How it works.** A button next to the search opens "How WatchFor
  works": the two sides it watches from (WatchFor from outside, Home
  Assistant from inside) and who hears it, what the colours mean, and what
  Acknowledge, Ignore and Don't watch do. On your first visit the button
  has a soft ring until you open it once (remembered for your Home
  Assistant user); it never opens by itself.
- **Don't watch a battery before it's low.** In the Batteries view every
  battery has a ⋯ menu with "Don't watch this battery", also while it's OK.
  It's the same as leaving it out in Device health's settings: it shows
  under Ignored with "Watch again", and in Ignored & paused; the line after
  it offers Undo.

### Changed

- An open incident's row in Open incidents says how long it has been open
  ("open for 52 min"), as the watch's dialog does, not when it opened
  ("opened 17:18"); when it opened is on hover.
- Device health's settings, Edit watches and Add a watch are as wide as the
  Batteries view, so long integration names ("Internet Printing Protocol
  (IPP) · 1 device") stay on one line. On a phone they stay full width, in
  one column.
- The search, How it works and the settings gear share one line in the
  headline (the gear sat higher than the search). On a phone the gear is on
  the headline's line, the search and How it works under it; the search's
  "/" hint, which needs a keyboard, is left out there.
- "Stop checking this device" and "Stop checking this battery" in the
  Ignore menus are now "Don't watch this device" and "Don't watch this
  battery", the words How it works uses.

### Fixed

- **Matter that can't reach its Matter Server says so.** Device health read
  "Can't connect — the device seems off" for every Matter device when the
  Matter Server app stopped. It now says "Matter offline since 14:02 (6
  devices can't report) — check that the Matter Server app or server is
  running", like Z-Wave JS, and its Repairs issue says the same. Once the
  app runs again (asked from the Supervisor, at most once a minute), the
  line says Home Assistant retries within 10 minutes, or reload Matter
  (Z-Wave JS the same, with its stick). System health no longer reports the
  Matter Server or Z-Wave JS app as stopped at the same time: one outage,
  one alert.
- **Many Matter devices offline together say where to look.** Thread
  devices offline while Wi-Fi ones work: "Thread devices offline since …
  — check your Thread border router or Home Assistant's IPv6 network".
  Every Matter device offline while the Matter Server runs: "the Matter
  Server runs but reaches none: check Home Assistant's network (Matter
  needs IPv6)". At least 3 devices and 80 % of them; one row on the
  dashboard with the advice under it, never "Moved them? Stop watching
  Matter". Thread is told apart by Matter's own Thread sensors. The Matter
  Server marks devices offline over a few minutes (each at its own pace, a
  battery sensor last); once 3 are offline for the time you set, the others
  offline at that moment are in the same line.
- A device with several parts (a power strip's outlets, which Home
  Assistant 2026.12 shows as child devices) counts as one in "N devices
  can't report", and on the dashboard. A part is named with its device:
  "Power strip Left", not "Left".
- **System health no longer says "OK" while an app that should start at
  boot is stopped.** For its 20 minutes it says it's checking that app and
  when you'll hear: "Paradox Alarm Interface hasn't started yet (it should
  start at boot). If it's still stopped at 15:56, WatchFor alerts."
  WatchFor still waits the 20 minutes before it alerts.
- On a phone, a group's devices (e.g. "zha: 23 devices offline") read as
  names again, not a letter column; the count goes under the group's name.
- A low battery behind a Zigbee coordinator that is away stays listed as
  low for as long as the coordinator is away, also past the week and
  through a restart, so its incident stays open instead of closing and
  opening again when the coordinator is back. A battery that was fine still
  shows "not checked" after a week.
- The status card's line under its headline says "Device health: warning"
  for a low battery, as its row does, not "Device health failing".
- The note to add the WatchFor dashboard no longer shows when you already
  have one (WatchFor added again), and a browser tab that was open before
  the note came hides it too. As before, anyone who opens the WatchFor
  dashboard hides it.
- With two WatchFor entries on different WatchFor servers, a row's
  "Incident open" chip finds its own incident, never the other server's with
  the same number.
- With the Zigbee coordinator watch on, System health no longer also names
  a ZHA that watch reports as down: one lost radio, one incident. Without
  the Zigbee watch, System health names it as before.
- In the Batteries view, the line after Ignore ("… not checked any more ·
  Undo") sat above the list, unstyled. It is one line at the foot of the
  list now, in view while the list scrolls, and its Undo shows the row as
  it was at once.

### Known

- With Home Assistant's language different from your profile's, the
  integration's own sentences on tiles and in dialogs ("Hall door: closed",
  "ZHA hasn't run since Home Assistant started") stay in Home Assistant's
  language; incident names follow your profile. After you change Home
  Assistant's language, closed incidents written before keep the words of
  the day.
- Each monitor's response-time bars are one read from WatchFor, so a
  dashboard with many monitors fills its bars over a few minutes. Fewer,
  larger reads need a change on WatchFor's side first.
- Thread outages were tested with recorded registries and simulated
  devices only, not with a real Thread network. HomeKit devices on Thread
  (not through Matter) aren't told apart.

### Tests

- Tests install with Home Assistant's own package constraints
  (`pip install -r requirements_test.txt -c constraints_test.txt`); CI
  checks the file matches the installed Home Assistant.

## 0.7.3 — 2026-12-21

### Changed

- **WatchFor no longer adds a dashboard to the sidebar by itself.** You add
  it in one go: Settings › Dashboards › Add dashboard › WatchFor › Create
  (its name and icon are already filled in). Right after setup a note with
  a link to Settings › Dashboards says so; it goes away when you dismiss it
  or open the WatchFor dashboard. The "Show WatchFor in the sidebar" option
  is gone. Home Assistant keeps its dashboards to itself, so an integration
  shouldn't make one; the WatchFor dashboard is the same whoever adds it.
- **A WatchFor dashboard an earlier version added is yours now.** It stays
  as it is, in the sidebar, also if you remove WatchFor: edit, rename or
  delete it like any dashboard.
- The WatchFor dashboard's description in Add dashboard is in your
  language.
- **The top of the WatchFor dashboard says how things are in a word and a
  count:** "1 problem" (something down or broken, or a critical incident),
  "Degraded" when only warnings need attention (a low battery, a
  certificate soon, a check that can't run), "All good" otherwise; while
  Home Assistant starts or WatchFor doesn't watch the home, it says that.
  What and where is listed once, in Needs attention. The tiles show counts,
  never names, and Home health says "Checking" while nothing is judged yet
  (never "0 of 8 OK").
- An open incident in a watch's Recent incidents says how long it has been
  open ("open for 25 min"); when it started is on hover.
- **In Needs attention, a row's "Incident open" chip takes you to its
  incident** in Open incidents (scrolled to and highlighted; from the
  keyboard too). Acknowledge and Resolve are only there now, once per
  incident, never twice on the same screen.
- A tile's number is in the text colour; its colour is in the small icon,
  the tint and the border.
- Lithuanian: "1 reikia dėmesio" puts the count first, like the other
  languages, so it never wraps alone onto its own line. Spanish: the
  Servers tile says "En línea".

### Fixed

- Ignoring a stopped app whose name has a dot in it (e.g. Paradox Alarm
  Interface 3.x) no longer fails.
- A watch whose event didn't happen in time shows as failing on the
  dashboard, as WatchFor was told, not "Checked by WatchFor" beside its
  open incident. It says so in your language and time format ("No ocurrió
  antes de las 7:00"), not in Home Assistant's ("Did not happen by 20 dic,
  23:57"), on its tile and on its open incident in Recent incidents.
- Spanish, Portuguese, French, German, Dutch and Polish: a time from
  another day reads right after "at", "checks again at", "judged from" and
  in the restart notes ("el 19 dic, 23:57", never "a las 19 dic, 23:57").
  French: "depuis le 19 déc., 07:00".
- A tile's "·" stays with the words before it, so no line is the dot
  alone, and a long part wraps in even lines.
- 12-hour times read "7:00 AM", as Home Assistant writes them, never
  "07:00 AM". A watch of your own says its times in your time format on its
  Needs attention row and on the status card too.
- An incident on one of your home's checks reads the same everywhere, in
  your language: what happened ("Durų kontaktas: atidaryta"), or the name of
  Device health's check ("Senkančios baterijos"), on its Open incidents row,
  in the watch's dialog and its Recent incidents, and on the status card
  (where the row already says what happened, its incident line is just
  "Incident · 4 min"). It led with WatchFor's rule name, in the language of
  the day the rule was made (a Lithuanian card showed "Door or window left
  open" beside the Lithuanian words). WatchFor's name for it is in the
  *Open in WatchFor* tooltip. Monitor and server incidents keep WatchFor's
  names, and so do Home Assistant offline, sensors gone, and every check of
  a home in private mode (WatchFor words those itself, in English). A
  "must happen by" watch's incident says what it missed in your words and
  time format ("Neįvyko iki 06:00"), open or closed, also once the event
  happened. With Home Assistant set to another language than your profile,
  an incident is named after its check in your language
  ("Paliktos atviros durys ar langas"), what happened under it.
- A watch OK again with its critical incident still open: Home health says
  "1 problem", as the top of the dashboard does, with "9 of 9 OK · 1
  incident open" under it (it said "1 needs attention").
- A watch whose sensors already couldn't report keeps telling WatchFor
  "sensors gone" when you turn on the Zigbee coordinator watch mid-outage
  (it said "unknown", and WatchFor showed that beside the open incident).
  The incident closes once the coordinator is back and the sensors read
  fine.
- The Zigbee coordinator watch covering only a ZHA that hasn't run since
  Home Assistant started says so after the start ("ZHA hasn't run since
  Home Assistant started", grey "Not running"), never an endless "Waiting
  for the Zigbee coordinator to start". The watch still doesn't alert: a ZHA
  entry left over after a move to Zigbee2MQTT reads the same (System health,
  when on, still reports a ZHA that fails to start). The Home health tile
  says "not running" under its count, not "checking". A ZHA the watch has
  seen running on this install (kept across restarts) that doesn't come back
  after a restart, a radio lost in an update, is down once the start's hold
  is over (within it, a slow radio may still be starting: it waits): one
  alert, on the Zigbee coordinator watch (Device health doesn't count the
  coordinator's devices offline too), as when ZHA stops while Home Assistant
  runs.
- **What you open loads first.** A server's charts, a check's details and a
  dialog's history no longer wait behind the dashboard's response-time bars:
  on a big dashboard a server's dialog said "Many charts were read in the
  last minute. Try again in 42 s." after one click. The bars now use part of
  the minute's reads and what you open the rest (the same total, so WatchFor's
  API limit is kept). If it still has to wait, the charts show their loading
  state with "WatchFor is loading a lot at once. The charts follow in 42 s.",
  counting down, and load by themselves; Try again is only for real errors.
- Disabling Matter or Z-Wave JS no longer makes System health report its app
  (Matter Server, Z-Wave JS) as stopped 20 minutes later: Home Assistant stops
  that app itself when you disable the integration. A failing one still
  counts.
- A Matter car charger's state of charge is the car's battery, not the
  charger's: it no longer shows as a low battery.

### Known

- Past the week's cap, a battery behind a Zigbee coordinator that is away
  is no longer held: Device health stops listing its low level until it
  reports again (the device stays offline). Planned for 0.7.4.
- The status card's line under its headline names Device health with only a
  low battery as "Device health failing", while its row says "Warning ·
  Hallway motion: 15 %". It will use the watch's own short words ("Device
  health: 1 low battery"), as the dashboard does. Planned for 0.7.4.
- The note to add the WatchFor dashboard shows after setup also when one is
  there already (WatchFor added again), and anyone who opens the dashboard
  hides it, a wall tablet's user too; a browser tab that had it open before
  the note came doesn't hide it. Planned for 0.7.4.
- With two WatchFor entries on different WatchFor servers, a row's
  "Incident open" chip finds its incident in Open incidents by its number
  only, which both servers can use. Planned for 0.7.4.
- System health's "Integrations not loading" also names a ZHA that the
  Zigbee coordinator watch already reports as down, so one lost radio opens
  two incidents (the Zigbee watch's, then System health's). Planned for
  0.7.4.
- With Home Assistant's language different from your profile's, the
  integration's own sentences on tiles and in dialogs ("Hall door: closed",
  "ZHA hasn't run since Home Assistant started") stay in Home Assistant's
  language; incident names follow your profile. After you change Home
  Assistant's language, closed incidents written before keep the words of
  the day.
- Each monitor's response-time bars are one read from WatchFor, so a
  dashboard with many monitors fills its bars over a few minutes. Planned for
  0.7.4: fewer, larger reads.

## 0.7.2 — 2026-12-20

### Added

- **System health tells you when an integration suddenly logs far more
  errors than usual**: "Tuya logged 312 errors in the last hour (usually
  about 4) — check its logs". Home Assistant counts error lines per
  integration (never their text) and learns what is usual for each over a
  week; it says nothing until it has counted 3 days (again after Home
  Assistant was off for days). It counts once an hour has at least 20
  errors and 5 times the usual, two hours in a row, and clears after a calm
  hour. A flood that goes on stays a problem (it is measured against the
  week before it began, never against itself). Ignore it for good (say,
  when that is its new normal), or until it calms down. In private mode
  WatchFor only hears that the error log is spiking, never which
  integration.
- **System health tells you when an app (an add-on, on Home Assistant OS or
  Supervised) that should start at boot has been stopped for 20 minutes**:
  "The Mosquitto broker app is stopped (it should start at boot) — start it
  in Settings › Apps", with Open app on the card. An app a backup or an
  update (of an app, Home Assistant or the OS) stops doesn't count, nor one
  stopped while Home Assistant starts; an app already reported stays
  reported through a backup or a settings change. Before an app is first
  reported, WatchFor asks the Supervisor about it, so an app whose start
  at boot you just switched off isn't reported. Ignore it for good, or
  until it runs again.
  WatchFor hears an app's name only when it comes from the official or
  community catalogue ("an app" otherwise); in private mode only how many.

### Fixed

- Saving a setting on the dashboard (an Ignore, for one) no longer restarts
  the wait before System health or Device health counts an integration that
  fails to load.
- **A watch on Zigbee2MQTT sensors no longer reports "sensors gone" while
  the Zigbee2MQTT bridge is away.** It used to open a "sensors gone"
  incident after 15 minutes and lead the dashboard as "can't check". Now it
  works the way Device health does. The sensors the bridge hides are not
  checked: "Zigbee2MQTT Bridge offline: sensor not checked" ("Checking"
  for the bridge's first 2 minutes, "Not checked" after them). WatchFor
  keeps the watch's last verdict, and there's no "Choose sensors" offer
  while the bridge is away. A leak sensor that was wet when the bridge
  went keeps its alarm. All of this holds through a reload or a restart.
  Once the bridge is back, each sensor is judged on its reading, with no
  new incident. A sensor still unavailable after that gets its own 15
  minutes; one that was already offline before the bridge went counts at
  once. Watches that check whether a sensor is unavailable work as before.
  A watch is held only while something tells you about the outage: the
  Zigbee coordinator watch, or Device health's own line, which counts only
  while Device health watches a device behind that bridge (watching another
  MQTT device, a plug say, doesn't). With neither, it works as before: after
  its 15 minutes it can't check, and says why ("Zigbee2MQTT isn't running
  (1 can't report)"); so does a watch whose report is turned off while the
  bridge is away, at once and since the sensor went, never 15 more minutes.
  A week after the bridge went, the hold ends: a sensor in alarm keeps its
  alarm (never OK, also beside other sensors that read fine), any other
  can't report from when it went, its integration named ("Zigbee2MQTT
  isn't running (1 can't report)"). Device health keeps a
  device that was offline before the bridge went offline for as long as
  the bridge is away (before, it let it go after a week).
- **ZHA works the same way.** While ZHA isn't running (its radio unplugged,
  say), a watch on ZHA sensors says "ZHA offline: sensor not checked" and
  keeps its last verdict, instead of "can't report". Device health keeps
  ZHA's devices' last verdict too, as it does behind a Zigbee2MQTT bridge,
  instead of counting them as offline: "While ZHA is offline, devices not
  checked: 3" while the Zigbee watch reports the outage, and one line ("ZHA
  offline (since 18:59), devices unreachable: 3") without it. This applies
  to a ZHA that has run since Home Assistant started (with a repair too),
  the same rule the Zigbee coordinator watch uses. ZHA is offline since it
  was last seen running, so a sensor that went with it is never taken for
  one offline before it, and "(since …)" says when it went. A ZHA that
  hasn't run (a leftover after a move to Zigbee2MQTT) is reported as
  before, and a ZHA with a repair still runs, so its sensors are judged on
  their readings. A restart while ZHA is still away keeps it counted when
  the Zigbee coordinator watch kept the outage: it goes on reporting "ZHA
  isn't running" since it went (before, with a Zigbee2MQTT bridge beside
  it, it said "Online" and WatchFor closed the ZHA incident; with ZHA alone
  it said "Checking" with no end). Without that record, a restart lets
  ZHA's sensors go at once, since they went. Removing ZHA drops that
  record. Leaving it out of the Zigbee coordinator watch drops the watch's
  own record, and Device health reports the outage itself from the time
  it kept. Before, Device health read OK for a few minutes, then "ZHA isn't
  running … Moved them to another integration?".
- **Saving a setting while a watch can't check no longer opens a false
  alarm.** With a Zigbee coordinator away and nothing holding the watches,
  a save that reloads WatchFor could start a sensor's 15 minutes again and
  send the watch's own problem at its own severity: a critical "Water leak"
  incident opened and the "sensors gone" one closed. Each sensor's clock now
  goes on through a reload or a restart, also its own 15 minutes after its
  coordinator came back. While a watch is undecided (a sensor that can't
  report, not for long yet), WatchFor keeps the problem it was told last,
  its rule and its severity too, never the watch's alarm in its place.
- Reloading WatchFor no longer makes the Zigbee coordinator watch forget
  that ZHA ran: with the radio still away, it keeps reporting "ZHA isn't
  running" instead of waiting for ZHA to start.
- When the Zigbee coordinator watch leaves a coordinator out, Device health
  now says that coordinator's outage itself ("Zigbee2MQTT Bridge offline
  (since 18:59), devices unreachable: 5"). Before, it kept the devices'
  last verdict as if the Zigbee watch were reporting it, and nothing did.
- Two Zigbee2MQTT bridges with the same name are told apart: Device health
  no longer reports the one the Zigbee coordinator watch covers because the
  other is left out, and a watch names each on its own line. One
  coordinator's integration starting no longer keeps another's sensors
  held.
- A watch whose sensors all read fine but some can't be checked right now
  says how many of all it checks: "1 of 2 watched, all OK".
- While a Zigbee2MQTT bridge or ZHA is away, the dashboard adds a muted
  line where the held verdicts show (the dialog and the Needs attention
  row): "Zigbee2MQTT Bridge offline: 5 devices not checked". It appears on
  Device health and on held watches, in your language, once: the dialog no
  longer repeats it under its reason.
- A watch that is otherwise fine while some of what it checks is held no
  longer shows a green "OK ✓": "Not checked: 6 of 7 (Zigbee2MQTT Bridge
  offline)", in grey, on its tile, on the status card and in its dialog.
  The dialog says it once, in Status; "What's checked" lists only what it
  checked ("1 device online, no low batteries"). With no Zigbee
  coordinator watch to report the coordinator, Device health says
  "Checking Zigbee2MQTT Bridge — offline, waiting 13 min" until its own
  line ("… offline (since …), devices unreachable: 5") comes, so the
  dashboard never says "All good" meanwhile; also when everything it
  checks is behind that coordinator (before: a quiet "Not checked"). Needs
  attention says it once, not "Checking" above it.
- Device health no longer closes and reopens an incident across a restart.
  An integration that was failing before it (a Shelly that can't reach its
  device, ZHA with its radio unplugged) still counts from when it started
  failing. Before, its wait began again at the restart: once the start's
  hold ended Device health read OK for a minute, WatchFor closed the
  incident and opened it again; with ZHA as the only integration it said
  "Nothing to check" for 15 minutes, then "ZHA isn't running … Moved them
  to another integration?". Device health now keeps the ZHA outage it
  reports itself (no Zigbee coordinator watch for it) through a restart, as
  that watch does. An integration Home Assistant hasn't set up yet after
  the restart (a slow start) is still starting: Device health waits for
  it and doesn't read OK meanwhile. It says the integration is failing
  only if it fails again or still isn't set up when the start's wait
  ends. Before, a slow start could get "Shelly isn't running … Moved them
  to another integration?" a few seconds before Shelly loaded.
- Turning the Zigbee coordinator watch or Device health on again never
  brings back an old outage. A watch turned off forgets what it kept as
  down and its history with WatchFor, and when you turn it back on its
  first verdict comes from what it reads now: a coordinator that came back
  meanwhile is fine at once, with no last problem from before. Before,
  turning the watch on could send a 0-second incident like "Zigbee2MQTT
  Bridge offline (since 08:08)". A ZHA that is still down stays counted
  when you switch from one watch to the other, or turn one off and on again
  across a restart: "ZHA offline (since 12:00)" at once, never "Waiting for
  the Zigbee coordinator to start" or "Nothing to check" for as long as it's
  down.
- The Zigbee coordinator watch with every coordinator left out says "No
  coordinator selected" and tells WatchFor all is well, so an open
  incident closes, instead of "No Zigbee coordinator found" and a failing
  incident.
- Open incidents shows a watch's new incident within about half a minute
  of the watch turning failing (each home a few seconds apart, so homes
  one outage reaches don't all ask WatchFor at once), as it already did
  for a closed one; also
  when a watch can't check, a sensor is gone or a Zigbee coordinator is
  away, whatever the watch showed before. Before, it could say "None"
  until the next update while the watch's dialog already listed the
  incident. A watch you turn off drops its closed incident from Open
  incidents just as soon (before: up to a minute later).
- A watch that can't check is amber everywhere (its tile, its line, Home
  health and the status dot), whatever its own severity. Before, only a
  Safety watch was; another stayed grey until its incident showed.
- In a sensor's first 15 minutes after its coordinator went (nothing
  holding the watch), the watch's dialog names the cause ("Zigbee2MQTT
  isn't running") once, on the sensor's line, and doesn't offer
  "Replace…": the sensor isn't the problem.
- "Last backup failed · since …" says when the backup failed, not when the
  last good one ran.
- An incident's "(since 22:16)" now uses your profile's time format on the
  dashboard ("since 10:16 PM" with a 12-hour clock), and so does a watch's
  own reason in its dialog (the Zigbee coordinator's "is the Zigbee radio
  plugged in? (since 10:18 PM)"). Every time Home Assistant wrote in those
  texts follows it ("judged from 10:31 PM"), never only the one after
  "since", and a range changes on both sides ("12:00 PM-01:00 PM"); a
  reading that only looks like a time ("Score 10:10", "16:10 display",
  "Programa de 16:10") and your watches' and sensors' names stay as
  written. "Use system settings"
  follows your device's clock, as Home Assistant does. Only the display
  changes: what WatchFor stores stays the same.
- Every time on the dashboard follows your profile's time zone the way Home
  Assistant does: "Use server time zone" shows Home Assistant's, "Use your
  local time zone" your device's. Before, a dialog could show two clocks
  at once (an incident's "(since 23:58)" in Home Assistant's zone beside
  "01:58" in the browser's). An incident's time written without its date
  is shown on the day it was written, never a later one; when its start
  isn't known, the latest such time before now. When that day isn't today
  it says the date ("since Dec 19, 11:01 PM"), also with "Use server time
  zone"; after words that only take a clock time (Spanish "antes de las",
  Portuguese "até às", French "avant"), the time stays as it is. Another
  day reads the same everywhere on the card, as its date and time ("since
  Dec 19, 11:01 PM"), also weeks back, never "yesterday" beside "Dec 19".
  In Spanish, Portuguese and French a date takes its own words, as in
  Needs attention ("desde el 19 dic, 23:01", never "desde las 19 dic").
  An Open incidents row says when the incident opened ("opened 11:18 PM")
  beside its own "(since …)", never two "since" times in a row; a Needs
  attention row says its time once.
- A 12-hour time never wraps between the time and its AM/PM (Recent
  incidents split "01:58 AM" over two lines).
- A watch's Recent incidents no longer says "No incidents in the last 30
  days" beside an open one after you rename the watch or switch Home
  Assistant's language. Its incidents are matched by the check they belong
  to, not by their name; so are the WatchFor incident events your
  automations get. A suggested watch (Water leak, say) changed to watch
  another kind of sensor becomes a check of its own, so its list starts
  fresh; the old incidents stay in WatchFor.
- **A failed automatic backup says why in words**: "Automatic backup
  failed: upload to a backup location failed", in your language, instead
  of Home Assistant's code ("upload_failed"), on the dashboard and in
  WatchFor's incident. A reason Home Assistant gives no more detail on
  ("unknown_error") says "Automatic backup failed".

## 0.7.1 — 2026-12-20

### Added

- **Server charts:** click a server for its last 24 hours (or 7 days) of CPU, memory, disk and more, with peaks and times; fetched only when you open it. A server that started reporting recently is charted from its first reading ("Since 13:15"), never with an empty stretch or a peak before it.
- **Batteries: every battery device in one list.** Device health's tile
  says "42 batteries · see all", and searching "batteries" (or a battery
  device's name) opens it too. Lowest first, each with its area, level (or
  Low/OK for a "battery low" sensor), when it last changed and its state:
  Low, Critical, Offline (with its last known level), No reading, Ignored
  until replaced or Not checked. Filter (All, Low, Offline, No reading when
  one has none, Ignored), search, Ignore or
  Stop ignoring where it applies, and the device's page one click away
  (Back returns to the panel). Local only: nothing new leaves the house.
- **Edit a watch of your own in the dashboard.** "Edit this watch" opens
  its settings right there: name, sensors, condition, how long and what
  happens when its sensors leave Home Assistant. A state is picked in
  Home Assistant's own words, in your language ("Wet", "Open"), with
  "Other value…" for anything else; a number shows its unit. The same
  checks as Configure › Add a watch; saving keeps the watch's history and
  any open alert in WatchFor, and the dashboard stays open (Undo too) while
  the change applies. Anyone can see a watch's settings there;
  administrators change them.

### Changed

- **How urgent a watch is: set in WatchFor.** WatchFor decides it per
  group (Safety alerts are critical, the rest warnings, unless you change
  that in WatchFor › Home › Alerting) and never used a watch's own choice.
  Configure › Add a watch no longer asks; it says where it is set, with a
  link for administrators. A watch keeps what it had. The panel colours a
  watch's problem as WatchFor alerts on it: red when critical, amber for a
  warning; it reads the home's Alerting settings every 5 minutes and after
  each incident, so a change there shows without an incident. A watch whose
  alerts are turned off there keeps its colour and says "Alerts off in
  WatchFor" where it shows a problem, with a link for administrators to turn
  them on again.
- **Faster check after a restart.** After Home Assistant restarts, Device
  health, the Zigbee coordinator and your watches no longer wait the whole
  restart grace (15 minutes by default) before they judge. They judge as
  soon as every device or sensor that was online before the restart reports
  again (a value only restored from before the restart doesn't count), at
  the earliest one minute after the start, so most homes get a
  verdict within 1–3 minutes. The grace is now only the longest wait: a
  sleepy battery sensor that takes longer is waited for until then, and
  after the grace only the devices still missing count as offline. A device
  that was already offline before the restart keeps its offline time and is
  judged at once. While it waits, the card says "Checking after restart · 9
  of 12 devices back" instead of a fixed time. A check that was a problem
  before the restart still never turns OK while it waits, and saving options
  during the wait keeps it. The restart's maintenance window in WatchFor now
  ends as soon as the home's first alive ping gets through, if that is
  before the usual 90 seconds.
- **Every status reads at the first glance.** A good state is green with a
  check mark and a plain word ("All OK", "All up", "All online", "None"); a
  bad one names the problem ("1 open", "1 needs attention", "1 offline"); no
  data says so ("No report yet", or "Not sent" for a metric an older agent
  doesn't send). Never a bare 0, 1 or "—": the tiles,
  Home health, the Monitors groups ("All 15 up · 1 paused", never counting a
  paused one as up), Servers, Certificates & domains, Batteries, the host
  and server dialogs and the status card. Assist answers in words too
  ("all 36 monitors are up · no open incidents").
- **Built-in checks are named in your language.** With Home Assistant in
  one language and your profile in another, Device health, System health,
  Backups and a suggested watch still under its own name ("Water leak") read
  in your language, like the host tile (also in the Watches dialog and what
  it offers to add). A name you typed stays as typed. A held alarm's last
  reading uses Home Assistant's own word for you ("Paskutinį kartą:
  uždaryta", never "closed"), and a sensor not in Home Assistant right now
  is said in your language too.
- **Home health says what the headline says.** When the headline names
  something under Home health, the tile names it in the same words, in its
  colour ("Door or window left open — closed when last seen · offline"; the
  headline adds since when), also for a host that is only watched locally;
  never "All OK" beside it. Needs attention, Open incidents and the watch's
  own tile use those words too, and a watch of your own says what its
  sensor says ("Freezer thermometer: -5 °C"), not a count.
- **A held alarm's words follow Home Assistant's language.** "Wet when last
  seen" is worded when it is shown, so a language switch never leaves an
  old-language word behind (also in what WatchFor is told). Smoke, CO and
  gas sensors say "Smoke detected when last seen" (Home Assistant's own word
  is a bare "Detected").
- **A certificate counted once is shown once.** When a site's row already
  names its certificate, the certificate monitor is a line under that row
  ("Its certificate monitor: … — SSL 9 d", one click to its dialog), and the
  Monitors filter counts it once, like the tile and Needs attention.
- **The headline's dot and words never disagree.** A certificate or domain
  expiring within 30 days made the dot amber while the headline said "All
  good"; it now says what is coming up ("1 thing coming up: shop.example —
  certificate expires in 21 days"). "All good" comes only with a green dot,
  and never while a watch isn't checked yet (Home Assistant starting, its
  sensors unavailable): the headline then says what Home health says ("Home
  health: 5 of 8 OK · 3 sensors unavailable") beside a calm grey dot.
- **One "Checking" while Home health waits.** Just set up, during the
  hold after a restart, or before a server's first reading: the headline,
  the Home health tile and its header, and Needs attention are the same
  calm grey "Checking", never a green "All clear" beside a grey dot. The
  status card says the same. A host Home Assistant can't read (access
  refused, an error) is grey "Can't read" with why, never counted as OK.
- **"Problem" only for what is critical.** A watch that sends a warning
  is amber and counted as "needs attention"; red and "problem" are for
  critical ones (a leak, Home Assistant offline).
- **Wide screens:** Needs attention and Home health share the row 5 : 7
  from about 1600 px, the time of a row stays next to its text, and Home
  health's tiles use the space.
- **Section icons show their state:** every panel's header icon (Needs
  attention, Home health, Monitors, Servers, Certificates & domains) is green
  when all is OK, amber when something needs a look, red when something is
  critical or down, and grey when there is nothing to judge, in the colours
  of the tiles above. Needs attention is amber, no longer red, when it lists
  only warnings; the Servers tile turns amber for a server over a limit and
  says so.
- **Straight and tidy everywhere:** tiles in a row share their height and
  the places of their name and state; texts in a row share one line; tables
  keep their columns (a server without a RAM reading leaves its place
  empty), with numbers on the right in figures of one width. A group of
  buttons or labels that doesn't fit wraps as whole rows, never one left
  alone: a dialog's buttons go in rows of equal width, a header's count and
  buttons move under the title together, and on a phone an incident's state
  sits on its own line above its buttons. In a panel narrower than about
  960 px an open incident's chip and buttons go under its text, which keeps
  its width (it was squeezed to a word a line). "2 batteries · see all"
  breaks between its parts, and a Batteries filter with nothing in it shows
  no count.
- **Times in one column:** on a wide screen every "since" time in Needs
  attention, Coming up, Recently and the open incidents ends at the same
  place. Home health uses as many tile columns as keep "2 batteries · see
  all" on one line, with its rows filled as evenly as they fit (8 tiles:
  4 + 4).
- **Saving the options no longer flashes your entities.** WatchFor's
  sensors, binary sensors, events and switches keep their state while the
  integration reloads: no "unavailable" or "unknown" lines in the logbook,
  and automations don't see a change that didn't happen. Changing only the
  polling interval doesn't reload at all.

### Fixed

- The headline names a watch's reason once ("Door or window left open —
  Hall door Contact: open", no longer "— 1 problem"), and its "also needs
  attention" list says why for each ("edge-eu-1 — CPU 97%").
- The Zigbee2MQTT tip updates at once after Turn on, Restart now or Not now,
  and when Zigbee2MQTT's own state changes, instead of after the next poll.
- Batteries: no empty action column for users who aren't administrators.
- **A number stays with its unit:** "1 min ago", "39 min", "1 problem" and
  "just now" never break across two lines on a narrow screen, in every
  language.
- **Device health no longer leaves out Zigbee2MQTT devices** after Home
  Assistant started while Zigbee2MQTT or its broker was away: it said "1
  device online, no low batteries" while 5 devices couldn't report. It now
  says "While Zigbee2MQTT Bridge is offline, devices not checked: 5", as
  for a bridge that is off.
- **A Zigbee bridge going away no longer closes your incidents.** When the
  Zigbee2MQTT bridge went unavailable, Device health said "OK · Nothing to
  check" at once, WatchFor closed the Low batteries incident, and a new one
  opened when the bridge came back. Now a battery or a device behind the
  bridge keeps what it showed last while the bridge is away (a low battery
  stays low, an offline device stays offline), on the card and in what
  WatchFor is told, also through a reload or a restart of Home Assistant,
  for up to a week after the bridge went. A device that was already offline
  when the bridge went is offline again at once when it's back. With
  nothing else left to check, Device health is grey,
  "While Zigbee2MQTT Bridge is offline, devices not checked: 5", never OK:
  "Checking" for the bridge's first 2 minutes, "Not checked" after them.
  Your other devices are checked as before. A bridge whose connection state
  sensor is turned off holds nothing: its devices are checked as they report.
- **An open WatchFor dialog stays open** when an entity is renamed or added
  anywhere in Home Assistant. The WatchFor dashboard is rebuilt only when
  its layout changes (a section appears or goes) or your language does, and
  a new section waits until a WatchFor dialog you have open is closed.
- A watch's name over 80 characters is refused with "That's too long",
  in the dashboard and in Configure alike, instead of being cut. A longer
  name a watch already has stays as it is, and its other settings still save.
- A temperature sensor reporting "nan" or "inf" no longer releases a held
  alarm, and never raises a new one: it is no reading, like "unknown". Its
  alarm says "-2 °C when last seen · no reading since 13:41", never
  "offline": the sensor is online, it just sends no number.
- **What WatchFor is told after a restart matches the card.** While Device
  health waits, its rows say "Checking after restart · 0 of 1 device back"
  (never "1 device online" beside a check that isn't judged yet), and a
  watch held by the restart says the same about its sensors. With nothing
  to wait for (a new install without devices) it says "Checking after
  restart", never "0 of 0", on the card too. Needs attention and an open
  incident's row say the tile's words in your language (the incident keeps
  its own text, the wait a grey line under it), never an English sentence.
- **Waiting before an alert reads "checking", never "OK".** Inside the
  Zigbee coordinator's 2-minute grace a bridge that is off read "Online:
  Zigbee2MQTT Bridge" beside a green dot. A check that is bad but not
  alerting yet by design (the bridge's 2 minutes, a watch's "for 10
  minutes" while it counts) is now grey and names what it waits on:
  "Checking Zigbee2MQTT Bridge — offline, waiting 2 min" on its tile, in
  Home health and in the headline, which never says "All good" then. Its
  details say when WatchFor alerts if it still is so. WatchFor is still told
  OK (no alert for a blip); past the wait it fails as before.
- **OK again, incident still open:** a watch that is OK again while
  WatchFor's incident is still open says "OK again — closing the incident"
  ("Back online — …" for the Zigbee coordinator and Home Assistant online)
  instead of its OK words beside an amber dot.
- **Each Device health incident says its own check.** With "Low batteries"
  and "Devices offline" open together, both rows said "1 device offline · 1
  low battery". Each row now names its own problems ("Coffee plug: offline",
  "Hallway motion: 15 %"), or says "OK again — closing the incident" when
  that check is fine again while its incident is still open.
- **Backups and the Zigbee coordinator say why:** "automatic backups not
  set up", "last backup failed" or "last backup 3 d ago", and "Zigbee2MQTT
  Bridge offline since 18:59", no longer "1 needs attention", and their
  rows in the watch's dialog say the same, never a code like "too_old". The
  integration's advice ("is the Zigbee radio plugged in?") stays in the
  details. Backups' row is called by its name in your language.
- **A "battery low" sensor says "Low"** in a watch's dialog, as a numeric
  battery says its level; it showed only when it last changed.
- **The headline counts only the incidents it doesn't name:** "1 other open
  incident", with each language's plural. A critical incident on a monitor
  the dashboard doesn't show now leads the headline, so a red dot always
  comes with its words.
- **Home health's tile names everything it counts** ("2 need attention:
  Backups · Device health"), not only the first.
- **Readings from Home Assistant keep their unit too:** "Freezer
  thermometer: -5 °C" no longer breaks between "-5" and "°C". This is on
  screen only; nothing changes in Home Assistant or WatchFor.
- **Certificates & domains never shows ✓ while one is down.** An SSL or
  domain monitor that is down leads its header ("1 down · …"), and one with
  no reading yet is counted in grey.
- **Device health's colour follows what fails:** one low battery takes its
  own check's urgency, no longer the worst of the three checks. "Alerts off
  in WatchFor" follows the failing checks too.
- **A name keeps its case:** "iPhone battery: low", "eBike lock: open". Only
  the card's own words start with a capital.
- Assist knows whether alerts are off in WatchFor for each watch, beside how
  urgent it is.
- **A battery that reads "nan" or "inf"** is "No reading" in the Batteries
  view (its last known level, its own filter), never "Offline". Device health
  no longer stops working on such a level: it uses the battery's last known
  level for a while, as for a sleepy sensor, and never counts it as fine.
- **A sensor you just deleted** (seen before, inside the grace) reads "Not
  in Home Assistant right now", never "Sensors not seen yet"; WatchFor hears
  that its sensors left Home Assistant. "Not seen yet" stays for a sensor
  that was never there.
- **Recent incidents on a phone:** in a watch's or a monitor's details, an
  incident's title wraps at words instead of breaking letter by letter
  ("S y s t e m"); when and how long go under it.
- **Home Assistant's own words, whole:** a failing integration in a watch's
  details shows Home Assistant's message in full, wrapped, no longer one line
  cut with "…". Needs attention keeps the short line; a tap shows the rest.
- **A name is never cut.** A monitor named after a state ("qa071 down")
  keeps its whole name in the headline ("qa071 down — Down").
- **A new SSL or domain monitor is listed.** Certificates & domains shows it
  with "No report yet" until WatchFor reads its expiry (it said "No
  certificates or domains yet"), and its tile says the same instead of "0 ms
  · 100%". One expiring today says "expires today", not "0 days left".
- **Never "0 GB" or "0 ms" for something that is there.** The host's
  database under a gigabyte reads "under 1 GB"; a value too small to round
  reads "< 1 ms", "< 1%" or "< 0.1 GB".
- **A good server's status has its check mark** in its dialog, as in its
  row. German says "Datenträger" for a disk everywhere (the Servers row,
  the dialogs and the entity names).
- **A low battery's incident is called Info,** no longer "Warning", in
  Recent incidents (in your language, amber as before).
- Device names in Home Assistant follow a monitor or server renamed in
  WatchFor within 5 minutes (unless you renamed the device in Home
  Assistant).
- Check names in WatchFor follow a quick change of Home Assistant's
  language. Switched twice within seconds, WatchFor could keep the names in
  the language in between for good; the last language now always goes out
  last, and when WatchFor is busy the names are sent again a little later.
- **Assist calls a watch what the card calls it** in every language
  (Lithuanian "patikros", German "Wächter", Dutch "bewakingen", Portuguese
  "monitorizações", Brazilian Portuguese "verificações").
- **Batteries on a phone:** each time says what it is ("Last changed
  15:16"), as the column header does on a wide screen.

## 0.7.0 — 2026-12-19

Needs WatchFor Homes. If your organization doesn't have Homes yet, stay on
0.6.x — 0.7.0 stops the old per-watch monitors and they would alert. You can
go back to 0.6.x after updating: nothing 0.6.x keeps is removed. If you go
back while your home is still waiting for a free slot, WatchFor keeps your old
monitors paused; resume them in WatchFor (Monitors) until WatchFor does it by
itself.

### Changed

- **One mode: Home Assistant is one home in WatchFor.** Every install
  registers its home, also one that still had a WatchFor monitor per watch
  from 0.5.x or 0.6.x. WatchFor removes that install's old per-watch
  monitors itself when the home is set up; Home Assistant no longer
  creates, renames, pings, pauses or deletes a monitor per watch. A calm
  notification says so once: "Your 4 old WatchFor monitors were replaced by
  this home". A home that waits for a free slot keeps them paused until it
  gets one ("… are paused until this home gets a slot"). Until WatchFor
  removes them, the old monitors never show up as devices, Monitors tiles,
  counts or incident events.
- **WatchFor Homes not available for your organization yet?** Setup says
  so before its questions, and Settings › Repairs keeps one calm note: your
  watches still work in Home Assistant, but WatchFor can't alert you about
  them. Only an install updated from 0.6.x is told to stay on 0.6.x until it
  is. Setup then asks no privacy question (nothing is sent). Home Assistant
  asks WatchFor again once a day.
- **A connection that can't add the home** (a member who isn't an owner or
  admin, a read-only key, or a "this home only" key made for another Home
  Assistant): setup shows WatchFor's reason and lets you finish without a
  home or go back and connect differently. Afterwards Repairs shows the
  reason: with an API key you paste a read + write key right there; a
  sign-in is changed with the integration's ⋮ › Reconfigure, which the note
  links to. Never an "Authentication expired" note. It is asked again once
  a day.
- **"Home Assistant online" is honest while the home waits for a slot**
  ("Not watched from outside · waiting for a slot"), and a watch held after
  a restart shows "Checking" until the hold ends, as WatchFor is told. A
  Zigbee coordinator's "since" no longer resets at every restart.
- **A home's own incidents reach Home Assistant.** A Water leak on the home
  shows in Open incidents, fires `watchfor_incident` events and can be
  acknowledged, also when the organization's summary doesn't count it. The
  home's incidents are read at every poll.
- **Assist acts only on this home.** Acknowledging needs one of this home's
  open incidents (never another home's); maintenance covers this home and
  its outside checks, or says that nothing was covered.
- **Alerts in setup:** an API key isn't offered email (it has no email of
  its own); email, Telegram and the app each say their own failure with
  WatchFor's reason; the app's QR code shows.
- **Monitors other Home Assistant installs made** (their old per-watch
  heartbeats, tagged `ha-…`) and other homes' own monitors never become
  devices, switches, tiles, counts or events here, so nobody pauses another
  install's monitors from this one; devices an earlier build made for them
  are removed. Outside checks (HTTPS, certificate) stay plain monitors, and
  a heartbeat you tagged `home-assistant` yourself still shows.
- **Saving the options is quiet.** The reload goes on with the last
  verdicts and the same report sequence: WatchFor's Activity no longer
  fills with "Unknown → Problem" lines, and nothing is registered again
  when the checks didn't change. A change of Home Assistant's language
  renames the built-in watches the same way.
- **Unexpected restarts** say "in the last 24 hours" and "check the power
  supply or storage" ("SD card" only on Home Assistant OS on a Raspberry
  Pi). Assist asks "Acknowledge 'Test Home · Water leak'?" and never says
  "0 devices online".
- **"Edit this watch" stays in the dashboard** for a watch of your own: its
  sensor picker when its sensors are gone, else the Watches list with that
  watch highlighted. Only "Something else" opens Home Assistant's
  Configure.
- **A new install is never told to stay on 0.6.x**: the "Homes not
  available" line in Home health uses the same words as setup and Repairs.
- **Blueprints name the check.** For one of the home's checks the speaker
  and phone say "Test Home: Freezer too warm" (Home Assistant's own name for
  the check), and "… is OK again" for that check, never the whole home. The
  `watchfor_incident` event carries `check` and `check_key` for them.
- **A home removed in WatchFor is told within a minute**: the Home
  Assistant tile says "Not watched from outside · this home was removed in
  WatchFor", and Repairs says how to leave it out (Ignore in the note's
  menu).
- **A home that gets its slot turns active sooner**: after its first report
  Home Assistant asks every 15 seconds until WatchFor says it's active.
- **"Home Assistant online" is never OK without a home**: it says "Not
  watched from outside" until the home is in WatchFor.
- **A fix in Repairs asks first again.** Recent Home Assistant versions
  open a fix flow with the issue's id as its input, so "Use the new
  sensor?", "Watch this sensor?" and "Add this home again?" acted on the
  click itself. They show their question first now.
- **Watches over the 64-check limit are named, never dropped silently.**
  Home health says "3 watches over the 64-check limit aren't sent to
  WatchFor", which ones, and to remove or combine watches; Repairs says the
  same.
- **A home removed in WatchFor** is asked about in Repairs ("Add this home
  to WatchFor again?"); it is never added back without asking.
- The API key step asks for a key that can set up this home, no longer for
  one that creates heartbeat monitors.
- **Watch names follow Home Assistant's language.** A watch that still has
  a suggested name ("Water leak") shows it in your language; a name you
  typed stays as you wrote it. The names WatchFor shows don't change.
- **Nothing is cut off.** Tile lines, watch names and Needs attention wrap
  whole instead of ending in "…"; the recorder and restarts read as
  themselves ("Recorder stopped saving history", "2 unexpected restarts
  today"), never "1 integration failing".
- After a watch is fixed, its incident catches up within half a minute.

### Added

- **Host resources: the machine Home Assistant runs on.** CPU, memory, disk
  and the database size (from the Supervisor on Home Assistant OS, from
  psutil elsewhere) as sensors, a Host tile with CPU · RAM · Disk bars and a
  dialog with the last 24 hours, used and free space and the limits.
  Limits are set in Home Assistant (disk 90 % or under 2 GB free, CPU and
  memory 90 % for 15 minutes); a crossed one shows in the headline and in
  WatchFor's "Home Assistant host resources" check.
- **"Can't check" instead of "All good".** A watch whose sensors have been
  unavailable longer than its grace can't protect anything, so the headline
  never says "All good" then: "Water leak +2 can't check". Home health reads
  "4 of 7 OK · 3 can't check", and Needs attention lists them in one line
  with **Choose sensors** and **Ignore** (until it's back, for 24 hours or
  for good, with Undo; it says so when the sensor is in more than one
  watch). Safety watches (leak, smoke, gas, CO, door or window, garage) come
  first, in amber; the others are grey. WatchFor hears it as "sensors gone"
  (its gone rule and severity, warning by default), never as the watch's
  alarm: "Bathroom leak sensor offline". A watch with other sensors still
  reporting stays OK and names the one that is offline. A sensor whose last
  reading was the alarm keeps it: a leak sensor that reported wet and then
  went offline is still a leak ("Bathroom leak sensor: wet — offline since
  14:02"), so its alarm stays open in WatchFor, also across a restart, until
  the sensor reports dry again. "Unknown" (a Zigbee2MQTT or MQTT sensor after
  a restart) and a sensor removed and re-added by its integration keep the
  alarm too; taking the sensor out of the watch closes it.
- **One home per dashboard.** In an organization with several homes, each
  Home Assistant shows its own home and the organization's other monitors:
  other homes' problems no longer appear as yours (headline, incidents,
  counts, search, Assist, sensors and events). One quiet line says "2
  other homes in this organization have problems" and opens WatchFor.
- **An acknowledged incident shows on its watch again** (the badge and
  Acknowledge), and the home's own monitor is no longer a tile under
  Monitors: its incidents read "Home · Water leak".
- **System health sees more.**
  - **The recorder stopped saving history** for 10 minutes: "Home
    Assistant stopped saving history — restart it to resume (history,
    logbook and Energy have gaps meanwhile)". Not while it starts or the
    database is migrated.
  - **Unexpected restarts:** "Home Assistant restarted unexpectedly 2 times
    today — check power or the SD card" (2 or more within 24 hours; one is a
    logbook line). Only the times are kept, and only a start counts, never a
    reload.
  - **Z-Wave JS** that lost its server or stick reads like the Zigbee
    coordinator: "Z-Wave JS offline since 19:40 (12 devices can't report) —
    check that the Z-Wave JS app or server and the Z-Wave stick are running".
  - **The Supervisor's "reboot required"** is listed as a line that doesn't
    count.
- **Choose what Home Assistant may change in WatchFor** when you sign in,
  where WatchFor offers it: Read + write (recommended), Read + this home
  only (least access: this home and nothing else), or Read only (no home).
  Change it later under Configure › Access (you sign in again). With "this
  home only" or "read only" the dashboard hides acknowledge, pause, check
  now and maintenance, and says why.

### Behaviour changes to know

- Sensor values (temperatures, door states) no longer go to WatchFor; Home
  Assistant still judges those watches and reports problems. (Sensor groups
  needed a monitor per watch: Configure › Sensor groups and the "Send entity
  IDs" option are gone.)
- "Alert when Home Assistant is silent for" is gone from Advanced settings:
  a home's silence is set in WatchFor (Homes › Alerting).
- Removing a watch removes it from the home; there is no monitor left to
  keep, pause or delete. Removing the integration deletes or pauses the home
  and the from-outside checks; without a home (Homes not available), the
  old per-watch monitors from 0.6.x too, as 0.6.x did.
- Resolving a "sensors gone" incident in WatchFor no longer makes the watch
  wait for a sensor; choose "Wait for a sensor" in Repairs.

### Fixed

- After every Home Assistant start, a check that was failing (for example
  the Zigbee coordinator with its bridge still down) briefly read OK, so
  WatchFor closed and reopened its incident and sent a false "recovered"
  alert. During the start hold a failing check now waits until its sensors
  report again.

## 0.6.7 — 2026-12-19

### Security

- **Text from WatchFor reaches Assist as data.** Monitor, organization and
  rule names, titles and error messages go to Home Assistant's AI as one
  short, cleaned line inside a field marked as WatchFor's data, never as
  instructions. Incident messages and raw check output are no longer passed
  on; an answer gives the rule's name and the status.
- **Assist changes nothing unless an administrator allows it.** Acknowledging
  incidents, maintenance and setting WatchFor up from Assist need an
  administrator and the new option "Assist may make changes" (off). The
  existing "Voice may acknowledge incidents" keeps working.
- **Text from WatchFor stays text** in Repairs, fix flows, notifications and
  the setup and options steps: one line, at most 300 characters, never
  formatting, a link or a heading.
- **Links go where they say.** A home's page opens on the WatchFor server
  you set up; a link WatchFor sends is used only when it is on that server.
  A Zigbee2MQTT link is a web page or a page of Home Assistant, nothing else.
- **An incident's reason is WatchFor's own one-line summary.** The raw
  response of a failed check is never shown, spoken or given to Assist.
- **Speakers and phones say our words.** *Announce WatchFor incidents* says
  "WatchFor alert: Freezer has a problem." (and "… is OK again."); the phone
  notification shows the monitor and WatchFor's title, never a check's raw
  output. Names are one line, cut to 60 characters, titles to 120.
- **iPhone critical alerts are each person's choice.** In *WatchFor
  incidents on my phone*, "critical incidents break through Do Not Disturb"
  is now off by default. An automation you set to on keeps it; one left at
  the old default sends ordinary notifications until you turn it on.
- **Screenshots** of browser checks load only from WatchFor's own storage,
  and only as a PNG, JPEG or WebP image, told by the file itself. A link
  elsewhere is not opened, and Settings › Repairs says so.
- **Answers from WatchFor** are read up to 5 MB (16 MB for the metrics
  export), never follow a redirect, and an answer that isn't JSON (NaN and
  Infinity included) is an error Home Assistant handles. Uptime numbers that
  can't be read keep their last values, with a note in Repairs, instead of
  taking the integration offline. A home's alive period is kept within 1
  minute and 1 hour. Pings go only to the WatchFor server you set up or its
  ingest host, and never follow a redirect; a ping refused for its address
  gets a note in Repairs.
- **E-mail addresses** in Repairs and setup texts are text, never a link.
- **Blueprints** are imported from this release's tag, not from `main`, and
  `watchfor.zip` comes with a build provenance attestation
  (`gh attestation verify watchfor.zip --repo watchfor-io/home-assistant`).

### Added

- **Who can see WatchFor monitors and incidents:** everyone (as before) or
  administrators only (Configure › Monitors shown in Home Assistant). With
  administrators only, other people see the home's health and one line
  saying why; the card, the sidebar dashboard and Assist leave the
  organization's monitors, servers and incidents out, and the logbook and
  incident events name no monitor. Home Assistant can't hide entities from
  some people only: the monitors' own entities stay visible to everyone
  (choose "None" in Monitors shown to leave them out).

### Behaviour changes to know

- **Assist no longer changes WatchFor** (acknowledge, maintenance, setting
  up) until an administrator turns on "Assist may make changes". "Voice may
  acknowledge incidents" keeps working as before.
- **iPhone critical alerts are off unless you turn them on** in *WatchFor
  incidents on my phone*; an automation left at the old default sends
  ordinary notifications now.
- **Spoken and phone texts use WatchFor's title** for the incident, never a
  check's raw output; an incident whose rule was removed reads "Incident".
- **Pings go only to WatchFor's own servers**; one sent elsewhere is refused
  and Settings › Repairs says so.
- **Blueprints** imported from the README or the dashboard come from this
  release, not from the latest code.

### Changed

- **"Is my website up?"** searches only the monitors you chose to show.
- **Connect AI** now says plainly that Home Assistant's AI gets WatchFor's
  full tool set, deleting monitors included, and doesn't ask before using it.
- **Setting up email, Telegram or the app alerts** from Home Assistant is
  offered only where WatchFor supports it; otherwise the last setup step
  says to choose who hears of problems in WatchFor.
- **What leaves your home** (PRIVACY.md) now describes the sensor values
  sent for WatchFor's sensor groups.

### Fixed

- **Home health said "waiting for first check" for watches whose sensors
  are unavailable.** The tile now names each watch's own reason: "sensor
  unavailable: Freezer, Water leak", "waiting for a sensor: Smoke alarm".

## 0.6.6 — 2026-12-18

### Fixed

- **A watch's "Recent incidents" listed nothing.** System health said "No
  downtime in the last 30 days" on a day with two System health warnings.
  A watch that once had a monitor of its own still named it after its home
  took over, and the dialog read that retired monitor. A home's watch now
  lists its own incidents of the last 30 days, warnings too, newest first
  (at most 5): how bad, what happened, when, how long or "open", and a
  link to each in WatchFor, plus "All incidents" (the home's list).
- **"‹" went to the wrong place.** Watches › System health › "‹" opened the
  settings menu. Every "‹" now returns to the step you came from, and to a
  watch's Details when you came from there; a dialog opened straight from
  the dashboard has no "‹". Closing closes every step.
- **Dialogs closed in different ways.** Every dialog on the dashboard now
  closes on a click outside it and on Escape. With changes you haven't
  saved, it asks first, in the dialog: "Unsaved changes · Discard · Save";
  so do × and "‹".
- **An OK watch said "What's wrong".** It says "What's checked" now; "What's
  wrong" only when something is.

## 0.6.5 — 2026-12-18

### Changed

- **A failing integration says what's wrong and what you can do.** "System
  health — 1 integration failing · Frontier Silicon" told nobody anything.
  The row now reads "Hue Bridge · Philips Hue", then in plain words what
  fails ("Failed to set up — it won't retry by itself", "Can't connect —
  the device seems off. Home Assistant retries on its own", "Needs you to
  sign in again"), then Home Assistant's own words on one muted line (tap
  for all of it). One button opens its device (or the integration when it
  has several), and Ignore offers "until it's back", "for 24 hours" or
  "for good", each with an Undo and a row in Ignored & paused. Home
  Assistant's words stay in Home Assistant: they can hold an address on
  your network, and WatchFor never gets them.
- **A device Home Assistant can't reach is a device offline, not a broken
  integration.** An integration that retries (or isn't set up) because its
  device on your network is off counts under Device health's "Devices
  offline", with its delay and its Ignore. System health keeps what is
  Home Assistant's own: setup errors, sign-ins, updates, repairs, cloud
  services and integrations without devices. When Device health doesn't
  watch that integration, System health still counts it.
- **Your decisions count in System health too.** An integration whose
  devices you all ignored for good, or that are TVs, speakers, consoles or
  internet radios you don't count, no longer fails System health.
- **Out of reach for a long time: a calm question, never silence.** A
  device that hasn't worked for over a week no longer counts as a problem,
  but it doesn't vanish either: Needs attention asks "Still offline after
  12 days: remove it or fix it?" with Open device and Ignore for good.
- **No more "Unknown".** A watch without a verdict says why and until when:
  "Checking after restart, from 19:42" on its tile, and in its dialog "Home
  Assistant just started. System health is judged from 19:42, so a restart
  can't raise a false alarm." Also "Waiting for the first check", "Waiting
  for a sensor", "Checked by WatchFor". System health is judged 5 minutes
  after Home Assistant has started.
- **Add and edit watches without leaving the dashboard.** "Add a watch"
  opens a short list of what this home can watch in one click: sensors
  found that nothing watches yet, and built-in checks that are off.
  "Edit watches" lists your watches with where each one is changed; any
  other rule is still Home Assistant's Configure › Add a watch.
- **"Edit this watch" opens that watch's own settings.** System health has
  its own page now (after how many days an update counts, the integrations
  it leaves out, each with Count it again); Device health and Zigbee open
  Device health's. A watch of your own still opens Configure (Home
  Assistant has no link into it), and "Home Assistant online" has nothing
  to change, so it has no Edit.
- **A home's watch lists its own incidents.** The dialog listed "No
  downtime in the last 30 days" while System health had two warnings. It
  now lists the incidents of that watch's checks, warnings too, each
  linked to WatchFor.
- **Every fact once at the top.** "All good" says it all: no "39 monitors
  up · 2 hosts online · 5 watches OK" under it. The tiles keep their value
  and add a line only when it says something more ("1 down · 1 paused",
  "System health: checking after restart, from 19:42"), not "all 39
  monitors up", "all 2 servers online" or "All clear" under "None". The
  green dot beside "Online" and the panel headers' counts (the tiles show
  them) are gone, and a watch's dialog says "What's wrong" once, above its
  list. The footer says whose scope it is: "Device health watches 5 of 7
  integrations".

### Fixed

- **Links land where they say, and Back comes back.** Home Assistant's own
  back arrow went to the Integrations or Devices list, not back to
  WatchFor; it returns to the dashboard now, and so does the browser's
  Back. Also: "Choose sensors" opens the sensor picker, not the top of the
  dialog; a pinned monitor opens its Details like its tile; "Settings ›
  Repairs" is a link; "Paused in WatchFor" has its Resume; the panel offers
  "Add integration" when WatchFor isn't set up yet; "Ask again" stays in
  place with an Undo; the automation tip opens a new automation when its
  blueprint is imported already (importing it twice was a dead end); a
  watch's "Open in Home Assistant" opens the watch, not its monitor; with
  two organizations, Home health's links open the one with the watches.
- **Repairs and notifications link inside Home Assistant.** "Integration
  isn't starting" opens that very integration entry; the "sensors gone"
  notification opens Settings › Repairs directly; the Zigbee2MQTT link is
  offered only when the add-on is installed; the alerting link respects
  your own WatchFor server.

## 0.6.4 — 2026-12-18

### Changed

- **Ignored & paused is a line in Home health, not a card of its own.**
  The WatchFor dashboard no longer has a separate "Ignored & paused" card.
  Home health's footer says "7 ignored or paused · Review" (hidden when
  nothing is), and Review opens a dialog with the same rows and actions as
  before: Waiting for a sensor (Choose sensors), Paused in WatchFor
  (Resume), Ignored for good (Count it again) and Ignored until back online
  (Stop ignoring). The tiles still say "Waiting for a sensor".
- **A device known only by its address reads "Unnamed device (0xa4c1…)".**
  The full address is in its tooltip.

### Fixed

- **WatchFor still showed the old version after an update.** It learns the
  integration's and Home Assistant's versions when Home Assistant registers
  the home, which a home already set up didn't do again at a start. A start
  with another version than the one WatchFor was last told tells it again
  (nothing else changes: the home's name and WatchFor's own settings stay).
- **A planned restart opened a System health incident for a minute.** A
  repair from before the restart came back before its integration loaded
  and cleared it, and counted at once. Nothing in System health counts in
  the first minutes after a start now; what is still there afterwards does.
- **The dashboard's counts disagreed.** "38 up" next to "all 39 monitors
  up", and "5 of 6 OK" next to "6 watches · all OK": a monitor or watch not
  checked yet was counted as fine. They are counted apart now and named, in
  the headline and on the tiles: "1 waiting for first check (Shop API)".
  A watch waiting for a sensor was also called "waiting for first check";
  it says "waiting for a sensor: Smoke, gas or CO alarm" now, and a watch
  paused in WatchFor counts as paused.

## 0.6.3 — 2026-12-18

### Fixed

- **"WatchFor monitor for … was deleted" right after the home took over.**
  Two watches without sensors (Smoke, gas or CO alarm; Door or window left
  open) raised it in Repairs, offering to create the monitor again or
  remove the watch, both wrong. The home's claim retires the monitors per
  watch (it doesn't delete them), and WatchFor's API answers "not found"
  for a retired monitor; a watch waiting for a sensor reads its monitor
  instead of reporting, so it took that for a deletion. A watch the home
  reports never raises it now, one raised before goes at the next start
  (and when the home takes over), and its fix only says there is nothing
  to do.

## 0.6.2 — 2026-12-18

### Changed

- **A watch's problem reads like a sentence.** "Bathroom leak sensor: wet"
  instead of "Problems (1): Bathroom leak sensor Water leak: Wet": each
  sensor by its device's name (its own full name when two are on one
  device, it has no device or you renamed it), and the state as Home
  Assistant words it, in lowercase. Several sensors are listed as
  "Bathroom leak sensor: wet · Kitchen leak sensor: wet", as many as fit,
  then "+3 more". Private mode is unchanged (counts only).
- **Device health and batteries read the same way.** "Hallway motion:
  offline" and "Hallway motion: 15 %" instead of "Offline devices (1): …"
  and "Low batteries (1): Hallway motion 15 %", with the same budget and
  "+N more"; a watch's numbers, silent and unreachable sensors too
  ("Freezer: -5 °C", "Door: silent since 14:02", "Leak sensor: can't
  report (since 14:02)").

## 0.6.1 — 2026-12-18

### Fixed

- **Alerts were held for 15 minutes after the upgrade to 0.6.0.** The short
  "Home Assistant restart" window that 0.5 opens when Home Assistant stops
  covered the old monitors per watch, and 0.6.0 only removed windows over
  the home itself, so the window stayed and held every home alert until
  it ran out. It now goes as soon as the old monitors become the home.
- **Battery alerts closed and opened again at every restart.** At start-up
  the integrations behind the batteries (Zigbee2MQTT over MQTT, ZHA …)
  often load after WatchFor; their batteries counted as "fine" until then,
  which closed an open low-battery alert, and a minute later it opened
  again. Until they report after a start, devices and batteries now count
  as "not known yet", and nothing closes.
- **Adding the integration again could leave the home paused, while setup
  said it reports.** When WatchFor refuses to resume a home that was paused
  on removal, setup now says the home is paused (and how to resume it),
  and Repairs keeps saying so.
- **A busy WatchFor looked like "no homes".** A "too many requests" answer
  during setup now asks you to submit again instead of setting up a
  monitor per watch, and later registrations wait as WatchFor says.
- **A restart could lose its maintenance window.** When the home's
  registration answered while Home Assistant was stopping, the window just
  opened for the restart was removed and the restart could alert. Nothing
  is undone while Home Assistant stops now; the next start finishes the
  switch to the home.
- **An integration that never came back after a restart counted as fine.**
  When an integration that ran in the last week (ZHA, a cloud service …)
  keeps failing to start for the "gone after" time (15 minutes by
  default), its devices now count as offline ("Zigbee Home Automation
  isn't running (12 devices can't report)"), and its batteries as "not
  known" (or their last level), never as fine. Before, a 15 % battery could
  read as OK for hours. The line says what to do ("Moved them to another
  integration? Disable or delete ZHA in Settings › Devices & services"),
  WatchFor links the integration's page, and Repairs offers **Stop watching
  ZHA's devices** (undo under Configure); the issue goes by itself once ZHA
  runs again. Where an integration has one entry per device (Shelly,
  ESPHome, Hue, Sonos), only the failing device's entry counts ("Shelly ·
  Garage plug hasn't started since 19:19 (1 device can't report). Removed
  it? Delete this entry in Settings › Devices & services"), and **Stop
  watching** leaves out only that device. An entry left behind after a move
  (ZHA to Zigbee2MQTT) that hasn't run for a week is still ignored, and a
  short retry raises nothing.
- **Restart windows over more than this install's monitors stay.** Only a
  "Home Assistant restart" window over this install's monitors alone is
  removed; one that also covers, say, your router is yours too.
- **Right after the upgrade, home alerts were still held for about 90
  seconds.** WatchFor lists a maintenance window that has just begun as
  "upcoming" for up to a minute, so the 0.5 restart window was missed when
  the home took over and only removed later. Upcoming windows of ours are
  removed too now, at once.
- **The card said "waiting for the first report" for up to a minute after
  it.** After setup or a resume, Home Assistant asks for the home's state
  again a few seconds after the first report, and shows "active".
- **A second, identical report could follow the first.** A watch judged
  while a report was on its way counted as news; it is compared with that
  report now.
- **"End maintenance" with no window ID ended other installs' windows.** It
  now ends only maintenance Home Assistant started for this install: over
  its monitors, or by the "home-assistant" tag under its name. Not any
  window named "Home · …" or with the same note, and not one you planned
  in WatchFor.
- **Private mode left some names behind.** The from-outside checks are read
  from WatchFor before renaming (and one that can't be read is tried
  again); monitors kept or paused when their watch was removed, and the
  old monitors per watch a home keeps for history, are renamed too (one
  WatchFor won't rename any more, or has deleted, is left alone).

### Changed

- **Battery news goes at once.** A battery that falls to (or recovers from)
  low or critical is reported within seconds, not at the next minute.
- **Private mode keeps your address out of WatchFor.** The home is called
  "Home" there (registration, reports, the restart window), not Home
  Assistant's location name, which is often an address and is part of
  every alert's title. Without a WatchFor home too: the monitors this
  install made are renamed "Home · Water leak", "Home · Watch 3" … when
  private mode is turned on, and get their names back when it is off.

## 0.6.0 — not released on its own (shipped in 0.6.1, 2026-12-18)

### Changed

- **One home, one channel.** Every watch had its own WatchFor monitor, with
  its own token, timer and incidents. A home with eight watches was eight
  monitors, and if Home Assistant went offline, all eight said "missed".
  When WatchFor offers homes for your organization, Home Assistant now
  reports as **one home**. A short "still here" ping goes out on the period
  WatchFor sets for your plan. One report carries every watch's verdict: a
  few seconds after a change, and every 10 minutes. WatchFor gives each
  watch its own alert ("Home · Water leak") and raises one "Home Assistant
  unreachable" alert when the pings stop, not eight "missed" ones. Leak and
  smoke changes jump the queue. When WatchFor asks Home Assistant to slow
  down, only the newest report is kept, so nothing is lost.
- **Upgrading groups what you already have.** Your "Home Assistant online"
  monitor becomes the home (same link, uptime and incidents), and each
  watch's monitor is linked to its check. Until WatchFor confirms the home
  is active, the watches keep reporting to their own monitors exactly as in
  0.5. A waiting or refused grouping never leaves a watch looking silent,
  and Repairs explains a refusal in plain words. Your silence limit and how
  loud removed sensors alert move to WatchFor with the grouping; from then
  on they are set in *WatchFor › Home › Alerting* (the options link there).
  Organizations without homes see no change. If the home is removed in
  WatchFor, the monitors per watch come back and Repairs offers to group
  them again. A home switched off in WatchFor for a while keeps reporting.
- **Device health is three alerts.** Offline devices, low batteries and
  critical batteries are now separate. You can route a dying smoke-alarm
  battery differently from a remote at 18 %.
- **"Happens by" deadlines are judged in Home Assistant.** In a WatchFor
  home, a deadline that passes while Home Assistant runs is a problem until
  the event happens. This survives restarts.

### Added

- **Two battery levels.** Low is now *at or below* 20 % (before: below
  20 %, so a battery at exactly 20 % now counts as low). The new critical
  level is at or below 5 %, or 10 % for a battery in a leak, smoke or door
  sensor that a Safety watch covers. You can change both under *Configure ›
  Advanced settings*. A "battery low" sensor without a percentage shows as
  low, or critical in a Safety sensor.
- **Private mode.** Setup asks whether WatchFor may know your sensors'
  names. In private mode only verdicts and counts leave your home: no
  sensor, device or room names, no entity ids, no battery percentages, and
  your first leak, smoke/gas/CO and door/window watch keep generic names
  ("Water leak"), the others are called "Watch 1", "Watch 2" … An alert
  then says "Water leak · 1 sensor reports a problem". Off unless you
  choose it; change it under *Configure › Advanced settings* (the checks
  are renamed, not made again).
- **Setup shows what's watched.** After *Start monitoring*, an *Almost done*
  step lists what is watched ("1 leak sensor, 1 door/window sensor") and
  who would get an alert; if nobody would, it says so first and one click
  picks email. It also sends a test alert, connects Telegram or installs
  the WatchFor app. *Finish setup* links to the home in WatchFor. Closing
  the step instead removes the home it made.
- **No free home on your plan?** Setup then gives each watch its own
  monitor, as before, and they become one home by themselves once a home
  is free.
- **A paused home says so.** A home paused in WatchFor gets a note in
  Repairs. Adding the integration again after removing it with *pause*
  resumes the home.
- **New safety sensors are watched by themselves.** A leak, smoke/gas/CO or
  door sensor paired after setup joins the Safety watch of its kind. If you
  prefer, Repairs can ask first (*Configure › When sensors disappear*).

### Privacy

- PRIVACY.md lists what the home report adds: a hash of Home Assistant's
  instance id, the Home Assistant version, time zone and language. For each
  watch it adds its status, summary and when a short-lived problem started
  and cleared. For batteries it adds the percentage, the level and whether
  a Safety watch covers the device. Values, units and limits are no longer
  sent, except a battery's percentage. It also lists what private mode
  leaves out.
- Removing the integration with *pause* chosen pauses the home in WatchFor
  instead of deleting it.

## 0.5.2 — 2026-12-14

### Fixed

- **A device with an unusual identifier could silently stop WatchFor's
  checks.** 0.5.1 fixed the start-up crash for removed devices, but the
  same reading was used for devices still in Home Assistant: a watched
  sensor on such a device, or one next to a removed sensor, stopped the
  checks from sending their pings, so WatchFor could report them as
  missed. Unusual identifiers and unique ids (also numbers instead of
  text) are now skipped everywhere.
- **No more deprecation warning about `deleted_devices`.** WatchFor no
  longer reads Home Assistant's list of removed devices (it only added a
  remembered device name for sensors removed before 0.5.0).

## 0.5.1 — 2026-12-14

### Fixed

- **WatchFor didn't start after updating to 0.5.0 on some homes.** While
  remembering sensors that were removed before 0.5.0, the integration read
  Home Assistant's list of removed devices. One removed device with an
  unusual identifier stopped the whole integration from starting ("Error
  setting up entry WatchFor"). Such entries are now skipped, and a problem
  while remembering a removed sensor never stops WatchFor from starting.
  Update and restart Home Assistant; nothing else is needed.

## 0.5.0 — 2026-12-14

### Fixed

- **A watch said "all OK" about sensors that were gone.** After a move from
  ZHA to Zigbee2MQTT, watches over the old sensors reported "1 watched, all
  OK" for hours, and sent that to WatchFor. The 15 minutes a sensor had to
  be gone before it counted started over at every reload (any change from
  the dashboard, any options change) and every restart, and meanwhile a
  sensor that wasn't there counted as checked. Now the clock is kept across
  reloads and restarts, and a sensor Home Assistant doesn't have is never
  counted as OK: the watch says "Not in Home Assistant right now" and sends
  nothing until it is back or counted as gone. The same for watches judged
  by WatchFor's sensor groups, which also no longer send gone sensors as
  offline members.
- **Turning an integration off doesn't silence a watch.** A sensor whose
  integration (or its device) is switched off can't report; that stays a
  problem ("ZHA is turned off") and never reports "OK", also in a watch over
  an area, device, label or integration (Home Assistant leaves such sensors
  out of those, so the watch remembers them). Only a sensor you turned off
  yourself is left out quietly.
- **A watch never says "OK" about a sensor that can't report.** While a
  sensor is unavailable for less than 15 minutes the watch waits; it
  reports neither a problem nor "OK" for it. That note ("Can't report right
  now") is shown on the card only, so a sensor that drops out for a minute
  now and then never sends WatchFor a new report, and a watch whose only
  sensor drops out keeps showing its last state instead of flickering to
  unknown.
- **A watch over an area, device, label or integration never says "nothing
  to check" when its sensors were deleted.** Once everything it covered is
  gone from Home Assistant, it works like a watch whose named sensors are
  gone: an open incident is closed with "removed from Home Assistant", then
  the to-do (or the wait) follows, and Repairs says the area is empty. It
  stops waiting by itself once the area or device has a sensor again.
- **Nothing is sent to a paused monitor.** A watch whose WatchFor monitor is
  paused (by you, or by Home Assistant while the watch waits for a sensor)
  sends no report of any kind until the monitor is resumed. The monitor's
  status is read from WatchFor.
- **Deleted devices leave the ignore lists.** A device or entity deleted
  from Home Assistant drops out of *Ignored*, *until back online* and *Count
  it anyway* by itself.

### Changed

- **A sensor that can't report is a problem in every custom watch.** A watch
  now reports a problem at its own severity when one of its sensors has
  been unavailable for 15 minutes or more (never longer, whatever the
  watch's own "for"), with the integration that isn't running; a reload
  doesn't start the 15 minutes over. Before, a "state is
  on" watch (water leak, smoke, door) treated an unavailable sensor as
  fine. Not in the first 15 minutes after a restart, and not while a
  Zigbee2MQTT restart started from WatchFor is under way.

### Added

- **When a sensor disappears, you're told what happened and what to do.**
  "Water leak detector is no longer in Home Assistant (deleted, renamed or
  re-paired). WatchFor stopped checking it." A renamed entity is followed by
  itself. A sensor that is still there but unavailable for 15 minutes is a
  problem, with the integration that isn't running ("Zigbee2MQTT isn't
  running"); a sensor you turned off is not an alarm.
- **The same three fixes everywhere a gone sensor shows**: on the watch in
  the dashboard, in *Needs attention*, in *Repairs* (a **Fix** button, one
  issue per watch) and in *Configure › Edit or remove watches*.
  **Replace…** offers sensors of the same kind, the best match first: the
  same Zigbee device re-paired under another integration, or a Wi-Fi device
  re-added, is one click. **Remove from this watch.** **Wait for a sensor**
  keeps the watch quiet with its WatchFor monitor paused and its history
  kept, and resumes when a sensor is picked; an empty watch can exist this
  way.
- **A move is one issue.** Three or more sensors of one integration gone
  together give a single Repairs issue ("12 sensors from ZHA are gone.
  Moved to Zigbee2MQTT?") that matches them by their Zigbee address and
  fixes them in one step.
- **When sensors disappear** (*Configure*): every sensor of a watch gone →
  a warning incident (default), a critical incident, or a Home Assistant
  notification only; some gone → a notice (default) or a warning incident;
  a waiting watch that sees the same device again → ask (default) or use
  it. A watch can set its own choice (*Critical* for your only smoke
  detector). The incident works as a to-do: one incident, open until you
  replace the sensor, remove it or let the watch wait. Resolving it in
  WatchFor counts as "wait for a sensor" (once WatchFor confirms it is
  resolved, not merely gone from the open list): the watch waits quietly
  with its monitor paused, and no new incident opens. With "notification only" the
  watch waits at once, with one notification and one Repairs issue. A
  warning incident doesn't count against uptime; no gone sensor is ever
  announced on a speaker or flashes the lights (the `watchfor_incident`
  event carries `cause: sensors_gone`, and the blueprints skip it). A real
  problem never folds into a gone-sensors incident: that one is closed
  first. Reports carry `cause: sensors_gone`, the requested severity and
  the Repairs link.
- **Watches from before 0.5.0** whose sensors were already deleted get
  their names and Zigbee addresses back from what Home Assistant's registry
  keeps, so a move from ZHA to Zigbee2MQTT is matched by address there too.
  The one-click suggestion needs the same device or clearly alike names; a
  sensor that is merely new is only offered in Replace…. A kind guessed
  from an old entity ID only words the message; it never narrows the
  offers and is never sent to WatchFor.
- **The very sensor back.** A watch waiting for a sensor that comes back
  under its old entity ID (re-paired with the same address) offers it
  first ("Water leak 2 is back in Home Assistant"), or takes it with *Use
  it automatically*.
- **Removing a waiting watch says what happens to its monitor**: delete it,
  or keep it paused with its history.
- **Ignored & paused**: a card below *Needs attention* lists everything
  silenced (muted until back online, ignored for good, waiting for a sensor,
  paused in WatchFor) with since when and one action each, and *Needs
  attention* reminds you once when something has been silenced for 30 days,
  or a muted device is still offline after 7.
- **Zigbee2MQTT Availability tip.** With Availability off, a dead battery
  sensor never turns unavailable and looks OK for good. When it's off and
  you have such a sensor from Zigbee2MQTT, a calm tip (and a Repairs issue)
  offers to turn it on, only when you click it; Zigbee2MQTT then needs a
  restart, which WatchFor treats as planned (no alert, no announcement).
  Only the answers to its own two requests are listened to.
- **A deleted monitor's repair can remove the watch** instead of creating
  the monitor again.

## 0.4.6 — 2026-12-13

### Fixed

- **Home health's footer no longer breaks off one link.** On a two-column
  dashboard "Edit watches" wrapped alone onto a second line below "Watching
  5 of 7 integrations · Change · Add a watch". The scope stays on the left
  and the two links stay together on the right: one line where it fits,
  otherwise the pair moves below as a group.

## 0.4.5 — 2026-12-13

### Added

- **"Needs attention" says more when all is clear.** It was mostly empty
  space next to Home health. Under "All clear" it now shows what's **coming
  up** (certificates expiring within 30 days, domains within 60, WatchFor
  maintenance windows in the next two weeks; three at most, soonest first),
  what happened **recently** (the last incident WatchFor resolved, and when
  the last backup was) and **one tip** for something your home doesn't use
  yet: flash the lights or speak on a speaker when a monitor goes down (via
  Home Assistant's blueprint import), get warned about low batteries, or
  turn on sensor groups when WatchFor offers them. Tips are for
  administrators; the ✕ hides one for good, on every device. Each part is
  hidden when it has nothing; with problems the card is as before. Only
  data the integration already reads: no extra requests.
- **Count a TV anyway.** A TV, speaker or console that "Don't count TVs,
  speakers and consoles" leaves out can be counted as offline again, one
  device at a time ("Count it anyway", with Undo).

### Changed

- **"Needs attention" and "Home health" side by side are the same height**
  (stacked on a phone, each keeps its own).
- **A monitor isn't "down" on the dashboard for a check nobody
  confirmed.** As the Status entity in 0.4.4: down or degraded only while
  WatchFor has an incident open; the monitor's detail says "Last check
  failed, not confirmed from other locations: no incident".

### Fixed

- **"Ignored: 2" while the list showed one device.** The chip also counted
  the TV that the TVs-and-speakers switch leaves out, which the list didn't
  show. It now reads "Ignored: 1 · Not counted: 1", and the list it opens
  ("Ignored or not counted") shows every one with its reason: excluded by
  you, until back online / replaced, or TV, not counted. "Include again" and
  "Count it anyway" there have an inline Undo.

## 0.4.4 — 2026-12-13

### Fixed

- **A monitor's Status no longer shows Problem for a check nobody
  confirmed.** One failed check from one location flipped the Status entity
  to Problem for a minute although WatchFor opened no incident, sent no
  notification and counted no downtime. Status now shows Problem only while
  WatchFor has an open incident for the monitor; a failed check that isn't
  confirmed keeps it OK and sets the attribute `last_check_failed`. The
  `watchfor_incident` events and the "WatchFor status" sensor (the last
  check's result) are unchanged.

### Added

- **The cause in Home Assistant's history.** While an incident is open, the
  Status entity carries its `reason` (one line), `incident_id`,
  `incident_url`, `since`, `severity` and the failing `locations`; they
  clear when it resolves, and `last_incident_*` keeps the latest resolved
  one (until Home Assistant restarts). No extra requests: it comes from the
  data the integration already reads.

## 0.4.3 — 2026-12-13

### Fixed

- **A watch no longer says OK about entities that are gone.** If an entity
  you watch was removed or renamed (a moved Zigbee device, a reinstalled
  integration), the watch kept checking nothing and still said OK. Now an
  entity that has been gone for 15 minutes on end (or the watch's own "for",
  if longer; never in the first 15 minutes after a start) is named on the
  watch: "No longer in Home Assistant (1): …". If other entities are left,
  the watch keeps judging them and only adds that note; if none is left, the
  watch is blind and reports a problem to WatchFor at its own severity.
  Either way a repair names the watch and the entities, and the card lists
  them. Pick the entities again in *Configure › Edit or remove watches* and
  it clears. A device that is re-paired or an entity that is reloaded comes
  back within moments and isn't reported.
- **Sensor groups keep a sensor's class and name.** An unavailable or
  restored sensor already kept its class from the entity registry; now the
  name also falls back to the device's name (instead of the entity id), and
  for an entity removed from Home Assistant the class and name you had set
  on it are still used.

## 0.4.2 — 2026-12-13

### Fixed

- **The online monitor is fitted once per plan, not again and again.** When
  WatchFor wanted a longer heartbeat period than the plan advertised, the
  integration set it back every hour and on every reload. It now remembers
  the plan minimum it fitted for and changes the period only when that
  changes. A new plan is noticed when it is read, even if no monitor changed.
- **Changing "Alert when Home Assistant is silent for" reaches WatchFor.**
  The online monitor's grace followed the setting only when the monitor was
  created; now a change is written at once (one change, the period kept).

## 0.4.1 — 2026-12-13

### Fixed

- **"This Home Assistant is online" works on the Free plan** (reported in
  #17). The online watch asked WatchFor for a heartbeat every minute, which
  the Free plan doesn't allow ("Check interval must be at least 3 min"), so
  the watch was never created and a repair stayed open. It now uses the
  plan's shortest heartbeat period (a minute on paid plans, 3 minutes on
  Free) and keeps the silence you chose: on Free it still alerts after about
  5 minutes without contact (3 min + 2 min grace). If WatchFor refuses a
  period anyway, the integration retries once with the minimum WatchFor
  names, and the repair clears once the watch exists. After an upgrade or a
  downgrade the period follows the plan (one change, only when it differs).
  *Configure › Advanced settings* shows after how long WatchFor alerts.

## 0.4.0 — 2026-12-13

### New

- **Sensor groups: WatchFor judges your sensors.** When sensor groups are
  switched on in WatchFor for a watch's monitor, that watch stops judging in
  Home Assistant and sends its sensors' values instead (`watchfor.report/v2`);
  WatchFor judges them with its groups (water leak, smoke, gas and CO,
  batteries, offline devices, temperature …). Nothing changes until WatchFor
  offers it for your organization and someone switches it on for a monitor;
  every other watch keeps its reports exactly as before. Sent:
  - a full snapshot when it starts and every 5 minutes (or your plan's
    minimum), cut into reports of at most 9,800 bytes that WatchFor puts back
    together (`batch` with `part`, `parts` and `offset`), leak and smoke
    sensors first;
  - changes in between: leak, smoke, gas and CO within 2 seconds, whatever
    went before; doors, windows and devices going offline or coming back
    within 30 seconds (at most 6 a minute); numbers wait for the next
    snapshot;
  - never more than 28 reports in any minute (WatchFor judges 30), the last 3
    kept for leak, smoke, gas and CO; a very large home's snapshot waits
    for room.
- **Only whole watches.** A watch qualifies only when everything it watches
  is a sensor or binary sensor. One that also covers a lock, a switch, a
  climate, a person or a place stays judged in Home Assistant (otherwise that
  part would be judged by nobody) and says so: "Not eligible for WatchFor
  sensor groups: contains lock.front_door".
- **What leaves your home, per sensor:** name, entity ID, area, type, value or
  state, unit and when it changed — only for the watch's sensors and binary
  sensors. *Configure › Advanced settings › Send entity IDs with sensor
  values* (on by default) can keep the entity IDs at home; then only the
  opaque key goes.
  Motion, occupancy, presence and every kind without a value worth sending
  (energy, sound, …) only say whether they are online. People, phones, zones
  and location sensors are never sent, not even when picked one by one.
  Attributes are never sent. Sensor keys are opaque (a hash with a random
  value that stays in Home Assistant), so WatchFor's per-sensor rules survive
  renames and keys from two homes can't be matched.
- **Configure › Sensor groups: judged by WatchFor** (shown once WatchFor has
  them on for a watch) lists those watches, the sensors each one sends and a
  link to its rules in WatchFor; *Edit or remove watches* says "Sensor groups:
  judged by WatchFor" for them. The watch's details in the dashboard say the
  same, with the list of sensors (each opens in Home Assistant) and *Rules in
  WatchFor*.

### Changed

- Watch reports (`watchfor.report/v1`) tell WatchFor whether the watch could
  send values (`source.values_capable`) and which Home Assistant they come
  from (`source.instance`, the same short hash as the `ha-…` tag). Older
  WatchFor servers ignore both.
- Home Assistant reads each watch monitor's page every 5 minutes while
  WatchFor offers sensor groups, and one monitor every 15 minutes while it
  doesn't — at most 3 extra requests a minute, none while the API's rate
  limit runs low.

### Safe by default

- Values go out only while WatchFor's answer is at most 30 minutes old. When
  it switches sensor groups off, stops offering them or can't be asked for
  30 minutes, the watch judges in Home Assistant again within one read (≤ 5
  minutes) and sends its report at once.
- If WatchFor refuses the values (an HTTP 4xx), the watch judges in Home
  Assistant for 15 minutes (doubling up to 2 hours) and the log says so once.
  A deleted monitor raises the usual repair.
- After a restart the last answer stands, so a watch WatchFor judges never
  starts with an old-style report (that could open a needless "Run failed").
  Devices coming back during the restart grace ride on the next snapshot.
- Diagnostics show counts per watch (sensors, snapshots, chunks, bytes) and
  never the salt, names, ids or keys.

### Known limitations

- When Home Assistant can't reach the WatchFor API for 30 minutes while its
  pings still arrive, it stops sending values and judges the watch itself
  again. If WatchFor already has a group incident open for those sensors, a
  "Run Failed" incident for the same problem can open next to it.

## 0.3.3 — 2026-12-13

### Changed

- **TVs, speakers and consoles that are switched off no longer count as
  offline — by default.** A TV turned off at night raised a Device health
  incident. Now they are left out unless you turn the switch off (*Configure ›
  Device health and Zigbee*, or the dashboard's Device health settings); if
  you turned it off, it stays off. They are still listed in Device health's
  details: "TV — probably switched off · not counted". "Ignored: N" counts
  only the ones it leaves out right now.

## 0.3.2 — 2026-12-12

### New

- **Ignore, right on the problem line.** Every Device health line (in *Needs
  attention* and in the details) has an *Ignore* button for admins, with
  choices that fit it, applied at once — no confirmation, because each one
  can be undone:
  - an offline device: *Stop checking this device*, *Ignore until it's back
    online* (it is checked again by itself once it has been back for 5
    minutes), or *Stop checking all <integration> devices* when there are
    more;
  - a low battery: *Alert only below N %* (for all batteries, when a lower
    step would help), *Ignore until the battery is replaced* (checked again
    once it is well above the threshold), or *Stop checking this battery*.

  The line then reads "Kitchen plug — not checked any more · Undo" for a few
  seconds and slides away; when it was the last problem, the card turns
  green. Undo takes back only that one change: it never undoes a later
  Ignore, and a setting changed since stays as it is (it says so).
- **TVs and speakers that are switched off.** A device whose entities are a
  media player or remote and whose model, maker, name or integration says TV,
  speaker or console reads "TV — probably switched off", and *Ignore* leads
  with *Stop checking TVs, speakers and consoles* (one switch in the settings)
  or *Only this TV*. Nothing changes unless you choose it.
- **Device health settings in the dashboard** also have *Count as offline
  after* (5–60 minutes), the TVs, speakers and consoles switch, and the list of what is
  ignored until back online or replaced, each with *Include again*. The
  details show "Ignored: N", which opens them.
- **Acknowledge and Resolve explain themselves** in a tooltip: "I'm on it:
  stops repeat notifications, the incident stays open" and "Close the
  incident now; if the problem continues, WatchFor opens a new one".
- **German, Dutch, French, Polish, Spanish and Portuguese.** Set-up, options,
  Repairs, entity names, device triggers, the dashboard and cards, rule
  previews and the alert reasons sent to WatchFor now follow Home Assistant's
  language in these languages too (Portuguese in both of Home Assistant's
  variants: Portugal and Brazil). They use Home Assistant's own words for its
  menus and buttons, and the smart search understands each language's status
  words and its words for watches, servers and devices. Any other language
  still shows English.
- **A smaller card download.** `watchfor-card.js.gz` ships next to the card:
  Home Assistant sends it to browsers that accept gzip, about 114 KB instead
  of 409 KB.

### Fixed

- **"Stop checking Mi 10's battery" left out the whole phone.** The one-click
  after Resolve excluded the device, so its offline check went too. It now
  leaves out only the battery, as it says.
- **Batteries keep their last known level across a restart.** A sleepy
  sensor that hadn't reported yet after a restart dropped out of the low
  battery list (closing and reopening its incident); its last level, up to a
  week old, now stands in.
- **Pending updates keep their age across a restart.** System health counted
  "waiting for more than 14 days" from Home Assistant's last restart; when an
  update first showed up is now remembered.
- **Names fit in a narrow Needs attention panel.** With an incident's chip
  and buttons the name shrank to "Dev…"; the chip and buttons now go on their
  own line when the panel is narrow.
- **"Device health settings"** instead of "Change device health", which read
  like changing the devices' health.
- **A restart never silences a watch for long.** With long thresholds (devices
  offline for an hour or more before they count, or a long restart grace) and
  one battery not reported yet, device health and System health could send
  nothing for over an hour after a restart, and WatchFor marked the watch as
  no longer reporting. The quiet period after a restart now ends after 45
  minutes at most, and meanwhile the watch repeats its last report every 10
  minutes.
- **Incident reasons never show raw JSON.** A structured report without a
  summary now shows no reason instead of the raw report.
- **Fewer requests for incident titles.** The details of a monitor read its
  incident list once a minute for all ranges (24 h, 7 d, 30 d), within the
  same per-minute budget as the history.
- **Daily deadlines with several targets say what the rule does.** "Alert me
  if none of the 3 entities has changed by 07:00 every day" — any one of them
  is enough. Before, the preview read "if any of 3 entities has not changed",
  the opposite.
- **The card picker suggests the WatchFor cards in every language.** It
  recognised WatchFor's organization and monitor devices by their English
  model name, so in Lithuanian it never suggested them.
- **Panel headers fit on phones.** At 390 px the *Monitors* and *Servers*
  headers (their count and *Choose what's shown*) ran over the title and made
  the page scroll sideways. They now wrap below the title when there isn't
  room.
- **Automate… names the new automation in your language** ("Wanneer Website
  offline gaat"), not "Website: offline gaat".
- **Durations and numbers in your language** in the dashboard ("3 Std. 5
  Min.", "2 j", "4,9 KB").
- **Latest check shows LCP, CLS, INP and TBT as acronyms**, with the full name
  as a tooltip; the long names took three lines in a cell.
- **Long names on buttons wrap on phones** ("Stop checking …" after Resolve,
  "Stop watching Zigbee Home Automation" in the abandoned-integration
  suggestion) instead of making the page scroll sideways.
- **Device trigger hints fit conditions too:** "When this many days or fewer
  are left" instead of "Fires when…".
- **Smaller wording fixes:** "Updates waiting for more than 1 day" (not "1
  days"); the abandoned-integration suggestion leaves out "(since …)" when the
  time is unknown instead of printing "offline , for"; a schedule preview with
  nothing picked yet reads "any of the selected entities (none match yet)";
  the *Monitors* tile no longer says "1 monitors"; the Lithuanian headline no
  longer shows two colons ("Reikia dėmesio: 1: Shop").
- **Smart search:** typing "constructor" or "toString" no longer counts as a
  status filter.

## 0.3.1 — 2026-12-12

### Fixed

- **Warnings are amber, not red.** A low battery, a door left open or a
  backup problem turned the headline, the Home health tile and the incident
  red, as if something were down. Colours now follow how WatchFor alerts: red
  for a monitor that is down, Home Assistant offline, a watch set to critical
  or a critical incident nobody acknowledged; amber for warnings.
- **After Resolve, the dashboard says why the problem is still there.**
  Resolving an incident while Home Assistant still reported the problem left
  "1 problem" with no open incident and no explanation. The row and the
  headline now say "Incident resolved · Home Assistant still reports this
  problem — WatchFor opens a new incident if it continues", with the fix next
  to it: "Stop checking Mi 10's battery" when one device is the cause,
  otherwise "Change battery watch" or "Change device health".
- **"Recovering" while WatchFor closes an incident.** Between Home Assistant
  reporting OK and WatchFor closing the incident, the dashboard showed an
  amber "needs attention" with the OK summary as the incident's reason. It now
  shows "Recovering — last report OK, WatchFor is closing the incident" in
  green and keeps the reason that opened the incident. If the incident is
  still open five minutes later, it needs attention again.
- **Incident reasons are one line.** For Home health incidents the
  `watchfor_incident` event's `reason` and `detected`, and the dashboard,
  carried the raw report (JSON); they now carry its summary, e.g. "Low
  batteries (1): Mi 10 1 %".
- **No false System health incident after an update.** Updating an
  integration from the Marketplace (or HACS) raises a "Restart required"
  repair, and System health reported it as an open repair: a
  not-acknowledged incident after every update, WatchFor's own included.
  Restart-required notices no longer count. Other repairs count once they
  have been open for 10 minutes (reloads raise and clear some within
  seconds). After a restart, repairs raised and integrations failing during
  start-up count once the restart grace (15 minutes) is over; until then the
  watch sends nothing, so an open incident is not closed and reopened.
- **Recent incidents in a monitor's details say what happened.** Every row
  read "Incident". Each now shows the alert rule (e.g. "Ping (Africa)"), why
  it opened, critical or warning, and a link to it in WatchFor.
- **A restart no longer closes and reopens an incident.** After Home
  Assistant starts, devices come back one by one, and device health reported
  OK before an offline device counted as offline again: the open incident
  closed, and a new one opened 15 minutes later. While devices are still
  coming back during the restart grace, device health now sends nothing.
- **No report from old settings.** Between saving new settings and the
  integration reloading, a queued or scheduled report could still go out
  evaluated with the old ones. Nothing is sent until the reload (30 seconds
  at most).

## 0.3.0 — 2026-12-12

### New

- **Device triggers, conditions and actions** in Home Assistant's automation
  editor:
  - Monitor triggers: went down, recovered, certificate or domain expires
    within N days, incident opened / acknowledged / resolved.
  - Monitor conditions: is down, is up, certificate or domain < N days, has
    an open incident.
  - Monitor actions: check now, pause, resume, acknowledge the open incident,
    start maintenance.
  - Servers: went offline / came back online and disk above N % (triggers and
    conditions).
  - Home health watches (on the WatchFor device): reports a problem / OK again
    (triggers and conditions).
  - "Went down", "recovered", "offline" and the watch triggers take an
    optional *for at least*.
  - "Went down" and "reports a problem" fire once per outage, not again when
    the integration reloads or an update fails while it lasts.
  - They work from Home Assistant's own entities and events: no extra
    requests to WatchFor.
- **Automate…** in the dashboard's detail dialog (admins): pick "goes down",
  "certificate has 14 days or fewer left", "disk use goes above 90 %"… and
  Home Assistant's automation editor opens with that trigger filled in. If
  the editor can't be opened that way, it goes to the device page, which
  lists the same triggers. Only triggers Home Assistant has are offered (a
  disabled sensor's are left out).
- Two blueprints:
  - **Certificate or domain expiring soon**: a daily reminder with the list,
    already expired ones included.
  - **Monitor down → run actions**: down (optionally after N minutes) and
    recovered actions; the recovered ones run only after the down ones did.
  - Both have import buttons in the README.
- **Latest check** in the detail dialog: the two to four numbers the WatchFor
  monitor page shows first, for each of the 35 monitor types (e.g. LCP, CLS,
  TBT and Performance for browser monitors; issuer, protocol and TLS grade
  for SSL; players and ping for game servers). They are read once when you
  open the dialog and cached for a minute — no new polling — and only those
  numbers leave the integration (never configuration or ping URLs).
- Browser and Playwright tiles say "run 19 s" instead of a bare "19 s",
  which read like a slow page.
- The card payload adds `device_id` for monitors and servers, and `entity_id`
  and `device_id` for watches. The host *Online* sensor carries
  `disk_used_percent` (whole percent, not recorded).

### Fixed

- Device health no longer sends an extra report each time another
  integration retries its setup (an integration stuck retrying could raise
  the reports from 6 to 15 an hour); it reports once that integration is
  loaded, failed or removed.

## 0.2.3 — 2026-12-12

### Fixed

- **Device health reports changes within a minute.** Removing an integration
  or its devices, or disabling or reloading one, now sends a fresh Device
  health report about 45 seconds after the last change (changing WatchFor's
  own options reloads it, which reports at once). Before, "22 devices
  offline" could stay in WatchFor until the next regular report, up to 10
  minutes later. At most one such extra report every 3 minutes.

### New

- Every row in *Certificates & domains* has an *Open in WatchFor* button that
  opens that monitor in WatchFor in a new tab; clicking the row still opens
  its details.
- Monitor tiles and server rows show an *Open in WatchFor* button on hover or
  keyboard focus (on touch screens it's in the details, as before).

## 0.2.2 — 2026-12-12

### New

- **Settings right in the dashboard (admins).**
  - A gear in the headline opens WatchFor settings.
  - Home health shows "Watching 5 of 7 integrations · Change", *Add a watch*
    and *Edit watches*.
  - Monitors and Servers have *Choose what's shown*.
  - A watch's detail has *Edit this watch*; each device in Device health has
    *Open in Home Assistant* and *Exclude from device health*.
  - Device health's integrations, battery level and excluded devices, and the
    monitors and servers shown, change in a small dialog. They use the same
    rules as *Configure*, followed by a reload. Everything else opens
    Home Assistant's page for this WatchFor entry.
  - None of this is shown to people who aren't administrators, and the
    integration refuses the changes for them.
- **"If you no longer use ZHA…"**
  - When most of one integration's devices (5 or more, 80 %+) go offline
    within ten minutes, Device health shows them as **one** row ("Zigbee
    Home Automation: 23 devices offline"). In the dashboard that row expands
    to the devices; the WatchFor report and incident carry the one row.
  - Only when they stay offline for **more than 6 hours** — typically after
    moving from ZHA to Zigbee2MQTT while ZHA is still set up, never during a
    router, Wi-Fi or power outage — a Repairs suggestion, and the same card
    on the dashboard for admins, offer *Stop watching it* (WatchFor's scope
    only, after a confirmation), *Open it* in Home Assistant, or *Keep
    watching* (remembered; *Ask again* in the settings undoes it).
  - Removing or disabling that integration in Home Assistant also clears
    it; WatchFor never removes or disables another integration.

### Changed

- **Device health says what it covers.**
  - *Configure › Device health and Zigbee* now says that the integrations you
    pick decide both **offline devices** and **low batteries**.
  - Batteries have their own list (only integrations also picked for offline
    devices count).
  - A *Quick choice* sets both lists at once: only MQTT (Zigbee2MQTT), none,
    or every integration.
  - New installs leave phones (Mobile App) out of the battery check: a phone
    running low is normal, not device health.
  - Existing setups keep their choices; batteries follow the device list
    until you change it.
- The Device health detail on the dashboard shows "Watching 5 of 7
  integrations for offline devices, 4 for low batteries · Change", and
  *Change* opens the integration's page.

### Fixed

- The "Incident open · Not acknowledged" badge on a Home health tile no longer
  runs out of the tile into the next one on wide screens: it shortens with
  "…" and shows the full text on hover.
- Server CPU / RAM / Disk bars no longer stick out of their row on phones.
- The phone blueprint and the README no longer promise that critical
  incidents always break through Do Not Disturb: that's iPhone only. On
  Android they're sent with high priority and follow Do Not Disturb unless the
  Home Assistant app's notification channel is allowed to override it.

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
