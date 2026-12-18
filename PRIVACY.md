# What leaves your home

WatchFor for Home Assistant is built local-first: Home Assistant decides
everything about your home **inside your home**. WatchFor only learns what it
needs to alert you from outside.

## Sent to WatchFor

| What | When | Example |
|---|---|---|
| A heartbeat ("still here") | every minute (or the period WatchFor sets for your plan), only if *This Home Assistant is online* is on — in a WatchFor home always | an empty request to your private ping URL |
| A short report for each watch (before 0.6.0, or while WatchFor has no homes for your organization) | when it changes and every 10 minutes | summary `Front door: offline`, plus one row per watched sensor or device (see below) |
| One report for the whole home (0.6.0, a WatchFor home) | a few seconds after a change and every 10 minutes | summary `Home · problems (1): Water leak`, plus one block per watch (see "A WatchFor home" below) |
| Your home's registration (0.6.0) | at setup, on upgrade, and when watches are added or removed | a hash of Home Assistant's instance id, the home's name, the Home Assistant and integration versions, time zone, language, the list of watches (key, name, group), whether private mode is on and, on upgrade, your silence limit and how loud removed sensors alert |
| The names of the watches and monitors it creates | at setup and when you add a watch | `Test Home · Water leak` |
| Your home's public address — **only if you tick** *Check if my Home Assistant is reachable from the internet* | once, at setup (and as the target of the HTTPS/certificate checks if you keep them) | `https://ha.example.com` |
| Sensor values for WatchFor's sensor groups — **only for a watch whose WatchFor monitor you switched sensor groups on for**, never in a WatchFor home or in private mode | while sensor groups are on: a full snapshot every 5 minutes (or your plan's minimum, if longer), leak/smoke/gas/CO changes within seconds, other changes within about 30 seconds | `Kitchen leak sensor: wet`, `Freezer: -17.5 °C` (see "Sensor values" below) |

Each report (JSON, `watchfor.report/v1`, at most 10 KB) has a one-line
summary, counts, and rows for the things the watch covers — only things **you
picked**: the entities, devices, areas or labels in a watch; for *Device
health* the devices and batteries of the integrations you keep in scope; for
*System health* pending updates, open repairs and the product names of
integrations that fail to load (e.g. "Philips Hue", never the account name or
e-mail shown on the integration); for *Zigbee coordinator* the bridge or ZHA.
A row holds the name, area, entity id, state or value (and its unit and your
limit), since when, an icon name, the device class and the integration domain.
A sensor removed from Home Assistant is reported with the same fields as
it had (its row says "removed"), and a report about removed sensors also
says so (`cause`), the severity Home Assistant asks for and the generic
Home Assistant Repairs link (`https://my.home-assistant.io/redirect/repairs/`).
Rows for things that are fine are included by default so WatchFor can show
the whole picture; turn off *Configure › Advanced settings › Include healthy
sensors in reports* to send only the problems and the counts. Attributes are
never sent. Nothing else from your home ever leaves it.

### Sensor values (sensor groups, 0.4.0)

Sensor groups are off until you switch them on in WatchFor for a watch's
monitor (its rules in WatchFor). Home Assistant asks WatchFor every few
minutes whether a watch has them on; only then does it send that watch's
sensor **values** (JSON, `watchfor.report/v2`, chunks of at most 9,800
bytes) so that WatchFor's rules judge them, and it stops judging that watch
itself. *Configure › Sensor groups: judged by WatchFor* lists the watches
and the very sensors that are sent. Switch sensor groups off in WatchFor
and Home Assistant goes back to the per-watch report above, within minutes.

- **Sent per sensor:** a key that can't be linked to other homes (a hash of
  a per-install secret and the entity's registry id), the name, the entity
  id (unless *Send entity IDs with sensor values* is off under
  *Configure › Advanced settings*), the area, the domain and device class,
  the value or state and its unit, whether it is online, and when it last
  changed.
