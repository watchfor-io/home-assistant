# WatchFor for Home Assistant

**Home Assistant can't tell you it's down. WatchFor can.**

Your home, watched from outside. Free for one Home Assistant. Secure by
design: open source, hosted in the EU, and only the sensors you choose ever
leave your home.

[![Open your Home Assistant instance and add this repository to the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=watchfor-io&repository=home-assistant&category=integration)
[![CI](https://github.com/watchfor-io/home-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/watchfor-io/home-assistant/actions/workflows/ci.yml)
[![Validate](https://github.com/watchfor-io/home-assistant/actions/workflows/validate.yml/badge.svg)](https://github.com/watchfor-io/home-assistant/actions/workflows/validate.yml)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/dashboard-dark.png">
  <img alt="The WatchFor dashboard in Home Assistant (demo data): a red status pulse with the headline 'Needs attention 2', key-number tiles, Needs attention with the down game server's open incident (Acknowledge, Resolve, Open in WatchFor) and a low battery with Ignore, Home health watches under it and every monitor grouped by type" src="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/dashboard-light.png">
</picture>

**Secure by design, in facts:**

- **Open source:** everything that runs in your Home Assistant is in this
  repository, MIT licence.
- **Hosted in the EU:** WatchFor is run by Innospike, UAB and hosted in
  Lithuania; the ping and API endpoints are served through Cloudflare.
- **Only the sensors you choose:** reports name only the sensors and devices
  in your watches. Never sent: Home Assistant tokens, where people or phones
  are, camera images, history or energy data. See
  [What leaves your home](#what-leaves-your-home).
- **No Home Assistant token:** the integration runs inside Home Assistant and
  holds only your WatchFor sign-in or API key. Every request goes out from
  Home Assistant; WatchFor never connects in, except the optional outside
  check of your public address if you tick it.
- **Encrypted:** all traffic is HTTPS, TLS 1.3 only.

> It needs Home Assistant 2026.12 or newer (see the
> [changelog](CHANGELOG.md)). Found a problem? Please report it in
> [Issues](https://github.com/watchfor-io/home-assistant/issues).

- **Watched from outside:** a heartbeat every minute; no heartbeat for 5
  minutes and WatchFor alerts you. Planned restarts don't alert.
- **Device health, backups, system health** and suggestions found in your home
  (water leak, smoke, freezer too warm, door left open), or your own watch on
  any entity, device, area, floor or label.
- **Alerts through WatchFor:** email, Slack, Discord, Telegram, Microsoft
  Teams, PagerDuty, ntfy, Pushover, webhooks and more (16 channel types), with
  on-call and escalation if you use them. No SMS or phone calls.
- **Two-way:** a device per WatchFor monitor, a `watchfor_incident` event,
  acknowledge/resolve/pause/maintenance actions, a status card, a ready-made
  dashboard, Assist tools, device triggers, conditions and actions in the
  automation editor, and five blueprints (phone, lights, speaker, expiring
  certificates and domains, monitor down → your actions).
- **A dashboard that builds itself:** a status pulse (red for critical, amber
  for warnings, green while an incident is *Recovering*), open incidents with
  *Acknowledge* and *Resolve*, home health, every monitor by type, servers,
  certificates and domains with days left, smart search, settings for admins,
  and *Automate…* to start an automation from any monitor.
- **In your language:** English, Lithuanian, German, Dutch, French, Polish,
  Spanish, Portuguese (Portugal) and Portuguese (Brazil), following each
  user's Home Assistant language ([details](#languages)).
- **Only what you pick leaves your home**, and only as a short reason when
  something is wrong. No Home Assistant token needed. See
  [What leaves your home](#what-leaves-your-home).

Works on the Free WatchFor plan: the whole home is one home in WatchFor,
however many watches it has. Sign in with WatchFor (or create a free
account), or use an API key.

## Contents

- [Install](#install)
- [Set up](#set-up)
- [What you get](#what-you-get)
- [And in WatchFor](#and-in-watchfor)
- [Who can do what](#who-can-do-what)
- [Assist and AI agents](#assist-and-ai-agents)
- [Automations and blueprints](#automations-and-blueprints)
- [Dashboard and cards](#watchfor-dashboard)
- [Languages](#languages)
- [Resource use](#resource-use-raspberry-pi-friendly)
- [What leaves your home](#what-leaves-your-home)
- [Removing](#removing), [Troubleshooting](#troubleshooting),
  [Known limitations](#known-limitations)
- [Development](#development), [Security](#security), [License](#license)

## Install

### From the Marketplace (recommended)

1. Go to **Settings › Marketplace**, search for **WatchFor**, open it and
   select **Install**. The Marketplace installs the latest stable release into
   `custom_components/watchfor/`.
2. Not listed? WatchFor is still waiting for its place in the Marketplace
   catalog. Until then, add it from its link once: select the button, or go to
   **Settings › Marketplace › Add from link** and enter
   `watchfor-io/home-assistant`. Then install it as in step 1; after that it
   updates like anything else in the Marketplace.

   [![Open your Home Assistant instance and add this repository to the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=watchfor-io&repository=home-assistant&category=integration)

   Adding a repository from a link needs a GitHub connection. If Home
   Assistant asks, select **Connect GitHub** and approve it on GitHub. The
   connection can't see private repositories or change anything on GitHub;
   you can revoke it on GitHub under *Settings › Applications › Authorized
   OAuth Apps*. Then add the repository again.
3. Set it up (below). New versions show up under **Settings › Updates**, with
   their release notes.

### By hand (zip)

Download `watchfor.zip` from the
[latest release](https://github.com/watchfor-io/home-assistant/releases/latest)
and unzip it into Home Assistant's configuration folder: it holds
`custom_components/watchfor/` and the blueprints in
`blueprints/automation/watchfor/`. Restart Home Assistant. Step by step for
Home Assistant OS (Samba share, Terminal & SSH) and Container:
[INSTALL.md](INSTALL.md).

## Set up

[![Open your Home Assistant instance and start setting up WatchFor.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=watchfor)

*Settings › Devices & services › Add integration › WatchFor*:

1. **Connect**: *Sign in with WatchFor (or create a free account)*
   (recommended) or *Use an API key* (scope **Read + write** for the home and
   actions; a read-only key still shows your monitors).
   - Where WatchFor offers it, you choose what Home Assistant may change:
     **Read + write** (recommended), **Read + this home only** (least access:
     this home and nothing else; acknowledge and pause in WatchFor) or
     **Read only** (your monitors, no home). Change it later under
     *Configure › Access*.
   - WatchFor's consent screen says **"Not verified by WatchFor"**. That is
     expected for an integration that isn't part of Home Assistant itself.
   - The first time, my.home-assistant.io may ask for your Home Assistant
     address (for example `http://homeassistant.local:8123`) so it can send
     you back.
2. **What should WatchFor watch?** Home Assistant checks your plan and looks
   at your devices (locally). If Home Assistant has an
   internet address you can tick *Check if my Home Assistant is reachable from
   the internet*: only then is the address sent, once, to WatchFor's probes.
   If it answers, you are offered an HTTPS and certificate check from the probe
   region nearest to you; if not ("that's normal and safe") the heartbeat
   covers outages. Everything else is pre-ticked.
3. **What's watched** (0.6.0, when WatchFor offers homes for your
   organization): the home is registered as **one home**, and the step lists
   what is watched (Safety, devices and batteries, system, your own watches)
   and who would get an alert. One click each: *Send me a test alert* (the
   result is shown), *Get alerts in Telegram*, *in the WatchFor app* or *by
   email*. *Finish* links to the home in WatchFor.
4. **Done**: the screen lists what was created in WatchFor. Home Assistant
   then offers to name and place the new WatchFor device; *Skip and finish*
   is fine. Monitor and server devices follow about two minutes later, so this
   dialog doesn't list your whole organization.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/setup-dark.png">
  <img alt="The setup step 'What should WatchFor watch?' (demo home): what it found in this home, then Home Assistant online, backups, device health and system health" src="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/setup-light.png">
</picture>

**Expect alerts right away if something is already wrong** (a battery at or
below 20 %, an update waiting more than 14 days, an open repair, a device offline for
a long time). Untick that watch in the same form, or later add the device to
*Configure › Advanced settings › Ignore these devices*.

Change anything later under **Configure**: *Add a watch*, *Edit or remove
watches* (delete, pause or keep its WatchFor monitor), *built-in watches*,
*Monitors shown in Home Assistant*, *Advanced settings* (poll interval, how long
Home Assistant may be silent, planned-restart window, device offline time,
battery threshold, ignored devices/entities, update/backup ages, extra tags,
what happens on removal).

## What you get

### Home Assistant → WatchFor (watched from outside)

| Watch | Alerts when | How |
|---|---|---|
| **This Home Assistant is online** | Home Assistant, its power or its internet stops (after the silence set in WatchFor › Homes) | the home's "still here" ping on the period WatchFor sets, sent from the stored ping URL from the first second of setup. It keeps going even when the WatchFor API is unreachable or the key/sign-in needs renewing (that shows up as a repair, never as a false "offline"). **Planned restarts never alert**: a 15-min maintenance window opens on shutdown and closes when it is back; if it doesn't come back, the alert still goes out |
| **Backups** | an automatic backup fails, or none succeeded for 3 days | Home Assistant's backup event and sensors |
| **Device health** | a device is offline for 15 min (all its entities unavailable, e.g. an unplugged Zigbee device), or a battery is at or below 20 % | evaluated inside Home Assistant every minute; after a restart it judges as soon as every device that was online before is back (at least a minute after the start, at most the restart grace for sleepy devices). The dashboard also lists every battery device (*N batteries · see all*). *Configure › Device health and Zigbee* picks the integrations to watch for offline devices and, separately, for low batteries (with a device count each; a *Quick choice* sets only MQTT, none or all); phones (Mobile App) are left out of the battery check on new installs; TVs, speakers and consoles that are switched off don't count as offline (on by default; listed in the details as "not counted"; turn it off under *Device health and Zigbee* or in the dashboard's settings); devices of integrations that are disabled, not loaded or removed are leftovers and ignored. Matter and Z-Wave JS that can't reach their server say so in one line (*check the Matter Server app or server*; with the app running again, that Home Assistant retries within 10 minutes), a node's outlets counting as one device; many Matter devices offline together say where to look (*your Thread border router or Home Assistant's IPv6 network*, or Home Assistant's network when every Matter device is offline) |
| **Zigbee coordinator** | the Zigbee2MQTT bridge reports offline (or MQTT isn't running) for 2 min, or ZHA stops / reports a repair | one clear alert instead of "N devices offline": while the coordinator is down, device health skips its devices. Suggested at setup when a Zigbee2MQTT bridge or a running ZHA is found |
| **System health** | updates wait for 2 weeks, repairs are open, an integration fails to load, the recorder stops saving history (10 min), Home Assistant restarts unexpectedly twice in 24 hours, an integration logs far more errors than usual (at least 20 in an hour and 5 times its usual, two hours in a row), an app that should start at boot is stopped (20 min; HA OS and Supervised; meanwhile the dashboard says it's checking that app and when it tells, never OK) | update entities, repairs, config entries, the recorder, a clean-stop flag, error counts per integration (never the log text; learned over a week, nothing said for the first 3 days), the Supervisor's apps. No false alarm after an update: "restart required" notices don't count (the Supervisor's "reboot required" is listed without counting), other repairs count once open for 10 minutes, and start-up problems only after the 15-minute restart grace. Apps a backup or an update stops don't count. The Supervisor's own repairs (time sync, disk lifetime, an app that fails to start, a network storage mount) are already counted here |
| **Home Assistant host resources** | CPU or memory at or above 90 % for 15 min, the disk at or above 90 % full or with less than 2 GB free, or the database above a size you set (no database limit by default) | read every minute inside Home Assistant. On Home Assistant OS and Supervised the disk comes from the Supervisor (the numbers *Settings › System › Storage* shows) and CPU and memory from psutil; on Container and Core all of it comes from psutil (a Core install without psutil: add the System Monitor integration, which installs it, and WatchFor finds it within half an hour). The database is the recorder's file when it is SQLite. One check in the *System* group in WatchFor, a warning; the latest numbers go with each home report, so the home's page there shows them over 24 hours. Change the limits or switch it off under the dashboard's *Settings › Host limits* (admins). Sensors for CPU, memory, disk, free disk space and the database size are there for automations |
| **Smart suggestions** | water leak, smoke/gas/CO, freezer or fridge too warm, door/window/garage left open, appliance problem | found automatically in your home at setup, one click |
| **Your own watches** | anything: a number above/below, a state is/is not, unavailable for N min, stopped reporting, an attribute, or *"must happen by 07:00 every day"* | pick entities, devices, areas, floors, labels or a whole integration (e.g. `mqtt` for Zigbee2MQTT) |

**One home, one channel.** The whole home reports as one: a short "still here" ping on the
period WatchFor sets, and one report (`watchfor.report/v3`) with every
watch's verdict a few seconds after a change and every 10 minutes. WatchFor
gives each watch its own alert ("Home · Water leak") and one "Home Assistant
unreachable" alert instead of a "missed" per watch. Device health becomes
three alerts: devices offline, low batteries (≤ 20 %) and critical batteries
(≤ 5 %, ≤ 10 % for leak, smoke and door sensors a Safety watch covers).

**One mode (0.7.0).** Every install connects as a home, also one that had a
WatchFor monitor per watch from 0.5.x or 0.6.x: WatchFor removes those old
monitors itself when the home is set up (or pauses them while the home
waits for a free slot), and a notification says so once. Where WatchFor
Homes isn't available for your organization yet, Settings › Repairs says so
and your watches are checked in Home Assistant only; Home Assistant asks
again once a day. A home has at most 64 checks: watches over the limit
aren't sent to WatchFor, and the dashboard's Home health and Repairs name
them. Setup asks
whether WatchFor may know your sensors' names: in **private mode** only
verdicts and counts leave your home, and your own watches are called
"Watch 1", "Watch 2" … ([PRIVACY.md](PRIVACY.md)).

### When sensors disappear (0.5.0)

Sensors leave Home Assistant: a device removed, an integration replaced
(ZHA → Zigbee2MQTT), an entity renamed. A watch tells these apart and says
plainly what happened:

- **Gone** (no longer in Home Assistant at all, for 15 minutes on end; the
  clock survives reloads and restarts, and nothing counts during the restart
  grace): "Water leak detector is no longer in Home Assistant (deleted,
  renamed or re-paired). WatchFor stopped checking it." A watch never says
  "all OK" about a sensor it can't see.
- **Renamed** (the same sensor under a new entity ID): the watch follows it
  by itself.
- **Can't report** (still in Home Assistant, unavailable for 15 minutes):
  a problem, with the integration that isn't running ("Zigbee2MQTT isn't
  running"). Shorter dropouts are only noted on the card.
- **Turned off** (disabled by you): not an alarm; the watch offers to stop
  watching it.

The same three fixes are on the watch in the dashboard, in *Needs
attention*, in *Settings › Repairs* (one issue per watch, with **Fix**) and in
*Configure › Edit or remove watches › Fix missing sensors*:

- **Replace…**: sensors of the same kind, the best match first. The same
  Zigbee device re-paired under another integration (same IEEE address) or a
  Wi-Fi device re-added (same MAC) is offered as one click: "Looks like you
  re-paired Water leak detector: use Water leak 2?"
- **Remove from this watch.**
- **Wait for a sensor**: the watch stays, quiet; its WatchFor monitor is
  paused with its history kept, and nothing is reported until a sensor is
  picked (or, with *Use it automatically*, the same device comes back). This
  is also how an empty watch exists.

Many sensors of one integration gone at once (a move from ZHA to
Zigbee2MQTT) give **one** Repairs issue that matches them by address and
fixes them in one step. A watch over an area, device, label or integration
whose sensors were all deleted counts them as gone too (never "nothing to
check"), and stops waiting by itself once the area has a sensor again.

*Configure › When sensors disappear* sets what WatchFor does meanwhile:
every sensor of a watch gone → **warning incident** (default; visible in
WatchFor, doesn't count against uptime), critical incident, or a Home
Assistant notification only; some gone → a notice (default) or a warning
incident. A watch can override it (*Critical* for your only smoke detector).
The incident is a to-do: open until you replace, remove or let the watch
wait (a waiting watch's check is paused in the home, its history kept).
With "notification only" the watch waits at once and Repairs asks. The
home's report carries `cause: sensors_gone` for that check and the Repairs
link.

**Behaviour change:** any custom watch now reports a problem (as urgent as
WatchFor sets its group: Safety critical, the rest warnings, changed in
WatchFor › Home › Alerting) when one of its sensors has been unavailable for
15 minutes or more. A sensor whose integration is switched off counts the same way; only
a sensor you turned off yourself is left out.

A monitor paused in WatchFor (by you, or by Home Assistant for a waiting
watch) gets no reports at all until it is resumed. The dashboard's
**Ignored & paused** card lists everything you ignored or that waits —
ignored until back online, for 24 hours or for good, waiting for a sensor,
paused — and *Needs attention* reminds you once when something has been
ignored for 30 days (7 for a device still offline). With Zigbee2MQTT's *Availability* off, a
calm tip offers to turn it on (only when you click it; Zigbee2MQTT then needs
a restart, which WatchFor treats as planned).

### WatchFor → Home Assistant

- A **device per monitor** (and per server running the WatchFor agent) with a
  *Status* problem sensor, an **Incident** event entity (opened / acknowledged
  / resolved), a *Monitoring* switch (pause/resume) and a *Check now* button.
- An **organization device**: overall status, open incidents, monitors down,
  health score, an Incident event for every incident, a problem sensor per Home
  Assistant watch, and a read-only **Maintenance calendar**.
- The bus event **`watchfor_incident`** for automations (see below).
- **Actions** (admin only): `watchfor.acknowledge_incident`,
  `resolve_incident`, `pause_monitor`, `resume_monitor`, `check_now`,
  `start_maintenance`, `complete_maintenance`, all returning a response.
- **Browser checks** get an optional *Last screenshot* image (disabled by
  default, fetched from WatchFor only when you look at it).
- **Activity**: incidents appear in the logbook in plain words.
- A **WatchFor dashboard** you add in one go, a **dashboard card** and a
  **monitor tile** (below).

#### Entities per monitor

| Monitor type | Enabled by default | Created disabled |
|---|---|---|
| every monitor | *Status* (problem), *WatchFor status* (up / degraded / down / paused / unknown), *Incident* event, *Monitoring* switch, *Check now* button | *Response time*, *Last check* |
| every monitor, Pro plan and above | *Uptime (30 days)*, updated at most once an hour | — |
| website / API (`https://…`) | *Certificate expires in* (days, from the certificate the latest check saw) | — |
| SSL certificate | *Certificate expires in* (days) and *Certificate expiry* (date) | — |
| domain (RDAP) | *Domain expires in* (days) and *Domain expiry* (date) | — |
| browser check | — | *Last screenshot* (image, fetched on demand) |
| server (WatchFor agent) | *Online* | *CPU*, *Memory*, *Disk*, *Last seen* |

Certificate and domain dates come from the Pro plan's per-monitor numbers
when available, otherwise from each monitor's page in WatchFor (read a few
monitors per minute, each one every 6 hours) — so they work on every plan.
On the Free plan *Uptime (30 days)* is created disabled.

## And in WatchFor

Home Assistant decides what to watch; WatchFor decides who hears about it and
how urgently.

A home's page starts with its uptime, its incidents and the CPU, memory and
disk of the machine Home Assistant runs on, over the last 24 hours.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/watchfor-home-header-light.png">
  <img alt="The top of a home's page in WatchFor (demo data): Uptime for the last 24 hours at 100 %, Incidents for the last 24 hours with one resolved warning, and the Home Assistant host card with CPU 8 %, memory 19 % (3 of 15.6 GB) and disk 62 % (87.9 GB free), each with its 24-hour line, within Home Assistant's limits" src="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/watchfor-home-header-dark.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/watchfor-home-overview-light.png">
  <img alt="A home in WatchFor (demo data): Needs attention with a critical water leak (Acknowledge, Resolve, Open incident), an acknowledged incident for three devices offline and a low battery, then six health groups (Home Assistant, Safety, Devices offline, Low batteries, System, My watches), each with its state, its checks and an hourly bar for the last 24 hours" src="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/watchfor-home-overview-dark.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/watchfor-homes-cards-light.png">
  <img alt="The Homes list in WatchFor (demo data): three homes as cards, each with its state, what needs attention, batteries, devices offline and its problems over the last 24 hours" src="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/watchfor-homes-cards-dark.png">
</picture>

## Who can do what

| | Any Home Assistant user | Administrators (and automations/scripts) |
|---|---|---|
| See WatchFor devices, entities, cards, history, the maintenance calendar | ✓ (with *Administrators only*: the card, the dashboard, history and the logbook show the home's health only; the devices stay, see below) | ✓ |
| Ask Assist what's down / is my website up | ✓ (with *Administrators only*: the home's health only) | ✓ |
| Pause/resume a monitor (switch), *Check now* (button) | — | ✓ |
| `watchfor.*` actions: acknowledge, resolve, pause, resume, check now, start/end maintenance | — | ✓ |
| Assist: acknowledge, start maintenance, set up WatchFor | — | ✓ (only after an admin turned on *Assist may make changes*; by voice only acknowledging, and only if allowed) |
| Configure the integration | — | ✓ |

The maintenance calendar is read-only (any user can add calendar events, so it
never changes WatchFor); start or end maintenance with the admin actions.

*Configure › Monitors shown in Home Assistant › Who sees monitors and
incidents* is *Everyone* by default. With *Administrators only*, other users
(and voice) see just the home's health — the watches and their states, and
the history of the home's own monitors — in the WatchFor card, the WatchFor
dashboard and Assist: no other monitors, hosts, incidents, expiring items or
organization. The logbook and the incident event entities then name no
monitor and carry no incident title (automations still get the full
`watchfor_incident` event; only administrators can listen to it). Switching
to *Administrators only* applies to what comes next: logbook lines and
history Home Assistant recorded before keep what they said.

Home Assistant has no per-user entity permissions, so WatchFor's devices stay
readable by every Home Assistant user in both modes: each monitor and server
shown in Home Assistant, and the organization's device with its name, counts,
incident events and maintenance calendar. *None* under *Show* removes the
monitors and servers; the organization's device stays.

## Assist and AI agents

Ask *"Is my website up?"* or *"What's down?"*; anyone can. Assist looks
among the monitors shown in Home Assistant and the problems the card shows,
never the whole organization. Administrators typing to Assist can also say
*"Acknowledge the incident"*, *"Start maintenance for 30 minutes"* (up to 4
hours) or *"Set up WatchFor for my home"* once an admin turned on *Configure ›
Advanced settings › Assist may make changes* (off by default). The assistant
asks for a yes first, but that question comes from the AI itself, so the
switch and the admin check are what decide. WatchFor's names and messages
reach the AI as one short, cleaned line, labelled as data and never as
instructions; an incident's own message isn't passed on (its rule and status
are).

- The `watchfor__…` tools are added to Home Assistant's Assist API, so every
  **AI conversation agent** that may control your home (OpenAI, Google Gemini,
  Anthropic, Ollama, …) and Home Assistant's MCP server can use them. Home
  Assistant's built-in Assist without an AI agent doesn't understand these
  questions. *Configure › Connect AI assistants* shows whether one is set up.
- Voice assistants don't know who is speaking, so by voice WatchFor is
  read-only unless an admin turns on *Configure › Advanced settings › Voice
  may acknowledge incidents* (acknowledging only).
- *Configure › Connect AI assistants* can also prepare the sign-in for Home
  Assistant's MCP client, to give agents all WatchFor tools. That is
  WatchFor's full tool set with your account's access, deleting monitors,
  alert rules and status pages included: Home Assistant doesn't confirm these
  tools, and anyone who can talk to that assistant, also by voice, can use
  them.

## Automations and blueprints

### Blueprints

| Blueprint | What it does | Import |
|---|---|---|
| **WatchFor incidents on my phone (with Acknowledge)** | Home Assistant app notification with *Acknowledge* and *Open* buttons, cleared when resolved; on iPhone, critical incidents can break through Do Not Disturb if you turn that on (off by default). On Android they are sent with high priority and follow Do Not Disturb unless the Home Assistant app's notification channel is allowed to override it ([how](https://companion.home-assistant.io/docs/notifications/critical-notifications/)) | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fwatchfor-io%2Fhome-assistant%2Fv0.7.6%2Fblueprints%2Fautomation%2Fwatchfor%2Fnotify_phone.yaml) |
| **Flash lights when a WatchFor monitor goes down** | red flashes, then the lights go back to how they were | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fwatchfor-io%2Fhome-assistant%2Fv0.7.6%2Fblueprints%2Fautomation%2Fwatchfor%2Fflash_lights.yaml) |
| **Certificate or domain expiring soon** | once a day, runs your actions (a notification by default) while any WatchFor certificate or domain has the given days or fewer left, or has expired; lists them in `{{ expiring_text }}` | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fwatchfor-io%2Fhome-assistant%2Fv0.7.6%2Fblueprints%2Fautomation%2Fwatchfor%2Fcertificate_or_domain_expiring.yaml) |
| **WatchFor monitor down → run actions** | pick a monitor; your actions when it goes down (optionally after N minutes) and others when it recovers — those run only after the down actions did, so a short blip runs neither | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fwatchfor-io%2Fhome-assistant%2Fv0.7.6%2Fblueprints%2Fautomation%2Fwatchfor%2Fmonitor_down_actions.yaml) |
| **Announce WatchFor incidents on a speaker** | text-to-speech on any speaker, an announcement that ducks the music, or an Assist satellite that asks *"Should I acknowledge it?"* and acknowledges when you say yes; quiet hours | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fwatchfor-io%2Fhome-assistant%2Fv0.7.6%2Fblueprints%2Fautomation%2Fwatchfor%2Fannounce_incidents.yaml) |

The Marketplace installs only the integration; import the blueprints with the
buttons (they are also in [`blueprints/automation/watchfor/`](blueprints/automation/watchfor/)
and in `watchfor.zip`). Then *Settings › Automations & scenes › Blueprints*,
pick one, choose your phone, lights or speaker and save.

Imported blueprints don't update by themselves: to get a fix, import the
blueprint again with its button and overwrite it (automations made from it
keep their settings).

### Device triggers, conditions and actions

In the automation editor, pick a WatchFor monitor, server or the WatchFor
organization as the device (or use **Automate…** in the dashboard's detail
dialog, which opens the editor with the trigger filled in):

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/automate-dark.png">
  <img width="420" alt="A monitor's detail dialog (demo data) with the Automate… menu open: goes down, recovers, certificate has 14 days or fewer left, gets a new incident, all triggers, conditions and actions" src="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/automate-light.png">
</picture>

| Device | Triggers | Conditions | Actions |
|---|---|---|---|
| Monitor | went down · recovered · certificate expires within N days · domain expires within N days · incident opened / acknowledged / resolved | is down · is up · certificate < N days · domain < N days · has an open incident | check now · pause · resume · acknowledge the open incident · start maintenance (N minutes) |
| Server | went offline · came back online · disk above N % | offline · online · disk above N % | — |
| WatchFor (organization) | a Home health watch reports a problem · is OK again | watch reports a problem · watch is OK | — |

"Went down", "recovered", "offline" and the watch triggers take an optional
*for at least* duration. They read Home Assistant's own entities and the
`watchfor_incident` event, so they cost no extra requests to WatchFor; the
"certificate" and "domain" items need the monitor's *Certificate expires in* /
*Domain expires in* sensor enabled (on by default).

"Went down" and "a watch reports a problem" fire once per outage: a failed
update, a restart or a reload of the integration while the monitor is still
down (the entity turns unavailable and back) doesn't fire them again. The
number triggers ("certificate expires within", "domain expires within",
"disk above") follow Home Assistant's own rule for numeric triggers: they fire
when the value crosses the line, and again if the entity was unavailable in
between (after a restart, a reload or a failed update) and the value is still
past it.

### The `watchfor_incident` event

```yaml
triggers:
  - trigger: event
    event_type: watchfor_incident
    event_data:
      type: incident_opened        # incident_opened | incident_acknowledged | incident_resolved
```

`trigger.event.data`: `config_entry_id`, `organization_id`, `type`, `status`,
`incident_id`, `monitor_id`, `monitor_name`, `title`, `message`, `detected`
(the plain-language reason for Home Assistant watches), `reason`, `severity`
(`critical`/`warning`), `started_at`, `url` (opens the incident in WatchFor).

Acknowledge from an automation:

```yaml
actions:
  - action: watchfor.acknowledge_incident
    data:
      incident_id: "{{ trigger.event.data.incident_id }}"
      config_entry_id: "{{ trigger.event.data.config_entry_id }}"
```

## WatchFor dashboard

Add it once: **Settings › Dashboards › Add dashboard › WatchFor ›
Create** (its name and icon are filled in; right after setup a note links
there, unless a WatchFor dashboard is already there; it goes once one is
opened). It builds itself and keeps itself up to date.

- **How it works** next to the search opens *How WatchFor works*: WatchFor
  checks from outside (Home Assistant checks in every minute), Home
  Assistant from inside, who hears it, what the colours mean, and what
  *Acknowledge*, *Ignore* and *Don't watch* do. It has a soft ring until you
  first open it; it never opens by itself.
- **Status headline**: "Needs attention" with the same count as the Needs
  attention block below it ("Needs attention 2"), or "All good", next to a
  live status pulse. The count and the pulse share one colour, in WatchFor's
  colours: red = something critical is wrong
  (a monitor down, Home Assistant offline, a Safety watch such as a leak, a critical
  incident) and nobody acknowledged it, amber = a warning (a low battery, a
  door left open, backups, a watch that can't check) or a
  certificate/domain expiring within 30 days,
  blue = every row in Needs attention is an acknowledged incident (a low
  battery can't be acknowledged, so it keeps the colour amber), green = all clear (also while
  WatchFor closes an incident after Home Assistant reported OK: *Recovering*),
  grey = no data. After you resolve an incident that Home Assistant still
  reports, the row says so and offers the fix (e.g. *Stop checking Mi 10's
  battery*). The pulse is CSS only, rests while the page is hidden or scrolled
  away, and stays still with *reduce motion*.
- **Tiles** (Home Assistant online, Home health, Monitors, Servers, Open
  incidents, Expiring soon): a click shows that whole area — every monitor,
  every server, every watch, every certificate — with problems first and a
  plain count ("37 monitors · all up"); the other panels step aside. Click the
  tile again, press Esc or *Clear filter* to go back.
- **Needs attention** (0.7.5: one block with the open incidents in it): one
  row per incident or problem, what is wrong in its first line ("2 devices
  offline", "2 batteries low"), then *Incident · Warning* (or *Critical*;
  *Warning* alone for a problem with no incident), where it comes from and
  for how long ("Device health · open for 8 h 32 min"). An incident's row has
  *Acknowledge* and *Resolve* (admins; Resolve asks first and warns when the
  check is still failing, since WatchFor then opens a new incident when the
  alert rule fires again), *Ignore* when it is about one device, and *Open in
  WatchFor*; acknowledged, it reads *✓ Acknowledged* and turns calm. Device
  health's checks are rows of their own (devices offline, low batteries,
  critical batteries), each device a line under its row with its value and
  *Ignore*; if you count TVs, speakers and consoles, one that is off reads
  "probably switched off". Incidents nobody acknowledged come first
  (critical before warnings), then acknowledged ones, then problems with no
  incident.
- *Home health* (checked by Home Assistant), all monitors grouped
  by type, servers (from WatchFor), and **Certificates & domains**: every known
  certificate and domain with its expiry date and days left (≤ 7 days red,
  ≤ 30 amber).
- *Open in WatchFor* on every certificate and domain row, and on monitor
  tiles and server rows on hover or keyboard focus (on touch screens it is in
  the details).
- Click anything for a detail dialog (response time, 30-day uptime,
  certificate/domain days, the latest check's headline numbers for that
  monitor type — e.g. LCP/CLS/TBT for browser monitors, issuer and TLS grade
  for SSL, players for game servers — read from WatchFor only when you open
  it, recent incidents, Check now / Pause and **Automate…** for admins);
  press `/` for smart search (`down`, `ssl<14`, `tag:prod`; the status words
  of every supported language work too).
- A watch's dialog lists its own incidents of the last 30 days, warnings
  too. They are matched by the check they belong to, never by name, so a
  rename or a language switch keeps them. A suggested watch (Water leak,
  say) that you change to watch another kind of sensor becomes a check of
  its own, so its list starts fresh; the old incidents stay in WatchFor.

Pencil › edit to limit it to monitors with certain tags; it is an ordinary
dashboard under *Settings › Dashboards*. The panels are also available as
`custom:watchfor-panel-card` (`part: hero | incidents | attention | watches |
monitors | hosts | certificates`) for your own dashboards. `part: attention`
lists the open incidents too (`show_incidents: false` leaves them out);
`part: incidents` shows only the incidents, and hides itself while a Needs
attention card on the page lists them.

- WatchFor never adds, changes or deletes a dashboard itself. A WatchFor
  dashboard that an earlier version (0.2–0.7.2) added to the sidebar is
  yours: it stays as it is, also if you remove the integration.

**Ignore, on the line (admins).** Every Device health line has *Ignore*
(on hover or keyboard focus; always on touch screens) with choices that fit
it: don't watch this device, ignore it until it's back online, stop
checking all devices of its integration, stop checking TVs, speakers and
consoles; for a battery, alert only below a lower level, ignore it until
the battery is replaced, or don't watch it. It applies at once and the line
offers *Undo* for a few seconds. In the Batteries view (*N batteries · see
all*) every battery also has a ⋯ menu with *Don't watch this battery*, also
while it's OK; *Watch again* under the *Ignored* filter, or *Ignored &
paused*, brings it back. "Until back online" and "until replaced" end by
themselves (back for 5 minutes; a battery well above the threshold).

**Settings from the dashboard (admins).** The gear in the headline, *Change*
next to "Watching N integrations" in Home health, "Ignored: N" in Device
health's details, and *Choose what's shown* on Monitors and Servers open a
small dialog for Device health's integrations (offline devices and low
batteries), battery level, *Count as offline after*, the TVs, speakers and
consoles switch, what is excluded or ignored until something happens, and the
monitors and servers shown. Watches and everything else open
Home Assistant's page for this WatchFor entry (*Configure* is on its row).
When most of one integration's devices go offline at once, Device health
shows one row for it; if they stay offline for more than 6 hours (say, ZHA
after a move to Zigbee2MQTT — not an outage), it suggests in Repairs and on
the dashboard to stop watching it, open it, or keep watching.
An integration that ran in the last week and keeps failing to start for the
*Count as offline after* time counts its devices as offline: "ZHA isn't
running (12 devices can't report)", with what to do (disable or delete it
after a move) and a link to its page. Repairs then offers to stop watching
its devices (undo under *Configure*), and the issue goes by itself once it
runs again. ZHA that stops while Home Assistant runs (its radio unplugged,
say) is the Zigbee coordinator's news instead: like behind a Zigbee2MQTT
bridge that is away, its devices keep their last verdict ("While ZHA is
offline, devices not checked: 12"), and without the Zigbee coordinator watch
they become one line after *Count as offline after* ("ZHA offline (since
18:59), devices unreachable: 12"); until then the dashboard says "Checking
ZHA — offline, waiting 13 min", never "All good", also when all Device
health checks is behind it. A restart keeps both clocks: an integration
failing before it, or ZHA still away, counts from when it went, so
WatchFor never closes the incident at the restart to open it again; one
Home Assistant hasn't set up yet (a slow start) is waited for, and is
failing again only if it fails again or still isn't set up when the
start's wait ends. Your
watches hold its sensors the same way ("ZHA offline: sensor not checked"),
as they do behind a Zigbee2MQTT bridge that is away, but only while the
Zigbee coordinator watch or Device health tells you about the outage: with
both off, a watch can't check after its 15 minutes and says why
("Zigbee2MQTT isn't running (1 can't report)").
A coordinator the Zigbee coordinator watch leaves out is Device health's to
report, and it counts as reported there only while Device health counts a
device behind it: watching another device of the same integration, an MQTT
plug say, doesn't count.
A week after the coordinator went, the hold ends and each sensor counts as
any sensor that can't report, its integration named ("Zigbee2MQTT isn't
running"): one in alarm keeps its alarm (never OK), any other can't report
from when it went. Where an integration has one entry per device (Shelly, ESPHome,
Hue, Sonos), only that device's entry counts and is named ("Shelly · Garage
plug hasn't started…"), and stopping leaves out only that device. An entry that hasn't run for a week (left behind after a move)
is ignored, and so is a short retry.

More WatchFor dashboards: *Settings › Dashboards › Add dashboard ›
**WatchFor*** (under "Community dashboards"). YAML equivalent:

```yaml
strategy:
  type: custom:watchfor
  sections: [problems, incidents, websites, servers, home]   # optional
  tags: [home-assistant]                                     # optional
```

> Removing the integration? Delete WatchFor dashboards you made yourself too,
> otherwise Home Assistant shows "Timeout waiting for strategy element" on
> them.

### WatchFor status card

Dashboard › Edit › Add card › search "WatchFor" › **WatchFor status**.
Everything is in the visual editor.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/card-dark.png">
  <img alt="The WatchFor status card (demo data): a down mail server with its open incident and Acknowledge, the other monitors and the Home Assistant watches, plus a WatchFor monitor tile with its response time and 30-day uptime" src="https://raw.githubusercontent.com/watchfor-io/home-assistant/main/docs/images/card-light.png">
</picture>

```yaml
type: custom:watchfor-status-card
title: WatchFor            # "" hides the title
show: [monitors, hosts, watches]
tags: [website]            # only monitors with these tags
status_filter: all         # all | problems | incidents
layout: list               # list | grid | compact
sort: problems_first       # problems_first | name
show_response_time: true
show_uptime: true
show_sparklines: false     # 24 h response-time sparkline per row (loaded only for rows on screen)
show_header: true          # the plain-language summary
tap_action: more-info      # more-info | open-watchfor | none
max_rows: 12               # more healthy items than this fold into one "+ 312 more up" line
```

### WatchFor monitor tile

Add card › **WatchFor monitor** (or pick a WatchFor monitor entity under "By
entity"; the tile is suggested).

```yaml
type: custom:watchfor-monitor-card
monitor_id: 0bef1388-…     # picked from a list in the editor
name: Our shop             # optional
icon: mdi:storefront       # optional
image: /local/shop.jpg     # optional background photo
show_sparkline: true       # 24 h response time
show_uptime_bar: true      # 30 days, status-page style
tap_action: more-info
```

The cards work in light and dark themes and at any width; admins see an
**Acknowledge** button on open incidents. With hundreds of monitors they share
one websocket subscription, render problems first and fold the rest. The cards
come with the integration: there is no dashboard resource to add.

## Languages

Available in English, Lithuanian, German, Dutch, French, Polish, Spanish,
Portuguese (Portugal) and Portuguese (Brazil). Follows each user's Home
Assistant language; any other language shows English.

- Set-up, options, Repairs, entity names, the dashboard and the cards follow
  your profile language. They use Home Assistant's own words for its menus and
  buttons (*Settings › Devices & services*, *Repairs*, *Configure*…).
- Texts built at runtime — alert reasons sent to WatchFor, rule previews, the
  names of the monitors created in WatchFor, the activity log — follow the
  **system** language (*Settings › System › Home information › Language*). Set
  it before connecting if you want the monitor names in it.
- Smart search understands each language's status words (`ausgefallen`,
  `hors ligne`, `awaria`, `caído`, `fora do ar`…).
- The blueprints are in English.

**A better word for your language?** Open an
[issue](https://github.com/watchfor-io/home-assistant/issues/new/choose) or a
pull request. The texts live in
[`scripts/strings_<language>.py`](scripts/) (set-up, options, Repairs,
entities; run the script to regenerate `translations/<language>.json`),
[`frontend/src/lang/`](frontend/src/lang/) (dashboard and cards) and
[`custom_components/watchfor/describe.py`](custom_components/watchfor/describe.py)
(runtime texts). Tests check that every language keeps the English keys and
placeholders.

## Resource use (Raspberry Pi friendly)

Designed so a Raspberry Pi with a large WatchFor organization doesn't fill its
disk or memory; the metrics already live in WatchFor.

- **Network**: one cheap `GET /summary` per minute; monitor/host/incident lists
  only when the summary changed or every 5 minutes; per-monitor numbers (Pro
  plans) every 5 minutes; maintenance windows every 15 minutes; certificate
  and domain expiry from monitor pages at most 3 a minute, each monitor every
  6 hours. Steady state **≈ 2 API requests a minute** (the WatchFor limit is
  60 per key). Backs off exponentially on errors and 429s. The card's charts
  and details are read only when shown, at most 20 a minute: response-time
  bars up to 14 of them, so what you open (a server's charts, a check's
  details) always finds room.
- **Heartbeats**: the home's "still here" ping (once a minute, or the period
  WatchFor sets) + one report for the whole home every 10 minutes and a few
  seconds after a change (at least 5 s apart).
- **Entities**: per monitor only slow-changing entities are enabled — status,
  incident event, monitoring switch, check now, certificate/domain expiry and
  (Pro) 30-day uptime at most once an hour; response time, last check and
  host CPU/RAM/disk are created **disabled** (enable per device if you want
  them in Home Assistant). See [Entities per monitor](#entities-per-monitor).
  No long-term statistics for the enabled sensors; the watch reason is not
  recorded.
- **Scale**: organizations with more than 25 monitors + servers default to
  showing only monitors tagged `home-assistant` (problems of all monitors still
  reach the card and the organization sensors). Hard caps: 200 monitor devices
  and 50 servers, with a repair notice if your selection is larger.
- **Memory/CPU**: only the latest snapshot is kept; watches listen to exactly
  their own entities (no global state listener); device health re-scans the
  state machine once a minute.

Measured with 500 monitors + 50 servers: see [Measurements](#measurements).

### Keep the recorder small (optional)

If you enable the disabled sensors and don't want their history in Home
Assistant's database:

```yaml
recorder:
  exclude:
    entity_globs:
      - sensor.*_response_time
      - sensor.*_uptime_30_days
      - sensor.*_last_check
```

## What leaves your home

Only what you pick leaves your home, and only as a short reason when something
is wrong:

- a heartbeat every minute (an empty request to your private ping URL), and
  one report for the whole home every 10 minutes and on changes: per watch a
  summary line (`Front door: offline`), counts and a row per watched
  sensor/device (name, area, state, since, integration). Healthy rows are
  optional (*Configure › Advanced settings › Include healthy sensors in
  reports*); attributes are never sent;
- the names of the watches and of the from-outside checks it creates;
- the CPU, memory, disk and database numbers of the machine Home Assistant
  runs on, with each report while the host check is on (numbers only, no
  names; [details](PRIVACY.md#the-machine-home-assistant-runs-on-07));
- your home's public address, **only if you tick** the reachability check.

Never sent: your Home Assistant password or tokens, where people or phones are,
camera images, history, energy data, or entities you did not pick. The
integration needs no Home Assistant access token. Full details, including what
is stored where: [PRIVACY.md](PRIVACY.md).

## Removing

*Settings › Devices & services › WatchFor › ⋮ › Delete.* By default the
monitors the integration created in WatchFor are deleted (choose *pause* or
*keep* under *Configure › Advanced settings*). Home Assistant then offers to
uninstall it from the Marketplace too (if you installed by hand, delete
`custom_components/watchfor/` and restart). Delete the WatchFor dashboard as
well (*Settings › Dashboards*): WatchFor never deletes a dashboard, and
without WatchFor it can't build itself.

## Troubleshooting

- **"This flow is already being configured"**: a setup window was closed
  halfway. Restart Home Assistant and add the integration again.
- Removed a watch? Its entities disappear on the next reload; a device Home Assistant no longer shows can also be deleted by hand
  (device page › ⋮ › Delete).
- *Settings › Devices & services › WatchFor › ⋮ › Download diagnostics*:
  keys, tokens, URLs, and the ids and names of your organization, home,
  monitors and watches are redacted.
- Repairs tell you when WatchFor Homes isn't available for your
  organization yet, this connection can't add the home (Reconnect), the
  home waits for a free slot or was removed in WatchFor, watches are over the 64-check limit, a watch's sensors are gone
  from Home Assistant (replace, remove or wait), or more monitors are
  selected than Home Assistant shows.
- Debug log: `logger: logs: custom_components.watchfor: debug`.

## Known limitations

- Runtime texts follow the system language, not each user's (see
  [Languages](#languages)).
- The blueprints are in English only.
- The monitors this Home Assistant creates for its own watches show up as
  watch sensors on the organization device, not as separate monitor devices.
- When a watch is already failing and its reason changes (another device goes
  offline), WatchFor keeps the first incident open; the newest reason is in
  the latest ping.
- Device health needs your Zigbee/Z-Wave integration to mark devices
  `unavailable`; in Zigbee2MQTT turn on *Settings › Availability*.
- The Zigbee coordinator watch counts a ZHA entry only after it ran once
  since Home Assistant started (an entry that never loads is usually a
  leftover after moving the radio to Zigbee2MQTT), once it saw ZHA go and
  ZHA hasn't run since, or when it saw ZHA running on this install before
  and ZHA doesn't come back after a restart (down once the start's hold is
  over: a radio lost in an update). It keeps that across restarts, also while the
  watch is off, until ZHA runs again or is removed, or you leave ZHA out of
  the watch, so a leftover the watch once saw go stays reported until then.
  System health still reports ZHA failing to start, but not while the Zigbee
  coordinator watch reports that ZHA down (one lost radio, one incident;
  with that watch off it does, counted from when ZHA went). Device health
  keeps its own such record of a ZHA it reports while it watches ZHA's
  devices (also once ZHA is left out of the Zigbee watch, or Device health
  is off), until ZHA runs again. A
  watch turned back on judges every other coordinator from what it reads.
  Turned on for the first time while ZHA hasn't run since Home Assistant
  started, the Zigbee watch says "ZHA hasn't run since Home Assistant
  started" (grey, *Not running*; "Waiting for the Zigbee coordinator to
  start" only during the start's hold) until ZHA runs, and tells WatchFor
  nothing is known: it can't tell a radio away from a leftover (System
  health, when on, reports ZHA failing to start). Device health and your
  watches hold ZHA's devices and sensors on the same rule, so a radio
  unplugged while Home Assistant was off (never seen going) is reported as
  ZHA failing to start, not held.
- Added from a link (not yet in the Marketplace catalog), the repository page
  shows a placeholder icon until it is installed: before installing, Home
  Assistant only knows icons of catalog integrations. Once installed the icon
  comes from the integration itself (`brand/`), in the Marketplace and under
  *Settings › Devices & services*.
- On Home Assistant Container there are no Supervisor update entities, so
  System health sees only integration updates.
- "Must happen by 07:00" means at least once in the 24 hours before 07:00.
- Per-monitor response time, uptime and certificate days need a WatchFor plan
  with the Prometheus export (Pro and above); on other plans these sensors stay
  empty and the card hides them.

## Measurements

Synthetic organization with **500 monitors and 50 servers** (mock WatchFor
API), two monitors flipping between up and down every 2 minutes (a busy org),
Home Assistant 2026.12.2 in a container:

| | Default (organization > 25 → only monitors tagged `home-assistant`, 20 of them) | Worst case: "all monitors" (capped at 200) |
|---|---|---|
| Entities enabled / disabled | 166 / 317 (incl. 50 servers and 8 Home Assistant watches) | 836 / 1,031 |
| WatchFor API requests | 3.8 / min with churn (≈ 2.6 / min without) | 5.2 / min with churn |
| Heartbeat pings | ≈ 1 / min | 1.6 / min (incl. failing watches) |
| Recorder rows written | ≈ 94 / hour | ≈ 138 / hour (after the one-time first states) |
| Long-term statistics rows | 0 | 0 |
| Memory retained after setup (tracemalloc, incl. loading the platforms) | 5.6 MiB | 11.6 MiB |
| Coordinator snapshot / full refresh | ≈ 0.1 MiB / 35 ms | ≈ 0.1 MiB / 37 ms |

Reproduce: `RUN_PERF=1 pytest tests/perf -s` (in-process numbers) and
`scripts/mock_watchfor.py` + `scripts/measure.py` on the dev environment.

## Development

```text
custom_components/watchfor/   the integration (what the Marketplace installs)
  frontend/watchfor-card.js   the built card bundle (generated, committed)
frontend/                     card source (TypeScript + Lit), tests, harness
blueprints/automation/watchfor/
tests/                        pytest (pytest-homeassistant), 100 % coverage
scripts/                      dev environment, translations, release zip
```

```bash
# Python: tests, lint, types
uv venv --python 3.14 .venv && uv pip install --python .venv/bin/python -r requirements_test.txt -c constraints_test.txt
.venv/bin/pytest --cov=custom_components.watchfor --cov-fail-under=100
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy custom_components/watchfor

# Card: typecheck, tests, build (writes custom_components/watchfor/frontend/watchfor-card.js)
cd frontend && npm ci && npm run check

# Translations: edit scripts/strings_en.py / strings_lt.py, then
python3 scripts/strings_en.py && python3 scripts/strings_lt.py

# Local Home Assistant 2026.12.2 + Mosquitto + fake Zigbee2MQTT devices (podman)
./scripts/dev-up.sh
./scripts/fake-z2m.sh offline "Front door"   # unplug a fake Zigbee device

# Manual-install archive (reproducible): dist/watchfor.zip
python3 scripts/build_zip.py
```

CI runs all of the above plus hassfest and the Marketplace (HACS) validation
on every push and pull request; the committed card bundle must match a fresh
build. The API client in `custom_components/watchfor/api/` has no Home
Assistant imports (aiohttp session injected) so it can become a stand-alone
library.

## Security

Please report vulnerabilities privately: see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) © Innospike, UAB (Lithuania, EU). WatchFor is a service of
Innospike, UAB. This integration is made by WatchFor, not by the Home Assistant
project.
