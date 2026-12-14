# Homes P2: the `watchfor.report/v3` contract

Source of truth for the home report and the wire around it, shared by www, the Go services
(ingest, alerting, writer, alert-manager) and the Home Assistant integration 0.6.0. Plan:
`ops/homes-p2-plan-2026-12-14/PLAN.md` (§4, §12, §13). Reference implementation:
www `lib/homes/contract/` (`report-v3.ts`, `judge.ts`, `rules.ts`, `ingest.ts`, `nats.ts`, `rest.ts`).

**Rule: a contract change goes through this folder first.** Change the TypeScript reference, regenerate
the golden files (§8), review the diff here, merge it in www, then copy the folder into the other repos.
No repo edits its copy alone: every copy is pinned by `../MANIFEST.sha256`.

## 0. Files

| Path | What |
|---|---|
| `bodies/NN-name.json\|.txt` | Ping bodies exactly as a receiver gets them (27 cases, list in §9). |
| `expected/NN-name.json` | Everything derived from that body (generated, §1). |
| `schema.json` | The sender contract as JSON Schema draft 2020-12 (generated from zod, §3). |
| `defaults.json` | Every constant: limits, rows and their defaults, urgency → rule, budgets, headers (§7). |
| `battery-levels.json` | Home Assistant's battery level table with the default thresholds (§7). |
| `wire/` | Valid and invalid examples of the ingest answers, NATS payloads and REST bodies (§6). |

Every fixture is received at `received_at_ms = 1797274205000` (2026-12-14T18:50:05Z).

## 1. `expected/*.json`

```
{ fixture, received_at_ms,
  sender:     { bytes, schema_valid, issues[], sender_ok },          §3   (HA's tests)
  p0:         { structured, line },                                   existing readers (../README.md §1)
  normalised: <HomeReportV3>,                                         §2   (www, alerting, writer)
  judge:      { judged, metrics, checks[], verdict, replays[] },      §4–§5 (alerting)
  rules:      [ { key, group, board_group, row, problem, gone } ],    §7   (www rule sync, defaults)
  writer:     { slim_header } }                                       §6   (writer)
```

Compare as parsed JSON (key order and escaping differ between Go and JavaScript: Go escapes `<`, `>`, `&`).

## 2. Receiver normalisation (`parseHomeReportV3`)

Lenient: unknown fields are ignored at every level; an invalid optional field is dropped (its zero form);
a check or item that fails a required field is dropped and counted. Zero forms: strings `""`, timestamps
`null`, objects `null`, counts `0`.

**Text** ("text ≤ N"): a JSON string of at most N **Unicode code points** (counted before cleaning; Go
`utf8.RuneCountInString`, Python `len`), then cleaned: lone surrogates, U+FFFD and every `Cf` character
removed; CR, NEL, U+2028, U+2029 → line break; other controls → one space; credentials and ping URLs
masked **while the line breaks are still there** (www `redactString`, Go `go-redact/text.go`), the loose
report ping-path rule (`/p/<16+ token characters>` → `[ping URL redacted]`); then whitespace collapsed and
trimmed. Empty after cleaning = invalid. (`homeDisplayText`; the v2 rule plus lone surrogates, which a Go
decoder turns into U+FFFD anyway.)

**Integer**: a JSON number whose value is a whole number within ±(2^53 − 1), whatever its spelling
(`600`, `600.0`, `6e2`). Go: decode with `UseNumber`, then `Float64()` and test.

**Date-time**: matches `HOME_DATE_TIME_RE` (RFC 3339 with a real calendar date, seconds, ≤ 9 fraction digits,
`Z` or `±HH:MM`; the pattern is in `schema.json`), converted to unix seconds (fraction floored), shifted by
`skew_s`, refused when outside `[recv_s − 400 d, recv_s + 1 d]`, then capped at `recv_s`
(`recv_s = floor(received_ms / 1000)`). Output: UTC, whole seconds, `2026-12-14T18:49:00Z`
(Go `time.Unix(s, 0).UTC().Format("2006-01-02T15:04:05Z")`).

### 2.1 Envelope

Checked in this order; the first failure gives `valid: false`, that `error` and every other field zero.

