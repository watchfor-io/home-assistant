# What leaves your home

WatchFor for Home Assistant is built local-first: Home Assistant decides
everything about your home **inside your home**. WatchFor only learns what it
needs to alert you from outside.

## Sent to WatchFor

| What | When | Example |
|---|---|---|
| A heartbeat ("still here") | every minute, only if *This Home Assistant is online* is on | an empty request to your private ping URL |
| A short report for each watch | when it changes and every 10 minutes | summary `Offline devices (1): Front door unavailable (since 22:01)`, plus one row per watched sensor or device (see below) |
| The names of the watches and monitors it creates | at setup and when you add a watch | `Test Home · Water leak` |
| Your home's public address — **only if you tick** *Check if my Home Assistant is reachable from the internet* | once, at setup (and as the target of the HTTPS/certificate checks if you keep them) | `https://ha.example.com` |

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
  monitors it created, in the config entry (`.storage/core.config_entries`).
  Diagnostics downloads redact them.
- In WatchFor: the monitors, pings (with the report, up to 10 KB each) and
  incidents, kept for your plan's history period. WatchFor is
  operated by Innospike, UAB, Lithuania (EU) and hosted in the EU; the ping and API
  endpoints are served through Cloudflare.

## Turning it off

- Untick any watch under *Configure* — its WatchFor monitor is deleted (or
  paused, your choice).
- Remove the integration — every monitor it created is deleted by default.
- WatchFor › Settings › API keys (or Account › Connected apps for sign-in)
  revokes Home Assistant's access at any time.
