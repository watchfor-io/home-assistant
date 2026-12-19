# Homes P2: the `watchfor.report/v3` contract

Source of truth for the home report and the wire around it, shared by www, the Go services
(ingest, alerting, writer, alert-manager) and the Home Assistant integration 0.6.0. Plan:
`ops/homes-p2-plan-2026-12-14/PLAN.md` (§4, §12, §13), revised by review round #549. Reference
implementation: www `lib/homes/contract/` (`report-v3.ts`, `trim.ts`, `judge.ts`, `judge-state.ts`,
`rules.ts`, `ingest.ts`, `nats.ts`, `rest.ts`). Revision 2 (delta review): the order guard on receive time,
deferred claims, boot ids, raw-at replay dedup, pruning, competing instances. v3.1: private mode (§10),
level-only batteries, Home Assistant's behaviour per home state (§9), claim settings, pause / resume,
the "checks not reporting" safety net, URL patterns and the 409 reasons of POST /homes (§5, §7, §8).
v3.1 review rounds: the stored private setting is Home Assistant's, set only by POST /homes (§2.4, §7), fixed vocabularies
for private items, a report within 60 s of every start (§3.1), 413 for an over-cap body on a home
token (§9). One mode (owner decision 2026-12-18): Home Assistant connects only as a home — `claim` is
accepted and ignored, `claim-preview` and Unmerge are gone, POST /homes never answers `claim_blocked` (§7).
v3.2 (2026-12-18, Home Assistant integration 0.7): the optional `host` block — CPU, memory,
disk and database size of the machine Home Assistant runs on — and the `host_resources` check (§2.5–§2.6),
why an unknown check is unknown (`pending`, §2.7), and the `features` list on every Home answer that tells
Home Assistant which of these the server accepts (§7.1).

**Rule: a contract change goes through this folder first.** Change the TypeScript reference, regenerate
the golden files (§11), review the diff here, merge it in www, then copy the folder into the other repos.
No repo edits its copy alone: every copy is pinned by `../MANIFEST.sha256`.

## 0. Files

| Path | What |
|---|---|
| `bodies/NN-name.json\|.txt` | Ping bodies exactly as a receiver gets them (50 cases, §12). 12 and 13 are trim outputs. |
| `expected/NN-name.json` | Everything derived from that body (generated, §1). |
| `trim/NN-name.input.json` / `.output.json` | A builder's untrimmed report and the reference trim of it (§3.1). |
| `sequences/inputs/NN.json` / `sequences/expected/NN.json` | 17 sequences of ordered steps — `{received_ms, body}`, `{received_ms, home_checks_removed: [...]}` or `{received_ms, home_reset}` — and what the judge does at each (§5). |
| `schema.json` | The sender contract as JSON Schema draft 2020-12 (generated from zod, §3). |
| `defaults.json` | Every constant: limits, patterns, Cf ranges, rows, urgency → rule, budgets, headers, Valkey keys (§8). |
| `battery-levels.json` | Home Assistant's battery level table with the default thresholds (§8). |
| `quiet-windows.json` | Quiet-window cases incl. midnight and DST (§8). |
| `host-cases.json` | The `host` block, its `limits` and `host_unavailable`: 49 cases, each a whole body, what receivers keep (`host` or `null`, `host_unavailable` or `""`) and its sender issues (§2.5). |
| `wire/` | Valid and invalid examples of the ingest answers, NATS payloads and REST bodies (§6, §7, §9). |

Every body in `bodies/` is received at `received_at_ms = 1797274205000` (2026-12-14T18:50:05Z).

## 1. `expected/*.json`

```
{ fixture, received_at_ms,
  sender:     { bytes, schema_valid, issues[], sender_ok },          §3   (HA's tests)
  p0:         { structured, line },                                   existing readers (../README.md §1)
  ingest:     { kind },                                               §9   (ingest)
  normalised: <HomeReportV3>,                                         §2   (www, alerting, writer)
  host:       <HomeReportV3Host> | null,                              §2.5 (writer, www; alerting ignores it)
  judge:      { judged, metrics, checks[], verdict, replays[] },      §4   (alerting; empty judge state)
  rules:      [ { key, group, board_group, row, problem, gone } ],    §8   (www rule sync, defaults)
  writer:     { slim_header } }                                       §6   (writer)
```

## 2. Receiver normalisation (`parseHomeReportV3`)

Lenient: unknown fields are ignored at every level; an invalid optional field is dropped (its zero form);
a check or item that fails a required field is dropped and counted. Zero forms: strings `""`, timestamps
and numbers `null`, objects `null`, counts `0`.

**Text** ("text ≤ N"): a JSON string of at most N **Unicode code points** (counted before cleaning; Go
`utf8.RuneCountInString`, Python `len`), then cleaned: lone surrogates, U+FFFD and the **Unicode 17.0 `Cf`
set** removed — pinned as ranges in `defaults.json` `report.format_char_ranges_unicode_17` (00AD, 0600–0605,
061C, 06DD, 070F, 0890–0891, 08E2, 180E, 200B–200F, 202A–202E, 2060–2064, 2066–206F, FEFF, FFF9–FFFB,
110BD, 110CD, 13430–1343F, 1BCA0–1BCA3, 1D173–1D17A, E0001, E0020–E007F); never use the runtime's `\p{Cf}`.
Then CR, NEL, U+2028, U+2029 → line break; other controls → one space; credentials and ping URLs masked
**while the line breaks are still there** (www `redactString`, Go `go-redact/text.go`) plus the loose
report ping-path rule (`/p/<16+ token characters>` → `[ping URL redacted]`); then whitespace collapsed and
trimmed. Empty after cleaning = invalid. **No reader re-caps a cleaned string**: masking can make it longer.

**Integer**: a JSON number whose value is a whole number within ±(2^53 − 1), whatever its spelling
(`600`, `600.0`, `6e2`); `1e400` and `9007199254740993` are not (body 28). Go: decode with `UseNumber`,
then `Float64()` and test.

**Date-time**: matches the RFC 3339 pattern in `schema.json` (real calendar date, seconds, ≤ 9 fraction
digits, `Z` or `±HH:MM`), converted to unix seconds (fraction floored), shifted by `skew_s`, refused when
outside `[recv_s − 400 d, recv_s + 1 d]`, then capped at `recv_s` (`recv_s = floor(received_ms / 1000)`).
Output: UTC, whole seconds, `2026-12-14T18:49:00Z` (Go `time.Unix(s, 0).UTC().Format("2006-01-02T15:04:05Z")`).

### 2.1 Envelope

Checked in this order; the first failure gives `valid: false`, that `error` and every other field zero.

| Step | Rule | `error` |
|---|---|---|
| 1 | body trimmed (JS `String.prototype.trim`: a leading BOM goes, ../README.md §1) starts with `{` | `not_json` |
| 2 | at most 65,536 bytes of UTF-8 | `too_large` |
| 3 | **sniff** `"schema"[ \t\n\r]*:[ \t\n\r]*"watchfor\.report/v3"` — JSON whitespace only (an NBSP is not, body 34; `\/` is not the literal, body 27) | `schema` |
| 4 | parses as JSON (duplicate keys: the last wins, as in Go and Python) | `not_json` |
| 5 | is an object | `not_object` |
| 6 | `schema` is exactly `watchfor.report/v3` | `schema` |
| 7 | `mode` is `refresh` or `change` | `mode` |
| 8 | `checks` is an array | `checks` |

| Field | Rule |
|---|---|
| `summary` | text ≤ 1,000, else `""` |
| `priority` | `"safety"`, else `""` |
| `source` | object, else all `""`. `kind` `^[a-z0-9][a-z0-9_-]{0,39}$`; `name` text ≤ 120; `version`, `platform_version` text ≤ 40; `instance` `^[0-9a-f]{64}$`; `instance_short` = first 8 of `instance` (or `""`); `time_zone` `HOME_TIME_ZONE_RE` ≤ 64; `language` `HOME_LANGUAGE_RE` ≤ 16. Each invalid field → `""`. `private`: `true` only when sent as `true` (§10), else `false`. |
| `sent_at` | integer ms within `[received_ms − 400 d, received_ms + 1 d]`, else `null` (still judged; display only) |
| `seq` | integer ≥ 0, else `null` |
| `boot` | `^[A-Za-z0-9_-]{16,64}$`, else `""` (never persisted by the sender, ≥ 96 random bits: `secrets.token_urlsafe(16)`) |
| `skew_s` | when `sent_at` is set and `|received_ms − sent_at| > 60,000`: `round_half_away((received_ms − sent_at) / 1000)`, else 0 |
| `interval` | integer 60–3,600 (seconds between refresh reports), else 600 |
| `checks_truncated` | `true` when sent as `true`, or when more than 64 checks were sent (only the first 64 raw entries are read, body 29) |
| `invalid_checks` | checks dropped for a required field |
| `duplicate_checks` | valid checks dropped because an earlier **valid** one had the same key (the first wins; an invalid one never blocks a later valid one, body 31) |

