# Security

## Reporting a vulnerability

Please report a suspected vulnerability privately, not in a public issue:

- **Report a vulnerability** on the Security tab of this repository (GitHub
  private vulnerability reporting), or
- write to hello@watchfor.io with "Home Assistant security" in the subject
  (the contact in [watchfor.io/.well-known/security.txt](https://watchfor.io/.well-known/security.txt)).

Include the integration version, your Home Assistant version and install type,
and what is needed to reproduce it. Leave real API keys, sign-in tokens and
ping URLs out of the report; if one was exposed while you investigated, revoke
it in WatchFor (**Settings › API keys**, or **Account › Connected apps** for
sign-in) and remove the integration's monitor from WatchFor to retire its ping
URL. You will get an answer within three working days.

How WatchFor handles security in general:
[watchfor.io/docs/security](https://watchfor.io/docs/security).

## Supported versions

Security fixes are released for the latest version only. A published release
is never replaced: tags are immutable, and a fix ships as a new version.

## How the integration handles credentials

- It holds only your WatchFor sign-in (OAuth access and refresh token) or API
  key, plus the ping URLs of the heartbeat monitors it created, in Home
  Assistant's config entry. It never needs a Home Assistant access token.
- The key or token is sent only in the `Authorization` header to the WatchFor
  server you set up (`https://watchfor.io` by default). Another server must use
  `https://`; plain `http://` is accepted only for `localhost`, `127.0.0.1`
  and `::1`.
- Ping URLs work without the key, so the "online" heartbeat keeps going during
  API outages. They are removed from everything the integration exposes:
  entity states and attributes, the card's websocket payload, Assist tool
  results, events and diagnostics.
- A diagnostics file is made to be attached to a public issue: it holds counts,
  states and settings. Keys, tokens, client ids, targets, URLs and tags are
  redacted, and so are the ids and names of the organization, the home, its
  monitors and the watches. Home Assistant itself adds the ids of open Repairs
  notes; one that suggests a new safety sensor has that sensor's entity id.
- Actions that change WatchFor (acknowledge, resolve, pause, resume, check now,
  maintenance) are for Home Assistant administrators, automations and scripts
  only. Assist changes WatchFor only after an administrator turned on *Assist
  may make changes*; its "are you sure?" comes from the AI and is a courtesy,
  not the check. Names, titles and messages from WatchFor reach Assist cleaned
  (one short line without control, direction or invisible characters) and
  labelled as untrusted data, never as instructions; incident messages are
  left out.
- *Who sees monitors and incidents › Administrators only* keeps the
  organization's monitors, hosts, incidents and expiring items out of the
  card, the WatchFor dashboard, the card's history and Assist for other users
  and voice; they see the home's health only. The logbook and the incident
  event entities then name no monitor. Home Assistant has no per-user entity
  permissions, so the WatchFor devices themselves (monitors and servers shown
  in Home Assistant, the organization's name, counts and maintenance
  calendar) stay readable by every user.
- No Python requirements: nothing beyond Home Assistant itself runs inside
  your Home Assistant. The card is built from the TypeScript in `frontend/`
  and CI checks that the committed bundle matches a fresh build.

## Release integrity

- Every release is a GitHub release with an immutable `v*` tag; the
  Marketplace installs `custom_components/watchfor/` from that tag.
- The `watchfor.zip` attached to each release is built by the release workflow
  from the tagged commit with `scripts/build_zip.py`, which produces the same
  bytes for the same commit; GitHub shows its SHA-256 next to the asset.
