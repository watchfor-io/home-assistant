# What leaves your home

WatchFor for Home Assistant is built local-first: Home Assistant decides
everything about your home **inside your home**. WatchFor only learns what it
needs to alert you from outside.

## Sent to WatchFor

| What | When | Example |
|---|---|---|
| A heartbeat ("still here") | every minute (or the period WatchFor sets for your plan), while this home is in WatchFor | an empty request to your private ping URL |
| One report for the whole home | a few seconds after a change and every 10 minutes | summary `Home · problems (1): Water leak`, plus one block per watch (see "A WatchFor home" below) |
| Your home's registration | at setup, on upgrade, and when watches are added or removed | a hash of Home Assistant's instance id, the home's name, the Home Assistant and integration versions, time zone, language, the list of watches (key, name, group) and whether private mode is on |
| The names of the watches and the from-outside checks it creates | at setup and when you add a watch | `Test Home · Water leak` |
| Your home's public address — **only if you tick** *Check if my Home Assistant is reachable from the internet* | once, at setup (and as the target of the HTTPS/certificate checks if you keep them) | `https://ha.example.com` |

Without a home in WatchFor (a read-only connection, or while WatchFor Homes
isn't available for your organization) nothing about your home is sent.

For each watch the home's report has a one-line summary, counts, and rows for
the things the watch covers — only things **you picked**: the entities, devices, areas or labels in a watch; for *Device
health* the devices and batteries of the integrations you keep in scope; for
*System health* pending updates, open repairs and the product names of
integrations that fail to load (e.g. "Philips Hue", never the account name or
e-mail shown on the integration), an integration logging far more errors than
usual (0.7.2: its domain and name, and how many errors in the last hour and
usually — the log lines themselves are never read or kept, only counted), and
an app (add-on) that should start at boot but is stopped (0.7.2: its name and
slug only when it comes from the official or community catalogue, otherwise
"An app"); for *Zigbee coordinator* the bridge or ZHA.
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

### A WatchFor home

Home Assistant sends one report (JSON, `watchfor.report/v3`, at most 9,800
bytes) for all watches. Besides the rows above it holds:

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
  covers the device. System health's error spikes (0.7.2) are one row that
  names no integration, and stopped apps one row each that names no app.
- **Not sent:** entity ids, sensor, device, area and integration names,
  summaries, when a row's state began, icons, free-text states, the query
  of a fix link, and battery percentages. The first leak, smoke/gas/CO and
  door/window watch keep generic names ("Water leak"); your other watches
  are called "Watch 1", "Watch 2" … (built-in ones keep their fixed names,
  like "Low batteries"); their keys are random or fixed and never made from
  a name.
- **The home's name (0.6.1):** in private mode the home is called "Home" in
  WatchFor: in its registration, in every report and in the name of the
  short "Home Assistant restart" window. Home Assistant's own location
  name (often an address) is in every alert's title otherwise, so it stays
  in Home Assistant. Turning private mode on renames a home that is already
  in WatchFor; turning it off gives it the location name again.
- **The from-outside checks** this install makes, the restart window and
  maintenance started from Home Assistant name no place either ("Home ·
  Website"). Turning private mode on or off renames the from-outside checks
  it already made; when one refuses or can't be read, it is logged and
  tried again at the next start.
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

- In Home Assistant: your WatchFor sign-in or API key and the ping URL of
  your WatchFor home, in the config entry (`.storage/core.config_entries`).
  Diagnostics downloads redact them, and the ids and names of your
  organization, home, monitors and watches.
- In WatchFor: the home, its reports (up to 10 KB each), the from-outside
  checks and incidents, kept for your plan's history period. WatchFor is
  operated by Innospike, UAB, Lithuania (EU) and hosted in the EU; the ping and API
  endpoints are served through Cloudflare.

## Turning it off

- Untick any watch under *Configure* — its check is removed from the home.
- Remove the integration — its WatchFor home and the from-outside checks it
  created are deleted by default. With *pause* chosen instead, the home is paused in
  WatchFor (no alerts; its history, checks and plan slot are kept).
- Closing the setup before *Finish setup* removes the home it just made.
- WatchFor › Settings › API keys (or Account › Connected apps for sign-in)
  revokes Home Assistant's access at any time.