| Step | Rule | `error` |
|---|---|---|
| 1 | body trimmed (JS `String.prototype.trim`: a leading BOM goes, ../README.md §1) starts with `{` | `not_json` |
| 2 | at most 65,536 bytes of UTF-8 | `too_large` |
| 3 | **sniff**: matches `"schema"\s*:\s*"watchfor\.report/v3"` (the literal; `watchfor.report\/v3` does not) | `schema` |
| 4 | parses as JSON | `not_json` |
| 5 | is an object | `not_object` |
| 6 | `schema` is exactly `watchfor.report/v3` | `schema` |
| 7 | `mode` is `refresh` or `change` | `mode` |
| 8 | `checks` is an array | `checks` |

| Field | Rule |
|---|---|
| `summary` | text ≤ 1,000, else `""` |
| `priority` | `"safety"`, else `""` |
| `source` | object, else all `""`. `kind` `^[a-z0-9][a-z0-9_-]{0,39}$`; `name` text ≤ 120; `version`, `platform_version` text ≤ 40; `instance` `^[0-9a-f]{64}$`; `instance_short` = first 8 of `instance` (or `""`); `time_zone` `HOME_TIME_ZONE_RE` ≤ 64; `language` `HOME_LANGUAGE_RE` ≤ 16. Each invalid field → `""`. |
| `sent_at` | integer ms within `[received_ms − 400 d, received_ms + 1 d]`, else `null` (the report is still judged) |
| `skew_s` | when `sent_at` is set and `|received_ms − sent_at| > 60,000`: `round_half_away((received_ms − sent_at) / 1000)`, else 0 |
| `interval` | integer 60–3,600 (seconds between refresh reports), else 600 |
| `checks_truncated` | `true` when sent as `true`, or when more than 64 checks were sent (only the first 64 raw entries are read) |
| `invalid_checks` | checks dropped for a required field |
| `duplicate_checks` | valid checks dropped because an earlier one had the same key (the first wins) |

### 2.2 Check