- **Only online or not:** motion, occupancy, presence, sound and other
  sensors without a value worth sending (no state, no time it changed).
- **With each report:** the home's name, the integration version, the
  hashed instance id, the unit system and how often snapshots come.
- **Never sent:** attributes, entities other than `sensor` and
  `binary_sensor`, people, phones, zones and location sensors (not even when
  picked one by one).
- **Not at all:** in a WatchFor home (0.6.0), which sends the one home
  report instead, and in private mode, which sends no names or values.

### A WatchFor home (0.6.0)

When WatchFor offers homes for your organization, Home Assistant sends one
report (JSON, `watchfor.report/v3`, at most 9,800 bytes) for all watches
instead of one per watch. Compared with the per-watch report it adds:

- **About Home Assistant:** the full SHA-256 hash of Home Assistant's
  instance id (WatchFor keeps only its first 8 characters in the report
  history — the same short id the monitors' `ha-…` tag always had), the Home
  Assistant version, the time zone and the language.
- **Per watch:** its name, status (OK, problem, waiting for a sensor,
  starting), summary, since when, whether the problem is only that sensors
  were removed, and — for a problem that came and went between two reports
  — when it started and cleared (and its summary), so the alert isn't lost.
- **Per row:** the name, area, state, since when and integration — but no
  numbers: values, units and your limits are not sent, except a battery's
  percentage. For batteries: the percentage, its level (OK, low, critical)
  and whether a Safety watch watches the device (leak, smoke or door sensor
  batteries have a higher critical limit).
- **OK rows:** with *Include healthy sensors in reports* on (the default), the
  names and areas of sensors that are fine are sent too and kept in the
  home's history in WatchFor; with it off, only problem rows and counts.

### The machine Home Assistant runs on (0.7)

When WatchFor says it takes them, a home's report also carries:

- **CPU, memory and disk:** CPU and memory in use (%), the data disk in use
  (%), its free and total space, memory in use and installed, the database's
  size when Home Assistant keeps it in its own SQLite file, where the numbers
  came from (the Supervisor or psutil), when they were read, and the limits
  you set. With them goes a check, "Home Assistant host resources", with OK
  or a problem per resource (CPU, memory, disk, database).
- **Why a check has no verdict yet:** fixed words such as "starting" or
  "waiting for a sensor", and for "starting" when it will be judged.

These are numbers about the machine and fixed words, with no names, so
private mode sends them too. When Home Assistant can't read them, the report
says why instead (no source, access refused, reading failed). Switch the
alerts off under the dashboard's *Settings › Host limits*: then no numbers
are sent. The five sensors (CPU, memory, disk, free disk space, database
size) stay in Home Assistant either way.

The setup's optional steps (*Send me a test alert*, Telegram, the WatchFor
app, email) talk to WatchFor only when you click them; they send nothing
about your home. Home Assistant opens only WatchFor's own links there: a
`t.me` bot link, the WatchFor app's Google Play page and a QR image from the
WatchFor server it is set up with.

### Private mode (0.6.0)

Setup asks whether WatchFor may know your sensors' names (*Share sensor
names*) or not (*Private: names stay in Home Assistant*). It is off unless
you choose it, and you can change it any time under *Configure › Advanced
settings*. In private mode the reports send **verdicts and counts only**:

- **Still sent:** the hashed instance id, the Home Assistant version, time
  zone and language; per watch its key, group,
  status, since when, whether sensors were removed, the counts and when a
  short-lived problem started and cleared; per row only OK or not, and its
  kind, state and device class from fixed lists (a state is one of "Wet",
  "Open", "Offline", "Low" and the like; anything else is left out), and,
  for batteries, the level (OK, low, critical) and whether a Safety watch
  covers the device.
