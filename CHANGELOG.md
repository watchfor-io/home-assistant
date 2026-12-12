# Changelog

All notable changes to WatchFor for Home Assistant. Versions follow
[Semantic Versioning](https://semver.org/); the version in
`custom_components/watchfor/manifest.json` always equals the release tag.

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