### 2.2 Check

| Field | Rule |
|---|---|
| `key` | **required**: a string matching `^[a-z0-9][a-z0-9_]{0,47}$` exactly (no trim, no case folding) |
| `group` | **required**: `safety`, `devices_offline`, `batteries_low`, `batteries_critical`, `system`, `watches` |
| `status` | **required**: `ok`, `problem`, `paused`, `unknown` |
| `name` | text ≤ 120, else **the key** (optional for senders; a verdict is never dropped for a cosmetic field) |
| `origin` | `preset` / `watch`, else `""` |
| `since` | date-time, else `null` |
| `summary` | text ≤ 1,000, else `""` |
| `cause` | `sensors_gone` when `status = problem` **and the group is not a battery group**, else `""` |
| `severity` | `critical` / `warning` / `notify` (Home Assistant's hint, display only), else `""` |
| `fix_url` | matches `HOME_FIX_URL_RE` (§3.2), else `""` |
| `counts` | `{problem, ok}`: each an integer 0–1,000,000 as sent, else counted from the kept items |
| `last_problem` | object with `at` and `cleared_at` date-times (both valid, `at ≤ cleared_at` after normalising), `at_raw_s` (unix seconds of `at` exactly as sent: no skew shift, no cap), `cause` (`sensors_gone`, never on a battery group, else `""`) and `summary` text ≤ 200 (else `""`); otherwise `null` |
| `items` | an array (else `[]`); the first 50 raw entries are read (body 30); invalid ones dropped and counted in `invalid_items`; kept items ordered not-OK first, then OK, each in the sender's order |
| `pending` | v3.2 (§2.7): only when `status` is `unknown`, one of `defaults.json` `pending.reasons`, else `""` |
| `pending_until` | v3.2: only with `pending: starting`; a date-time shifted by the skew and within the window but **not capped at receive** (it is usually ahead), else `null` |
| `truncated` | `true` when sent as `true`, or when more than 50 items were sent |

### 2.3 Item

| Field | Rule |
|---|---|
| `ok` | **required** boolean |
| `id` | text ≤ 200, else `""` |
| `name` | text ≤ 200, else `id`; neither → item dropped |
| `area`, `integration` | text ≤ 200, else `""` |
| `kind`, `device_class` | `^[a-z0-9][a-z0-9_-]{0,39}$`, else `""`; in private mode only a word of `defaults.json` `private_mode.item_kinds` / `private_mode.device_classes` (§2.4) |
| `state` | text ≤ 40, else `""` |
| `since` | date-time, else `null` |
| `icon` | `^mdi:[a-z0-9]+(-[a-z0-9]+)*$` ≤ 70, else `""` |
| `battery` | **only on items of a `batteries_low` / `batteries_critical` check**: `{pct, level: ok\|low\|critical, safety: boolean}` with `level` and `safety` valid, else `null`. `pct`: a finite number 0–100, or `null` when not sent (a **level-only** battery: a binary "battery low" sensor, body 38) or in private mode; a `pct` sent but invalid makes the battery `null`. Always `null` on other checks. |

Nothing else of an item is kept: `value`, `unit`, `threshold` (v1 fields) never reach the output.

### 2.4 Private mode (`source.private: true`, §10)

**Which mode applies**: a report is private when the home's STORED setting says so **or** its
`source.private` is `true`. The stored setting (www `home.private`, `Home.private`) is **Home Assistant's
choice** (asked in its setup and options; owner decision) and is set **only by POST /homes `private`**
(Home Assistant re-sends it when the user changes the option, §7) — there is no PATCH for it. **A report
never changes it**: `source.private: true` makes that one report private (a report can raise the mode for
itself), and `false` or no flag never lowers the stored setting. Every reader that knows the stored setting passes it as `parseHomeReportV3(…, {private})`: www
always; alerting and the writer through their read-only DSN (`SELECT (monitor_id, private, silence_seconds) ON home`, §5).
A reader without it relies on the report flag. Residual risk: a sender that leaves private mode without
telling WatchFor, read by a reader without the stored setting, sends names that this reader keeps; the
sender is the one that promised privacy (bodies 37, 39, 41 and 42 are the leaky-sender cases).

Receivers enforce it whatever the sender sent:
- **Checks**: a key that is neither a preset key nor `watch_<n>` / `watch_<12 hex>` makes the check
  **dropped** (counted in `invalid_checks`), whatever `origin` it claims (body 37's `grandma_fridge`, body
  39's `anna_bedroom_window`). Every kept check is **named by its key** — the sender's name and `origin` are
  never trusted; titles use the registered name anyway (§4). `fix_url` loses its query (a query can name an
  entity). `summary` is rebuilt from the verdict (`homePrivateCheckLine`: "1 sensor reports a problem", "2
  devices report a problem", "1 battery reports a problem", "Sensors gone from Home Assistant", "OK",
  "Paused", "Unknown" — noun by group: safety/watches sensor, devices_offline device, batteries battery,
  system item); `last_problem.summary` is `""`.
- **Items**: no `id`, `name`, `area`, `integration`, `since` or `icon`; named `Item 1`, `Item 2`, … in the
  sender's order (an item needs only `ok`); `state` only from `defaults.json`
  `private_mode.item_states` (case-insensitive, stored in that spelling), else `""`; `kind` only from
  `private_mode.item_kinds` (Home Assistant's report kinds) and `device_class` only from
  `private_mode.device_classes` (Home Assistant's device classes, 2026.12), exact match, else `""` (body
  41: a free word could hold a name); `battery.pct` `null`.
- **Envelope**: `source.name` (the home's own name, often an address) is `""`; the top-level `summary` is
  rebuilt (`homePrivateReportLine`: "All 8 checks OK", "3 checks report a problem").
- **Raw-body readers** (the P0 rule, ../README.md §1) show **no line** for a private body: one that parses
  when its `source.private` is `true` wherever `source` sits (body 42 puts it after `checks`) or its head
  (before the first `"checks"` key) matches `"private"[ \t\n\r]*:[ \t\n\r]*true`; one that doesn't
  parse (cut) by its head alone (body 40 is cut and still shows none).
- **The writer** never stores a v3-looking body raw (§6).

A UI shows `<registered check name> · <summary>` ("Water leak · 1 sensor reports a problem").

### 2.5 Host resources (`host`, v3.2; `parseHomeHostV3`)

Home Assistant integration 0.7+ may add one top-level `host` object: the machine Home Assistant runs on,
read from the **Supervisor API** (Home Assistant OS, Supervised) or **psutil** (Container, Core). Home
Assistant judges the readings against its own limits (defaults: disk ≥ 90 % or < 2 GB free; memory ≥ 90 %
for 15 min; CPU ≥ 90 % for 15 min; an optional database size) and reports the verdict as the
**`host_resources`** check (§2.6). WatchFor never judges the numbers: it stores them for the home page's
24-hour lines and the API.

| Field | Type | Unit | Sender rule (schema.json `$defs/host` + §3) | Receivers |
|---|---|---|---|---|
| `cpu_pct` | number | % of all cores | 0–100; at most one decimal, an integral value as an integer | rounded to one decimal (half up) |
| `mem_pct` | number | % | as `cpu_pct` | as `cpu_pct` |
| `disk_pct` | number | % of Home Assistant's data disk | as `cpu_pct` | as `cpu_pct` |
| `disk_free_bytes` | integer | bytes | 0 – 2^53 − 1, ≤ `disk_total_bytes` | integer rule (§2) |
| `disk_total_bytes` | integer | bytes | 1 – 2^53 − 1 | integer rule |
| `mem_used_bytes` | integer | bytes | 0 – 2^53 − 1, ≤ `mem_total_bytes` | integer rule |
| `mem_total_bytes` | integer | bytes | 1 – 2^53 − 1 | integer rule |
| `db_bytes` | integer, **optional** | bytes | 0 – 2^53 − 1; left out when unknown | invalid → `null`, the rest kept |
| `source` | `"supervisor"` \| `"psutil"` | — | where the numbers came from | exact match |
| `sampled_at` | date-time | — | when Home Assistant read them: within 600 s before `sent_at`, never after it | date-time rule (§2: skew shift, window, cap at receive) |
| `limits` | object, **optional** | — | the limits Home Assistant judges against (below) | invalid → `null`, the readings kept |

`host.limits` (schema.json `$defs/host_limits`): shown next to the readings ("Alert at ≥ 90 % for 15 min"),
never used by WatchFor to judge.

| Field | Type | Unit | Sender rule | Receivers |
|---|---|---|---|---|
| `cpu_pct` | number | % | a problem at or above this; 0–100, at most one decimal | rounded to one decimal |
| `cpu_for_s` | integer | seconds | … held this long; 0 (at once) – 86,400 | integer rule |
| `mem_pct` | number | % | as `cpu_pct` | as `cpu_pct` |
| `mem_for_s` | integer | seconds | as `cpu_for_s` | as `cpu_for_s` |
| `disk_pct` | number | % | a problem at or above this disk use | as `cpu_pct` |
| `disk_free_min_bytes` | integer | bytes | … or with less than this free; 0 = off; 0 – 2^53 − 1 | integer rule |
| `db_max_bytes` | integer, **optional** | bytes | a problem above this database size; left out = off; 1 – 2^53 − 1 | invalid → `null`, the rest kept |

Unknown fields inside `limits` are ignored; any required field invalid → `limits: null`.

**`host_unavailable`** (top level, optional, `"no_source"` \| `"permission"` \| `"error"`): why a report
carries no readings — neither the Supervisor nor psutil exists on this install, Home Assistant was refused
access, or reading failed this time. An **exclusive alternative** to `host`: receivers read it only from a
valid v3 report with **no `host` member** (`expected.host_unavailable`, `parseHomeHostUnavailableV3`; `""`
otherwise); a sender that sends both has sender issue `host_with_unavailable` and the readings win. Private
mode keeps it (a fixed vocabulary).

- **Receivers keep the block whole or not at all**: any required field invalid, free above total, used above
  total, or a sample more than **900 s** before the receive time (after the skew shift) → `host: null`. Only
  an invalid `db_bytes` is dropped alone. Unknown fields inside `host` are ignored. Byte counts are never
  re-checked against the percentages (the Supervisor counts reserved blocks and caches its own way).
- **Not a v3 report** (any §2.1 envelope error) → `null`; the block never changes how checks are read,
  judged or trimmed by a receiver, and a report without it (every report before integration 0.7) is read as
  before.
- **Private mode keeps it whole** (§2.4, §10): numbers about the machine, no names, ids or personal data.
- **Size**: at most ~480 bytes with `limits` (~330 without) of the 9,800-byte budget; the ingest's
  10,240-byte cap and its 413 are unchanged. A sender that must trim drops `host` (or `host_unavailable`)
  after the check names and before any summary (§3.1).
- Where it sits: anywhere in the object; Home Assistant writes it (or `host_unavailable`) after `interval`,
  before `checks`.
- Readers: the writer stores one `home_host_samples` row per valid report that carries a valid `host` or a
  `host_unavailable` (§6); www reads those rows for the home page and `GET /v1/homes/{id}` `host`. Alerting
  ignores both.

### 2.6 The `host_resources` check

A preset (`defaults.json` `presets`, `private_mode.preset_keys`) in group **`system`** named "Home Assistant
host resources" (registered through POST /homes and `PUT /checks` like every check). Its rules, incident,
routing (the System row), quiet hours, digest and sensors-gone handling are those of every check (§4, §8).

- `status`: `problem` while a resource is over its limit; `ok` otherwise; `unknown` while Home Assistant
  can't read its source this time (a Supervisor restart: no metrics, so its rules keep their state);
  `paused` when the user switched host resources off in Home Assistant without removing the check. An
  install with neither source sends `host_unavailable: "no_source"` and does not register the check;
  WatchFor shows "Not available on this install" with the how-to for that reason.
- `items`: one per resource Home Assistant judges, `kind` one of `defaults.json` `host.item_kinds`
  (`host_cpu`, `host_memory`, `host_disk`, `host_database` — also in `private_mode.item_kinds`), `ok: false`
  when over its limit, problems first; standard mode names them "CPU", "Memory", "Disk", "Database" (Home
  Assistant's language; a nameless one is still sender issue `item_unnamed`). **Receivers name a system item by
  its kind** (`defaults.json` `system_kinds.names`; on any check, by the item's `kind`) when it has neither a
  name nor an id, and always in private mode — system words,
  not personal data — so a private home's notification says "Disk", never "Item 1" (bodies 45, 50, 51).
  WatchFor colours the matching bar by `kind`.
- `summary` (standard mode) in Home Assistant's words ("Disk 92 % full · 2.4 GB free"); in private mode
  receivers rebuild a **System** check's problem summary from its failing system kinds
  (`system_kinds.problem_words`, joined with " · ": "Memory over its limit", "Memory over its limit · Disk
  nearly full" — in `system_kinds.kinds` order; `homeSystemProblemLine`; none of them → the usual private
  line), any other
  status as every private check (§2.4). `severity: warning` as the hint; no `cause` (a source that goes away
  is `unknown`, never `sensors_gone`).

### 2.6a System items of Home Assistant 0.7.2

Two more item kinds in `private_mode.item_kinds` and `system_kinds` (System checks, e.g. `system_health`):

| `kind` | Means | Name | Problem words |
|---|---|---|---|
| `error_spike` | Home Assistant's error log far above its own baseline (counts only, never a log line) | Error log | Error log spiking |
| `addon_stopped` | a Supervisor app (an add-on before Home Assistant 2026.12: Settings › Apps) with boot `auto` stopped or errored for 10 min or more | App | App stopped |

Standard mode is unchanged (Home Assistant's own names and summary; a nameless one is named by kind).
Private mode names them by kind and words a System check's problem from them (body 51).

### 2.7 Why a check is unknown (`pending`, v3.2)

Home Assistant 0.7+ says why a check is `unknown`, so WatchFor can show words instead of "No report yet".
Fixed words only — no names — so private mode keeps them. Display only: an `unknown` check has no metrics
whatever its reason (§4), so its rules keep their state.

| `pending` | Meaning (WatchFor's words, short · long) |
|---|---|
| `starting` | Home Assistant just started; with `pending_until`, when it judges the check · "Checking — Home Assistant just started, judged from 19:42" |
| `first_check` | the check was just added and hasn't run yet · "Waiting for the first check" |
| `waiting_for_sensor` | a sensor it needs isn't there yet · "Waiting for a sensor" |
| `not_seen_yet` | its sensors haven't reported since Home Assistant started · "Sensors not seen yet" |
| `sensors_unavailable` | its sensors are unavailable in Home Assistant · "Sensors unavailable" |
| `nothing_to_check` | it watches nothing right now (no sensors match) · "Nothing to check" |
| `sensors_gone` | its sensors left Home Assistant, not yet judged a problem · "Sensors gone" |
| `schedule` | a scheduled check that isn't due yet · "Waiting for its schedule" |
| `zigbee_waiting` | the Zigbee coordinator isn't ready yet · "Waiting for the Zigbee coordinator" |

`pending_until` goes only with `starting` (UTC or with an offset; shown in the viewer's time format). Sent only
while the server's Home answers list `check_pending` (§7.1); an older server would ignore both fields anyway.

## 3. Sender contract (Home Assistant 0.6.0)

A conforming body passes `schema.json` **and** has no `issues` (`homeReportV3SenderIssues`). Required
top-level fields include `seq` and `boot` (§5).

| Issue | Rule |
|---|---|
| `bytes` | at most 9,800 bytes of UTF-8 |
| `bom` | no byte-order mark |
| `summary_not_first` | `summary` is the first key (`^\{[ \t\n\r]*"summary"[ \t\n\r]*:`): a cut body still yields it |
| `summary_too_long` | the top-level `summary` is at most **200 UTF-16 code units** (older readers show nothing longer) |
| `schema_not_literal` | the body matches the receivers' sniff (§2.1 step 3) |
| `not_json`, `schema` | parses, and passes `schema.json` |
| `duplicate_key` | check keys are unique |
| `cause_without_problem` | `cause` only with `status: problem` |
| `cause_on_battery_check` | no `cause` and no `last_problem.cause` on `batteries_low` / `batteries_critical` (a dead battery shows under devices offline) |
| `header_after_checks` | `mode` (and `priority`, when sent, and `source` with `"private":true` in private mode) come before the top-level `"checks"` key — the ingest and the raw-body readers sniff only that head (body 42) |
| `battery_pct_form` | an integral `battery.pct` is written as an integer (`8`, never `8.0` or `8e0`; Python `int(pct)`), so Python and JavaScript measure the same bytes |
| `priority_on_refresh` | `priority` only with `mode: change` (and only when a Safety check's status changed) |
| `last_problem_order` | `last_problem.at ≤ cleared_at` |
| `item_unnamed` | every item has a `name` or `id` that is **not empty once cleaned** (§2); not in private mode |
| `private_item_fields` | private mode: no item carries `id`, `name`, `area`, `integration`, `since` or `icon` |
| `private_item_state` | private mode: an item `state` is one of `private_mode.item_states` |
| `private_item_kind` | private mode: an item `kind` is one of `private_mode.item_kinds` and its `device_class` one of `private_mode.device_classes` |
| `private_fix_url` | private mode: `fix_url` without a query |
| `private_battery_pct` | private mode: batteries are level-only (no `pct`) |
| `private_summary` | private mode: no check `summary`, no `last_problem.summary` (the top-level `summary` is generic: "Home · 3 checks report a problem") |
| `private_key` | private mode: a preset's key is a preset key (`defaults.json` `private_mode.preset_keys`); any other check's key is `watch_<n>` or `watch_<12 hex>` — never derived from a name |
| `private_name` | private mode: a custom watch is named `Watch <n>` |
| `item_order` | within a check, every `ok: false` item comes before every `ok: true` item |
| `battery_outside_battery_check` | `battery` only on items of the two battery checks |
| `battery_missing` | every item of a battery check carries `battery` |
| `battery_ok_mismatch` | `ok` is `true` exactly when `battery.level` is `ok` |
| `battery_wrong_check` | `batteries_critical` lists only `critical` batteries; `batteries_low` lists `low` and `ok` ones |
| `host_inconsistent` | `host`: `disk_free_bytes` ≤ `disk_total_bytes` and `mem_used_bytes` ≤ `mem_total_bytes` |
| `host_stale` | `host.sampled_at` within 600 s before `sent_at` (`defaults.json` `host.sender_max_age_seconds`), never after it |
| `pending_without_unknown` | `pending` only with `status: unknown` |
| `pending_until_without_starting` | `pending_until` only with `pending: starting` |
| `host_with_unavailable` | `host_unavailable` only without `host` |
| `host_number_form` | `host` numbers in their minimal form: a percentage with at most one decimal and an integral one as an integer (`12`, never `12.0`; Python `round(x, 1)`, then `int` when whole), byte counts and `limits.*_for_s` as integers (never `3.1e10` or `8000000000.0`) |

**Invariant** (tested over the fixtures and every ajv-accepted document of the ~13,800-document mutation
corpus): a conforming body normalises with `valid: true`, no check and no item dropped.

Python: use `re.fullmatch` (Python's `$` also matches before a final newline) and `re.ASCII`.

### 3.1 Building and trimming a report (decision B, final)

- Complete snapshot every time; never chunked. `mode: change` (debounce 3 s, ≥ 5 s apart) or `refresh`
  (every 600 s). `X-WatchFor-Priority: safety` and `"priority":"safety"` only when a Safety check's status
  changed. `seq` +1 for every report built; a new `boot` at every start / integration load —
  never persisted, ≥ 96 random bits (`secrets.token_urlsafe(16)`). `battery.pct` as an int when integral.
- A new boot sends its first report at least 3 s after load, through the change debounce
  (`defaults.json` `ingest.client_budget.firstReportAfterLoadSeconds`), so it rarely shares a receive second
  with the previous boot's last report.
- **…and within 60 s of every start or integration load** (`ingest.client_budget.firstReportWithinSeconds`),
  in every home state (a `refresh` in `paused` / `waiting_for_slot`, §9), without waiting for any start-up
  grace: every check is listed, a check still in its grace as `status: "unknown"` (no metrics, so its
  rules keep their state). The safety net counts from this report (§5 step 7): a restart shorter than
  `silence_seconds` is no resumption, so a sender that reports only after its grace fires "checks not
  reporting" (`sequences/17`; `16` is the conforming sender).
- A retry re-sends only the newest report built (or rebuilds one with a new `seq`); never an older `seq`.
- Device health is three checks (plan §8.5–8.6): `devices_offline`, `batteries_low` (`low` batteries as
  problems, `ok` batteries as OK items) and `batteries_critical` (`critical` batteries only).
- Trim with `trimHomeReportV3` (`lib/homes/contract/trim.ts`), golden-tested by `trim/`: order checks
  (problems first, then `safety, devices_offline, batteries_critical, batteries_low, system, watches`),
  keep 64 (`checks_truncated`), 50 items each (`truncated`); then, while over 9,800 bytes, each step
  re-measured: **OK items** (the last OK item of the check with the most, ties → the later check) →
  **not-OK items** (same) → **names** (last check first) → **`host` / `host_unavailable`** (v3.2, `trim/05`;
  `trim/06` keeps it)
  → **`summary` / `since` / `fix_url`** → `counts` / `pending_until` /
  `origin` / `severity` / `last_problem.summary` / an empty `items` → `last_problem` → only for
  pathological reports (`trim/04`) the last checks, with `checks_truncated`. A check that lost items gets
  `truncated: true`; a key the trimmer adds goes at the end of its object. Size = UTF-8 bytes of
  `json.dumps(r, separators=(",", ":"), ensure_ascii=False)` (byte-identical to the outputs when numbers
  are ints; compare parsed JSON otherwise).
- A binary "battery low" sensor is sent level-only (`battery` without `pct`), its level by
  `homeBinaryBatteryLevel`: off → `ok`; on → `low`, or `critical` when a Safety check watches the device
  (`battery-levels.json` `binary_cases`). It goes in `batteries_low` / `batteries_critical` by that level
  like any other battery.
- `last_problem`: the newest episode of an OK check that started and cleared since the check was last
  reported OK, with `cause: "sensors_gone"` for a sensors-gone episode; kept for 15 minutes after
  `cleared_at`, then left out.

### 3.2 Tightenings of plan §12.1

1. `additionalProperties: false` at every level; `name` optional; `seq` / `boot` / `last_problem.cause` added.
2. `fix_url`: `^https://my\.home-assistant\.io/redirect/[a-z0-9_]{1,64}/(\?[A-Za-z0-9._~%=&+-]{1,200})?$`
   (≤ 300): Home Assistant's own "My" redirects only.
3. `source.time_zone` and `source.language` have patterns.
4. Date-times carry an explicit ASCII RFC 3339 pattern.
5. Lengths count code points everywhere (JSON Schema semantics).

## 4. Judge (alerting `internal/homes`; `judgeHomeReport`)

- `judged` = `normalised.valid`. Not judged → the envelope goes on unchanged: no `home.*` metric at all, so
  every check rule keeps its state (frozen).
- Metrics per check (`homeCheckValues`; review P1):

| status | `cause` | `home.check.<key>.problem` | `home.check.<key>.gone` |
|---|---|---|---|
| `ok` | — | 0 | 0 |
| `problem` | `""` | 1 | 0 |
| `problem` | `sensors_gone` | **0** | 1 |
| `paused`, `unknown` | — | absent | absent |

  A gone check is **not a problem for the alarm rule** (v3.2, 2026-12-19): `sensors_gone` says its sensors
  can't report — not a reading — so problem → gone resolves the problem incident and opens the gone one
  (the gone rule's own severity), OK → gone raises no problem alert, and OK again resolves the gone one
  (`sequences/05`). This closes the alarm incidents Home Assistant 0.6.x opened on sensors that couldn't
  report (it sent that as a plain problem, `cause: ""`) once 0.7 names the same state `sensors_gone`.
  **Senders**: `sensors_gone` only when no failing item is a real reading; a check whose last reading
  was a problem (a leak sensor that reported wet, then went silent) stays `problem` without a cause, so
  its alarm stays open. `home.checks.problem_count` = checks with `status: problem` (either cause). A
  quiet check (§5: missing from N reports) still sets only `gone = 1` (its problem rule keeps its state).
- Verdict `results.response.home`: `{v: 1, mode, sent_at, checks_truncated, checks: {<key>: {s, cause, sev,
  name, group, sum, since, failing, more, fp, fix, quiet}}}` with every kept check (`quiet: false`; §5 adds quiet keys). `sent_at` = the report's, or
  `received_ms` when `null` (display only). `failing` (status `problem` only): the first 20 `ok: false`
  items as `{id, n, a}`; `more` = the rest; `fp` = first 8 hex of sha256 over the identities (`id`, else
  `name`) of **all** `ok: false` items, sorted by UTF-8 bytes, joined with `\n`; `""` when none.
- `metadata.trigger_value.response.home` of a check alert = the verdict with **only that rule's check**
  (`slimHomeVerdictForCheck`).
- Names: titles and notification text use the **registered** name (www `home_check.name`, cleaned at
  registration). The report's `name` (or the key) is a display fallback only.
- Replays (empty state): every OK check whose `last_problem.cleared_at ≥ recv_s − 900`. Envelope
  (pinned): `prober_name: "home-judge"`, `run_id: "hc-<job>-<key>-<unix s of at>"`, `executed_at` = the
  normalised `at`, `results.success = true` (`run_id` uses `at_raw_s`), metrics only `home.check.<key>.problem = 1` — or
  `home.check.<key>.gone = 1` when `last_problem.cause = sensors_gone`. The real envelope follows.

## 5. Across reports (`judge-state.ts`; `sequences/`)

`received_ms` is always the **ingest receive time**: `server.Event.timestamp`, which coalescing (the flushed
event keeps the original receive time), the write-ahead log and NATS redelivery all preserve, **as the
scheduler's envelope carries it: `executed_at`, truncated to whole seconds** (the scheduler is unchanged), in
ms — always a multiple of 1,000. Every receive-time comparison is therefore at second granularity; a tie
between two boots goes to the current boot (`received_ms ≤ boot_since_ms` → `stale_boot`, `sequences/11`).
**Never** the time a service processes the envelope. This supersedes decision C's first sketch (an NTP
jump-back reset of a `sent_at` mark): ordering is `boot` / `seq` only, replay dedup uses the raw `at`, and no
clock is ever reset.

`stepHomeJudge(state, body, received_ms)` is the reference for alerting's Valkey `hc:<job>` state:

1. Not a valid v3 report → `not_judged`, nothing changes.
2. **Order guard** (`homeOrderGuard`; decision C and delta review P1); `sent_at` is never used:
   - same `boot`: `seq` above the mark → `accepted`; otherwise, received more than 15 min after the newest
     accepted report → `seq_reset` (accepted, mark reset — the safety valve for a counter that restarted);
     else `stale_seq`;
   - another boot in `superseded` (the last 16 boots a newer one replaced) → `stale_boot`, with
     `competing: true` when received after the current boot's first report (a second live instance on the
     token; the newest boot wins);
   - another boot received **no later than the current boot's first report** (`received_ms ≤
     boot_since_ms`) → `stale_boot`: a straggler from an old, forgotten or never-seen boot never resolves a
     check and never locks out the live boot (`sequences/02`, `06`, `07`);
   - otherwise a new boot → accepted (`boot_since_ms` = its `received_ms`), the old one into `superseded`;
   - no valid `boot` + `seq`: `unordered` (judged) only while no boot is known, else `stale_unordered`.
   Dropped reports leave the envelope and the state unchanged.
3. Metrics as §4.
4. **Replay dedup**: an OK check's in-window `last_problem` replays when its `at_raw_s` is newer than the
   newest one stored for the check AND the stored state is not already that kind (`problem`, or `gone` for a
   sensors-gone episode). Dedup uses the raw `at`, so a skew crossing the 60 s threshold never replays an
   episode twice (`sequences/03`). Every valid `last_problem` of an OK check raises the stored stamp.
5. **Went quiet**: a stored key missing from the report counts a miss only on a `refresh` without
   `checks_truncated`; from 3 misses on, every judged report carries `home.check.<key>.gone = 1` (not in
   `problem_count`) and a verdict entry `{s: "problem", cause: "sensors_gone", name, group}` (the name and
   group stored from its last report, `quiet: true`, other fields empty), so alert-manager still gets
   `home_check`. Every other verdict entry has `quiet: false`. A key present again starts from 0.
6. **Pruning**: a key missing more than 8 days is forgotten (`pruned`, `sequences/10`); a key `PUT /checks`
   removed is forgotten at once — www publishes `alerting.homes.checks.removed` `{organization_id,
   scheduler_id, home_check_keys, reason: "home_check_removed"}` after switching its rules off
   (`sequences/04`). Only the www NATS user may publish it (granted explicitly, below); alerting checks the
   job is that organization's and ignores every key that still has an enabled rule on the job. It is its
   own subject: the scheduler-only form of `alerting.state.reset` would reset every rule of the job.
   The ownership check reads www's tables through alerting's optional `alerting.homes.watchfor_dsn`, a
   **least-privilege, read-only** role: `SELECT (id, organization_id, scheduler_job_id) ON monitor` and
   `SELECT (monitor_id, private, silence_seconds) ON home` only — the second so alerting (and the writer,
   through its own read-only DSN with the same grants) passes the home's stored private setting to the
   parser (§2.4), and so the safety net (step 7) reads each home's own `silence_seconds`: a gap longer than
   the home's silence is a resumption, so alerting needs that home's value, not a default. The grant, as the
   role's owner runs it:
   `GRANT SELECT (id, organization_id, scheduler_job_id) ON monitor TO <role>;`
   `GRANT SELECT (monitor_id, private, silence_seconds) ON home TO <role>;`
   A role granted only `(monitor_id, private)` fails the safety net's read (`permission denied for table
   home`), so the column goes into the grant before alerting reads it. Without that DSN, alerting
   **ignores** every checks-removed command (fail closed), removed keys age out through the 8-day prune,
   and private mode rests on the report flag.

**NATS permissions**: `alerting.homes.checks.removed` and `alerting.homes.reset` (step 7) are published by
the **www user only**, and each is **granted explicitly**: the www user's publish allow-list names both
subjects (never a wildcard such as `alerting.>` or `alerting.homes.>`), and no other user's publish list
covers them (alerting only subscribes). A missing grant drops a fire-and-forget publish silently (core NATS
answers with an async permissions error only), so the grants go in before www publishes either subject
(`nats.ts` `HOME_WWW_ONLY_SUBJECTS`).

**Two instances on one token**: the writer's slim header carries `boot` and `seq`; www runs
`homeCompetingInstance` over the stored reports and shows "Two Home Assistant instances use this home's
token" while a superseded boot sent within the last hour (`sequences/08`). Alerting counts competing reports
(`step.competing`) and notes `competing_ms`.

7. **Safety net** ("checks not reporting"; review #555 P2-2): an accepted report carries
   `home.reports.stale = 0` and stamps `last_report_ms`, `last_ping_ms` and the report's `interval`. Every
   other ping of the home (a dropped or unjudged body; not a competing instance's) stamps `last_ping_ms`.
   An alive ping (empty body; reason `alive`), once any report was ever accepted: when the gap since the
   previous ping is longer than the home's `silence_seconds` (or the clock was reset), it is a
   **resumption** and stamps `alive_resumed_ms`; it carries `home.reports.stale = 1` when `received −
   max(last_report_ms, alive_resumed_ms) > max(alerting.homes.report_stale_seconds (default 1,200, at
   least 660), 2 × interval + 60) s`, else 0. Dropped and non-v3 bodies carry nothing, so a stuck sender
   re-sending an old `seq` is caught (`sequences/12`), while an outage, a pause or a slow sender never fires
   it (`13`, `14`, `15`). **A restart shorter than `silence_seconds`** is no resumption (the alive pings
   barely pause); the net then relies on the sender rule that a new boot reports within 60 s, checks in
   grace as `unknown` (§3.1). `sequences/16`: the last report at 0, alive pings to 9 min, a 120 s restart,
   the start report 30 s later, only alive pings through the grace, the next report at 23 min — nothing
   fires. A sender that breaks the rule (no report until its grace ends at 23 min) **would fire** "checks
   not reporting" at 22 min (1,320 s > 1,260 s since the report at 0) and resolve it a minute later:
   `sequences/17`, the same steps without the start report. **Pause and resume** reset the clock: www publishes `alerting.homes.reset`
   `{organization_id, scheduler_id, reason: "paused" | "resumed"}` (www NATS user only, granted explicitly;
   alerting checks the job's organization) and the judge clears `last_report_ms`, `last_ping_ms` and
   `alive_resumed_ms` (`homeReportClockReset`). The rule: `defaults.json` `reports_stale_rule` (§8).

`sequences/expected` also show the mark after each step and how threshold-1 rules move
(`applyHomeRuleStates`: replays open, then the real metrics apply — ≥ 1 firing, 0 resolved, absent untouched).

## 6. Writer

- `heartbeat_results.response_json` of a judged body keeps the slim header instead of the body:
  `{"body": "<slim JSON>"}`, slim = `writer.slim_header` = `{summary, schema, mode, checks: <count>,
  problems: <count>, boot?, seq?, private?: true, source?: {kind?, name?, version?, instance_short?}}` — **never the 64-hex
  instance**; `boot` / `seq` only when both are valid.
  `homeStoredHeader`: a body that sniffs as v3 is **never stored raw** — a valid one as its slim header, an
  invalid or cut one as `{summary: "", schema: "watchfor.report/v3", error}` (it may be a private home's
  and its flag can't be read). `slim_header: null` = not a v3 body: stored as it came. The writer passes
  the home's stored private setting (`home.private`, read through its read-only DSN, §5) when it has it.
- `home_check_states`: one row per normalised check of **every valid report** — the writer has no order
  state, so it stores what alerting dropped too, with `boot` and `seq` columns. **Every check-history view
  applies the order guard**: `ORDER BY timestamp, seq, boot` (`compareHomeReportRows`: receive time, then
  seq, then boot by UTF-8 bytes — a total order), then `homeOrderGuard` row by row, keeping only accepted
  rows. No divergence on restart (there is no writer state); a reader can differ from alerting only on
  same-second ties, which alerting judged in arrival order. `severity_hint` = `severity`, `problems` / `ok_count` = `counts`,
  `items_json` = the normalised items. Replay envelopes write no row.
- `home_host_samples` (v3.2): one row per valid report whose `host` is not `null` (§2.5, `expected.host`) —
  receive time, the readings, `source`, `sampled_at`, the limits (`limit_*`, all `NULL` without `limits`;
  `limit_db_max_bytes` alone `NULL` without a database limit), `unavailable = ''` — **or** whose
  `host_unavailable` is not `""` (`expected.host_unavailable`): `unavailable` = the reason, the readings 0,
  `source` `''`, `sampled_at` = the receive time, limits `NULL`. Retention as `home_check_states`. www draws
  the 24-hour lines from the reading rows (`unavailable = ''`; 30-minute buckets: average, peak and the
  peak's time), takes the newest reading row as the current values and the newest row of all to know whether
  Home Assistant says it can't read them now.

## 7. Claims, tenancy and commands (`rest.ts`, `nats.ts`; review P2.4–P2.5)

- **One mode (2026-12-18).** Home Assistant connects only as a home. WatchFor no longer converts, links or
  retires the per-watch heartbeat monitors an install made before 0.6.0: they stay ordinary heartbeat
  monitors (pings accepted, alerts as before, listed under Monitors). `claim` in POST /homes is
  **deprecated, accepted and ignored**: any JSON object passes (its content is never read — no 400 for a key
  outside `checks`, a monitor named twice or a short `silence_seconds`), and the answer carries
  `claim_result: {status: "linked", linked: [], resolved_quietly: 0, not_carried: [], blocked: []}` —
  exactly that, every time — so Home Assistant 0.6.x leaves its legacy mode and reports through the home.
  Without `claim`, `claim_result` is `null`. `POST /homes/claim-preview` and `POST /homes/{id}/unmerge` are
  gone (no such routes). Home Assistant's next stable release sends no `claim`.
- **Old monitors go with a new home** (option A, 2026-12-18). When POST /homes **creates** a home (201), the
  install's old per-watch monitors in that organization — heartbeats tagged `home-assistant` **and**
  `ha-<instance_short>`, neither retired nor a home's history holder nor a home's own monitor — are removed
  (purged like any deleted monitor) when the home holds a slot. A new home **waiting for a slot** pauses them
  instead (kept, no job, no alerts — never no monitoring, never a false "missed"): they are removed when it gets
  its slot, and resumed if it is deleted while it still waits. The pause applies only to a home-only integration
  (0.7.0+); a 0.6.x install keeps pinging its per-watch monitors while its home waits, so they keep running.
  A 0.6.x re-POST for a home still waiting resumes the ones a 0.7.0+ re-POST paused (a **rollback**; logged
  `home.legacy_monitors_resumed`, the answer says `legacy_paused: 0`); a later 0.7.0+ re-POST pauses them
  again. A **re-POST** does the same for the install's
  remaining old monitors only when `integration_version` is 0.7.0 or later (the home-only line; a prerelease such
  as `0.7.0b1` counts; missing or unparsable reads as older): those may have been made after the home, as 0.6.x
  falls back to them while its home waits. A 0.6.x re-POST never changes them (it may still ping them).
  `legacy_removed` / `legacy_paused` in the answer say how many (always present; 0 when nothing was done — a
  later re-POST finds none left). Home Assistant may tell the user ("7 old monitors removed").
- A home connected **before** 2026-12-18 through the old claim keeps what that claim left: its monitor is
  the converted "online" heartbeat (same id, token and history), its checks' `legacy_monitor_id` names the
  retired heartbeat whose rows and incidents are the check's history before `claimed_at`, and
  `home_check.continue_incident_ids` stays as written. Nothing writes these any more.
- **409 on POST /homes**, always `{error: {code: "conflict", message, reason}}`: `idempotency_in_progress`
  (retry shortly), `idempotency_mismatch`
  (that key was used with a different body; never retry with it), `instance_in_progress` (another POST
  for the same install is running; retry shortly), `checks_not_private` (a re-POST turns private mode on
  while a registered check fails `homePrivateCheckOk`; nothing changed — send `PUT /checks` first).
- **Pause / resume** (`POST /homes/{id}/pause`, `/resume`, body `{reason?: "integration_removed" |
  "user"}`, 200 with the Home, idempotent): pause sets `state = paused` and pauses the home monitor like any
  monitor (job off — no dead-man; open incidents closed with the wording **"Monitoring paused"**, never
  "recovered" or "resolved"; `alerting.homes.reset` sent on pause and on resume, §5); history, checks,
  rules and settings are kept and **the slot is kept** (resume never waits for one). Resume restarts the
  job with a fresh window, `state = waiting_first_report` (`waiting_for_slot` for a home that never had a
  slot). While paused the ingest answers 200 with `X-WatchFor-Home-State: paused` and publishes; the
  scheduler drops the pings.
- **`Home.features`** (§7.1): `alert_route` = `POST /homes/{id}/alert-route` works — Home Assistant
  shows its Email / Telegram / app buttons only then (before, it answered 501).
- **`POST /alert-route`** (write scope; owners and admins for an OAuth member): the route joins the
  home's own contact group (`Home · <name>`, made on the first click), which every **enabled** row of
  the home alerts (and checks with their own groups), through channels of the home's own that serve
  only that group — never the organization's default group or an organization channel, so the route
  hears only this home; a switched-off row stays off. `email` → `ready` with the signed-in user's
  verified account email (masked `to`; an API key has no email → 400) and the home's own email channel
  (`Home · <name> email`); repeated, it changes nothing. `telegram` → `pending` with a single-use link
  valid 15 minutes (at most 10 per organization per 10 minutes, then 429); the chat that sends
  `/start <code>` to the bot becomes the home's own Telegram channel and the bot confirms. `app` →
  `pending`; nothing changes on the server.
- **`GET /alert-route`** lists who a Safety problem reaches (while the Safety row is on) **and** every
  route of the home's own group, whatever the Safety row's state — so Home Assistant's Telegram poll
  completes; labels masked, `nobody_told` when the list is empty.
- **URLs Home Assistant shows** (`POST /alert-route`): `link` matches `HOME_TELEGRAM_LINK_RE`
  (`https://t.me/<bot>?start=<code>`); `play_url` matches `HOME_PLAY_URL_RE` (the Play page of
  `io.watchfor.android` only); `qr_url` is `<origin>/api/v1/homes/<id>/alert-route/app-qr.png`, served by
  www, and Home Assistant shows it only when `<origin>` is exactly the WatchFor origin it talks to.
- **Private mode, stored setting** (§2.4). `Home.private` is the home's stored setting: **Home
  Assistant's choice** (asked in its setup and options, off by default), set **only by POST /homes
  `private`**. No PATCH sets it — a WatchFor-side switch would leave Home Assistant in standard mode,
  its new custom watches would then fail `PUT /checks` (a silent miss) and names would still leave the
  house — and a report never changes it.
  - `POST /homes` `private`: its checks then obey `homePrivateCheckOk` (preset keys; custom watches
    `watch_<n>` / `watch_<12 hex>` named `Watch <n>`), else 400. The first POST stores it (absent =
    false); a re-POST for an existing home replaces it (absent = unchanged). Home Assistant re-sends
    POST /homes with `private` whenever the user changes the option.
  - Turning it **on** for an existing home needs every registered check to pass `homePrivateCheckOk`,
    else **409 `checks_not_private`** and nothing changes — a reader that knows the setting drops any
    other key from every report (§2.4), so that check would go quiet. Home Assistant sends `PUT /checks`
    with the private list first, then POST /homes; turning it off needs nothing.
  - www shows "Names stay in Home Assistant" and an "Open in Home Assistant" button while `Home.private`
    is on — it can only come from Home Assistant, so the names really stay there.
- `PUT /homes/{id}/checks` carries **no counts** (counts travel only in reports); while `Home.private` is on
  (Home Assistant is in private mode, so it registers only private checks), www refuses (400) a check that
  fails `homePrivateCheckOk`.
- REST names (`name`, check names) follow the report's text rule exactly: the cap counts code points **as
  sent** (before cleaning), the value is cleaned (§2) and stored cleaned, empty once cleaned is a 400;
  nothing re-caps the cleaned value. Request bodies are strict (unknown field = 400).
- `DELETE /homes/{id}`: the history holders of a home connected through the old claim (retired monitors) are
  deleted with it. The counting and listing helpers exclude `retired_at IS NOT NULL` and `parent_monitor_id IS
  NOT NULL`, so a holder is never listed or counted while it exists.
- `resolve-quiet` (`reason: moved_to_home | unmerged`; www no longer sends it — its senders were the claim
  and Unmerge — the alert-manager still answers it) resolves an incident only when `incident.scheduler_id ∈
  scheduler_ids`, the www monitor with that `scheduler_job_id` has `organization_id` = the command's, the
  incident is open, and — `moved_to_home` — the monitor's `retired_at IS NOT NULL`, or — `unmerged` (Unmerge,
  sent before the home monitor turns back into a heartbeat) — the incident is a check incident
  (`metadata.home_role = 'check'`); every other id is `skipped`. Only the www NATS user may publish on it.
- Test alert: the home test-notification command carries `organization_id` (alert-manager checks the job
  is that organization's); `severity` = the row's rule severity (`info` for a daily-digest row; a test is
  never held). A row with no check → 409 `row_has_no_checks`, nothing sent.

### 7.1 `features`: what the server accepts (v3.2)

Every Home answer (POST /homes, GET /homes, GET /homes/{id}, PATCH /homes/{id}, pause, resume) carries
`features` (an array of `[a-z][a-z0-9_]{0,39}` words, at most 32; absent on a server before 2026-12-18):
the additions beyond v3.1 this server supports (`defaults.json` `features`; rest.ts `HOME_FEATURES`).
Home Assistant keeps the list from the newest Home answer it got (registration, every start, every option
change) and sends a newer field only while its feature is listed:

| Feature | Home Assistant may send or offer |
|---|---|
| `alert_route` | its Email / Telegram / app buttons (`POST /homes/{id}/alert-route`, §7) |
| `check_pending` | `pending` / `pending_until` on unknown checks |
| `homes_own` | a credential with the `homes:own` scope (read, plus only the home of the install that registered; /docs/api/home-assistant-scope): Home Assistant may ask for it when it connects. Listed on every Home answer, and Home answers exist only where Homes is on — exactly where the scope exists |
| `host_resources` | the report's `host` block (with `limits`) or `host_unavailable`, and the `host_resources` check (registered with POST /homes or `PUT /checks`) |

The list is sorted; a feature joins it in the release that makes it work.

No list (a server older than v3.2) or a feature missing → leave the field out (a rolled-back server would drop
it, and an older server's private-mode registration refuses the `host_resources` key). Unknown features are
ignored. `GET /homes/{id}` also carries `host` (`HomeHost`: the newest readings of the last 24 hours with
their `limits`, the check's `status` and the resources `over_limit`; `null` when none) and `host_unavailable`
(the newest report's reason when it is newer than those readings; `null` otherwise).

## 8. Rules, defaults, quiet windows

`defaults.json` holds the row defaults (plan §7.2), urgency → `{severity, delivery_mode}` and the test-alert
severity, the gone rule per `gone_severity`, the rule condition (`>= 1`, threshold 1, no duration, system
rule), the liveness rule, presets, battery thresholds, limits, patterns and the ingest
budgets/headers/keys. `expected.rules` applies the default rows: problem rule
`metrics['home.check.<key>.problem'] >= 1`, and for `safety`, `devices_offline`, `system`, `watches` a gone
rule `metrics['home.check.<key>.gone'] >= 1` at `gone_severity` (default `warning`) with the row's quiet
hours. **Decision G (owner to confirm):** `safety_quiet_hours_default = false` — one constant
(`HOME_SAFETY_QUIET_HOURS_DEFAULT`), so a Safety gone warning never waits. Rule-metric parsers accept
`metrics['…']`, `metrics["…"]` or bare, and refuse mismatched quotes.

Check rules: `>= 1`, failure threshold 1, **success threshold 1, min failed probes 1**, no duration, system
rule (`defaults.json` `check_rule_condition`).

**Where the home's settings live**: the www `home` table is authoritative for `time_zone`, `quiet_start`,
`quiet_end`, `digest_time` and `gone_severity` (plan §3.1); alert-manager reads them from it (by the home
monitor's `scheduler_job_id`, cached 60 s). Plan §12.5's `monitor.config.home.quiet` is superseded.

Quiet window (`isInHomeQuietWindow`, `quiet-windows.json`): wall clock in the home's time zone, start
inclusive, end exclusive; `start > end` crosses midnight; `start == end` or either null = no window. Across
DST only the wall clock counts (a skipped minute never occurs; a repeated hour is inside both times).
Alert-manager releases held alerts at the first minute outside.

**Checks not reporting** (`HOME_REPORTS_STALE_RULE`): one system rule per home, rule kind `reports_stale`,
`metrics['home.reports.stale'] >= 1`, always `warning`, **always delivered at once (never held for quiet
hours)**; enabled and recipients follow the `system` row. Incident title "Home Assistant: checks not reporting", `metadata.home_role = reporting`
(excluded from uptime, held like a non-critical check alert while Home Assistant is unreachable).

`battery-levels.json`: `critical` at or below 5 % (10 % when `safety`), `low` at or below 20 %, else `ok`;
a binary "battery low" sensor (no %): on → `low`, or `critical` with `safety`, off → `ok` — computed by Home
Assistant, never recomputed by WatchFor.

## 9. Ingest (`ingest.ts`; decision D, final)

| Body kind (`classifyHomePingBody`) | Budget / over it |
|---|---|
| `alive`: empty after trimming (or a GET) | 6/min; over: 200, not published |
| `report`: sniffs as v3 | 24 general + 6 safety; over: 202 coalesced (`ing:co:report:<id>`) |
| `values`: sniffs as v2 | 30/min; over: 429 + `Retry-After` (chunked snapshots are never coalesced) |
| `other`: anything else | the 24 general; over: 429 |

**Over-cap bodies**: a body over 10,240 bytes (`report.ingest_body_max_bytes`) on a home token is answered
**413** (`too_large`) and refused whole — never cut, never published, counted in no kind's budget (the
per-IP guard still applies), no WatchFor header. A cut report can't be judged and would lose its privacy
flag with the cut part. Plain heartbeat tokens keep what fits, as before (bodies 15 and 40 are what a
receiver can still meet that way). Home Assistant never sends one (9,800-byte budget); on a 413 it drops
that body (never re-sends it), logs keys and counts only, and trims the next report as usual.

- `X-WatchFor-Priority: safety` counts only on a `report` whose **head** (the body before its first
  `"checks"` key) sniffs `"mode"[ \t\n\r]*:[ \t\n\r]*"change"` and `"priority"[ \t\n\r]*:[ \t\n\r]*"safety"`; a
  `mode` or `priority` nested inside a check never counts. One nested in `source` (before `"checks"`) does — a
  known, accepted heuristic, bounded by the 6 safety slots and the misuse rule. Misuse = the header without those, or more than 4 honoured
  safety reports in a minute; 3 misuse minutes in an hour → the header is ignored for 1 h. **The ingest owns
  the counters and the flag** (`ing:pm:<monitor_id>`, keyed by the home monitor's id); alerting only counts
  `alerting_homes_priority_misuse_total`.
- `X-WatchFor-Alive-Seconds` and `X-WatchFor-Home-State` on 200/202 (Home-State also on the token's 429);
  **never** on 404/410/413/503 or on the per-IP 429 (it answers before the token is looked up); 503 (write-ahead
  log full) carries `Retry-After: 30`. `Retry-After`
  in whole seconds, **per body kind**: it tells when that kind's budget opens again; a client keeps one
  backoff per kind, so a values 429 never delays a report or an alive ping. `wire/ingest-responses.json` has
  every case.

**What Home Assistant does per home state** (`X-WatchFor-Home-State`): `active` and
`waiting_first_report` — alive pings, change and refresh reports as usual. `paused` (paused in WatchFor)
and `waiting_for_slot` — keep
sending alive pings at `X-WatchFor-Alive-Seconds` and a refresh report every 600 s, send no change
reports; on **any** change of the answered state out of `paused` or `waiting_for_slot` (to `active`,
`waiting_first_report` or the other), send a refresh report at once. **In every state**, a report within
60 s of every start or integration load, checks in grace as `unknown` (§3.1).

## 10. Logs and privacy

**Logs** (every implementation): keys, statuses, kinds and counts only — never a name, summary, area, id,
state, fix_url or body from a report.

**What leaves the house** (for the integration's PRIVACY.md; owner gate, plan §10). Home Assistant asks
during setup; **private mode is off by default** (owner decision 2026-12-14).

- **Both modes:** the full sha256 of Home Assistant's instance id (`source.instance`; WatchFor stores only
  the 8-hex short form in report history), `platform_version`, `time_zone`, `language`, the home's name;
  with integration 0.7+ the host's numbers (`host`: CPU, memory and disk in % and bytes, the database size,
  where they were read and when, the limits Home Assistant judges them against — or `host_unavailable`, why
  there are none — no names, §2.5), the host check's item kinds named by fixed words ("Disk");
  per check its key, group, name (presets: fixed names like "Water leak"), status, `since`, `cause`,
  counts, `last_problem` timestamps; per item its `ok`, kind, state ("Wet", "Offline 30 min"), `since`,
  icon, device class and, for batteries, `battery.level` and `battery.safety` (whether a Safety check
  watches the device).
- **Standard mode adds:** custom watch names; check summaries and `last_problem` summaries; per item its
  entity id, name, area, integration and `battery.pct`. OK items' names and areas are stored in
  `home_check_states` (history) when the integration's **Include healthy sensors** option is on; with it
  off, only problem items are sent.
- **Private mode (`source.private: true`) sends verdicts and counts only:** no entity ids, item names,
  areas, integrations, item times or icons, summaries, free-text states (a fixed vocabulary: "Wet",
  "Open", "Offline", …), item kinds or device classes outside fixed vocabularies (Home Assistant's report
  kinds and device classes) or battery % (level only); custom watches are named "Watch 3" with
  non-identifying keys (`watch_<n>` / random `watch_<12 hex>`); fix links without a query. WatchFor does
  not keep the home's own name from the report (the registered name is used). Receivers enforce all of it
  (§2.4) even if a sender leaks. WatchFor shows "Names stay in Home Assistant", numbered items ("Item 1")
  and lines built from counts ("Water leak · 1 sensor reports a problem"), with an "Open in Home
  Assistant" button (Home Assistant's own My links) for the details.

## 11. Changing the contract, mirroring it

```bash
# www: after changing lib/homes/contract/*.ts, a body, a trim input or a sequence input
UPDATE_HOME_CONTRACT=1 npx vitest run tests/home-report-v3-contract.test.ts
cd tests/fixtures/contract
find . -type f ! -name MANIFEST.sha256 | sed 's|^\./||' | LC_ALL=C sort | xargs sha256sum > MANIFEST.sha256
cd - && npx vitest run tests/home-report-v3-contract.test.ts tests/home-contract-wire.test.ts tests/sensor-contract-pin.test.ts
```

Go repos copy the **whole** `tests/fixtures/contract/` folder byte for byte into the package that tests
against it (e.g. `alerting/internal/homes/testdata/contract/`, `writer/internal/homereport/testdata/contract/`,
`alert-manager/internal/store/testdata/contract/`, `ingest/internal/server/testdata/contract/`):

```bash
rsync -a --delete <www>/tests/fixtures/contract/ internal/homes/testdata/contract/
```

Rules for every mirror's tests:
- keep `TestContractManifest` (every listed file matches its sha256, every file is listed);
- iterate `bodies/` (and `sequences/inputs/`, `trim/`) with `os.ReadDir` — never a hard-coded list — and
  **fail** when an expected file is missing;
- compare **whole** objects (`require.JSONEq` on the marshalled block), never a few fields;
- decode with `json.Decoder.UseNumber()`; substitute `{job}` in `run_id`.

alerting: `normalised`, `judge` and `sequences/` (it ignores `host`); writer: `normalised` + `writer` + `host`
(every body and `host-cases.json`); alert-manager: `wire/nats.json`,
verdicts and `quiet-windows.json`; ingest: `ingest.kind` of every body, `wire/ingest-responses.json`,
`defaults.json` `ingest`. Home Assistant: `schema.json` + §3 rules, `trim/`, `battery-levels.json`.

## 12. Bodies

| Body | Case |
|---|---|
| 01 | minimal: required fields only |
| 02 | the owner's home (8 checks), all OK, `refresh` |
| 03 | a leak: Safety `change` with `priority: safety` |
| 04 | sensors gone (`cause`), hints `warning` and `critical`: gone 1, problem 0 |
| 05 | devices offline (+ Zigbee) |
| 06 | device split with battery levels: 8 % leak → critical, 8 % remote → low, 4 % → critical, 25 % → ok |
| 07 | a paused and an unknown check: no metrics |
| 08 | `last_problem`: one replays, one sensors-gone replay, one too old, one on a still-open check |
| 09 | duplicate key: the first wins |
| 10 | Expr-injection and malformed keys: refused |
| 11 | hostile strings, hostile `fix_url`s, 120 vs 121 emoji |
| 12 | `trim/01` trimmed to 9,800 bytes: 64 of 70 checks, items cut |
| 13 | `trim/01` trimmed to 10,200 bytes: over the sender budget, receivers still read it |
| 14 | oversize (> 64 KiB): `too_large` |
| 15 | cut at 10,240 bytes (a plain heartbeat token keeps what fits; a home token answers 413, §9): `not_json`, leading summary |
| 16 | a non-Safety `change` (no priority) |
| 17–20 | v1 body, v2 body, plain text, empty (an alive ping) |
| 21 | clock skew (+2 h): times shifted, capped at receive |
| 22 | invalid optional fields, unknown fields, invalid items |
| 23–25 | bad `mode`, `checks` not an array, `sent_at` out of window |
| 26–27 | a byte-order mark; the schema literal with `\/` |
| 28 | number spellings: `6e2`, `600.0`, `1e400`, `2^53+1` |
| 29–30 | 66 raw checks; 52 raw items |
| 31 | an invalid check, then a valid one with the same key |
| 32 | checks without names |
| 33 | `cause` on battery checks: a sender issue, ignored by receivers |
| 34 | an NBSP before the colon: no sniff |
| 35 | a top-level summary over 200 UTF-16 units |
| 36 | private mode: verdicts, counts and level-only items; generic watch name |
| 37 | private mode with leaked names, ids, summaries and a %: sender issues; receivers strip them |
| 38 | level-only batteries (binary "battery low" sensors) next to a % battery |
| 39 | private mode, every gap review #555 probed: a naming key (dropped), a claimed `origin`, a fix query, a free-text state, item since / icon, the home's name |
| 40 | a private home's body cut at 10,240 bytes (as on a plain heartbeat token): no line, stored as an invalid header |
| 41 | private mode, item kinds and device classes outside the fixed vocabularies: dropped (`""`) next to kept ones |
| 42 | private mode with `source` after `checks` and a summary naming someone: the parsed flag hides the P0 line |
| 43 | host resources all OK (Supervisor, database size, limits with a database limit): `host` kept, one item per resource |
| 44 | a limit crossed: disk 92 % full, `host_resources` problem (item `host_disk`), no `db_bytes`, limits without a database limit |
| 45 | private mode keeps `host` (psutil, limits) and the `host_resources` check; items named by kind ("Memory"), summary "Memory over its limit" |
| 46 | an invalid `host` (free above total, `12.0`): `host: null`, every check kept |
| 47 | every `pending` reason on an unknown check, `starting` with `pending_until` (+02:00) |
| 48 | private mode keeps the reasons; a reason on an OK check, an unknown word, a time without `starting`, a bad and a far time: dropped |
| 49 | no readings: `host_unavailable: "permission"`, the host check unknown (`sensors_unavailable`) |
| 50 | `host` and `host_unavailable` (a sender issue): the readings win; nameless host items named by kind ("Disk") |
| 51 | private mode, Home Assistant 0.7.2 system items: `error_spike` + `addon_stopped` → "Error log" / "App", summary "Error log spiking · App stopped"; a System check with another kind keeps the usual private line |