- **Not sent:** entity ids, sensor, device, area and integration names,
  summaries, when a row's state began, icons, free-text states, the query
  of a fix link, and battery percentages. The first leak, smoke/gas/CO and
  door/window watch keep generic names ("Water leak"); your other watches
  are called "Watch 1", "Watch 2" … (built-in ones keep their fixed names,
  like "Low batteries"); their keys are random or fixed and never made from
  a name. Monitors per watch (without a home) get the same generic names.
- **The home's name (0.6.1):** in private mode the home is called "Home" in
  WatchFor: in its registration, in every report and in the name of the
  short "Home Assistant restart" window. Home Assistant's own location
  name (often an address) is in every alert's title otherwise, so it stays
  in Home Assistant. Turning private mode on renames a home that is already
  in WatchFor; turning it off gives it the location name again.
- **Without a home (a monitor per watch, 0.6.1):** the same rule. The
  monitors this install makes are called "Home · Water leak", "Home ·
  Watch 3", "Home · Home Assistant online", with no rule text naming a
  sensor; the reports, the restart window, maintenance started from Home
  Assistant and the from-outside checks name no place. Turning private mode
  on or off renames the monitors it already made, names and descriptions:
  the live ones, the ones a removed watch left kept or paused, and (with a
  home) the old monitors per watch that keep their history. When one
  refuses or can't be read, it is logged and tried again at the next
  start.
- **In WatchFor** an alert then reads "Water leak · 1 sensor reports a
  problem", and you open Home Assistant to see which one. WatchFor removes
  names even if an older version were to send them. Home Assistant tells
  WatchFor the mode on every registration, so turning private mode off (or
  reinstalling without it) is always taken over.

**Never sent:** your Home Assistant password or tokens, where people or phones
are (GPS, addresses, zone names), camera images or URLs, history, energy data,
or entities you did not pick.

People (`person`), phones (`device_tracker`), zones and location sensors (for
example the Companion app's *geocoded location*) are never pulled into a watch
through an area, floor, label, device or integration. You can still pick one
individually (e.g. "alert me if nobody's phone reported for 2 days"); the flow
then shows a privacy note, and what is sent to WatchFor only says whether the
rule matched (`Anna's phone: matches the rule`; its report row has just the
name and OK/problem) — never the state, address or coordinates. Device health
never describes a location sensor in its rows. Location attributes (latitude, address, …) can't be used in a
watch at all. The integration does not use or need a
Home Assistant access token; it runs inside Home Assistant and holds only your
WatchFor sign-in (or API key).

## Received from WatchFor

Your WatchFor monitors, servers and incidents (status, response time, uptime),
fetched about twice a minute. Only the latest snapshot is kept in memory;
Home Assistant's database stores only what the enabled entities show (by
default a status per monitor and three organization numbers). History stays in
WatchFor and is fetched on demand for the card.

## Where it is stored

- In Home Assistant: your WatchFor sign-in or API key and the ping URLs of the
  monitors it created (or of your WatchFor home), in the config entry
  (`.storage/core.config_entries`).
  Diagnostics downloads redact them.
- In WatchFor: the monitors, pings (with the report, up to 10 KB each) and
  incidents, kept for your plan's history period. WatchFor is
  operated by Innospike, UAB, Lithuania (EU) and hosted in the EU; the ping and API
  endpoints are served through Cloudflare.

## Turning it off

- Switch sensor groups off in WatchFor (the watch's rules) — Home Assistant
  stops sending that watch's sensor values within minutes.
- Untick any watch under *Configure* — its WatchFor monitor is deleted (or
  paused, your choice); in a WatchFor home, its check is removed from the
  home.
- Remove the integration — every monitor it created (and its WatchFor home)
  is deleted by default. With *pause* chosen instead, the home is paused in
  WatchFor (no alerts; its history, checks and plan slot are kept).
- Closing the setup before *Finish setup* removes the home it just made.
- WatchFor › Settings › API keys (or Account › Connected apps for sign-in)
  revokes Home Assistant's access at any time.
