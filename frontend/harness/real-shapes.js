// The real payloads as the mock's mould (QA 0.7.1).
//
// fixtures/real/*.json is what a real Home Assistant running this integration answered (captured, then scrubbed:
// fixtures/real/README.md). The harness's scenarios stay hand-typed for what they show; this module makes what the
// mock sends match the real shapes:
//   - ids: in watchfor/status a watch of your own is `watch_<its 12-hex option id>`, never a word like "water", and
//     the editor's watches/get answers with the same id. The commands take it or the bare option id (the contract's
//     `ids` section), so the editor no longer opens on an id that only the mock knows;
//   - every field the integration always sends is present (when a scenario leaves one out, it gets the value the
//     real integration sends for "nothing there", or the real one from the capture);
//   - the editor's choices are the real ones, in the real order.
// test/harness-mock.test.ts holds the mock's answers to frontend/contract/ws-contract.json, the same as the
// real payloads.
import status from "./fixtures/real/status.json" with { type: "json" };
import statusAfter from "./fixtures/real/status_after.json" with { type: "json" };
import watchGet from "./fixtures/real/watches_get_custom_raw_id.json" with { type: "json" };

const REAL = status.result.entries[0];
const realWatch = (name) => REAL.watches.find((w) => w.kind === "custom" && w.name === name);

/** The editor's choices as the integration sends them (watch_edit.py), order included. */
export const REAL_CHOICES = watchGet.result.choices;

/* ------------------------------------------------------------------ */
/* ids */

// The mock's words for its watches of your own → the real option ids, taken from the capture where it has the same
// watch (same name), else a stable 12-hex id made from the word.
const FROM_CAPTURE = { water: "Water leak", freezer: "Freezer too warm", door: "Door or window left open" };
// A watch made from a suggestion keeps the suggestion's key as its check key (the capture: "leak", "door_window").
const SUGGESTION_KEYS = { water: "leak", door: "door_window", smoke: "smoke" };
const PRESETS = new Set(["alive", "backups", "device_health", "system_health", "zigbee"]);
// The oldest demo's words for the built-in watches (the integration only ever sent the keys).
const PRESET_KEYS = { "w-online": "alive", "w-backups": "backups", "w-devices": "device_health", "w-system": "system_health", "w-zigbee": "zigbee" };

function hex12(word) {
  // FNV-1a, twice (two seeds): 12 hex characters, the same for the same word in every run.
  const fnv = (seed) => {
    let h = seed >>> 0;
    for (const ch of word) h = Math.imul(h ^ ch.charCodeAt(0), 16777619) >>> 0;
    return h.toString(16).padStart(8, "0");
  };
  return (fnv(2166136261) + fnv(0x9747b28c)).slice(0, 12);
}

const optionIds = new Map();
const keys = new Map();
/** The option id (12 hex) of the mock's watch `key`. */
export function optionId(key) {
  if (!optionIds.has(key)) {
    const real = FROM_CAPTURE[key] ? realWatch(FROM_CAPTURE[key])?.id?.replace(/^watch_/, "") : null;
    const id = real ?? hex12(key);
    optionIds.set(key, id);
    keys.set(id, key);
  }
  return optionIds.get(key);
}
/** The id watchfor/status gives the mock's watch `key` (what the card's tiles carry as data-watch). */
export const statusId = (key) => `watch_${optionId(key)}`;
/** The mock's own word for an id the card sent (watch_<id>, the bare option id, or a preset's key). */
export function keyOf(id) {
  if (typeof id !== "string") return id;
  const bare = id.replace(/^watch_/, "");
  return keys.get(bare) ?? id;
}

/* ------------------------------------------------------------------ */
/* the status payload */

// Every built-in check as captured (status_after.json: after watches/add turned the last one on).
const realPreset = Object.fromEntries(
  [...statusAfter.result.entries[0].watches, ...REAL.watches].filter((w) => w.kind === "preset").map((w) => [w.id, w]),
);
// The integration's icons for a watch of your own (report.py), by what the watch's name says.
const CUSTOM_ICONS = [
  [/leak|water|flood/i, "mdi:water", "leak"],
  [/smoke|gas|co\b|fire/i, "mdi:smoke-detector", "smoke"],
  [/door|window|gate/i, "mdi:door", "door"],
  [/freez|fridge|temperat/i, "mdi:thermometer", "temperature"],
  [/batter/i, "mdi:battery-alert", "battery"],
];
const TRIGGERS = realPreset.alive.triggers;
const MONITOR_TRIGGERS = REAL.monitors.find((m) => m.category !== "ssl")?.triggers ?? ["went_down", "recovered", "incident_opened", "incident_acknowledged", "incident_resolved"];
const CERT_TRIGGERS = REAL.monitors.find((m) => m.category === "ssl")?.triggers ?? MONITOR_TRIGGERS;
const HOST_TRIGGERS = REAL.hosts[0]?.triggers ?? ["went_offline", "came_online", "disk_above"];
// "No host to read" as host.py sends it (the limits are the integration's defaults, as in the capture).
const NO_HOST = {
  source: null,
  unavailable: "no_source",
  enabled: true,
  status: null,
  installation: null,
  hardware_page: null,
  limits: REAL.host.limits,
  verdicts: {},
  over_since: {},
  reading: null,
  sensors: {},
  check: false,
};
const ENTRY_DEFAULTS = {
  health_score: null,
  monitors_truncated: false,
  home: null,
  homes_unavailable: false,
  upgraded: false,
  home_blocked: false,
  home_removed: false,
  access: "write",
  other_homes: null,
  z2m_availability: null,
  long_offline: [],
  silenced: { rows: [], reminder: null },
  available: true,
};
const EXTRAS_DEFAULTS = { maintenance: [], last_resolved: null, usage: {}, tips_dismissed: [] };

