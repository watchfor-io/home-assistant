# Sensor groups: cross-repo contract (P0/P1)

Source of truth for the fixtures every repo copies. Design: `ops/ha-sensor-groups-2026-12-12/DESIGN.md`.
Owner repos: `sensor-report-v2/` and `sensor-rules-v1/` live in www (`tests/fixtures/contract/`),
`sensor-verdict-v1/` in alerting (`internal/sensors/testdata/contract/`). Every other repo keeps a
byte-identical copy and a test that compares each file's sha256 with `MANIFEST.sha256`, so drift is loud.

Homes P2 (`watchfor.report/v3`, owned by www): `home-report-v3/README.md`. Its files are pinned by the
same `MANIFEST.sha256`; copy the whole folder.

## 1. P0 display rule (every reader that shows a ping body as a reason line)

For a ping body `B` (string):

1. `t = trim(B)`, where trim is exactly JavaScript's `String.prototype.trim`: at both ends it removes
   U+0009–U+000D, U+0020, U+00A0, U+1680, U+2000–U+200A, U+2028, U+2029, U+202F, U+205F, U+3000 and
   **U+FEFF** (a byte-order mark). (Go's `strings.TrimSpace` differs: it keeps U+FEFF and drops U+0085;
   use the shared `TrimBody`.) When `t` starts with `{`:
   - JSON-parse it (at most 65,536 characters; longer = not parsed). When it is an object whose
     `schema` is a string starting with `watchfor.report/`, it is a **structured report**:
     - `watchfor.report/v1` that passes the existing v1 parser → existing v1 behaviour (summary + items).
     - a Home Assistant home in private mode (home-report-v3 §2.4) → the line is **empty**: an object
       whose `source` is an object with `private` exactly `true` (wherever `source` sits, also after
       `checks`), or whose head (the text before its first `"checks"` key) matches
       `"private"[ \t\n\r]*:[ \t\n\r]*true`.
     - anything else (v2, a future version, an invalid v1) → **never quoted**. The line is its `summary`
       when that is a string of 1–200 UTF-16 units that is not empty after display cleaning; otherwise
       the line is empty (no reason shown).
   - When the JSON does not parse (typically a body cut by the 10 KB cap of a plain heartbeat token; a
     home token answers 413 instead, home-report-v3 §9) but `t` matches
     `"schema"\s*:\s*"watchfor\.report/` **anywhere** (no window: byte and UTF-16 windows disagree), it is
     a structured report too: the line is empty when the head matches the private pattern above (the
     only private test a cut body allows); otherwise the `summary` only when `t` starts with
     `{"summary":"…"` (summary is the first key in v2, `^\{\s*"summary"\s*:\s*("(?:[^"\\]|\\.)*")`,
     decoded as a JSON string, same 200-unit rule); otherwise empty.
2. Anything else is plain text, as today (cleaned, redacted, capped).

A structured line is display-cleaned and credential-redacted like every reason. Recovery text
(`ExtractRecoveryText`) returns `""` for every structured report. `expected.p0.json` lists the
expected `{structured, line}` per body.

## 2. `watchfor.report/v2` normalisation (alerting, writer, www)

Input: body string, `received_at_ms` (fixtures: `1765533605000`). Output (snake_case JSON):

```
{ valid, error, summary, mode, source{kind,name,version,instance}, sent_at, skew_s, interval,
  batch{id,part,parts,total} | null, dropped, units_system, invalid_items, truncated_items, items[] }
item: { key, id, name, area, domain, class, group, device, value, unit, canonical, canonical_unit,
        unit_ok, state, available, changed, reported, avail_changed, scope, key_src }
```