| Field | Rule |
|---|---|
| `key` | **required**: a string matching `^[a-z0-9][a-z0-9_]{0,47}$` exactly (no trim, no case folding) |
| `group` | **required**: `safety`, `devices_offline`, `batteries_low`, `batteries_critical`, `system`, `watches` |
| `status` | **required**: `ok`, `problem`, `paused`, `unknown` |
| `name` | text ≤ 120, else **the key** (a verdict is never dropped for a cosmetic field) |
| `origin` | `preset` / `watch`, else `""` |
| `since` | date-time, else `null` |
| `summary` | text ≤ 1,000, else `""` |
| `cause` | `sensors_gone` **and** `status = problem`, else `""` |
| `severity` | `critical` / `warning` / `notify` (Home Assistant's hint, display only), else `""` |
| `fix_url` | matches `HOME_FIX_URL_RE` (≤ 300; §3.2), else `""` |
| `counts` | `{problem, ok}`: each an integer 0–1,000,000 as sent, else counted from the kept items |
| `last_problem` | object with `at` and `cleared_at` date-times (both valid, `at ≤ cleared_at` after normalising) and `summary` text ≤ 200 (else `""`); otherwise `null` |
| `items` | an array (else `[]`); the first 50 raw entries are read; invalid ones dropped and counted in `invalid_items`; kept items ordered problems (`ok: false`) first, then OK, each in the sender's order |
| `truncated` | `true` when sent as `true`, or when more than 50 items were sent |

### 2.3 Item

| Field | Rule |
|---|---|
| `ok` | **required** boolean |
| `id` | text ≤ 200, else `""` |
| `name` | text ≤ 200, else `id`; neither → item dropped |
| `area`, `integration` | text ≤ 200, else `""` |
| `kind`, `device_class` | `^[a-z0-9][a-z0-9_-]{0,39}$`, else `""` |
| `state` | text ≤ 40, else `""` |
| `since` | date-time, else `null` |
| `icon` | `^mdi:[a-z0-9]+(-[a-z0-9]+)*$` ≤ 70, else `""` |
| `battery` | **only on items of a `batteries_low` / `batteries_critical` check**: `{pct: finite number 0–100, level: ok\|low\|critical, safety: boolean}`, all three valid, else `null`. Always `null` on other checks. |

Nothing else of an item is kept: `value`, `unit`, `threshold` (v1 fields) never reach the output (privacy,
plan §4.1: no numeric value except battery %).

## 3. Sender contract (Home Assistant 0.6.0)

A conforming body passes `schema.json` **and** has no `issues` (`homeReportV3SenderIssues`):

| Issue | Rule |
|---|---|
| `bytes` | at most 9,800 bytes of UTF-8 |
| `bom` | no byte-order mark |
| `summary_not_first` | `summary` is the first key (`^\{\s*"summary"\s*:`): a cut body still yields it |
| `schema_not_literal` | the body contains `"schema":"watchfor.report/v3"` literally (no `\/` escape) |
| `not_json`, `schema` | parses, and passes `schema.json` |
| `duplicate_key` | check keys are unique |
| `cause_without_problem` | `cause` only with `status: problem` |
| `priority_on_refresh` | `priority` only with `mode: change` (and only when a Safety check changed, plan §4.3) |
| `last_problem_order` | `last_problem.at ≤ cleared_at` |
| `item_unnamed` | every item has a non-blank `name` or `id` |
| `item_order` | within a check, every `ok: false` item comes before every `ok: true` item |
| `battery_outside_battery_check` | `battery` only on items of the two battery checks |
| `battery_missing` | every item of a battery check carries `battery` |
| `battery_ok_mismatch` | `ok` is `true` exactly when `battery.level` is `ok` |
| `battery_wrong_check` | `batteries_critical` lists only `critical` batteries; `batteries_low` lists `low` and `ok` ones |

**Invariant** (tested in www, to be tested in alerting and the writer): every conforming fixture normalises
with `valid: true`, `invalid_checks = duplicate_checks = 0`, every check kept, every item kept.

Python: use `re.fullmatch` (Python's `$` also matches before a final newline, so `"leak\n"` passes a
`jsonschema` `pattern`), and `re.ASCII` for any `\d`/`\w` you add.

### 3.1 Building a report (Home Assistant)

- Complete snapshot every time; never chunked. `mode: change` (debounce 3 s, ≥ 5 s apart) or `refresh`
  (every 600 s). `X-WatchFor-Priority: safety` and `"priority":"safety"` only when a Safety check's status
  changed.
- Order checks problems first, then `safety, devices_offline, batteries_critical, batteries_low, system,
  watches`. More than 64 → send the first 64 and `checks_truncated: true`.
- Device health is three checks (plan §8.5–8.6): `devices_offline` (`device_offline`, `coordinator` and
  abandoned-integration rows), `batteries_low` (`low` batteries as problems, `ok` batteries as OK items) and
  `batteries_critical` (`critical` batteries only). A battery's level: `battery-levels.json`.
- Trim to 9,800 bytes: the verdict fields of a sent check (`key`, `group`, `name`, `status`, `cause`) are
  never trimmed. Drop OK items first, then problem items (each check keeps its problems first), and set
  `truncated: true` on every check that lost items. `12-max-checks-trimmed.json` shows the result for 70
  checks × 60 items (round-robin across checks, problems before OK items). If 64 bare verdicts still do not
  fit (very long non-ASCII names), shorten `summary` fields, then names, then send fewer checks with
  `checks_truncated: true` — see "Open points" in the PR.
- `last_problem`: the newest problem episode of an OK check that started and cleared since the check was
  last reported OK; keep sending it for 15 minutes after `cleared_at` (so coalescing or a lost report can't
  lose it), then leave it out.
- Keep the top-level `summary` within 200 characters: older readers show a longer one as nothing
  (../README.md §1).

### 3.2 Tightenings of plan §12.1 (all deliberate; flagged in the PR)

1. `additionalProperties: false` at every level (as the v2 sender schema).
2. `fix_url`: `^https://my\.home-assistant\.io/[A-Za-z0-9._~%/?=&+-]{0,268}$`, at most 300: no quotes,
   angle brackets, spaces, backslashes, `#`, user info or port (the plan's prefix-only pattern let all of
   those through and had no length cap).
3. `source.time_zone` and `source.language` have patterns (`HOME_TIME_ZONE_RE`, `HOME_LANGUAGE_RE`).
4. Date-times carry an explicit RFC 3339 pattern (JSON Schema does not assert `format` by default).
5. Lengths count code points everywhere (JSON Schema semantics); zod's own `.max()` would count UTF-16 units.

## 4. Judge (alerting `internal/homes`; `judgeHomeReport`)

- `judged` = `normalised.valid`. Not judged → the envelope goes on unchanged: no `home.*` metric at all, so
  every check rule keeps its state (frozen). Alive pings (empty body), missed results, v1/v2/plain bodies,
  cut bodies and invalid envelopes are never judged.
- Metrics per check (`homeCheckValues`):

| status | `cause` | `home.check.<key>.problem` | `home.check.<key>.gone` |
|---|---|---|---|
| `ok` | — | 0 | 0 |
| `problem` | `""` | 1 | 0 |
| `problem` | `sensors_gone` | 0 | 1 |
| `paused`, `unknown` | — | absent | absent |

- `home.checks.problem_count` = checks with `status: problem` (either cause); present on every judged report.
- Verdict `results.response.home` (plan §12.4, plus `more`, `fix`, `checks_truncated`):
  `{v: 1, mode, sent_at, checks_truncated, checks: {<key>: {s, cause, sev, name, group, sum, since, failing,
  more, fp, fix}}}` with every kept check. `sent_at` = the report's, or `received_ms` when it was `null`.
  `since` / `cause` / `sev` / `fix` are `""` when absent. `failing` (status `problem` only, else `[]`): the
  first 20 `ok: false` items in normalised order as `{id, n: name, a: area}`; `more` = the rest.
  `fp` = first 8 hex of sha256 over the identities (`id`, else `name`) of **all** `ok: false` items of a
  problem check, sorted by UTF-8 bytes (Go `sort.Strings`), joined with `\n`; `""` when none.
- The verdict is bounded by the body: every string comes from it (the ingest caps bodies at 10,240 bytes).

## 5. Transient replay and the stateful rules

`judge.replays` lists the replays **on an empty judge state**: every `status: ok` check whose
`last_problem` is set and whose `cleared_at ≥ recv_s − 900`. Each replay is a synthetic envelope before the
real one: `prober_name: "home-judge"`, `run_id: "hc-<job>-<key>-<unix s of at>"` (the fixtures write
`{job}`), metrics only `home.check.<key>.problem = 1`. The real envelope then resolves it.

With state (alerting's, not pinned here): replay only when the stored status of the check is not `problem`
and `at` is newer than the last `at` the judge replayed or saw open for that check — compare normalised
(skew-corrected) times with normalised times, never with raw `sent_at`. The 900 s bound stays: a fresh
state never replays an old episode.

Also alerting's (plan §1.3): the order guard per check, the 30/min judge budget, and "went quiet" — a key
seen before but missing from 3 consecutive `refresh` reports gets `gone = 1`. **A refresh with
`checks_truncated: true` never counts toward that rule** (its missing keys were cut, not removed).

## 6. Writer and wire

- `heartbeat_results.response_json` of a judged body keeps the slim header instead of the body (v2 pattern):
  `{"body": "<slim JSON>"}`, slim = `writer.slim_header` = `{summary, schema, mode, checks: <count>,
  problems: <count>, source?: {kind?, name?, version?, instance?}}` (`source` holds only non-empty fields
  and is left out when all are empty; `summary` is the cleaned one). `slim_header: null` = store the body
  as it came (it is not a valid v3 report; P0 readers handle it).
- `home_check_states`: one row per normalised check of a judged report (plan §3.4); `severity_hint` =
  `severity`, `problems` / `ok_count` = `counts`, `items_json` = the normalised items.
- `wire/ingest-responses.json`: status and headers per case (`lib/homes/contract/ingest.ts`).
  `X-WatchFor-Alive-Seconds` and `X-WatchFor-Home-State` on 200/202 (Home-State also on 429), `Retry-After`
  in whole seconds on 202/429, `X-WatchFor-Coalesced: 1` on 202. Home Assistant never parses bodies.
- `wire/nats.json`, `wire/nats-invalid.json`: `server.Event` with `priority` / `coalesced`, the alert
  metadata fields (`home_check`, `home_role`, `held_by`), `resolve-quiet` command and reply, the
  test-notification command (`lib/homes/contract/nats.ts`).
- `wire/rest.json`, `wire/rest-invalid.json`: `/api/v1/homes` bodies and objects (`lib/homes/contract/rest.ts`).
  Request bodies are strict: an unknown field is a 400.

## 7. Rules and defaults

`defaults.json` holds the row defaults (plan §7.2), urgency → `{severity, delivery_mode}`, the gone rule
per `gone_severity`, the rule condition (`>= 1`, threshold 1, no duration, system rule), the liveness rule,
presets, battery thresholds, report limits and the ingest budgets/headers. `expected.rules` applies the
default rows to each check: problem rule `metrics['home.check.<key>.problem'] >= 1`, and for `safety`,
`devices_offline`, `system`, `watches` a gone rule `metrics['home.check.<key>.gone'] >= 1` at
`gone_severity` (default `warning`) with the row's quiet hours. Home Assistant's `severity` hint never
changes a rule. `battery-levels.json`: `critical` at or below 5 % (10 % when `safety`), `low` at or below
20 %, else `ok` — computed by Home Assistant, never recomputed by WatchFor.

## 8. Changing the contract, mirroring it

```bash
# www: after changing lib/homes/contract/*.ts or a body
UPDATE_HOME_CONTRACT=1 npx vitest run tests/home-report-v3-contract.test.ts
cd tests/fixtures/contract
find . -type f ! -name MANIFEST.sha256 | sed 's|^\./||' | LC_ALL=C sort | xargs sha256sum > MANIFEST.sha256
cd - && npx vitest run tests/home-report-v3-contract.test.ts tests/home-contract-wire.test.ts tests/sensor-contract-pin.test.ts
```

Go repos copy the **whole** `tests/fixtures/contract/` folder (this subfolder, the sensor-groups files and
`MANIFEST.sha256`) byte for byte into the package that tests against it, e.g.
`alerting/internal/homes/testdata/contract/`, `writer/internal/homereport/testdata/contract/`,
`alert-manager/internal/store/testdata/contract/` (existing), `ingest/internal/server/testdata/contract/`:

```bash
rsync -a --delete <www>/tests/fixtures/contract/ internal/homes/testdata/contract/
```

and keep the existing `TestContractManifest` pattern (every listed file matches its sha256, every file is
listed). Then, per repo: alerting asserts `normalised`, `judge` (`{job}` substituted) for every body; the
writer `normalised` + `writer`; alert-manager decodes `wire/nats.json` and the verdicts; ingest uses
`wire/ingest-responses.json` and `defaults.json` `ingest`. Home Assistant validates its builder output with
`schema.json` + the §3 rules and its battery levels with `battery-levels.json`.

## 9. Bodies

| Body | Case |
|---|---|
| 01 | minimal: required fields only |
| 02 | the owner's home (8 checks), all OK, `refresh` |
| 03 | a leak: Safety `change` with `priority: safety` |
| 04 | sensors gone (`cause`), hint `warning` and `critical`: gone 1, rule `warning` |
| 05 | devices offline (+ Zigbee) |
| 06 | device split with battery levels: 8 % leak → critical, 8 % remote → low, 4 % → critical, 25 % → ok |
| 07 | a paused and an unknown check: no metrics |
| 08 | `last_problem`: one replays; one too old; one on a still-open check |
| 09 | duplicate key: the first wins |
| 10 | Expr-injection and malformed keys: refused |
| 11 | hostile strings, hostile `fix_url`s, 120 vs 121 emoji |
| 12 | 70 checks × 60 items trimmed to 64 checks within 9,800 bytes, `checks_truncated` |
| 13 | over the sender budget (≤ 10,240): receivers still read it |
| 14 | oversize (> 64 KiB): `too_large` |
| 15 | cut by the ingest at 10,240 bytes: `not_json`, leading summary |
| 16 | a non-Safety `change` (no priority) |
| 17–20 | v1 body, v2 body, plain text, empty (an alive ping) |
| 21 | clock skew (+2 h): times shifted, capped at receive |
| 22 | invalid optional fields, unknown fields, invalid items |
| 23–25 | bad `mode`, `checks` not an array, `sent_at` out of window |
| 26–27 | a byte-order mark; the schema literal with `\/` |