const fill = (obj, defaults) => {
  for (const [k, v] of Object.entries(defaults)) if (obj[k] === undefined) obj[k] = typeof v === "object" && v !== null ? structuredClone(v) : v;
  return obj;
};

function realCheckKey(key, customs) {
  if (!customs.has(key)) return key;
  return SUGGESTION_KEYS[key] ?? statusId(key);
}

function watchShape(w, customs) {
  const custom = w.kind === "custom";
  const preset = realPreset[PRESET_KEYS[w.id] ?? w.id];
  const [, icon, hint] = custom ? (CUSTOM_ICONS.find(([re]) => re.test(w.name ?? "")) ?? [null, "mdi:eye-check-outline", "custom"]) : [null, preset?.icon ?? "mdi:eye-check-outline", preset?.icon_hint ?? w.id];
  fill(w, {
    severity: preset?.severity ?? "warning",
    missing: [],
    icon,
    icon_hint: hint,
    items: [],
    triggers: TRIGGERS,
    entity_id: null,
    device_id: null,
    last_ping_at: null,
    ping_every_s: null,
    alert_after_s: null,
  });
  if (!("problems" in w)) w.problems = w.items.length;
  for (const it of w.items) if (!("ok" in it)) it.ok = false;
  // cant_check.py: a held alarm's kept reading is always sent (null when private or kept before 0.7.1).
  for (const a of w.alarm_offline ?? []) fill(a, { reading: null });
  if (Array.isArray(w.check_keys)) w.check_keys = w.check_keys.map((k) => realCheckKey(k, customs));
  if (custom) w.id = statusId(w.id);
  else w.id = PRESET_KEYS[w.id] ?? w.id;
  return w;
}

function monitorShape(m) {
  return fill(m, {
    category: m.type ?? "http",
    in_home_assistant: true,
    maintenance: false,
    last_check_failed: m.status === "down",
    ssl_expires_at: null,
    domain_expires_at: null,
    domain_days_left: null,
    triggers: m.type === "ssl" ? CERT_TRIGGERS : MONITOR_TRIGGERS,
  });
}

/**
 * The entries as the integration sends them: a deep copy with the real ids and every always-sent field.
 * Values a scenario sets are kept; only what it leaves out is filled in.
 */
export function realEntries(entries) {
  const out = structuredClone(entries);
  for (const e of out) {
    const customs = new Set((e.watches ?? []).filter((w) => w.kind === "custom").map((w) => w.id));
    fill(e, { ...ENTRY_DEFAULTS, host: NO_HOST, incidents: [], expiring: [], expiry_pending: 0, monitors_total: (e.monitors ?? []).length });
    e.extras = fill(e.extras ?? {}, EXTRAS_DEFAULTS);
    // home.py: the home's Alerting page is always sent (null for a user who isn't an administrator).
    if (e.home) fill(e.home, { alerting_url: null });
    for (const m of e.monitors ?? []) {
      monitorShape(m);
      fill(m, { device_id: null, entity_id: null });
      if (m.open_incident) fill(m.open_incident, { url: `https://watchfor.io/dashboard/organization/incidents/${m.open_incident.id}`, severity: null });
    }
    for (const h of e.hosts ?? []) fill(h, { triggers: HOST_TRIGGERS, entity_id: null, device_id: null, dashboard_url: `https://watchfor.io/dashboard/organization/hosts/${h.id}` });
    for (const i of e.incidents ?? []) {
      fill(i, { check_key: null, rule_name: null, url: `https://watchfor.io/dashboard/organization/incidents/${i.id}` });
      if (i.check_key) i.check_key = realCheckKey(i.check_key, customs);
    }
    for (const r of e.silenced?.rows ?? []) {
      fill(r, { by: null });
      // A waiting watch's row: watch and key carry the status id (silenced.py: "wait:<runner.key>").
      if (r.watch && customs.has(r.watch)) {
        r.watch = statusId(r.watch);
        if (typeof r.key === "string" && r.key.startsWith("wait:")) r.key = `wait:${r.watch}`;
      }
    }
    e.watches = (e.watches ?? []).map((w) => watchShape(w, customs));
  }
  return out;
}

/* ------------------------------------------------------------------ */
/* Ignore's Undo, as settings.py's _undo makes it */

const INVERSE = {
  exclude_device: "include_device",
  exclude_entity: "include_entity",
  snooze_device: "unsnooze_device",
  snooze_battery: "unsnooze_battery",
  count_media_device: "uncount_media_device",
  exclude_device_integration: "include_device_integration",
};
const SCALARS = ["battery_threshold", "ignore_media_devices", "unavailable_minutes"];

/** The way back from `changes` (a delta, never a snapshot); `before`: the scalars as they were. */
export function undoFor(changes, before = {}) {
  const undo = {};
  for (const [k, back] of Object.entries(INVERSE)) if (k in changes) undo[back] = changes[k];
  for (const k of SCALARS) {
    if (k in changes && changes[k] !== before[k]) (undo.restore_if ??= {})[k] = { expect: changes[k], value: before[k] ?? null };
  }
  return Object.keys(undo).length ? undo : null;
}

export { PRESETS };
