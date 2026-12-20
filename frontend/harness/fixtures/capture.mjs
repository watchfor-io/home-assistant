// Capture the card's websocket answers from a REAL Home Assistant running this integration (QA, 0.7.1).
//
//   HA_USER=… HA_PASSWORD=… node harness/fixtures/capture.mjs --url http://127.0.0.1:18391 --out /some/private/dir
//
// Logs in over HA's REST login flow, opens /api/websocket and calls every `watchfor/*` command the card sends,
// writing one RAW (unscrubbed) JSON file per call into --out. Then `node harness/fixtures/scrub.mjs --in DIR`
// writes the scrubbed fixtures into harness/fixtures/real/. Never commit the raw directory.
//
// Commands that change something are undone right away (the watch's name is put back, the battery threshold is
// set back). `watches/add` turns one built-in check on (on a throwaway copy that is fine).
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const args = process.argv.slice(2);
const opt = (k, d) => {
  const i = args.indexOf(k);
  return i >= 0 ? args[i + 1] : d;
};
const base = opt("--url", "http://127.0.0.1:18391").replace(/\/$/, "");
const out = opt("--out");
if (!out) throw new Error("--out DIR is required (a private directory: the raw answers hold tokens and names)");
const user = process.env.HA_USER;
const password = process.env.HA_PASSWORD;
if (!user || !password) throw new Error("HA_USER and HA_PASSWORD must be set");
mkdirSync(out, { recursive: true });

async function json(path, body, form = false) {
  const res = await fetch(base + path, {
    method: "POST",
    headers: { "Content-Type": form ? "application/x-www-form-urlencoded" : "application/json" },
    body: form ? new URLSearchParams(body).toString() : JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return res.json();
}

async function token() {
  const cid = `${base}/`;
  const flow = await json("/auth/login_flow", { client_id: cid, handler: ["homeassistant", null], redirect_uri: cid });
  const step = await json(`/auth/login_flow/${flow.flow_id}`, { username: user, password, client_id: cid });
  if (!step.result) throw new Error("login failed");
  return (await json("/auth/token", { grant_type: "authorization_code", code: step.result, client_id: cid }, true)).access_token;
}

function socket(access) {
  const ws = new WebSocket(`${base.replace(/^http/, "ws")}/api/websocket`);
  let id = 0;
  const waiting = new Map();
  const events = new Map();
  let ready;
  const authed = new Promise((res, rej) => (ready = { res, rej }));
  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(String(ev.data));
    if (msg.type === "auth_required") ws.send(JSON.stringify({ type: "auth", access_token: access }));
    else if (msg.type === "auth_ok") ready.res();
    else if (msg.type === "auth_invalid") ready.rej(new Error("auth_invalid"));
    else if (msg.type === "event") events.get(msg.id)?.(msg.event);
    else if (msg.type === "result") {
      const w = waiting.get(msg.id);
      waiting.delete(msg.id);
      w?.(msg);
    }
  });
  return {
    authed,
    call(payload) {
      const n = ++id;
      ws.send(JSON.stringify({ id: n, ...payload }));
      return new Promise((res) => waiting.set(n, res));
    },
    async firstEvent(payload) {
      const n = ++id;
      const got = new Promise((res) => events.set(n, res));
      ws.send(JSON.stringify({ id: n, ...payload }));
      const ev = await got;
      ws.send(JSON.stringify({ id: ++id, type: "unsubscribe_events", subscription: n }));
      return ev;
    },
    close: () => ws.close(),
  };
}

const conn = socket(await token());
await conn.authed;
const saved = [];
/** After a change the entry reloads (a few seconds against a real server): wait until it answers again. */
async function loaded() {
  for (let i = 0; i < 60; i++) {
    await new Promise((r) => setTimeout(r, 1000));
    const r = await conn.call({ type: "watchfor/status" });
    if (r.success && r.result.entries.length) return;
  }
  throw new Error("the WatchFor entry did not load again within 60 s");
}
/** One call: the result (or the error) as the card sees it, with the message that asked. */
async function capture(name, msg) {
  let r = await conn.call(msg);
  // WatchFor's per-key budget (60 a minute) can run out during a capture: wait a minute and ask once more.
  if (r.success && r.result?.error === "rate_limited") {
    await new Promise((res) => setTimeout(res, 65_000));
    r = await conn.call(msg);
  }
  const body = r.success ? { request: msg, result: r.result } : { request: msg, error: r.error };
  writeFileSync(join(out, `${name}.json`), `${JSON.stringify(body, null, 2)}\n`);
  saved.push(`${name}${r.success ? "" : ` (error ${r.error?.code})`}`);
  return r.success ? r.result : null;
}

const status = await capture("status", { type: "watchfor/status" });
const sub = await conn.firstEvent({ type: "watchfor/subscribe_status" });
writeFileSync(join(out, "subscribe_status.json"), `${JSON.stringify({ request: { type: "watchfor/subscribe_status" }, event: sub }, null, 2)}\n`);
saved.push("subscribe_status");
const entry = status.entries[0];
const entryId = entry.entry_id;
const watches = entry.watches ?? [];
const custom = watches.filter((w) => w.kind === "custom");
const mine = custom.find((w) => !["leak", "smoke", "door_window", "appliance"].some((k) => (w.check_keys ?? []).includes(k))) ?? custom[0];
const safety = custom.find((w) => w !== mine) ?? null;
const rawId = (w) => String(w.id).replace(/^watch_/, "");