Envelope. An invalid envelope gives `valid: false`, `error` set and every other field in its zero form
(`summary ""`, `mode ""`, source fields `""`, `sent_at null`, `skew_s 0`, `interval 0`, `batch null`,
`dropped 0`, `units_system ""`, counts 0, `items []`). Rounding everywhere is half away from zero
(not JavaScript's `Math.round`). Reference implementation: alerting `internal/sensors/report.go`;
`expected.normalised.json` is generated from it and reviewed by hand.

| Field | Rule |
|---|---|
| body | trimmed (JS trim, §1 — a leading BOM goes), starts with `{`, ≤ 65,536 bytes UTF-8 (`too_large`), JSON object (`not_json`/`not_object`). Numbers are decoded exactly (Go `UseNumber`), so `1e400` is an invalid *value*, not an invalid body. |
| `schema` | exactly `watchfor.report/v2` (`schema`) |
| `mode` | `values` or `delta` (`mode`) |
| `items` | array (`items`); more than 500 → first 500 kept, `truncated_items` = the rest |
| `summary` | display text ≤ 200 UTF-16 units, else `""` |
| `source` | object; `kind` word `^[a-z0-9][a-z0-9_-]*$` ≤ 40; `name` text ≤ 200; `version` text ≤ 40; `instance` `^[0-9a-f]{8}$`. Each invalid field → `""`. Not an object → all `""`. |
| `sent_at` | integer ms within received ± (−400 d, +1 d), else `null` |
| `skew_s` | when `sent_at` is set and `abs(received_ms − sent_at) > 60,000`: `round((received_ms − sent_at)/1000)`, else 0 |
| `interval` | integer 30–86,400, else 300 |
| `batch` | `mode = values` only: `{id: ^[A-Za-z0-9_-]{1,16}$, part: int ≥ 0 < parts, parts: int 1–32, total: int ≥ 0 or null, offset: int 0–16,000 or null}`; any invalid field (except total and offset) → `null`. `offset` = the position of this chunk's first item in the snapshot (the item counts of the earlier parts). `delta` → `null`. A `values` report with `batch: null` is judged but never sweeps. |
| `dropped` | integer ≥ 0, else 0 |
| `units_system` | `metric` / `us_customary`, else `""` |

Item (an invalid *required* field drops the item and counts `invalid_items`; an invalid optional field becomes null/"" and keeps the item):

| Field | Rule |
|---|---|
| object | else dropped |
| `index` | (output only) the item's position in this chunk's `items` array as sent, 0-based, counted before invalid items are dropped. The plan cap judges a snapshot item only when `offset + index < max_sensors` (by position, whatever order the chunks arrive in); without `offset`, in arrival order. Deltas are never capped (safety is never paywalled); an over-cap snapshot item keeps the state a delta gave it. |
| `key` | **required** `^[0-9a-fA-F]{16}$`, lower-cased |
| `name` | text ≤ 200; missing/invalid → `id` (if valid); neither → dropped |
| `id` | text ≤ 200, else `""` |
| `area` | text ≤ 200, else `""` |
| `domain` | **required** `sensor` or `binary_sensor` |
| `class` | `^[a-z0-9_]+$` ≤ 40, else `""` |
| `group` | from (domain, class), §3 |
| `device` | `^[0-9a-fA-F]{16}$` lower-cased, else `""` |
| `scope` | `availability` or `full` (anything else → `full`) |
| `value` | `domain = sensor`, `scope = full`: finite number, else null. Always null for binary sensors. |
| `unit` | text ≤ 20, else `""` (null-scope: `""`) |
| `canonical`, `canonical_unit`, `unit_ok` | §4. `canonical` rounded to 4 decimals. |
| `state` | `scope = full`: text ≤ 40, lower-cased; `"unavailable"` → null and `available = false`; else null |
| `available` | boolean when sent; otherwise `true` unless `state` was `"unavailable"` |
| `changed`, `reported` | `scope = full`: integer unix s; shifted by `skew_s`; then within received ± (−400 d, +1 d) else null; then capped at `received_s` (`floor(received_ms/1000)`) |
| `avail_changed` | same rules, both scopes |
| `key_src` | `entity_id` when sent as `"entity_id"`, else `registry` |

`scope = availability` items carry only availability: `value`, `unit`, `state`, `changed`, `reported`
are null/`""` whatever was sent, `canonical` null, `unit_ok` true.

Display text ("text"): checked against the limit *before* cleaning (too long = invalid); cleaned like
v1: Unicode `Cf` and U+FFFD removed, CR, NEL, U+2028 and U+2029 → a line break, other controls → one
space; then **masked while the line breaks are still there** — the name rules read lines, so
`"Garage\npassword: hunter2"` loses the value — by the credential + ping-URL redaction (www
`redactString`; alert-manager, alerting and writer: the Go engine `go-redact/text.go`, §9) and the loose
report ping-path rule (any `/p/<16+ token characters>`); then whitespace collapsed and trimmed. A value
on the next line (`"password:\nhunter2"`) is the engine's documented limitation and stays (fixture 38).
Empty after cleaning = invalid.

### 2.1 Sender contract (`sensor-report-v2/schema.json`)

A JSON Schema (draft 2020-12) for what a conforming sender (Home Assistant 0.3+) must produce: stricter
than the receivers (required `summary`, `source`, `sent_at`, `interval`; `batch` with `offset` on `values` only, never on
`delta`; no unknown fields; availability-only items carry no value/state/unit/changed/reported), plus at most
9,800 bytes of UTF-8 per chunk and no byte-order mark (checked by the sender's tests). `expected.schema.json` pins which fixtures
are conforming; every conforming fixture normalises with `valid: true` and zero dropped items (checked in
alerting's contract test), so anything the sender's tests accept is accepted whole by every receiver.

## 3. Groups (domain.class → group)

| Group | Members |
|---|---|
| `leak` | `binary_sensor.moisture` |
| `smoke_gas_co` | `binary_sensor.smoke`, `.gas`, `.carbon_monoxide`, `.safety`; `sensor.carbon_monoxide` |
| `battery` | `sensor.battery`, `binary_sensor.battery` |
| `door_window` | `binary_sensor.door`, `.window`, `.garage_door`, `.opening` |
| `temperature` | `sensor.temperature` |
| `humidity` | `sensor.humidity` |
| `power` | `sensor.power` |
| `illuminance` | `sensor.illuminance` |
| `other` | everything else (incl. `sensor.moisture`, unknown/empty class) |
| `unavailable` | cross-cutting: any item with `available = false` (never an item's own `group`) |

Order of the group keys everywhere (metrics, verdict, UI): `leak, smoke_gas_co, battery, unavailable,
door_window, temperature, humidity, power, illuminance, other`.

## 4. Units → canonical

| Class (domain `sensor`) | Accepted unit → canonical |
|---|---|
| temperature | `°C` `C` `℃` → °C · `°F` `F` `℉` → (v−32)·5/9 °C · `K` → v−273.15 °C |
| power | `W` · `kW` ×1,000 · `MW` ×1,000,000 · `mW` ÷1,000 → W |
| humidity, battery, moisture | `%` or `""` → % |
| illuminance | `lx` → lx |
| carbon_monoxide, carbon_dioxide | `ppm` → ppm |
| any other class | passthrough: canonical = value, canonical_unit = unit |

A listed class with any other unit: `unit_ok = false`, `canonical = null`, `canonical_unit = ""`
("show only · unit not understood"). No value → `canonical = null`, `unit_ok = true`.

## 5. Rules (`sensor-rules-v1/defaults.json`, built-in "WatchFor defaults")

`SensorGroupConfig {key, enabled, showOnly, conditions[], clear, staleAfterSeconds, contactGroupId}`,
`SensorCondition {level: warning|critical, kind: state|above|below|unavailable, value, forSeconds, inclusive?}`,
`SensorTemplate {key, name, group, conditions[], clear}`. Thresholds canonical. `inclusive: true` makes
`above` ≥ and `below` ≤.

- A condition applies to the items it can judge: `state` → items with a state (compared lower-case);
  `above`/`below` → items with `canonical != null && unit_ok`; `unavailable` → `available = false`
  (only in the `unavailable` group, cross-cutting).
- Hysteresis (`clear`, default on): a *firing* `above T` condition clears only at `v ≤ T − clear`
  (inclusive: `v < T − clear`); `below T` at `v ≥ T + clear` (inclusive: `v > T + clear`). State
  conditions clear as soon as the state differs. Pending (not yet firing) sensors drop at once.
- Stale ("silent sensor"): group `staleAfterSeconds` → level `warning`, condition `stale`, when
  `received_s − (reported ?? changed) > staleAfterSeconds` (full-scope items only).
- Effective rule (DESIGN §4.5): override `ignore` → not judged at all; `show_only` → shown, never alerts;
  `template` → template conditions (rule-set template, then built-in) + template `clear`; `custom` →
  its conditions + `clear`; else the group's (rule set ⊕ `group_overrides`). Group `enabled = false`
  or `showOnly = true` → show-only. `unavailable` applies on top unless `ignore`.
- Alert rules per active group (`enabled && !showOnly && (conditions ≠ [] || staleAfterSeconds ||
  a sensor rule in the group)`): `"<Group name> (Critical)"` `metrics['sensors.<key>.level'] >= 2`
  critical and `"<Group name> (Warning)"` `metrics['sensors.<key>.level'] >= 1` warning;
  `isSystem`, failure threshold 1, duration 0, contact group = the group's `contactGroupId`.
  Names: Water leak, Smoke, gas & CO, Batteries, Offline devices, Doors & windows, Temperature,
  Humidity, Power, Light level, Other.

## 6. Alerting DB (alerting migration `005_sensor_policies.sql`; www writes, alerting reads)

```sql
sensor_rule_sets(id uuid PK, organization_id uuid NULL, rev int, groups jsonb, templates jsonb, updated_at)
sensor_policies(scheduler_job_id bigint PK, organization_id uuid, monitor_id uuid, enabled bool,
                rule_set_id uuid NULL, rev int, group_overrides jsonb, sensors jsonb, caps jsonb, updated_at)
sensor_policy_changes(change_id bigserial PK, kind text, ref text, at timestamptz)
-- triggers: INSERT/UPDATE/DELETE on both → change row + pg_notify('sensor_policy_changed', kind||':'||ref)
```

- `rule_set_id NULL` = built-in defaults (alerting embeds `defaults.json`; never a row).
- `group_overrides`: `{"battery": {partial SensorGroupConfig without key}}` merged field by field.
- `sensors`: `{"<16-hex key>": {"mode": "template"|"custom"|"show_only"|"ignore", "template"?: key,
  "group"?: key, "conditions"?: [...], "clear"?: number}}`.
- `caps`: `{"max_sensors": int (-1 = unlimited), "min_interval_seconds": int}`.
- `enabled = false` (monitor opted out or paused) or a missing row → the judge ignores the job and
  deletes its state.

## 7. Engine → alert-manager

- Metrics: `sensors.<group>.level` (0 ok / 1 warning / 2 critical) for every group that is enabled
  in the effective policy, on every judged report and every due-timer result.
- Verdict: `results.response.sensors` (≤ 4,096 bytes), fixtures in `sensor-verdict-v1/`:
  `{v:1, at, interval, stale, units, groups: {<g>: {level, failing, pending, sensors, fp, more, items:
  [{k, n, a, lvl, cond, st, v, u, th, inc, for, since, tpl, dev, cls}]}}}`. `cond` ∈ `state|above|below|
  unavailable|stale`; items = failing sensors (≤ 20 per group, worst first, then name); `fp` = first 8
  hex of sha256 of the sorted `key:lvl` list of **all** failing sensors (`""` when none); `more` = failing
  sensors not listed. Values canonical; `units` = the home's `units_system` (display only).
- `slimTriggerValue`: a heartbeat result with `response.sensors` drops `response.body`.
- `AlertMetadata.sensor_group` = `<group>` on alerts of a rule whose expression is
  `metrics['sensors.<group>.level'] …`.
- An open group incident gets an immediate keep-alive when its group's `fp` changes (as "Also failing").
- Synthetic due-timer results: `type: heartbeat`, `prober_name: "sensor-judge"`, `run_id: "sj-<job>-<unix>"`,
  `results: {success: true, metrics: {sensors.*}, response: {sensors: …}}` (no `heartbeat.*` metrics).

## 8. Writer

- `heartbeat_results.response_json` of a v2 ping keeps a slim header instead of the body:
  `{"body": "<slim JSON>"}` where slim = `{"summary", "schema": "watchfor.report/v2", "mode",
  "batch"?, "items": <count>, "dropped", "source"?}`. Readers treat it as a structured report (§1).
- `home_sensor_values` one row per valid item (canonical value, NaN when none), `home_sensor_meta` on change.

## 9. Masking engine (Go)

`go-redact/text.go` is the masking engine the Go services show text through (alert-manager's
notifications, alerting's and writer's sensor text, §2): byte-identical at `internal/redact/text.go` in
alert-manager, alerting and writer, each with a test that compares the file's sha256 with this
manifest, so a copy edited alone fails CI. Its rules are www's `lib/probes/redact.ts` `redactString`:
`go-redact/redact_cases.json` is the shared parity file — www `tests/fixtures/redact-cases.json`, the
prober's and every `internal/redact/testdata/redact_cases.json`, byte-identical and pinned the same way —
whose leak cases the engine must mask exactly as www does, whose false positives it must leave alone,
and whose linear inputs it must scan in linear time (also under `-race`). The prober's
`internal/redact` holds the same rules split for probe results (`embedded.go` + `redact.go`, other
files, not pinned here). LATER: one shared Go module once there is a private module setup.
