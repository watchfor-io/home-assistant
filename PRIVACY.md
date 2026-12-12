# What leaves your home

WatchFor for Home Assistant is built local-first: Home Assistant decides
everything about your home **inside your home**. WatchFor only learns what it
needs to alert you from outside.

## Sent to WatchFor

| What | When | Example |
|---|---|---|
| A heartbeat ("still here") | every minute, only if *This Home Assistant is online* is on | an empty request to your private ping URL |
| "OK" for each watch | when it changes and every 10 minutes | `12 devices online, no low batteries` (counts only) |
| A short reason when a watch fails | only when something is wrong | `Offline devices (1): Front door unavailable (since 22:01)` |
| The names of the watches and monitors it creates | at setup and when you add a watch | `Test Home · Water leak` |
| Your home's public address — **only if you tick** *Check if my Home Assistant is reachable from the internet* | once, at setup (and as the target of the HTTPS/certificate checks if you keep them) | `https://ha.example.com` |

The reasons contain only the names (and the state/value) of things **you
picked**: entities, devices, areas or labels in a watch, or — for *Device
health* — the devices that are currently offline or have a low battery, and —
for *System health* — the product names of integrations that fail to load
(e.g. "Philips Hue", never the account name or e-mail shown on the
integration) and of pending updates. Nothing else from your home ever leaves it.

**Never sent:** your Home Assistant password or tokens, where people or phones
are (GPS, addresses, zone names), camera images or URLs, history, energy data,
or entities you did not pick.

People (`person`), phones (`device_tracker`), zones and location sensors (for
example the Companion app's *geocoded location*) are never pulled into a watch
through an area, floor, label, device or integration. You can still pick one
individually (e.g. "alert me if nobody's phone reported for 2 days"); the flow
then shows a privacy note, and the reason sent to WatchFor only says that the
rule matched (`Anna's phone: matches the rule`) — never the state, address or
coordinates. Location attributes (latitude, address, …) can't be used in a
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
- In WatchFor: the monitors, pings (with the short reason text, up to 10 KB
  each) and incidents, kept for your plan's history period. WatchFor is
  operated by Innospike, UAB, Lithuania (EU) and hosted in the EU; the ping and API
  endpoints are served through Cloudflare.

## Turning it off

- Untick any watch under *Configure* — its WatchFor monitor is deleted (or
  paused, your choice).
- Remove the integration — every monitor it created is deleted by default.
- WatchFor › Settings › API keys (or Account › Connected apps for sign-in)
  revokes Home Assistant's access at any time.