// The editor: a watch of your own by the id the status payload gives it, and by its raw option id.
const got = await capture("watches_get_custom", { type: "watchfor/watches/get", entry_id: entryId, watch_id: mine.id });
const gotRaw = await capture("watches_get_custom_raw_id", { type: "watchfor/watches/get", entry_id: entryId, watch_id: rawId(mine) });
if (safety) {
  await capture("watches_get_safety", { type: "watchfor/watches/get", entry_id: entryId, watch_id: safety.id });
  await capture("watches_get_safety_raw_id", { type: "watchfor/watches/get", entry_id: entryId, watch_id: rawId(safety) });
}
await capture("watches_get_preset", { type: "watchfor/watches/get", entry_id: entryId, watch_id: "device_health" });
const editable = got ?? gotRaw;
const sensors = editable?.watch?.target ?? { entity_id: [] };
await capture("watches_states", { type: "watchfor/watches/states", entry_id: entryId, target: sensors, integration: "" });
if (safety) {
  const leakTarget = (await conn.call({ type: "watchfor/watches/get", entry_id: entryId, watch_id: rawId(safety) })).result?.watch?.target;
  if (leakTarget) await capture("watches_states_binary", { type: "watchfor/watches/states", entry_id: entryId, target: leakTarget, integration: "" });
}
if (editable) {
  const id = got ? mine.id : rawId(mine);
  const name = editable.watch.name;
  // Refused first (nothing saved, no reload), then a rename (the entry reloads quietly), then the name back.
  await capture("watches_update_errors", { type: "watchfor/watches/update", entry_id: entryId, watch_id: id, watch: { ...editable.watch, name: "", value: "warm" } });
  await capture("watches_update_saved", { type: "watchfor/watches/update", entry_id: entryId, watch_id: id, watch: { ...editable.watch, name: `${name} (QA)` } });
  await loaded();
  await capture("watches_update_restore", { type: "watchfor/watches/update", entry_id: entryId, watch_id: id, watch: { ...editable.watch, name } });
  await loaded();
}
await capture("watches_catalog", { type: "watchfor/watches/catalog", entry_id: entryId });
await capture("settings_get", { type: "watchfor/settings/get", entry_id: entryId });
const settings = await conn.call({ type: "watchfor/settings/get", entry_id: entryId });
const threshold = settings.result?.device_health?.battery_threshold ?? 20;
await capture("settings_set", { type: "watchfor/settings/set", entry_id: entryId, changes: { battery_threshold: threshold + 5 } });
await loaded();
await capture("settings_set_back", { type: "watchfor/settings/set", entry_id: entryId, changes: { battery_threshold: threshold } });
await loaded();
await capture("watch_incidents_device_health", { type: "watchfor/watch/incidents", entry_id: entryId, watch: "device_health" });
await capture("watch_incidents_custom", { type: "watchfor/watch/incidents", entry_id: entryId, watch: mine.id });
const sensor = sensors.entity_id?.[0];
if (sensor) await capture("sensors_candidates", { type: "watchfor/sensors/candidates", entry_id: entryId, watch: mine.id, entity_id: sensor });
// A monitor's history and latest check (the home's own monitor when the organization has no other).
const monitor = (entry.monitors ?? []).find((m) => m.type !== "home") ?? (entry.monitors ?? [])[0];
const monitorId = monitor?.id ?? entry.home?.monitor_id;
if (monitorId) {
  await capture("history_24h", { type: "watchfor/history", entry_id: entryId, monitor_id: monitorId, range: "24h" });
  await capture("history_7d", { type: "watchfor/history", entry_id: entryId, monitor_id: monitorId, range: "7d" });
  await capture("latest", { type: "watchfor/latest", entry_id: entryId, monitor_id: monitorId });
}
const host = (entry.hosts ?? [])[0];
if (host) {
  await capture("host_metrics_24h", { type: "watchfor/host/metrics", entry_id: entryId, host_id: host.id, range: "24h" });
  await capture("host_metrics_7d", { type: "watchfor/host/metrics", entry_id: entryId, host_id: host.id, range: "7d" });
} else {
  await capture("host_metrics_unknown", { type: "watchfor/host/metrics", entry_id: entryId, host_id: "no-such-host", range: "24h" });
}
await capture("tips_dismiss", { type: "watchfor/tips/dismiss", entry_id: entryId, tip: "battery_watch" });
await capture("silenced_dismiss", { type: "watchfor/silenced/dismiss", entry_id: entryId, signature: "qa-capture" });
await capture("dashboard_opened", { type: "watchfor/dashboard_opened" });
await capture("z2m_availability_dismiss", { type: "watchfor/z2m/availability", entry_id: entryId, action: "dismiss" });
const catalog = await conn.call({ type: "watchfor/watches/catalog", entry_id: entryId });
const preset = catalog.result?.builtin?.[0]?.key;
if (preset) await capture("watches_add_preset", { type: "watchfor/watches/add", entry_id: entryId, preset });
await loaded();
await capture("status_after", { type: "watchfor/status" });
conn.close();
console.log(`captured ${saved.length}: ${saved.join(", ")}`);
