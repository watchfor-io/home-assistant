// Mock Home Assistant runtime for the harness: ha-card, a fake `hass` with a fake websocket, demo data.
// Demo names are invented (no real customers).
// QA 0.7.1: what it sends is shaped by the real payloads (real-shapes.js, fixtures/real): the real ids, every field.
import { REAL_CHOICES, keyOf, realBackupWatch, realEntries, realZigbeeWatch, statusId, undoFor, zigbeeReason, zigbeeRow } from "./real-shapes.js";
import realStatus from "./fixtures/real/status.json" with { type: "json" };
import V074_APPS from "../test/fixtures/v074-app-grace.json" with { type: "json" };
import V074_MATTER from "../test/fixtures/v074-matter.json" with { type: "json" };
import V074_KNOWN from "../test/fixtures/v074-known.json" with { type: "json" };

/* ------------------------------------------------------------------ */
/* ha-card stand-in (same styles as HA's ha-card) */
if (!customElements.get("ha-card")) {
  class HaCard extends HTMLElement {
    constructor() {
      super();
      const root = this.attachShadow({ mode: "open" });
      root.innerHTML = `<style>
        :host{background:var(--ha-card-background,var(--card-background-color,white));box-sizing:border-box;
        border-radius:var(--ha-card-border-radius,12px);border:1px solid var(--ha-card-border-color,var(--divider-color,#e0e0e0));
        color:var(--primary-text-color);display:block;position:relative}
      </style><slot></slot>`;
    }
  }
  customElements.define("ha-card", HaCard);
}

/* ------------------------------------------------------------------ */
const MIN = 60_000;
const now = () => Date.now();
const iso = (ms) => new Date(ms).toISOString();
function hash(s) {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return (h >>> 0) / 4294967295;
}
function rng(seed) {
  let x = Math.floor(seed * 1e9) || 1;
  return () => {
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    return ((x >>> 0) % 100000) / 100000;
  };
}

const ORG = { id: "org_demo", name: "Maple Street Studio", dashboard_url: "https://watchfor.io/dashboard/organization" };
const mon = (o) => ({
  type: "http",
  tags: ["ha-demo"],
  ssl_days_left: null,
  open_incident: null,
  last_check_at: iso(now() - 40_000),
  dashboard_url: `https://watchfor.io/dashboard/organization/monitors/${o.id}`,
  entity_id: `binary_sensor.watchfor_${o.id.replace(/-/g, "_")}_problem`,
  ...o,
});

export function demoEntries(scenario) {
  const t = now();
  const monitors = [
    mon({ id: "website", name: "Website", type: "http", target: "https://maplestreet.example", status: "up", response_time_ms: 182, uptime_pct_30d: 99.98, ssl_days_left: 64, tags: ["ha-demo", "website"] }),
    mon({
      id: "shop-api",
      name: "Shop API",
      type: "api",
      target: "https://api.maplestreet.example/v1/health",
      status: "degraded",
      response_time_ms: 1840,
      uptime_pct_30d: 99.41,
      ssl_days_left: 64,
      tags: ["ha-demo", "api"],
      open_incident: { id: 4821, title: "Shop API responding slowly", started_at: iso(t - 23 * MIN), acknowledged: true },
    }),
    mon({ id: "portal", name: "Customer portal", type: "http", target: "https://portal.maplestreet.example", status: "up", response_time_ms: 236, uptime_pct_30d: 100, ssl_days_left: 64 }),
    mon({ id: "booking", name: "Booking calendar", type: "http", target: "https://book.maplestreet.example", status: "up", response_time_ms: 311, uptime_pct_30d: 99.95, ssl_days_left: 41 }),
    mon({ id: "mail", name: "Mail server", type: "smtp", target: "mail.maplestreet.example:587", status: "up", response_time_ms: 48, uptime_pct_30d: 100 }),
    mon({ id: "router", name: "Office router", type: "icmp", target: "203.0.113.10", status: "up", response_time_ms: 12, uptime_pct_30d: 99.99 }),
    mon({ id: "dns", name: "DNS", type: "dns", target: "maplestreet.example", status: "up", response_time_ms: 21, uptime_pct_30d: 100 }),
    mon({ id: "status-page", name: "Status page", type: "http", target: "https://status.maplestreet.example", status: "paused", response_time_ms: null, uptime_pct_30d: 100 }),
    mon({ id: "backup-job", name: "Nightly backup job", type: "heartbeat", target: null, status: "up", response_time_ms: null, uptime_pct_30d: 100, last_check_at: iso(t - 7 * 60 * MIN) }),
    // 0.7, one mode: the home's own monitor; a check's incident (Garage battery) is the home's.
    mon({
      id: "home",
      name: "Maple Street",
      type: "home",
      target: null,
      status: "up",
      response_time_ms: null,
      uptime_pct_30d: 99.2,
      tags: ["home-assistant"],
      open_incident: { id: 4823, title: "Garage battery", started_at: iso(t - 9 * MIN), acknowledged: false },
    }),
  ];
  if (scenario === "incident") {
    const b = monitors.find((m) => m.id === "booking");
    Object.assign(b, {
      status: "down",
      response_time_ms: null,
      uptime_pct_30d: 99.71,
      open_incident: { id: 4822, title: "Booking calendar returns HTTP 503", started_at: iso(t - 6 * MIN), acknowledged: false },
    });
  }
  const hosts = [
    { id: "nas", name: "Home NAS", status: "up", cpu_pct: 94, mem_pct: 61, disk_pct: 72, last_seen_at: iso(t - 25_000), entity_id: "binary_sensor.watchfor_home_nas_problem", dashboard_url: "https://watchfor.io/dashboard/organization/hosts/nas" },
    { id: "web", name: "Web server", status: "up", cpu_pct: 18, mem_pct: 42, disk_pct: 37, last_seen_at: iso(t - 40_000), entity_id: "binary_sensor.watchfor_web_server_problem", dashboard_url: "https://watchfor.io/dashboard/organization/hosts/web" },
  ];
  const watches = [
    { id: "w-online", name: "This Home Assistant is online", kind: "preset", state: "ok", reason: null },
    { id: "w-backups", name: "Backups", kind: "preset", state: "ok", reason: null, check_names: ["Backups"] },
    { id: "w-devices", name: "Device health", kind: "preset", state: "ok", reason: null, check_names: ["Devices offline", "Low batteries", "Critical batteries"] },
    { id: "w-system", name: "System health", kind: "preset", state: "ok", reason: null, check_names: ["System health"] },
    { id: "w-garage", name: "Garage battery", kind: "custom", state: "failing", severity: "critical", reason: "Garage door sensor battery at 12 % (alert below 20 %)", check_names: ["Garage battery"] },
  ];
  const home = { state: "active", url: "https://watchfor.io/dashboard/organization/homes/home-1", monitor_id: "home", last_report_at: iso(t - 40_000), over_limit: [], check_limit: 64 };
  if (scenario === "allgood") {
    for (const m of monitors) {
      if (m.status !== "paused") m.status = "up";
      m.open_incident = null;
      m.response_time_ms = m.response_time_ms || null;
      if (m.id === "shop-api") m.response_time_ms = 214;
    }
    hosts[0].cpu_pct = 23;
    watches[4].state = "ok";
    watches[4].reason = null;
  }
  if (scenario === "empty") return [{ entry_id: "entry_demo", organization: ORG, updated_at: iso(t - 20_000), open_incidents: 0, monitors: [], hosts: [], watches: [] }];
  // 0.3.1: a warning-level problem (amber, not red).
  // 0.3.3: a TV switched off with the default "don't count TVs and speakers": listed, not counted.
  if (scenario === "mediaquiet") {
    for (const m of monitors) {
      if (m.status !== "paused") m.status = "up";
      m.open_incident = null;
    }
    hosts[0].cpu_pct = 23;
    watches[4].state = "ok";
    watches[4].reason = null;
    Object.assign(watches[2], {
      id: "device_health",
      state: "ok",
      reason: "24 devices online, no low batteries",
      problems: 0,
      // 0.4.5: the owner's case — one excluded by hand (Philips TAM6805), the TV not counted.
      ignored: 1,
      not_counted: 1,
      scope: { integrations: 15, watched: 15, batteries: 14 },
      items: [{ kind: "offline", ok: true, quiet: true, name: "Samsung Q77AA 75 TV", since: iso(t - 3 * 60 * MIN), entity_id: "media_player.samsung_q77aa_75_tv", device_id: "dev-tv", integration: "dlna_dmr", hint: "tv" }],
    });
    return [{ entry_id: "entry_demo", organization: ORG, updated_at: iso(t - 35_000), open_incidents: 0, incidents: [], monitors, hosts, watches, home }];
  }
  // 0.3.2: "Ignore" - a TV that is switched off, a plug, a phone's battery; one warning incident.
  if (scenario === "ignore") {
    for (const m of monitors) {
      if (m.status !== "paused") m.status = "up";
      m.open_incident = null;
    }
    hosts[0].cpu_pct = 23;
    watches[4].state = "ok";
    watches[4].reason = null;
    const hm = monitors.find((m) => m.id === "home");
    hm.open_incident = { id: 4890, title: "Devices offline", started_at: iso(t - 18 * MIN), acknowledged: false, severity: "warning" };
    Object.assign(watches[2], {
      id: "device_health",
      state: "failing",
      severity: "warning",
      reason: "Offline devices (2): Samsung Q77AA 75 TV unavailable, Kitchen plug unavailable. Low batteries (1): Mi 10 12 %",
      problems: 3,
      battery_threshold: 20,
      ignored: 1,
      scope: { integrations: 15, watched: 15, batteries: 14 },
      integrations: { dlna_dmr: { name: "DLNA Digital Media Renderer", devices: 1 }, zha: { name: "Zigbee Home Automation", devices: 12 }, mobile_app: { name: "Mobile App", devices: 2 } },
      items: [
        { kind: "offline", ok: false, name: "Samsung Q77AA 75 TV", since: iso(t - 31 * MIN), entity_id: "media_player.samsung_q77aa_75_tv", device_id: "dev-tv", integration: "dlna_dmr", hint: "tv" },
        { kind: "offline", ok: false, name: "Kitchen plug", since: iso(t - 22 * MIN), entity_id: "switch.kitchen_plug", device_id: "dev-plug", integration: "zha" },
        { kind: "battery", ok: false, name: "Mi 10", value: 12, unit: "%", threshold: 20, entity_id: "sensor.mi_10_battery", device_id: "dev-mi10", integration: "mobile_app" },
      ],
    });
    const incidents = [
      { id: 4890, monitor_id: "home", monitor_name: "Maple Street", title: "Devices offline", rule_name: "Devices offline", acknowledged: false, severity: "warning", started_at: iso(t - 18 * MIN), reason: "Offline devices (2): Samsung Q77AA 75 TV unavailable, Kitchen plug unavailable" },
    ];
    return [{ entry_id: "entry_demo", organization: ORG, updated_at: iso(t - 35_000), open_incidents: 1, incidents, monitors, hosts, watches, home }];
  }
  // 0.3.1: the incident was resolved from this browser; the monitor still fails (0.7: a watch has no incident of its own).
  if (scenario === "resolvedstill") {
    for (const m of monitors) {
      if (m.status !== "paused") m.status = m.id === "booking" ? "down" : "up";
      m.open_incident = null;
    }
    hosts[0].cpu_pct = 23;
    watches[4].state = "ok";
    watches[4].reason = null;
    Object.assign(watches[2], {
      id: "device_health",
      state: "failing",
      severity: "warning",
      reason: "Low batteries (1): Mi 10 1 %",
      problems: 1,
      items: [{ kind: "battery", ok: false, name: "Mi 10", value: 1, unit: "%", entity_id: "sensor.mi_10_battery", device_id: "dev-mi10" }],
    });
    return [{ entry_id: "entry_demo", organization: ORG, updated_at: iso(t - 35_000), open_incidents: 0, incidents: [], monitors, hosts, watches, home }];
  }
  if (scenario === "warning") {
    for (const m of monitors) {
      if (m.status !== "paused") m.status = "up";
      if (m.id !== "home") m.open_incident = null;
    }
    hosts[0].cpu_pct = 23;
    const g = monitors.find((m) => m.id === "home");
    g.open_incident = { ...g.open_incident, severity: "warning" };
    watches[4].severity = "warning";
    const incidents = [
      { id: 4823, monitor_id: "home", monitor_name: "Maple Street", title: "Garage battery", rule_name: "Garage battery", acknowledged: false, severity: "warning", started_at: iso(t - 9 * MIN), reason: "Garage door sensor battery at 12 % (alert below 20 %)" },
    ];
    return [{ entry_id: "entry_demo", organization: ORG, updated_at: iso(t - 35_000), open_incidents: 1, incidents, monitors, hosts, watches, home }];
  }
  const open = monitors.filter((m) => m.open_incident).length;
  // 0.7: the home's open incidents, with their rule's name (the check's): its watch shows them.
  const hm = monitors.find((m) => m.id === "home")?.open_incident;
  const incidents = hm ? [{ id: hm.id, monitor_id: "home", monitor_name: "Maple Street", title: hm.title, rule_name: hm.title, acknowledged: !!hm.acknowledged, severity: hm.severity ?? "warning", started_at: hm.started_at, reason: null }] : [];
  return [{ entry_id: "entry_demo", organization: ORG, updated_at: iso(t - 35_000), open_incidents: open, incidents, monitors, hosts, watches, home }];
}

const WORDS = ["Store", "Checkout", "Search", "Login", "Images", "Catalog", "Payments", "Status", "Docs", "Mail", "VPN", "Edge"];
export function bigEntries(count = 500) {
  const t = now();
  const monitors = [];
  for (let i = 0; i < count; i++) {
    const r = rng(hash(`m${i}`));
    const region = ["eu", "us", "ap"][i % 3];
    const name = `${WORDS[i % WORDS.length]} ${region.toUpperCase()}-${String(i + 1).padStart(3, "0")}`;
    let status = "up";
    if (i === 17 || i === 233 || i === 401) status = "down";
    else if (i % 97 === 5) status = "degraded";
    else if (i % 61 === 3) status = "paused";
    monitors.push(
      mon({
        id: `m-${i}`,
        name,
        type: i % 7 === 0 ? "dns" : i % 5 === 0 ? "tcp" : "http",
        target: `https://${WORDS[i % WORDS.length].toLowerCase()}-${i}.${region}.example.net`,
        status,
        response_time_ms: status === "down" || status === "paused" ? null : Math.round(40 + r() * 400),
        uptime_pct_30d: status === "down" ? 98.7 + r() : 99.5 + r() * 0.5,
        tags: i < 40 ? ["ha-demo", "fleet"] : ["fleet"],
        open_incident: status === "down" ? { id: 9000 + i, title: `${name} unreachable`, started_at: iso(t - (5 + i % 30) * MIN), acknowledged: i === 233 } : null,
      }),
    );
  }
  const hosts = [];
  for (let i = 0; i < 24; i++) hosts.push({ id: `h-${i}`, name: `node-${String(i + 1).padStart(2, "0")}`, status: i === 9 ? "down" : "up", cpu_pct: i === 3 ? 97 : 10 + (i * 7) % 60, mem_pct: 30 + (i * 11) % 50, disk_pct: 20 + (i * 13) % 60, last_seen_at: iso(t - 30_000) });
  return [{ entry_id: "entry_big", organization: { ...ORG, name: "Fleet operations" }, updated_at: iso(t - 10_000), open_incidents: 3, monitors, hosts, watches: [] }];
}

/* ------------------------------------------------------------------ */
/* "Owner shape" (dashboard v2): 37 monitors of mixed types, 2 servers, 8 watches, Device health failing with
   23 offline devices + 3 low batteries (acknowledged incident), one certificate 9 days from expiry. Invented names. */
const OFFLINE = [
  "Hallway motion sensor", "Stairs motion sensor", "Water leak detector #1", "Water leak detector #2", "Garage LED strip",
  "Porch light", "Living room plug", "Office plug", "Kitchen plug 2", "Bedroom TH sensor", "Attic TH sensor",
  "Front door contact", "Back door contact", "Window contact (kids)", "Window contact (office)", "Smoke detector hall",
  "Vibration sensor washer", "Zigbee repeater 1", "Zigbee repeater 2", "IKEA remote", "Hue dimmer", "TS0601 radiator valve", "TS0044 scene switch",
];
const LOW_BATTERY = [["Bathroom TH sensor", 0], ["Mi T&H sensor", 1], ["Kitchen motion sensor", 4]];

/**
 * 0.7.1: Device health's every battery device (the Batteries view), as the integration sends it: lowest first.
 * The three low ones match its "3 low batteries"; one offline (its last level), one ignored until replaced, one not
 * checked (a phone), binary ones. ?batteries=many: 60 devices with long names and areas (overflow, keyboard).
 */
function batteryList(t, variant) {
  const many = typeof location !== "undefined" && new URLSearchParams(location.search).get("batteries") === "many";
  const lt = typeof location !== "undefined" && new URLSearchParams(location.search).get("lang") === "lt";
  // ?batnan=1 (0.7.1 QA): a battery online whose level reads "nan": "No reading" (its last known level), never "Offline".
  const nan = typeof location !== "undefined" && new URLSearchParams(location.search).get("batnan") === "1";
  const ago = (min) => new Date(t - min * 60_000).toISOString();
  const row = (name, area, level, status, min, extra = {}) => ({
    entity_id: `sensor.${String(name).toLowerCase().replace(/[^a-z0-9]+/g, "_")}_battery`,
    device_id: `dev-bat-${String(name).toLowerCase().replace(/[^a-z0-9]+/g, "-")}`,
    name,
    area,
    level,
    binary: false,
    low: null,
    status,
    last_changed: ago(min),
    safety: false,
    ...extra,
  });
  const rows = [
    row("Bathroom TH sensor", lt ? "Vonia" : "Bathroom", 0, "critical", 300),
    row("Mi T&H sensor", lt ? "Miegamasis" : "Bedroom", 1, "critical", 1500),
    row("Back door contact", lt ? "Koridorius" : "Hallway", null, "low", 40, { binary: true, low: true }),
    row("Kitchen motion sensor", lt ? "Virtuvė" : "Kitchen", 4, "low", 90),
    row("Front door lock", lt ? "Koridorius" : "Hallway", 9, "snoozed", 2 * 1440),
    row("Garden thermometer", lt ? "Sodas" : "Garden", 23, "offline", 3 * 1440),
    row("Mi 10", null, 38, "not_checked", 20),
    row("Bathroom leak sensor", lt ? "Vonia" : "Bathroom", 64, "ok", 600, { safety: true }),
    row("Smoke alarm hallway", lt ? "Koridorius" : "Hallway", 81, "ok", 4000, { safety: true }),
    row("Window contact living room", lt ? "Svetainė" : "Living room", null, "ok", 7000, { binary: true, low: false }),
    row("Remote", null, 100, "ok", 12000),
  ];
  if (nan) rows.splice(6, 0, row("Hallway thermometer", lt ? "Koridorius" : "Hallway", 31, "no_reading", 25));
  if (!many) return rows;
  const areas = lt ? ["Svetainė", "Virtuvė", "Miegamasis", "Vaikų kambarys", "Garažas", "Rūsys"] : ["Living room", "Kitchen", "Bedroom", "Children's room upstairs", "Garage", "Basement storage room"];
  const extra = Array.from({ length: 50 }, (_, i) => {
    const level = (i * 7) % 101;
    const status = i % 13 === 0 ? "offline" : i % 11 === 0 ? "not_checked" : level <= 5 ? "critical" : level <= 20 ? "low" : "ok";
    const name = i % 5 === 0 ? `Aqara temperature and humidity sensor in the ${areas[i % areas.length]} near the window ${i + 1}` : `Zigbee door sensor ${i + 1}`;
    return row(name, areas[i % areas.length], level, status, 30 + i * 97);
  });
  return [...rows, ...extra].sort((a, b) => (a.level ?? (a.low ? 0.5 : 101)) - (b.level ?? (b.low ? 0.5 : 101)) || a.name.localeCompare(b.name));
}

export function ownerEntries(variant = "") {
  // 0.6.5 entry fields of a scenario (home, long offline, Ignored & paused rows).
  let sysFields = {};
  const t = now();
  const since = (h) => t - h * 3_600_000;
  const pad = (n) => String(n).padStart(2, "0");
  const fmt = (ms) => { const d = new Date(ms); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`; };
  const offSince = since(15.3);
  const list = (arr) => arr.slice(0, 5).join(", ") + (arr.length > 5 ? ` and ${arr.length - 5} more` : "");
  const reason =
    `Offline devices (${OFFLINE.length}): ${list(OFFLINE.map((n) => `${n} unavailable (since ${fmt(offSince)})`))}. ` +
    `Low batteries (${LOW_BATTERY.length}): ${list(LOW_BATTERY.map(([n, v]) => `${n} ${v} %`))}`;
  const items = [
    ...OFFLINE.map((name, i) => ({ kind: "offline", name, since: iso(offSince - i * 60_000), entity_id: `binary_sensor.${name.toLowerCase().replace(/[^a-z0-9]+/g, "_")}`, device_id: `dev-${name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}` })),
    ...LOW_BATTERY.map(([name, v]) => ({ kind: "battery", name, value: v, unit: "%", entity_id: `sensor.${String(name).toLowerCase().replace(/[^a-z0-9]+/g, "_")}_battery` })),
  ];
  const M = (id, name, type, target, extra = {}) =>
    mon({ id, name, type, target, status: "up", response_time_ms: 40 + Math.round(hash(id) * 380), uptime_pct_30d: 99.9 + hash(id + "u") * 0.1, tags: ["ha-demo"], ...extra });
  const monitors = [
    M("site", "Website", "http", "https://maplestreet.studio", { ssl_days_left: 64 }),
    M("shop", "Shop", "http", "https://shop.maplestreet.studio", { ssl_days_left: 9, response_time_ms: 412 }),
    M("shop-api", "Shop API", "api", "https://api.maplestreet.studio/v1/health", { ssl_days_left: 41 }),
    M("portal", "Customer portal", "http", "https://portal.maplestreet.studio"),
    M("booking", "Booking calendar", "http", "https://book.maplestreet.studio"),
    M("blog", "Blog", "http", "https://blog.maplestreet.studio"),
    M("docs", "Docs", "http", "https://docs.maplestreet.studio"),
    M("checkout", "Checkout flow", "playwright", "https://shop.maplestreet.studio/checkout", { response_time_ms: 3120 }),
    M("search", "Search API", "api", "https://api.maplestreet.studio/v1/search"),
    M("cdn", "CDN assets", "cdn", "https://cdn.maplestreet.studio"),
    M("admin", "Admin panel", "http", "https://admin.maplestreet.studio"),
    M("webhook", "Payments webhook", "api", "https://api.maplestreet.studio/hooks/pay"),
    M("lt", "Landing page (LT)", "http", "https://maplestreet.lt"),
    M("status", "Status page", "http", "https://status.maplestreet.studio", { status: "paused", response_time_ms: null }),
    M("mcp", "Assistant MCP endpoint", "mcp", "https://mcp.maplestreet.studio"),
    M("cert-site", "maplestreet.studio certificate", "ssl", "maplestreet.studio:443", { ssl_days_left: 64, response_time_ms: 88 }),
    M("cert-shop", "shop.maplestreet.studio certificate", "ssl", "shop.maplestreet.studio:443", { ssl_days_left: 9, response_time_ms: 91 }),
    M("cert-api", "api.maplestreet.studio certificate", "ssl", "api.maplestreet.studio:443", { ssl_days_left: 41, response_time_ms: 79 }),
    M("dom-studio", "maplestreet.studio domain", "rdap", "maplestreet.studio", { domain_days_left: 23, response_time_ms: 210 }),
    M("dom-lt", "maplestreet.lt domain", "rdap", "maplestreet.lt", { domain_days_left: 212, response_time_ms: 190 }),
    M("dns", "DNS", "dns", "maplestreet.studio", { response_time_ms: 21 }),
    M("spf", "Email security (SPF/DKIM)", "email_policy", "maplestreet.studio", { response_time_ms: 31 }),
    M("smtp", "Mail server", "smtp", "mail.maplestreet.studio:587", { response_time_ms: 48 }),
    M("imap", "IMAP", "imap", "mail.maplestreet.studio:993", { response_time_ms: 52 }),
    M("rbl", "Blacklist check", "blacklist", "203.0.113.25", { response_time_ms: 640 }),
    M("backup-job", "Nightly backup job", "heartbeat", null, { response_time_ms: null, last_check_at: iso(since(6.5)) }),
    M("invoices", "Invoice export", "cron", null, { response_time_ms: null, last_check_at: iso(since(2)) }),
    M("worker", "Sync worker", "heartbeat", null, { response_time_ms: null, last_check_at: iso(t - 40_000) }),
    M("router", "Office router", "icmp", "203.0.113.10", { response_time_ms: 12 }),
    M("edge", "Route to EU edge", "mtr", "198.51.100.7", { response_time_ms: 327 }),
    M("vpn", "VPN gateway", "tcp", "vpn.maplestreet.studio:1194", { response_time_ms: 33 }),
    M("ntp", "Time server", "ntp", "ntp.maplestreet.studio", { response_time_ms: 18 }),
    M("sftp", "SFTP backups", "sftp", "files.maplestreet.studio:22", { response_time_ms: 140 }),
    M("ports", "Firewall ports", "ports", "203.0.113.10", { response_time_ms: 3010 }),
    M("game", "Minecraft server", "game", "play.maplestreet.studio:25565", { response_time_ms: 49 }),
    M("canary-af", "Canary · region confirmation (Africa)", "http", "https://maplestreet.studio/ping", { response_time_ms: 1 }),
    M("cs", "CS test", "game", "203.0.113.40:27015", { uptime_pct_30d: 96.91, response_time_ms: 49 }),
    // 0.7, one mode: the home's own monitor; Device health's incident is the home's.
    mon({ id: "home", name: "Maple Street", type: "home", target: null, status: "up", response_time_ms: null, uptime_pct_30d: 99.1, tags: ["home-assistant"],
      open_incident: { id: 5101, title: "Devices offline", started_at: iso(t - 7 * 60_000), acknowledged: true } }),
  ];
  // 0.7.1: ?servers=nodata, servers that never reported (the Servers tile says so, never "0 online").
  const noData = typeof location !== "undefined" && new URLSearchParams(location.search).get("servers") === "nodata";
  const hosts = [
    { id: "edge-1", name: "edge-eu-1", status: "online", cpu_pct: 7, mem_pct: 27, disk_pct: 33, last_seen_at: iso(t - 40_000), entity_id: "binary_sensor.watchfor_edge_eu_1_online", dashboard_url: "https://watchfor.io/dashboard/organization/hosts/edge-1" },
    { id: "nas", name: "home-nas", status: "online", cpu_pct: 3, mem_pct: 41, disk_pct: 72, last_seen_at: iso(t - 25_000), entity_id: "binary_sensor.watchfor_home_nas_online", dashboard_url: "https://watchfor.io/dashboard/organization/hosts/nas" },
  ];
  if (noData) for (const h of hosts) Object.assign(h, { status: "pending", cpu_pct: null, mem_pct: null, disk_pct: null, last_seen_at: null });
  // As the integration sends them with a home: every watch's check names but the home's own ("online").
  const W = (id, name, kind, extra = {}) => ({ id, name, kind, state: "ok", reason: null, ...(id === "alive" ? {} : { check_names: [name] }), ...extra });
  const watches = [
    W("alive", "Home Assistant online", "preset"),
    W("backups", "Backups", "preset", { reason: "Last successful backup 03:12" }),
    W("device_health", "Device health", "preset", { state: "failing", reason, problems: items.length, items, check_names: ["Devices offline", "Low batteries", "Critical batteries"], battery_threshold: 20, batteries: batteryList(t, variant) }),
    W("system_health", "System health", "preset"),
    W("water", "Water leak", "custom"),
    W("smoke", "Smoke, gas or CO alarm", "custom"),
    W("door", "Door or window left open", "custom"),
    W("appliance", "Appliance reports a problem", "custom"),
  ];
  const expiring = [
    { monitor_id: "cert-shop", name: "shop.maplestreet.studio certificate", kind: "certificate", target: "shop.maplestreet.studio", expires_at: iso(t + 9 * 86_400_000), days_left: 9 },
    { monitor_id: "dom-studio", name: "maplestreet.studio domain", kind: "domain", target: "maplestreet.studio", expires_at: iso(t + 23 * 86_400_000), days_left: 23 },
  ];
  // SSL and RDAP monitors know the exact date; HTTP monitors only the days left.
  for (const m of monitors) {
    if (m.type === "ssl" && typeof m.ssl_days_left === "number") m.ssl_expires_at = iso(t + m.ssl_days_left * 86_400_000 + 5 * 3_600_000);
    if (m.type === "rdap" && typeof m.domain_days_left === "number") m.domain_expires_at = iso(t + m.domain_days_left * 86_400_000 + 5 * 3_600_000);
  }
  // Device health tells the card what it covers (0.2.2).
  const dh = watches.find((w) => w.id === "device_health");
  if (dh) dh.scope = { integrations: 7, watched: 5, batteries: 4 };
  // 0.7.1 QA: a watch the person renamed keeps the name as typed (in any language).
  if (typeof location !== "undefined" && new URLSearchParams(location.search).get("renamed") === "1") watches.find((w) => w.id === "smoke").name = "Upstairs smoke alarm";
  // 0.3.0: Home Assistant device ids (and watch entities) for the Automate… menu.
  for (const m of monitors) m.device_id = `dev-${m.id}`;
  for (const h of hosts) h.device_id = `dev-${h.id}`;
  for (const w of watches) Object.assign(w, { entity_id: `binary_sensor.watchfor_${w.id}`, device_id: "dev-org" });
  // The watch heartbeats report to WatchFor; the online one every minute.
  watches[0].last_ping_at = iso(t - 20_000);
  watches[0].ping_every_s = 60;
  watches[0].alert_after_s = 300;
  for (const w of watches.slice(1)) Object.assign(w, { last_ping_at: iso(t - 4 * MIN), ping_every_s: 600, alert_after_s: null });
  let incidents = [
    { id: 5101, title: "Devices offline", rule_name: "Devices offline", monitor_id: "home", monitor_name: "Maple Street", severity: "warning", acknowledged: true, started_at: iso(t - 7 * MIN), reason: null, url: "https://watchfor.io/dashboard/organization/incidents/5101" },
  ];
  // 0.6.0+: the home in WatchFor (its monitor holds the incidents of its checks).
  sysFields = { home: { state: "active", url: "https://watchfor.io/dashboard/organization/homes/home-1", monitor_id: "home", last_report_at: iso(t - 40_000), over_limit: [], check_limit: 64 } };
  let mlist = monitors;
  let hostList = hosts;
  let watchList = watches;
  let exp = expiring;
  if (variant === "unack") {
    incidents = incidents.map((x) => ({ ...x, acknowledged: false }));
    const hm = mlist.find((m) => m.id === "home");
    hm.open_incident = { ...hm.open_incident, acknowledged: false };
  }
  if (variant === "allok" || variant === "foreign" || variant.startsWith("allclear")) {
    incidents = [];
    mlist = mlist.map((m) => ({ ...m, status: m.status === "paused" ? "paused" : "up", open_incident: null, ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left, domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 120) : m.domain_days_left }));
    watchList = watches.map((w) => ({ ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] }));
    exp = [];
  }
  // 0.7.1 QA (real HA, Home Assistant in English): the freezer watch's sensor isn't in Home Assistant right now (it
  // was re-paired), its earlier incident still open. As the integration sends it: its reason in Home Assistant's
  // language, the sensors it waits for by name.
  if (typeof location !== "undefined" && new URLSearchParams(location.search).get("notseen") === "1") {
    watchList = [
      ...watchList,
      {
        ...W("freezer", "Freezer too warm", "custom"),
        state: "unknown",
        pending: "not_seen_yet",
        pending_until: null,
        pending_sensors: ["Freezer thermometer"],
        reason: "Not in Home Assistant right now (1): Freezer thermometer",
        check_keys: ["freezer"],
        entity_id: "binary_sensor.watchfor_freezer",
        device_id: "dev-org",
      },
    ];
    incidents = [
      ...incidents,
      { id: 5120, title: "Freezer too warm", rule_name: "Freezer too warm", check_key: "freezer", monitor_id: "home", monitor_name: "Maple Street", severity: "warning", acknowledged: false, started_at: iso(t - 25 * MIN), reason: "Freezer thermometer: -9 °C (above -15 °C)", url: "https://watchfor.io/dashboard/organization/incidents/5120" },
    ];
  }
  // QA batch 8 (real HA, "Homes QA"): monitors named after their state ("qa071 down", "qa071 up", both down), one
  // paused, and an SSL monitor just added (WatchFor sends 0 ms and 100 %, no expiry yet).
  // QA batch 10 (stage, 390 px): ?qa10=1, the same scene as the stage showed it: "qa071 cert" read (65 days left) and a
  // second SSL monitor with no expiry yet, down with an open incident (the Certificates header said "✓ 1 certificate");
  // the Freezer watch failing on its reading as the integration sends it, a plain space before the unit
  // ("Freezer thermometer: -5 °C", which wrapped as "-5 / °C"), its incident open.
  const qa10 = typeof location !== "undefined" && new URLSearchParams(location.search).get("qa10") === "1";
  if (typeof location !== "undefined" && (new URLSearchParams(location.search).get("qa8") === "1" || qa10)) {
    const DASH = "https://watchfor.io/dashboard/organization/incidents/";
    const down = (id, name, target, inc) =>
      mon({ id, name, type: "http", target, status: "down", response_time_ms: null, uptime_pct_30d: 97.4, tags: ["ha-demo"], open_incident: { id: inc, title: `${name}: Availability Check`, started_at: iso(t - 2 * MIN), acknowledged: false, severity: "critical" } });
    const qa = [
      down("qa-down", "qa071 down", "https://nothing-here.example.invalid", 8101),
      down("qa-up", "qa071 up", "https://status.example.net", 8102),
      mon({ id: "qa-paused", name: "qa071 paused", type: "http", target: "https://status.example.net", status: "paused", response_time_ms: null, uptime_pct_30d: null, tags: ["ha-demo"] }),
      mon({ id: "qa-cert", name: "qa071 cert", type: "ssl", target: "status.example.net:443", status: "up", response_time_ms: 0, uptime_pct_30d: 100, tags: ["ha-demo"] }),
    ];
    if (qa10) {
      Object.assign(qa[3], { response_time_ms: 74, ssl_days_left: 65, ssl_expires_at: iso(t + 65 * 86_400_000 + 5 * 3_600_000) });
      qa.push(
        mon({
          id: "qa-cert-down",
          name: "qa071 cert down",
          type: "ssl",
          target: "nothing-here.example.invalid:443",
          status: "down",
          response_time_ms: null,
          uptime_pct_30d: 96.1,
          tags: ["ha-demo"],
          open_incident: { id: 8104, title: "qa071 cert down: SSL Check", started_at: iso(t - 6 * MIN), acknowledged: false, severity: "critical" },
        }),
      );
      const reading = "Freezer thermometer: -5 °C";
      // The rest calm (as on the stage): the Freezer leads Home health's tile.
      watchList = [
        ...watchList.filter((w) => w.id !== "freezer").map((w) => ({ ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] })),
        W("freezer", "Freezer too warm", "custom", {
          state: "failing",
          severity: "warning",
          reason: reading,
          problems: 1,
          items: [{ kind: "entity", ok: false, name: "Freezer thermometer", since: iso(t - 14 * MIN), value: -5, unit: "°C", entity_id: "sensor.freezer_temperature" }],
          check_keys: ["freezer"],
        }),
      ];
      incidents = [
        ...incidents,
        { id: 7110, monitor_id: "home", monitor_name: "Maple Street", title: "Freezer too warm", rule_name: "Freezer too warm", check_key: "freezer", acknowledged: false, severity: "warning", started_at: iso(t - 12 * MIN), reason: reading, url: "https://watchfor.io/dashboard/organization/incidents/7110" },
      ];
    }
    for (const m of qa) m.device_id = `dev-${m.id}`;
    mlist = [...mlist.filter((m) => m.type === "home" || m.type === "heartbeat"), ...qa];
    exp = [];
    incidents = [
      ...incidents,
      ...qa
        .filter((m) => m.open_incident)
        .map((m) => ({ id: m.open_incident.id, title: m.open_incident.title, monitor_id: m.id, monitor_name: m.name, severity: "critical", acknowledged: false, started_at: m.open_incident.started_at, reason: "Down", url: `${DASH}${m.open_incident.id}` })),
    ];
  }
  // All clear, with what "Needs attention" adds (0.4.5): coming up, recently, one tip.
  let extras = null;
  if (variant.startsWith("allclear") && variant !== "allclear-empty") {
    mlist = mlist.map((m) => (m.id === "cert-shop" || m.id === "shop" ? { ...m, ssl_days_left: 21, ssl_expires_at: m.ssl_expires_at ? iso(t + 21 * 86_400_000) : m.ssl_expires_at } : m));
    watchList = watchList.map((w) => (w.id === "backups" ? { ...w, last_success_at: iso(t - 4 * 3_600_000), reason: "Last successful backup 4 h ago" } : w));
    extras = {
      maintenance: [{ id: "mw-router", name: "Router firmware update", starts_at: iso(t + 3 * 86_400_000 + 2 * 3_600_000), duration_minutes: 30, monitor_ids: ["site"], url: "https://watchfor.io/dashboard/organization/maintenance" }],
      last_resolved: { id: 5090, title: "Shop API: HTTP 503", monitor_id: "shop-api", monitor_name: "Shop API", started_at: iso(t - 3 * 86_400_000 - 2 * 3_600_000), resolved_at: iso(t - 3 * 86_400_000), url: "https://watchfor.io/dashboard/organization/incidents/5090" },
      usage: { automations: false, flash: false, announce: false },
      tips_dismissed: variant === "allclear-items" ? ["flash_lights", "announce", "battery_watch"] : [],
    };
  }
  if (variant === "allclear-pending") {
    // 0.6.4: a new monitor not checked yet, and a watch not judged yet (the counts must agree and say which).
    mlist = mlist.map((m) => (m.id === "shop-api" ? { ...m, status: "pending", response_time_ms: null } : m));
    watchList = watchList.map((w) =>
      w.id === "system_health"
        ? { ...w, state: "unknown", reason: null }
        : w.id === "smoke"
          ? { ...w, state: "unknown", reason: "Waiting for a sensor: pair one and pick it in this watch", waiting: true, waiting_for: [{ entity_id: "binary_sensor.smoke_detector_1_smoke", name: "Smoke detector 1" }] }
          : w,
    );
  }
  if (variant.startsWith("sysint")) {
    // 0.6.5: failing integrations. System health: the Hue bridge failed to set up; Device health: a Shelly plug
    // it can't reach (Home Assistant retries). Old cards see only name/state/since; 0.6.5 adds the card facts.
    incidents = [];
    mlist = mlist.map((m) => ({ ...m, status: m.status === "paused" ? "paused" : "up", open_incident: null }));
    const hue = {
      kind: "integration", ok: false, name: "Philips Hue", state: "failed to set up", since: iso(t - 38 * MIN), integration: "hue", icon: "mdi:puzzle-remove",
      entry_id: "ent-hue", title: "Hue Bridge", entry_state: variant === "sysint-auth" ? "reauth" : "setup_error",
      detail: "Error communicating with the bridge at 192.168.1.20: 403 Forbidden (the bridge rejected the username; press its link button and set the integration up again)",
      device_ids: ["dev-hue"],
    };
    const shelly = {
      kind: "integration", ok: false, name: "Shelly · Kitchen plug", state: "down", since: iso(t - 52 * MIN), integration: "shelly",
      entry_id: "ent-shelly", title: "Kitchen plug", entry_state: "unreachable",
      detail: "Could not connect to http://192.168.1.38:80/rpc", device_ids: ["dev-shelly"],
    };
    const long = variant === "sysint-long";
    if (long) {
      hue.title = "Philips Hue Bridge im Wohnzimmer über der Küchentür";
      hue.name = "Philips Hue";
      shelly.title = "Svetainės kampinis kištukas prie televizoriaus spintelės";
      shelly.name = "Shelly · Svetainės kampinis kištukas prie televizoriaus spintelės";
    }
    const starting = variant === "sysint-start";
    watchList = watches.map((w) =>
      starting && w.id === "system_health"
        ? { ...w, state: "unknown", severity: "warning", reason: "Checking: Home Assistant just started", problems: 0, items: [], pending: "starting", pending_until: iso(t + 4 * MIN), check_names: ["System health"] }
        : starting
          ? { ...w, state: w.id === "alive" ? "ok" : "ok", reason: null, problems: 0, items: [] }
          : w.id === "system_health"
        ? { ...w, state: "failing", severity: "warning", reason: "Integrations not loading: Philips Hue (failed to set up)", problems: 1, items: [hue], check_names: ["System health"] }
        : w.id === "device_health"
          ? { ...w, state: "failing", severity: "warning", reason: "Shelly · Kitchen plug hasn't started since 17:58 (1 device can't report)", problems: 1, items: [shelly] }
          : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] },
    );
    exp = [];
    // 0.6.5: an integration out of reach for long, and integrations ignored for good / until they're back in
    // Ignored & paused.
    sysFields = {
      ...sysFields,
      long_offline: starting
        ? []
        : [{ entry_id: "ent-radio", name: long ? "Küchenradio im Erdgeschoss neben dem Kühlschrank (Frontier Silicon)" : "Philips TAM6805 (Frontier Silicon)", domain: "frontier_silicon", device_ids: ["dev-tam"], offline_since: iso(t - 12 * 86_400_000), days: 12 }],
      silenced: {
        rows: [
          { group: "ignored", kind: "integration", key: "exi:ent-sonos", name: "Bedroom speaker (Sonos)", action: "include_config_entry", id: "ent-sonos", since: iso(t - 3 * 86_400_000), stale: false },
          { group: "muted", kind: "integration", key: "sni:ent-tado", name: "Tado (tado°)", action: "unsnooze_config_entry", id: "ent-tado", until: "until_loaded", since: iso(t - 5 * 3_600_000), stale: false },
        ],
        reminder: null,
      },
    };
  }
  if (variant === "restart-back" || variant === "restart-empty") {
    // 0.7.1: just restarted. Device health waits for the devices that were online before (9 of 12 back), the water
    // leak watch (a problem before the restart) for its sensor; System health says when it judges, as before.
    // -empty (QA, a fresh install): nothing was online before (0 of 0): no count, as the integration says it.
    const empty = variant === "restart-empty";
    incidents = [];
    mlist = mlist.map((m) => ({ ...m, status: m.status === "paused" ? "paused" : "up", open_incident: null }));
    exp = [];
    const held = (w, back, total, unit) => ({ ...w, state: "unknown", reason: total ? null : "Checking after restart", problems: 0, items: [], pending: "starting", pending_until: iso(t + 13 * MIN), back, total, back_unit: unit });
    watchList = watches.map((w) =>
      w.id === "device_health"
        ? held(w, empty ? 0 : 9, empty ? 0 : 12, "devices")
        : w.id === "water"
          ? held(w, 0, empty ? 0 : 1, "sensors")
          : w.id === "system_health"
            ? { ...w, state: "unknown", reason: null, problems: 0, items: [], pending: "starting", pending_until: iso(t + 4 * MIN) }
            : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] },
    );
  }
  if (variant === "restart-inc") {
    // QA batch 9 (real HA, DE/LT): Device health held after a restart (0 of 5 devices back), its "Low batteries"
    // incident still open, nobody on it. The watch's reason as the integration sends it: English, whatever the
    // user's language; the card says the tile's words in every row and the incident keeps its own text.
    const until = iso(t + 14 * MIN);
    const end = new Date(t + 14 * MIN);
    const at = `${String(end.getHours()).padStart(2, "0")}:${String(end.getMinutes()).padStart(2, "0")}`;
    const reason = "Low batteries (1): Mi 10 12 %";
    incidents = [
      { id: 5131, monitor_id: "home", monitor_name: "Maple Street", title: "Low batteries", rule_name: "Low batteries", acknowledged: false, severity: "warning", started_at: iso(t - 104 * MIN), reason, url: "https://watchfor.io/dashboard/organization/incidents/5131" },
    ];
    mlist = mlist.map((m) => ({
      ...m,
      status: m.status === "paused" ? "paused" : "up",
      open_incident: m.id === "home" ? { id: 5131, title: "Low batteries", started_at: iso(t - 104 * MIN), acknowledged: false, severity: "warning" } : null,
      ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left,
      domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 41) : m.domain_days_left,
    }));
    exp = [];
    watchList = watches.map((w) =>
      w.id === "device_health"
        ? {
            ...w,
            state: "unknown",
            reason: `Checking: Home Assistant just restarted. Devices back: 0 of 5. Device health is judged once all are back, at ${at} at the latest`,
            problems: 0,
            items: [],
            pending: "starting",
            pending_until: until,
            back: 0,
            total: 5,
            back_unit: "devices",
          }
        : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] },
    );
  }
  if (variant === "dh-checks" || variant === "dh-checks-ok") {
    // QA 0.7.1 (P3-8, the marketing shots): Device health with two open incidents, "Low batteries" and "Devices
    // offline", each on its own check (check_key), nobody on them. Shaped as the captured payload
    // (fixtures/real/status.json): its battery item and battery list, its check keys; a device offline as card_items
    // sends one. Both rows said "1 device offline · 1 low battery". -ok: the battery is fine again, its incident still open.
    const ok = variant === "dh-checks-ok";
    const real = realStatus.result.entries[0].watches.find((w) => w.id === "device_health");
    const bat = structuredClone(real.items[0]);
    const plug = { kind: "offline", ok: false, name: "Coffee plug", since: iso(t - 26 * MIN), entity_id: "switch.coffee_plug", device_id: "feed0000000000000000000000000020", icon: "mdi:power-plug-off", integration: "mqtt" };
    const items = ok ? [plug] : [plug, bat];
    const inc = (id, key, rule, reason, min) => ({
      id,
      monitor_id: "home",
      monitor_name: "Maple Street",
      title: `Maple Street: ${rule}`,
      rule_name: rule,
      check_key: key,
      acknowledged: false,
      severity: "warning",
      started_at: iso(t - min * MIN),
      reason,
      url: `https://watchfor.io/dashboard/organization/incidents/${id}`,
    });
    incidents = [inc(7101, "batteries_low", "Low batteries", `${bat.name}: ${bat.value} %`, 9), inc(7102, "devices_offline", "Devices offline", "Coffee plug: offline", 11)];
    mlist = mlist.map((m) => ({
      ...m,
      status: m.status === "paused" ? "paused" : "up",
      open_incident: m.id === "home" ? { id: 7101, title: "Maple Street: Low batteries", started_at: iso(t - 9 * MIN), acknowledged: false, severity: "warning" } : null,
      ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left,
      domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 41) : m.domain_days_left,
    }));
    exp = [];
    watchList = watches.map((w) =>
      w.id === "device_health"
        ? {
            ...w,
            state: "failing",
            reason: ["Coffee plug: offline", ...(ok ? [] : [`${bat.name}: ${bat.value} %`])].join(" · "),
            problems: items.length,
            items,
            check_names: real.check_names,
            check_keys: real.check_keys,
            batteries: structuredClone(real.batteries).map((b) => (ok && b.entity_id === bat.entity_id ? { ...b, level: 64, status: "ok" } : b)),
          }
        : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] },
    );
  }
  if (variant.startsWith("door-open")) {
    // QA 0.7.1 (real HA): the door left open. The watch as the integration sends it (taken from a real watchfor/status:
    // failing, its sensor by name with its reading, an "entity" item), WatchFor's incident on the home's check, nobody
    // on it. The hero said "1 problem: Door or window left open — 1 problem (incident open)".
    // -acked: someone is on it; -two: and a second door.
    const two = variant === "door-open-two";
    // 0.7.1 review: ?sensor=eBike lock, the sensor's name as its user wrote it (it must never get a capital).
    // 0.7.3: ?winc=1&lang=lt, a Lithuanian Home Assistant (its sensor named in Lithuanian, its states and the integration's
    // words in it) whose WatchFor rule was named in English the day it was made.
    const q = typeof location !== "undefined" ? new URLSearchParams(location.search) : new URLSearchParams();
    const ltHome = q.get("winc") === "1" && q.get("lang") === "lt";
    const sensor = q.get("sensor") || (ltHome ? "Durų kontaktas" : "Hall door Contact");
    const opened = ltHome ? "atidaryta" : "open";
    const hall = { kind: "entity", ok: false, name: sensor, since: iso(t - 9 * MIN), state: ltHome ? "Atidaryta" : "Open", entity_id: "binary_sensor.hall_door_contact", icon: "mdi:door-open" };
    const back = { ...hall, name: "Back door Contact", since: iso(t - 4 * MIN), entity_id: "binary_sensor.back_door_contact" };
    const reason = two ? `${sensor}: ${opened} · Back door Contact: ${opened}` : `${sensor}: ${opened}`;
    const acked = variant === "door-open-acked";
    incidents = [
      { id: 5120, monitor_id: "home", monitor_name: "Maple Street", title: "Door or window left open", rule_name: "Door or window left open", check_key: "door", acknowledged: acked, severity: "critical", started_at: iso(t - 9 * MIN), reason, url: "https://watchfor.io/dashboard/organization/incidents/5120" },
    ];
    mlist = mlist.map((m) => ({
      ...m,
      status: m.status === "paused" ? "paused" : "up",
      open_incident: m.id === "home" ? { id: 5120, title: "Door or window left open", started_at: iso(t - 9 * MIN), acknowledged: acked, severity: "critical" } : null,
      ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left,
      domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 41) : m.domain_days_left,
    }));
    exp = [];
    watchList = watches.map((w) =>
      w.id === "door"
        ? // 0.7.1 sends WatchFor's severity: a Safety watch is critical (the real payload had its stored "warning").
          { ...w, state: "failing", severity: "critical", reason, problems: two ? 2 : 1, items: two ? [hall, back] : [hall], check_keys: ["door"], icon: "mdi:door", icon_hint: "door", missing: [], sensors_gone: [], cant_check: [] }
        : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] },
    );
  }
  if (variant === "door-held") {
    // QA 0.7.1 batch 9 (real HA, d7631f1): the door's sensor went offline while the alarm stood: the hero said "Door or
    // window left open — closed when last seen · offline since 03:57 PM (incident open)", the Home health tile "Door or
    // window left open: 1 offline · 2 need attention" (other words). The Zigbee coordinator a warning beside it.
    incidents = [
      { id: 5130, monitor_id: "home", monitor_name: "Maple Street", title: "Door or window left open", rule_name: "Door or window left open", check_key: "door", acknowledged: false, severity: "critical", started_at: iso(t - 150 * MIN), reason: "Front door Contact: open", url: "https://watchfor.io/dashboard/organization/incidents/5130" },
      { id: 5131, monitor_id: "home", monitor_name: "Maple Street", title: "Zigbee coordinator", rule_name: "Zigbee coordinator", check_key: "zigbee", acknowledged: false, severity: "warning", started_at: iso(t - 30 * MIN), reason: "Zigbee2MQTT Bridge offline", url: "https://watchfor.io/dashboard/organization/incidents/5131" },
    ];
    mlist = mlist.map((m) => ({
      ...m,
      status: m.status === "paused" ? "paused" : "up",
      open_incident: m.id === "home" ? { id: 5130, title: "Door or window left open", started_at: iso(t - 150 * MIN), acknowledged: false, severity: "critical" } : null,
      ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left,
      domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 41) : m.domain_days_left,
    }));
    exp = [];
    const at = new Date(t - 33 * MIN).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
    watchList = [
      ...watches.map((w) =>
        w.id === "door"
          ? {
              ...w,
              state: "failing",
              severity: "critical",
              safety: true,
              reason: `Front door Contact: closed when last seen · offline since ${at}`,
              problems: 1,
              // As the integration sends it: its item is the offline sensor (which alone reads "1 offline").
              items: [{ kind: "offline", ok: false, name: "Front door Contact", since: iso(t - 33 * MIN), device_id: "dev-front-door" }],
              check_keys: ["door"],
              cant_check: [],
              alarm_offline: [{ entity_id: "binary_sensor.front_door_contact", name: "Front door Contact", since: iso(t - 33 * MIN), last: "closed", reading: { kind: "state", state: "off", domain: "binary_sensor", device_class: "door", platform: "zha" } }],
            }
          : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] },
      ),
      // As the integration sends it (QA 0.7.1 batch 10): its problem row with the state code and since when.
      W("zigbee", "Zigbee coordinator", "preset", { state: "failing", severity: "warning", reason: zigbeeReason("offline", "en", t - 32 * MIN), problems: 1, items: [zigbeeRow("offline", iso(t - 32 * MIN))], check_keys: ["zigbee"] }),
    ];
  }
  if (variant.startsWith("severity-one")) {
    // QA 0.7.1 (real HA): one severity per problem. The Freezer's stored "How urgent" is Critical (an integration
    // before 0.7.1 sent it as the watch's severity); WatchFor alerts on it as a warning (its incident). -leak: and a
    // Safety watch failing, its incident critical.
    const leak = variant === "severity-one-leak";
    const freezer = W("freezer", "Freezer too warm", "custom", {
      state: "failing",
      severity: "critical",
      reason: "Freezer thermometer: -5 °C",
      problems: 1,
      items: [{ kind: "entity", ok: false, name: "Freezer thermometer", since: iso(t - 14 * MIN), value: -5, unit: "°C", entity_id: "sensor.freezer_temperature" }],
      check_keys: ["freezer"],
    });
    incidents = [
      { id: 7110, monitor_id: "home", monitor_name: "Maple Street", title: "Freezer too warm", rule_name: "Freezer too warm", check_key: "freezer", acknowledged: false, severity: "warning", started_at: iso(t - 12 * MIN), reason: "Freezer thermometer: -5 °C", url: "https://watchfor.io/dashboard/organization/incidents/7110" },
      ...(leak ? [{ id: 7111, monitor_id: "home", monitor_name: "Maple Street", title: "Water leak", rule_name: "Water leak", check_key: "water", acknowledged: false, severity: "critical", started_at: iso(t - 3 * MIN), reason: "Bathroom leak sensor: wet", url: "https://watchfor.io/dashboard/organization/incidents/7111" }] : []),
    ];
    mlist = mlist.map((m) => ({
      ...m,
      status: m.status === "paused" ? "paused" : "up",
      open_incident: m.id === "home" ? { id: incidents[incidents.length - 1].id, title: incidents[incidents.length - 1].title, started_at: incidents[incidents.length - 1].started_at, acknowledged: false, severity: incidents[incidents.length - 1].severity } : null,
      ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left,
      domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 41) : m.domain_days_left,
    }));
    exp = [];
    watchList = [
      ...watches.map((w) =>
        leak && w.id === "water"
          ? { ...w, state: "failing", severity: "critical", safety: true, reason: "Bathroom leak sensor: wet", problems: 1, items: [{ kind: "entity", ok: false, name: "Bathroom leak sensor", since: iso(t - 3 * MIN), state: "Wet", entity_id: "binary_sensor.bathroom_leak" }], check_keys: ["water"] }
          : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] },
      ),
      freezer,
    ];
  }
  if (variant === "grace" || variant === "grace-over") {
    // 0.7.1 QA (owner rule): the Zigbee2MQTT bridge went off a minute ago, inside its 2-minute grace: grey, "Checking
    // Zigbee2MQTT Bridge — offline, waiting 2 min"; the hero never "All good". -over: past it, still off: failing (amber).
    const over = variant === "grace-over";
    incidents = [];
    mlist = mlist.map((m) => ({ ...m, status: m.status === "paused" ? "paused" : "up", open_incident: null, ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left, domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 120) : m.domain_days_left }));
    exp = [];
    const lt = typeof location !== "undefined" && new URLSearchParams(location.search).get("lang") === "lt";
    const until = iso(t + 1 * MIN);
    const bridge = over
      ? { state: "failing", severity: "warning", reason: zigbeeReason("offline", "en", t - 3 * MIN), problems: 1, items: [zigbeeRow("offline", iso(t - 3 * MIN))] }
      : { state: "unknown", reason: "Zigbee2MQTT Bridge offline — waiting 2 min before alerting", pending: "grace", pending_until: until, grace_until: until, grace_name: "Zigbee2MQTT Bridge", grace_what: lt ? "nėra ryšio" : "offline" };
    watchList = [
      ...watches.map((w) => ({ ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [], ...(w.id === "device_health" ? { batteries: [] } : {}) })),
      W("zigbee", "Zigbee coordinator", "preset", { check_keys: ["zigbee"], items: [], ...bridge }),
    ];
  }
  if (variant === "ok-closing") {
    // 0.7.1 QA: the water leak watch OK again, its WatchFor incident still open (it closes in a moment): amber, "OK again
    // — closing the incident", never its OK reason beside the amber dot.
    incidents = [{ id: 7202, monitor_id: "home", monitor_name: "Maple Street", title: "Water leak", rule_name: "Water leak", check_key: "water", acknowledged: false, severity: "critical", started_at: iso(t - 6 * MIN), reason: "Bathroom leak sensor: wet", url: "https://watchfor.io/dashboard/organization/incidents/7202" }];
    mlist = mlist.map((m) => ({ ...m, status: m.status === "paused" ? "paused" : "up", open_incident: null }));
    exp = [];
    watchList = watches.map((w) => ({ ...w, state: "ok", reason: w.id === "backups" ? w.reason : w.id === "water" ? "1 watched, all OK" : null, problems: 0, items: [], ...(w.id === "water" ? { check_keys: ["water"] } : {}) }));
  }
  if (variant === "zigbee-back") {
    // 0.7.1 QA: the Zigbee2MQTT bridge is back, WatchFor's incident is still open (it closes it in a moment): amber,
    // "Back online — closing the incident", never "Online: Zigbee2MQTT Bridge" beside the amber dot.
    incidents = [{ id: 7201, monitor_id: "home", monitor_name: "Maple Street", title: "Zigbee coordinator", rule_name: "Zigbee coordinator", check_key: "zigbee", acknowledged: false, severity: "warning", started_at: iso(t - 6 * MIN), reason: "Zigbee2MQTT Bridge offline (since 13:01)", url: "https://watchfor.io/dashboard/organization/incidents/7201" }];
    mlist = mlist.map((m) => ({ ...m, status: m.status === "paused" ? "paused" : "up", open_incident: null }));
    exp = [];
    watchList = [...watches.map((w) => ({ ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] })), W("zigbee", "Zigbee coordinator", "preset", { reason: "Online: Zigbee2MQTT Bridge", check_keys: ["zigbee"] })];
  }
  if (variant === "unavail") {
    // 0.6.7 (seen on a real home): three watches whose sensors are unavailable, nothing failing.
    incidents = [];
    mlist = mlist.map((m) => ({ ...m, status: m.status === "paused" ? "paused" : "up", open_incident: null }));
    exp = [];
    // ?more=1: four of them ("4 sensors unavailable", never "sensor unavailable: 4").
    const more = typeof location !== "undefined" && new URLSearchParams(location.search).get("more") === "1";
    const waiting = more ? ["door", "leak", "smoke", "water", "appliance"] : ["door", "leak", "smoke"];
    watchList = watches.map((w) =>
      waiting.includes(w.id)
        ? { ...w, state: "unknown", reason: "Can't report right now (1): a sensor", problems: 0, items: [], pending: "sensors_unavailable" }
        : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] },
    );
  }
  if (variant.startsWith("v075")) {
    // 0.7.5 (owner's final mockup, its real situation): one device offline with WatchFor's "Devices offline" incident
    // on the home's check (warning, open 8 h 32 min), nothing else wrong. ?dev=2: a second device; ?batt=1: two low
    // batteries (?batt=one: one) (WatchFor's digest-level "info" incident: shown with no incident's buttons); ?ack=1: someone is on it; ?mon=1: a monitor's incident too (critical);
    // ?dev=7: seven devices ("Show all"). v075-clear: all clear. Shaped as the integration sends them
    // (fixtures/real/status.json: its battery items and battery list, its check keys; a device offline as card_items).
    const q = typeof location !== "undefined" ? new URLSearchParams(location.search) : new URLSearchParams();
    const clear = variant === "v075-clear";
    const devs = clear ? 0 : Number(q.get("dev") ?? 1);
    const batt = !clear && (q.get("batt") === "1" || q.get("batt") === "one");
    const ack = q.get("ack") === "1";
    const real = realStatus.result.entries[0].watches.find((w) => w.id === "device_health");
    const PLUGS = [
      ["Aquarium plug", 8.53],
      ["Garage smart plug", 2.1],
      ["Hallway lamp", 1.4],
      ["Office heater plug", 1.2],
      ["Porch light", 0.9],
      ["Garden pump", 0.7],
      ["Attic fan", 0.5],
    ];
    const offline = PLUGS.slice(0, devs).map(([name, h], n) => ({
      kind: "offline",
      ok: false,
      name,
      since: iso(t - h * 3_600_000),
      entity_id: `switch.${name.toLowerCase().replace(/[^a-z0-9]+/g, "_")}`,
      device_id: `feed00000000000000000000000000${30 + n}`,
      icon: "mdi:power-socket-eu",
      integration: "mqtt",
    }));
    const lows = batt
      ? [
          ["Kitchen door sensor", 12, "sensor.kitchen_door_sensor_battery"],
          ["Hallway motion sensor", 15, "sensor.hallway_motion_battery"],
        ]
          .slice(0, q.get("batt") === "one" ? 1 : 2)
          .map(([name, value, entity_id], n) => ({ ...structuredClone(real.items[0]), name, value, entity_id, device_id: `feed00000000000000000000000000${50 + n}` }))
      : [];
    const items = [...offline, ...lows];
    const home = "Linden Cottage";
    const inc = (id, key, rule, sev, reason, min, acked) => ({
      id,
      title: `${home}: ${rule}`,
      monitor_id: "home",
      monitor_name: home,
      rule_name: rule,
      check_key: key,
      severity: sev,
      acknowledged: acked,
      started_at: iso(t - min * MIN),
      reason,
      url: `https://watchfor.io/dashboard/organization/incidents/${id}`,
    });
    incidents = devs ? [inc(7501, "devices_offline", "Devices offline", "warning", offline.map((x) => `${x.name}: offline`).join(" · "), 8 * 60 + 32, ack)] : [];
    // Low batteries: WatchFor's digest-level incident (severity "info", as recorded from a real home): no Acknowledge.
    if (batt) incidents.push(inc(7503, "batteries_low", "Low batteries", "info", lows.map((x) => `${x.name}: ${x.value} %`).join(" · "), 2 * 24 * 60 + 40, false));
    const monInc = q.get("mon") === "1" && !clear;
    if (monInc) {
      incidents.push({ id: 7502, title: "Minecraft server: Availability Check", monitor_id: "game", monitor_name: "Minecraft server", rule_name: "Availability Check", check_key: null, severity: "critical", acknowledged: false, started_at: iso(t - 14 * MIN), reason: "Server did not answer the status query", url: "https://watchfor.io/dashboard/organization/incidents/7502" });
    }
    mlist = mlist.map((m) => ({
      ...m,
      status: m.status === "paused" ? "paused" : monInc && m.id === "game" ? "down" : "up",
      open_incident: monInc && m.id === "game" ? { id: 7502, title: "Minecraft server: Availability Check", started_at: iso(t - 14 * MIN), acknowledged: false, severity: "critical" } : m.id === "home" && devs ? { id: 7501, title: `${home}: Devices offline`, started_at: iso(t - (8 * 60 + 32) * MIN), acknowledged: ack, severity: "warning" } : null,
      ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left,
      domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 120) : m.domain_days_left,
    }));
    exp = [];
    const batteries = structuredClone(real.batteries).filter((b) => b.entity_id !== "sensor.hallway_motion_battery").map((b) => ({ ...b, status: "ok", level: Math.max(b.level ?? 60, 40) }));
    for (const x of lows) batteries.push({ entity_id: x.entity_id, device_id: x.device_id, name: x.name, area: "Hallway", level: x.value, binary: false, low: null, status: "low", last_changed: iso(t - 2 * 86_400_000), safety: false });
    watchList = watches
      .filter((w) => !["water", "smoke", "door"].includes(w.id))
      .map((w) =>
        w.id === "device_health"
          ? {
              ...w,
              state: items.length ? "failing" : "ok",
              severity: "warning",
              reason: items.length ? items.map((x) => (x.kind === "battery" ? `${x.name}: ${x.value} %` : `${x.name}: offline`)).join(" · ") : null,
              problems: items.length,
              items,
              check_names: real.check_names,
              check_keys: real.check_keys,
              batteries,
            }
          : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] },
      );
    watchList.splice(4, 0, { id: "zigbee", name: "Zigbee coordinator", kind: "preset", state: "ok", reason: null, check_names: ["Zigbee coordinator"], check_keys: ["zigbee"], entity_id: "binary_sensor.watchfor_zigbee", device_id: "dev-org", last_ping_at: iso(t - 4 * MIN), ping_every_s: 600, alert_after_s: null });
    sysFields = { ...sysFields, home: { state: "active", url: "https://watchfor.io/dashboard/organization/homes/home-1", monitor_id: "home", last_report_at: iso(t - 40_000), over_limit: [], check_limit: 64 } };
  }
  if (variant.startsWith("homeinc-lowbattery")) {
    // QA r8 (seen on a real home): everything else fine, Device health failing with one low battery only. WatchFor
    // opens its incident with severity "info" (a low battery is digest-level): amber everywhere, never red.
    // -sys (r5): and System health failing (3 open repairs), its incident a warning.
    mlist = mlist.map((m) => ({ ...m, status: m.status === "paused" ? "paused" : "up", open_incident: null, ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left, domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 120) : m.domain_days_left }));
    exp = [];
    const kitchen = items.find((x) => x.kind === "battery" && x.name === "Kitchen motion sensor");
    const repairs = ["Zigbee coordinator firmware", "Backup location unreachable", "Deprecated YAML option"].map((name) => ({ kind: "repair", name, state: "open" }));
    watchList = watches.map((w) =>
      w.id === "device_health"
        ? { ...w, severity: "warning", reason: "Low batteries (1): Kitchen motion sensor 4 %", problems: 1, items: [kitchen] }
        : w.id === "system_health" && variant === "homeinc-lowbattery-sys"
          ? { ...w, state: "failing", severity: "warning", reason: "3 open repairs", problems: 3, items: repairs }
          : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] },
    );
  }
  if (variant.startsWith("homeinc")) {
    // 0.7, home mode: the watches' incidents are the home monitor's, one rule per check named after it.
    // homeinc: Device health's incident acknowledged; -open: nobody has; -nomatch: a rule no watch has (unchanged);
    // -lowbattery: a low battery only, its incident "info" (nobody acknowledged it).
    const DEV = ["Devices offline", "Batteries low", "Batteries critical"];
    const low = variant.startsWith("homeinc-lowbattery");
    const rule = variant === "homeinc-nomatch" ? "Garage door left open" : low ? DEV[1] : DEV[0];
    const acked = variant === "homeinc" || variant === "homeinc-others";
    const inc = { id: low ? 5104 : 5101, title: rule, rule_name: rule, monitor_id: "mon-home", monitor_name: "Linden Cottage", severity: low ? "info" : "warning", acknowledged: acked, started_at: iso(t - (low ? 12 : 7) * MIN), reason: low ? "Kitchen motion sensor 4 %" : null, url: `https://watchfor.io/dashboard/organization/incidents/${low ? 5104 : 5101}` };
    incidents = [inc];
    if (variant === "homeinc-lowbattery-sys") {
      incidents.push({ id: 5105, title: "System health", rule_name: "System health", monitor_id: "mon-home", monitor_name: "Linden Cottage", severity: "warning", acknowledged: false, started_at: iso(t - 30 * MIN), reason: "3 open repairs", url: "https://watchfor.io/dashboard/organization/incidents/5105" });
    }
    // No monitor per watch: the home's own (Home Assistant online and every check) is one, never a tile.
    mlist = [
      // (one mode's demo home monitor "home" is replaced by this one).
      ...mlist.filter((m) => m.id !== "hb-devices" && m.id !== "home"),
      mon({ id: "mon-home", name: "Linden Cottage", type: "heartbeat", target: "/p/home", status: "degraded", response_time_ms: null, uptime_pct_30d: 99.4, tags: ["home-assistant"],
        open_incident: { id: inc.id, title: inc.title, started_at: inc.started_at, acknowledged: acked, severity: inc.severity } }),
    ];
    watchList = watchList.map((w) => ({
      ...w,
      ...(w.id === "alive" ? {} : { check_names: w.id === "device_health" ? DEV : [w.name] }),
      ...(w.id === "device_health" ? { severity: "warning" } : {}),
      // Batch 3: a Lithuanian Home Assistant shows it in Lithuanian; its check names stay WatchFor's (English).
      ...(w.id === "device_health" && new URLSearchParams(location.search).get("lang") === "lt" ? { name: "Prietaisų būklė" } : {}),
    }));
    sysFields = { ...sysFields, home: { state: "active", url: "https://watchfor.io/dashboard/organization/homes/home-1", monitor_id: "mon-home", last_report_at: iso(t - 40_000), over_limit: [], check_limit: 64 } };
    // -others: two other homes in the organization have a problem (the integration leaves their checks out).
    if (variant === "homeinc-others") sysFields.other_homes = { problems: 2, url: "https://watchfor.io/dashboard/organization/homes" };
  }
  if (variant.startsWith("cantcheck")) {
    // 0.7 (seen on a real home): watches whose sensors have been unavailable for a while: they can't check.
    // cantcheck: two Safety watches (one still holding "OK") and the freezer; -start: Home Assistant just started
    // (nothing listed yet); -blip: unavailable 2 min; -one: only the freezer; -problem: and a real problem.
    incidents = [];
    mlist = mlist.map((m) => ({ ...m, status: m.status === "paused" ? "paused" : "up", open_incident: null, ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left, domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 120) : m.domain_days_left }));
    exp = [];
    const ago = (min) => iso(t - min * 60_000);
    const blip = variant === "cantcheck-blip";
    const start = variant === "cantcheck-start";
    // -old: since yesterday (the time comes with its date, as the owner saw it after midnight).
    const old = variant === "cantcheck-old";
    // [id, name, minutes, watches that check it (the leak sensor: two)].
    const listed = (rows) => (start ? [] : rows.map(([id, name, min, uses = 1]) => ({ entity_id: id, name, since: ago(blip ? 2 : old ? min + 26 * 60 : min), watches: uses })));
    const unavailable = { state: "unknown", reason: "Can't report right now (1): a sensor", problems: 0, items: [], pending: "sensors_unavailable" };
    watchList = [...watches, W("freezer", "Freezer too warm", "custom")].map((w) => {
      const base = { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [], safety: ["water", "smoke", "door"].includes(w.id) };
      if (w.id === "device_health" && variant === "cantcheck-problem") return { ...w, safety: false };
      // -problem's real problem (QA 0.7.1, real shapes): Device health is always a warning, so a watch of your own
      // set to critical is failing.
      if (w.id === "appliance" && variant === "cantcheck-problem")
        return { ...base, state: "failing", severity: "critical", reason: "Washing machine problem: Problem", problems: 1, items: [{ kind: "state", name: "Washing machine problem", state: "on", entity_id: "binary_sensor.washing_machine_problem" }] };
      // -warn (stage QA): a warning beside them (the Zigbee coordinator, amber): the Safety ones still lead.
      if (w.id === "device_health" && variant === "cantcheck-warn") return { ...w, safety: false, severity: "warning" };
      if (variant === "cantcheck-one" && w.id !== "freezer") return base;
      // -held (0.7, contract v3.2): the leak sensor reported wet, then went silent: the alarm stands (failing, critical),
      // never "can't check" (no cant_check for it). As the integration sends it: its item is the offline sensor (which
      // alone reads "1 offline"), alarm_offline says what it read last ("wet").
      if (w.id === "water" && variant === "cantcheck-held") {
        const at = new Date(t - 9 * 60_000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
        return {
          ...base,
          state: "failing",
          severity: "critical",
          reason: `Bathroom leak sensor: wet when last seen · offline since ${at}`,
          problems: 1,
          items: [{ kind: "offline", name: "Bathroom leak sensor", since: ago(9), device_id: "dev-bath-leak" }],
          check_keys: ["water"],
          cant_check: [],
          // 0.7.1: with the reading as kept, so the card words it in the user's language ("šlapias").
          alarm_offline: [{ entity_id: "binary_sensor.bathroom_leak_water_leak", name: "Bathroom leak sensor", since: ago(9), last: "wet", reading: { kind: "state", state: "on", domain: "binary_sensor", device_class: "moisture", platform: "zha" } }],
        };
      }
      // -nan (0.7.1 QA): the freezer read -2 °C (too warm), then "nan": online without a number. The alarm stands, in
      // its own words: "-2 °C when last seen · no reading since …", never "offline". Its item: the threshold row, no value.
      if (variant === "cantcheck-nan") {
        if (w.id !== "freezer") return base;
        const at = new Date(t - 9 * 60_000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
        return {
          ...base,
          state: "failing",
          severity: "critical",
          reason: `Garage freezer temperature: -2 °C when last seen · no reading since ${at}`,
          problems: 1,
          items: [{ kind: "entity", name: "Garage freezer temperature", since: ago(9), state: "unknown", unit: "°C", threshold: -10, entity_id: "sensor.garage_freezer_temperature" }],
          check_keys: ["freezer"],
          cant_check: [],
          alarm_offline: [{ entity_id: "sensor.garage_freezer_temperature", name: "Garage freezer temperature", since: ago(9), last: "-2 °C", no_reading: true }],
        };
      }
      // -notinha (0.7.1 QA): the leak sensor was deleted a minute ago (seen before, inside the grace): "Not in Home
      // Assistant right now", never "Sensors not seen yet".
      if (variant === "cantcheck-notinha") {
        if (w.id !== "water") return base;
        return { ...base, state: "unknown", reason: "Not in Home Assistant right now (1): Bathroom leak sensor", pending: "not_in_ha", check_keys: ["water"], cant_check: [] };
      }
      if (w.id === "water") return { ...base, ...unavailable, check_keys: ["water"], cant_check: listed([["binary_sensor.bathroom_leak_water_leak", "Bathroom leak sensor", 9, 2]]) };
      // Still holding what WatchFor was told last ("OK"): it can't check all the same.
      if (w.id === "door") return { ...base, reason: "Can't report right now (2): Front door, Back door", cant_check: listed([["binary_sensor.front_door_contact", "Front door", 7], ["binary_sensor.back_door_contact", "Back door", 8]]) };
      // -cause (0.7.2 QA): its sensor's integration isn't running (cant_check.py names it): said, and no "Replace…".
      if (w.id === "freezer" && variant === "cantcheck-cause")
        // As the integration sends it: the sensor in cant_report too, with its integration (QA final: said once).
        return { ...base, ...unavailable, cant_report: [{ entity_id: "sensor.garage_freezer_temperature", name: "Garage freezer temperature", integration: "Zigbee2MQTT", turned_off: false }], cant_check: listed([["sensor.garage_freezer_temperature", "Garage freezer temperature", 12]]).map((x) => ({ ...x, cause: "Zigbee2MQTT" })) };
      if (w.id === "freezer") return { ...base, ...unavailable, cant_check: listed([["sensor.garage_freezer_temperature", "Garage freezer temperature", 12]]) };
      return base;
    });
    // -gone (QA): past the grace WatchFor was told "sensors gone" for Water leak: its gone rule's incident (by key),
    // with WatchFor's own reason, as the integration sends it (0.7.3 review: not the home's words).
    if (variant === "cantcheck-held") {
      incidents = [{ id: 7102, monitor_id: "home", monitor_name: "Maple Street", title: "Water leak", rule_name: "Water leak", check_key: "water", acknowledged: false, severity: "critical", started_at: ago(30), reason: "Bathroom leak sensor: wet", url: "https://watchfor.io/dashboard/organization/incidents/7102" }];
    }
    if (variant === "cantcheck-gone") {
      // Its title as the integration words it, in Home Assistant's language (rule_gone).
      const ltGone = typeof location !== "undefined" && new URLSearchParams(location.search).get("lang") === "lt";
      incidents = [{ id: 7101, monitor_id: "home", monitor_name: "Maple Street", title: ltGone ? "Vandens nuotėkis: jutikliai dingo" : "Water leak: sensors gone", rule_name: "Water leak: sensors gone", check_key: "water", acknowledged: false, severity: "warning", started_at: ago(4), reason: "Sensors gone from Home Assistant", home_words: false, url: "https://watchfor.io/dashboard/organization/incidents/7101" }];
    }
    // Sensors ignored earlier: one until it reports again, one for good (Ignored & paused, each with its way back).
    sysFields = {
      ...sysFields,
      silenced: {
        rows: [
          { group: "muted", kind: "sensor", key: "sns:binary_sensor.attic_smoke", name: "Attic smoke sensor", action: "unsnooze_sensor", id: "binary_sensor.attic_smoke", until: "until_online", since: ago(90), stale: false },
          { group: "ignored", kind: "sensor", key: "exs:sensor.old_fridge_temperature", name: "Old fridge temperature", action: "unignore_sensor", id: "sensor.old_fridge_temperature", since: ago(3 * 1440), stale: false },
          // Muted for 24 hours (QA: its own group, never "until back online").
          { group: "muted", kind: "sensor", key: "sns:binary_sensor.cellar_leak", name: "Cellar leak sensor", action: "unsnooze_sensor", id: "binary_sensor.cellar_leak", until: iso(t + 20 * 60 * 60_000), since: ago(240), stale: false },
        ],
        reminder: null,
      },
    };
  }
  if (variant === "allclear-many") {
    const more = ["Freezer temperature", "Fridge door", "Garage door", "Basement humidity", "Front door lock", "Washing machine", "Attic smoke", "Boiler pressure", "Solar inverter", "Aquarium heater"];
    watchList = [...watchList, ...more.map((name, i) => ({ id: `extra${i}`, name, kind: "custom", state: "ok", reason: null, check_names: [name] }))];
  }
  if (variant === "acked" || variant === "warn") {
    // Everything else fine; acked = Device health being handled; warn = a slow API with an open warning.
    incidents = variant === "acked" ? incidents : [];
    mlist = mlist.map((m) => ({ ...m, status: m.status === "paused" ? "paused" : "up", open_incident: m.id === "home" && variant === "acked" ? m.open_incident : null, ssl_days_left: typeof m.ssl_days_left === "number" ? Math.max(m.ssl_days_left, 41) : m.ssl_days_left, domain_days_left: typeof m.domain_days_left === "number" ? Math.max(m.domain_days_left, 120) : m.domain_days_left }));
    watchList = watches.map((w) => (w.id === "device_health" && variant === "acked" ? w : { ...w, state: "ok", reason: w.id === "backups" ? w.reason : null, problems: 0, items: [] }));
    exp = [];
    if (variant === "warn") {
      const api = mlist.find((m) => m.id === "shop-api");
      Object.assign(api, { status: "degraded", response_time_ms: 2840, open_incident: { id: 5202, title: "Shop API: Slow response", started_at: iso(t - 4 * MIN), acknowledged: false, severity: "warning" } });
      incidents = [{ id: 5202, title: "Shop API: Slow response", monitor_id: "shop-api", monitor_name: "Shop API", severity: "warning", acknowledged: false, started_at: iso(t - 4 * MIN), reason: "Response time above 2 s", url: "https://watchfor.io/dashboard/organization/incidents/5202" }];
    }
  }
  if (variant === "foreign") {
    // An incident on a monitor this dashboard doesn't show (another tag).
    incidents = [{ id: 5303, title: "Payments API: Down", monitor_id: "not-shown", monitor_name: "Payments API", severity: "critical", acknowledged: false, started_at: iso(t - 12 * MIN), reason: "HTTP 503 from 3 locations", url: "https://watchfor.io/dashboard/organization/incidents/5303" }];
  }
  if (variant === "twoinc") {
    // One monitor, two open incidents (one per alert rule): the current one acknowledged, a newer one not.
    const api = mlist.find((m) => m.id === "shop-api");
    Object.assign(api, { status: "down", open_incident: { id: 5301, title: "Shop API: Status code", started_at: iso(t - 30 * MIN), acknowledged: true, severity: "critical" } });
    incidents = [
      ...incidents,
      { id: 5301, title: "Shop API: Status code", monitor_id: "shop-api", monitor_name: "Shop API", severity: "critical", acknowledged: true, started_at: iso(t - 30 * MIN), reason: "HTTP 503", url: "https://watchfor.io/dashboard/organization/incidents/5301" },
      { id: 5302, title: "Shop API: Response time", monitor_id: "shop-api", monitor_name: "Shop API", severity: "critical", acknowledged: false, started_at: iso(t - 5 * MIN), reason: "Above 2 s", url: "https://watchfor.io/dashboard/organization/incidents/5302" },
    ];
  }
  if (variant === "abandoned") {
    // Moved from ZHA to Zigbee2MQTT, ZHA still loaded: 23 devices offline at 15:53, grouped.
    const zha = Array.from({ length: 23 }, (_, n) => ({ kind: "offline", name: `ZHA device ${n + 1}`, since: iso(t - 70 * MIN + n * 2000), entity_id: `switch.zha_${n + 1}`, device_id: `dev-zha-${n + 1}`, group: "Zigbee Home Automation" }));
    const dh = watchList.find((w) => w.id === "device_health");
    Object.assign(dh, {
      state: "failing",
      reason: "Zigbee Home Automation: 23 devices offline (since 15:53)",
      problems: 1,
      items: [{ kind: "integration", name: "Zigbee Home Automation", value: 23, since: iso(t - 70 * MIN), state: "offline" }, ...zha],
      abandoned: [{ domain: "zha", name: "Zigbee Home Automation", count: 23, since: iso(t - 70 * MIN) }],
    });
  }
  // 0.5.0: sensors gone from Home Assistant (the owner's ZHA → Zigbee2MQTT move), a watch waiting for a sensor,
  // the Zigbee2MQTT Availability tip and Ignored & paused with its reminder.
  if (variant.startsWith("gone050")) {
    const set = (id, fields) => {
      const w = watchList.find((x) => x.id === id);
      if (w) Object.assign(w, fields);
    };
    const lt = new URLSearchParams(location.search).get("lang") === "lt";
    const leakName = lt ? "Vonios nuotėkio jutiklis" : "Water leak detector";
    set("water", {
      state: "failing",
      severity: "warning",
      problems: 1,
      items: [{ kind: "removed", name: leakName, state: "removed", since: iso(t - 41 * MIN), entity_id: "binary_sensor.lumi_lumi_sensor_wleak_aq1_ias_zone" }],
      reason: `${leakName} was removed from Home Assistant (deleted, renamed or re-paired). WatchFor stopped checking it.`,
      missing: ["binary_sensor.lumi_lumi_sensor_wleak_aq1_ias_zone"],
      sensors_gone: [
        {
          entity_id: "binary_sensor.lumi_lumi_sensor_wleak_aq1_ias_zone",
          name: leakName,
          since: iso(t - 41 * MIN),
          safety: "leak",
          suggestion: { entity_id: "binary_sensor.water_leak_2_water_leak", name: lt ? "Vandens nuotėkis 2" : "Water leak 2", reason: "same_device", strong: true, integration: "mqtt" },
        },
      ],
      gone_mode: "warning",
    });
    set("smoke", {
      state: "unknown",
      reason: "Waiting for a sensor: pair one and pick it in this watch",
      problems: 0,
      items: [],
      waiting: true,
      waiting_for: [{ entity_id: "binary_sensor.smoke_detector_1_smoke", name: lt ? "Dūmų detektorius 1" : "Smoke detector 1" }],
      sensors_gone: [],
    });
    set("door", {
      state: "ok",
      reason: "2 watched, all OK. No longer in Home Assistant (1): Motion sensor PIR 1",
      problems: 0,
      items: [],
      missing: ["binary_sensor.motionsensorpir1_opening"],
      sensors_gone: [{ entity_id: "binary_sensor.motionsensorpir1_opening", name: lt ? "Judesio jutiklis PIR 1" : "Motion sensor PIR 1", since: iso(t - 38 * MIN), safety: null, suggestion: null }],
    });
    const D = 86_400_000;
    extras = { ...(extras ?? {}) };
    const entryFields = {
      z2m_availability: { state: variant === "gone050-restart" ? "restart" : "off", dismissed: false, hours: 25, sensors: 3, url: "/hassio/ingress/45df7312_zigbee2mqtt" },
      silenced: {
        rows: [
          { group: "muted", kind: "device", key: "dev:garage", name: lt ? "Garažo durų jutiklis" : "Garage door sensor", action: "unsnooze_device", id: "dev-garage", since: iso(t - 12 * D), offline_since: iso(t - 12 * D), still_offline: true, stale: true },
          { group: "muted", kind: "battery", key: "bat:lock", name: lt ? "Spynos baterija" : "Front door lock battery", action: "unsnooze_battery", id: "sensor.lock_battery", since: iso(t - 2 * D), stale: false },
          { group: "ignored", kind: "device", key: "exd:plug", name: lt ? "Senas virtuvės kištukas" : "Old kitchen plug", action: "include_device", id: "dev-old", since: iso(t - 45 * D), by: "Anna", stale: true },
          { group: "ignored", kind: "media", key: "med:tv", name: "Samsung Q77AA 75 TV", action: "count_media_device", id: "dev-tv", since: iso(t - 6 * D), hint: "tv", stale: false },
          { group: "ignored", kind: "device", key: "exd:raw", name: "0xa4c1384d7725cec9", action: "include_device", id: "dev-raw", since: iso(t - 9 * D), stale: false },
          { group: "waiting", kind: "watch", key: "wait:smoke", name: lt ? "Dūmai, dujos ar CO" : "Smoke, gas or CO alarm", action: "pick", watch: "smoke", since: iso(t - 3 * 3_600_000), stale: false },
        ],
        reminder: { count: 2, signature: "demo" },
      },
    };
    const out = [{ entry_id: "entry_owner", organization: { ...ORG, name: "Maple Street Studio" }, updated_at: iso(t - 20_000), expiry_pending: 0, open_incidents: incidents.length, monitors_total: mlist.length, expiring: exp, incidents, monitors: mlist, hosts: hostList, watches: watchList, extras, ...sysFields, ...entryFields }];
    return out;
  }
  if (variant === "nohosts") hostList = [];
  if (variant === "nomonitors") {
    mlist = mlist.filter((m) => m.id === "home");
    exp = [];
  }
  if (variant === "nocerts" || variant === "reading") {
    mlist = mlist.map((m) => ({ ...m, ssl_days_left: null, domain_days_left: null })).filter((m) => m.type !== "ssl" && m.type !== "rdap");
    exp = [];
  }
  if (variant === "big") {
    const extra = bigEntries(120)[0].monitors.map((m) => ({ ...m, id: `x-${m.id}`, open_incident: null, status: m.status === "down" ? "degraded" : m.status }));
    mlist = [...mlist, ...extra];
  }
  // 0.7.3 (QA 2026-12-20): ?missed=today|yesterday, a watch of your own whose event didn't happen by its time. The
  // integration writes its sentence in Home Assistant's language (English here) and 24 hours; its row says when.
  // 0.7.3 review: as heartbeats.py sends it (_missed_facts): failing, its event_missing row, its check's key, no pending.
  // 0.7.3 QA: &happened=1, the event happened since: the watch OK again, its incident still open (WatchFor closes it
  // on its next check); the incidents carry the deadline they missed (missed_time) and their words' language.
  const missedMs = missedAtMs(t);
  if (missedMs) {
    const at = new Date(missedMs);
    const hhmm = `${String(at.getHours()).padStart(2, "0")}:00`;
    const happened = new URLSearchParams(location.search).get("happened") === "1";
    watchList = [
      ...watchList,
      happened
        ? { id: "watch_bins", name: "Bins out by 7", kind: "custom", state: "ok", severity: "warning", reason: "Happened", problems: 0, check_names: ["Bins out by 7"], check_keys: ["watch_bins"], items: [] }
        : { id: "watch_bins", name: "Bins out by 7", kind: "custom", state: "failing", severity: "warning", reason: `Did not happen by ${hhmm}`, problems: 1, check_names: ["Bins out by 7"], check_keys: ["watch_bins"], items: [{ kind: "event_missing", ok: false, name: "Bins out by 7", since: iso(at.getTime()) }] },
    ];
    // Its WatchFor incident, opened on the ping that said so: the integration's sentence as its reason.
    incidents = [
      ...incidents,
      { id: 7301, monitor_id: "home", monitor_name: "Maple Street", title: "Bins out by 7", rule_name: "Bins out by 7", check_key: "watch_bins", acknowledged: false, severity: "warning", started_at: iso(at.getTime() + 60_000), reason: `Did not happen by ${hhmm}`, home_words: true, lang: "en", missed_time: hhmm, url: "https://watchfor.io/dashboard/organization/incidents/7301" },
    ];
  }
  // 0.7.3: ?zha=notrun, the Zigbee coordinator watch covering only a ZHA that hasn't run since Home Assistant
  // started, past the start's hold (the integration's words, in Home Assistant's language: the card's here).
  if (typeof location !== "undefined" && new URLSearchParams(location.search).get("zha") === "notrun") {
    watchList = [
      ...watchList.filter((w) => w.id !== "zigbee"),
      { id: "zigbee", name: "Zigbee coordinator", kind: "preset", state: "unknown", reason: new URLSearchParams(location.search).get("lang") === "lt" ? "ZHA neveikė nuo Home Assistant paleidimo" : "ZHA hasn't run since Home Assistant started", pending: "zha_not_run", problems: 0, items: [], check_names: ["Zigbee coordinator"], check_keys: ["zigbee"] },
    ];
  }
  // 0.7.3 review: ?sched=1, a "must happen by" watch with nothing missed: WatchFor judges it ("Checked by WatchFor").
  if (typeof location !== "undefined" && new URLSearchParams(location.search).get("sched") === "1") {
    watchList = [
      ...watchList,
      { id: "watch_bins", name: "Bins out by 7", kind: "custom", state: "unknown", severity: "warning", reason: "Expected by 07:00", pending: "schedule", problems: 0, items: [], check_names: ["Bins out by 7"], check_keys: ["watch_bins"] },
    ];
  }
  const open = incidents.length;
  return [{ entry_id: "entry_owner", organization: { ...ORG, name: "Maple Street Studio" }, updated_at: iso(t - 20_000), expiry_pending: variant === "reading" ? 6 : 0, open_incidents: open, monitors_total: mlist.length, expiring: exp, incidents, monitors: mlist, hosts: hostList, watches: watchList, extras, ...sysFields }];
}

/** ?missed=today|yesterday: when the bins watch's event missed 07:00 (ms), else 0. */
function missedAtMs(t) {
  const q = typeof location !== "undefined" ? new URLSearchParams(location.search).get("missed") : null;
  if (!q) return 0;
  const at = new Date(t);
  at.setHours(7, 0, 0, 0);
  if (q === "yesterday" || at.getTime() > t) at.setDate(at.getDate() - 1);
  return at.getTime();
}

/** ?missed=: when the bins watch's event missed its time (ms), else 0 (its watch in the payload, missed or happened). */
function binsMissed(entries) {
  const w = entries.flatMap((e) => e.watches ?? []).find((x) => keyOf(x.id) === "watch_bins");
  return w ? missedAtMs(now()) : 0;
}

/* ------------------------------------------------------------------ */
/* History mock in the integration's contract (websocket.py / history.py):
   {monitor_id, range, uptime_pct, bucket_seconds, points:[{t,avg_ms,max_ms,checks,failed}], bars:[{start,end,status,uptime_pct,downtime_s}]} */
export function demoHistory(monitorId, range = "24h") {
  const t = now();
  const r = rng(hash(monitorId + range));
  const base = monitorId === "shop-api" ? 900 : monitorId === "router" ? 12 : monitorId === "mail" ? 45 : 150 + r() * 150;
  const points = [];
  if (range !== "30d") {
    for (let i = 119; i >= 0; i--) {
      const ts = t - i * 12 * MIN;
      const daily = Math.sin((i / 120) * Math.PI * 2) * base * 0.12;
      let v = base + daily + (r() - 0.5) * base * 0.25;
      if (monitorId === "shop-api" && i < 5) v = 1500 + r() * 600;
      if (r() > 0.99) v = base * 2.4;
      const gap = monitorId === "booking" && i > 16 && i < 19;
      points.push({ t: iso(ts), avg_ms: gap ? null : Math.max(1, Math.round(v)), max_ms: null, checks: 12, failed: gap ? 12 : 0 });
    }
  }
  const count = range === "30d" ? 30 : 24;
  const width = range === "30d" ? 86_400_000 : 3_600_000;
  const bars = [];
  for (let b = 0; b < count; b++) {
    const start = t - (count - b) * width;
    const x = rng(hash(monitorId + range + b))();
    let pct = 100;
    let status = "up";
    if (x > 0.93) {
      pct = 99.2 + x * 0.6;
      status = "down";
    } else if (x > 0.9) status = "degraded";
    if (monitorId === "shop-api" && b === count - 1) {
      pct = 98.4;
      status = "down";
    }
    if (monitorId === "website" && b === 17) {
      pct = 96.8;
      status = "down";
    }
    const noData = monitorId === "portal" && range === "30d" && b < 5;
    bars.push({ start: iso(start), end: iso(start + width), status: noData ? "up" : status, uptime_pct: noData ? null : pct, downtime_s: Math.round(((100 - pct) / 100) * (width / 1000)) });
  }
  // 0.3.1: recent incidents with what happened, why, how bad and a link (30 days).
  const DASH = "https://watchfor.io/dashboard/organization/incidents/";
  const t0 = now();
  const recent_incidents =
    range === "30d" && monitorId === "home"
      ? [
          { id: 6256, title: "System health", reason: "1 integration failing", severity: "warning", started_at: iso(t0 - 52 * 60_000), resolved_at: null, url: `${DASH}6256`, rule_name: "System health" },
          { id: 6250, title: "Water leak", reason: "Bathroom leak sensor: wet", severity: "critical", started_at: iso(t0 - 3 * 3_600_000), resolved_at: iso(t0 - 3 * 3_600_000 + 6 * 60_000), url: `${DASH}6250`, rule_name: "Water leak" },
          { id: 6248, title: "System health", reason: "1 update waiting", severity: "warning", started_at: iso(t0 - 7 * 3_600_000), resolved_at: iso(t0 - 6 * 3_600_000), url: `${DASH}6248`, rule_name: "System health" },
        ]
      : range === "30d" && monitorId === "website"
      ? [
          { id: 4711, title: "Status code", reason: "HTTP 503 from 3 locations", severity: "critical", started_at: iso(t0 - 13 * 86_400_000), resolved_at: iso(t0 - 13 * 86_400_000 + 11 * 60_000), url: `${DASH}4711` },
          { id: 4702, title: "Response time", reason: "Above 2 s for 5 minutes", severity: "warning", started_at: iso(t0 - 21 * 86_400_000), resolved_at: iso(t0 - 21 * 86_400_000 + 7 * 60_000), url: `${DASH}4702` },
          { id: 4650, title: null, reason: null, severity: null, started_at: iso(t0 - 27 * 86_400_000), resolved_at: iso(t0 - 27 * 86_400_000 + 3 * 60_000), url: null },
        ]
      : undefined;
  return { monitor_id: monitorId, range, uptime_pct: range === "30d" ? 99.9 : 99.95, bucket_seconds: range === "30d" ? null : 720, points, bars, recent_incidents };
}

/* ------------------------------------------------------------------ */
/* Fake hass */
/** Invented latest-check numbers per type, as `watchfor/latest` returns them. */
function latestFor(m) {
  const ssl = typeof m.ssl_days_left === "number" ? [{ key: "ssl_certificate", value: m.ssl_days_left, unit: "d" }] : [];
  switch (m.type) {
    case "http":
      return [{ key: "response_time", value: m.response_time_ms ?? 180, unit: "ms" }, ...ssl, { key: "status_code", value: m.status === "down" ? "503" : "200", unit: "text" }, { key: "ttfb", value: 92, unit: "ms" }].slice(0, 4);
    case "api":
      return [{ key: "response_time", value: m.response_time_ms ?? 240, unit: "ms" }, { key: "status_code", value: "200", unit: "text" }, { key: "assertions_failed", value: 0, unit: "count", of: 6 }, ...ssl].slice(0, 4);
    case "browser":
      return [{ key: "lcp", value: 2140, unit: "ms" }, { key: "cls", value: 0.04, unit: "unitless" }, { key: "tbt", value: 180, unit: "ms" }, { key: "performance", value: 0.91, unit: "score" }];
    case "ssl":
      return [{ key: "ssl_certificate", value: m.ssl_days_left ?? 60, unit: "d" }, { key: "issuer", value: "Let's Encrypt R11", unit: "text" }, { key: "protocol", value: "TLS 1.3", unit: "text" }, { key: "tls_grade", value: "A+", unit: "text" }];
    case "rdap":
      return [{ key: "domain_expiry", value: m.domain_days_left ?? 200, unit: "d" }, { key: "registrar", value: "Example Registrar", unit: "text" }, { key: "nameservers", value: ["ns1.example.net", "ns2.example.net"], unit: "list" }];
    case "dns":
      return [{ key: "lookup_time", value: 21, unit: "ms" }, { key: "rcode", value: "NOERROR", unit: "text" }, { key: "answers", value: 2, unit: "count" }];
    case "smtp":
      return [{ key: "connect_time", value: 48, unit: "ms" }, { key: "tls", value: true, unit: "bool" }, { key: "open_relay", value: false, unit: "bool" }, { key: "fcrdns", value: true, unit: "bool" }];
    case "icmp":
      return [{ key: "ping_rtt", value: 12.4, unit: "ms" }, { key: "packet_loss", value: 0, unit: "%" }, { key: "jitter", value: 1.3, unit: "ms" }];
    case "game":
      return [{ key: "players", value: 7, unit: "count", of: 20 }, { key: "ping", value: 49, unit: "ms" }, { key: "server", value: "Maple Street LAN", unit: "text" }];
    case "heartbeat":
      return [{ key: "last_ping", value: iso(now() - 4 * 60_000), unit: "timestamp" }, { key: "next_ping", value: iso(now() + 6 * 60_000), unit: "timestamp" }, { key: "missed", value: m.status === "down", unit: "bool" }];
    default:
      return [{ key: "response_time", value: m.response_time_ms ?? 100, unit: "ms" }];
  }
}

// Batch 3: what the integration sends in Home Assistant's language (describe.py preset_*, discovery.py _LABELS,
// the System health rows' words): a stored default name ("Water leak") comes translated, a renamed watch as written.
export const BACKEND_WORDS = {
  "en": {
    "alive": "Home Assistant online",
    "backups": "Backups",
    "device_health": "Device health",
    "system_health": "System health",
    "zigbee": "Zigbee coordinator",
    "water": "Water leak",
    "smoke": "Smoke, gas or CO alarm",
    "door": "Door or window left open",
    "appliance": "Appliance reports a problem",
    "recorderState": "Not recording",
    "restartsState": "Restarted unexpectedly 2 times in the last 24 hours",
    "restartsHint": "Check the power supply or storage",
    "reboot": "Reboot required to apply settings",
    "sysReason": "Home Assistant stopped saving history — restart it to resume (history, logbook and Energy have gaps meanwhile). Home Assistant restarted unexpectedly 2 times in the last 24 hours — check the power supply or storage"
  },
  "lt": {
    "alive": "Home Assistant veikia",
    "backups": "Atsarginės kopijos",
    "device_health": "Prietaisų būklė",
    "system_health": "Sistemos būklė",
    "zigbee": "Zigbee koordinatorius",
    "water": "Vandens nuotėkis",
    "smoke": "Dūmų, dujų ar CO aliarmas",
    "door": "Paliktos atviros durys ar langas",
    "appliance": "Prietaisas praneša apie gedimą",
    "recorderState": "Neįrašo",
    "restartsState": "Per paskutines 24 valandas netikėtai persikrovė 2 kartus",
    "restartsHint": "Patikrinkite maitinimą arba laikmeną",
    "reboot": "Reikia perkrauti sistemą, kad įsigaliotų nustatymai",
    "sysReason": "Home Assistant nustojo saugoti istoriją – paleiskite jį iš naujo, kad tęstų (istorijoje, žurnale ir Energijoje iki tol bus spragų). Home Assistant per paskutines 24 valandas netikėtai persikrovė 2 kartus – patikrinkite maitinimą arba laikmeną"
  },
  "de": {
    "alive": "Home Assistant online",
    "backups": "Backups",
    "device_health": "Gerätezustand",
    "system_health": "Systemzustand",
    "zigbee": "Zigbee-Koordinator",
    "water": "Wasserleck",
    "smoke": "Rauch-, Gas- oder CO-Alarm",
    "door": "Tür oder Fenster steht offen",
    "appliance": "Haushaltsgerät meldet ein Problem",
    "recorderState": "Zeichnet nicht auf",
    "restartsState": "In den letzten 24 Stunden 2-mal unerwartet neu gestartet",
    "restartsHint": "Prüfe die Stromversorgung oder den Speicher",
    "reboot": "Neustart nötig, damit Einstellungen wirken",
    "sysReason": "Home Assistant speichert keinen Verlauf mehr – starte es neu, damit es weitergeht (Verlauf, Logbuch und Energie haben bis dahin Lücken). Home Assistant ist in den letzten 24 Stunden 2-mal unerwartet neu gestartet – prüfe die Stromversorgung oder den Speicher"
  },
  "nl": {
    "alive": "Home Assistant online",
    "backups": "Back-ups",
    "device_health": "Apparaatstatus",
    "system_health": "Systeemstatus",
    "zigbee": "Zigbee-coördinator",
    "water": "Waterlek",
    "smoke": "Rook-, gas- of CO-melder",
    "door": "Deur of raam staat open",
    "appliance": "Apparaat meldt een probleem",
    "recorderState": "Neemt niet op",
    "restartsState": "In de afgelopen 24 uur 2 keer onverwacht herstart",
    "restartsHint": "Controleer de stroomvoorziening of de opslag",
    "reboot": "Herstart nodig om instellingen toe te passen",
    "sysReason": "Home Assistant slaat geen geschiedenis meer op – herstart het om verder te gaan (geschiedenis, logboek en Energie hebben tot dan gaten). Home Assistant is in de afgelopen 24 uur 2 keer onverwacht herstart – controleer de stroomvoorziening of de opslag"
  },
  "fr": {
    "alive": "Home Assistant en ligne",
    "backups": "Sauvegardes",
    "device_health": "Santé des appareils",
    "system_health": "Santé du système",
    "zigbee": "Coordinateur Zigbee",
    "water": "Fuite d'eau",
    "smoke": "Alarme fumée, gaz ou CO",
    "door": "Porte ou fenêtre restée ouverte",
    "appliance": "Un appareil signale un problème",
    "recorderState": "N’enregistre pas",
    "restartsState": "Redémarré de façon inattendue 2 fois au cours des dernières 24 heures",
    "restartsHint": "Vérifiez l’alimentation ou le stockage",
    "reboot": "Redémarrage requis pour appliquer des réglages",
    "sysReason": "Home Assistant n’enregistre plus l’historique – redémarrez-le pour reprendre (historique, journal et Énergie ont des trous en attendant). Home Assistant a redémarré de façon inattendue 2 fois au cours des dernières 24 heures – vérifiez l’alimentation ou le stockage"
  },
  "pl": {
    "alive": "Home Assistant online",
    "backups": "Kopie zapasowe",
    "device_health": "Kondycja urządzeń",
    "system_health": "Kondycja systemu",
    "zigbee": "Koordynator Zigbee",
    "water": "Wyciek wody",
    "smoke": "Alarm dymu, gazu lub czadu",
    "door": "Niezamknięte drzwi lub okno",
    "appliance": "Urządzenie AGD zgłasza problem",
    "recorderState": "Nie zapisuje",
    "restartsState": "W ciągu ostatnich 24 godzin nieoczekiwanie uruchomiony ponownie 2 razy",
    "restartsHint": "Sprawdź zasilanie lub pamięć masową",
    "reboot": "Wymagany restart, aby zastosować ustawienia",
    "sysReason": "Home Assistant przestał zapisywać historię – uruchom go ponownie, aby wznowić (historia, dziennik i Energia mają do tego czasu luki). Home Assistant w ciągu ostatnich 24 godzin nieoczekiwanie uruchomił się ponownie 2 razy – sprawdź zasilanie lub pamięć masową"
  },
  "es": {
    "alive": "Home Assistant en línea",
    "backups": "Copias de seguridad",
    "device_health": "Salud de dispositivos",
    "system_health": "Salud del sistema",
    "zigbee": "Coordinador Zigbee",
    "water": "Fuga de agua",
    "smoke": "Alarma de humo, gas o CO",
    "door": "Puerta o ventana abierta",
    "appliance": "Avería de electrodoméstico",
    "recorderState": "No registra",
    "restartsState": "Reiniciado inesperadamente 2 veces en las últimas 24 horas",
    "restartsHint": "Revisa la alimentación o el almacenamiento",
    "reboot": "Hay que reiniciar para aplicar ajustes",
    "sysReason": "Home Assistant dejó de guardar el historial: reinícialo para continuar (historial, registro y Energía tienen huecos mientras tanto). Home Assistant se reinició inesperadamente 2 veces en las últimas 24 horas: revisa la alimentación o el almacenamiento"
  },
  "pt": {
    "alive": "Home Assistant online",
    "backups": "Cópias de segurança",
    "device_health": "Saúde dos dispositivos",
    "system_health": "Saúde do sistema",
    "zigbee": "Coordenador Zigbee",
    "water": "Fuga de água",
    "smoke": "Alarme de fumo, gás ou CO",
    "door": "Porta ou janela esquecida aberta",
    "appliance": "Eletrodoméstico reporta um problema",
    "recorderState": "Não está a gravar",
    "restartsState": "Reiniciou inesperadamente 2 vezes nas últimas 24 horas",
    "restartsHint": "Verifique a alimentação ou o armazenamento",
    "reboot": "É preciso reiniciar para aplicar definições",
    "sysReason": "O Home Assistant deixou de guardar o histórico – reinicie-o para retomar (histórico, registo e Energia ficam com falhas entretanto). O Home Assistant reiniciou inesperadamente 2 vezes nas últimas 24 horas – verifique a alimentação ou o armazenamento"
  },
  "pt-BR": {
    "alive": "Home Assistant online",
    "backups": "Backups",
    "device_health": "Saúde dos dispositivos",
    "system_health": "Saúde do sistema",
    "zigbee": "Coordenador Zigbee",
    "water": "Vazamento de água",
    "smoke": "Alarme de fumaça, gás ou CO",
    "door": "Porta ou janela esquecida aberta",
    "appliance": "Aparelho informa um problema",
    "recorderState": "Não está gravando",
    "restartsState": "Reiniciou inesperadamente 2 vezes nas últimas 24 horas",
    "restartsHint": "Verifique a alimentação ou o armazenamento",
    "reboot": "É preciso reiniciar para aplicar configurações",
    "sysReason": "O Home Assistant parou de salvar o histórico – reinicie-o para retomar (histórico, registro e Energia ficam com falhas enquanto isso). O Home Assistant reiniciou inesperadamente 2 vezes nas últimas 24 horas – verifique a alimentação ou o armazenamento"
  }
};
// 0.7.2: System health's error spikes and stopped apps, as the integration words them (describe.py, Home Assistant's
// language): generated from the Python texts, so the card is checked against the real words.
export const SYS072_WORDS = {
  "en": {
    "spikeState": "312 errors in the last hour",
    "spikeHint": "Usually about 4 — check its logs",
    "setupName": "Integration setup",
    "setupState": "40 errors in the last hour",
    "setupHint": "Usually none — check its logs",
    "appStopped": "Stopped",
    "appError": "Stopped with an error",
    "appHint": "It should start at boot — start it in Settings › Apps",
    "reason": "Tuya logged 312 errors in the last hour (usually about 4) — check its logs. Integration setup logged 40 errors in the last hour (usually none) — check its logs. The Mosquitto broker app is stopped (it should start at boot) — start it in Settings › Apps. An app is stopped (it should start at boot) — start it in Settings › Apps"
  },
  "lt": {
    "spikeState": "312 klaidų per paskutinę valandą",
    "spikeHint": "Paprastai apie 4 – patikrinkite žurnalą",
    "setupName": "Integracijų paleidimas",
    "setupState": "40 klaidų per paskutinę valandą",
    "setupHint": "Paprastai nė vienos – patikrinkite žurnalą",
    "appStopped": "Sustabdyta",
    "appError": "Sustojo dėl klaidos",
    "appHint": "Ji turėtų pasileisti kartu su sistema – paleiskite ją skiltyje Nustatymai › Programėlės",
    "reason": "Tuya per paskutinę valandą užregistravo 312 klaidų (paprastai apie 4) – patikrinkite žurnalą. Integracijų paleidimas per paskutinę valandą užregistravo 40 klaidų (paprastai nė vienos) – patikrinkite žurnalą. Programėlė „Mosquitto broker“ sustabdyta (ji turėtų pasileisti kartu su sistema) – paleiskite ją skiltyje Nustatymai › Programėlės. Viena programėlė sustabdyta (ji turėtų pasileisti kartu su sistema) – paleiskite ją skiltyje Nustatymai › Programėlės"
  },
  "de": {
    "spikeState": "312 Fehler in der letzten Stunde",
    "spikeHint": "Sonst etwa 4 – prüfe die Protokolle",
    "setupName": "Einrichtung von Integrationen",
    "setupState": "40 Fehler in der letzten Stunde",
    "setupHint": "Sonst keine – prüfe die Protokolle",
    "appStopped": "Gestoppt",
    "appError": "Mit Fehler gestoppt",
    "appHint": "Sollte beim Systemstart starten – starte sie unter Einstellungen › Apps",
    "reason": "Tuya hat in der letzten Stunde 312 Fehler protokolliert (sonst etwa 4) – prüfe die Protokolle. Einrichtung von Integrationen hat in der letzten Stunde 40 Fehler protokolliert (sonst keine) – prüfe die Protokolle. Die App Mosquitto broker ist gestoppt (sie sollte beim Systemstart starten) – starte sie unter Einstellungen › Apps. Eine App ist gestoppt (sie sollte beim Systemstart starten) – starte sie unter Einstellungen › Apps"
  },
  "nl": {
    "spikeState": "312 fouten in het afgelopen uur",
    "spikeHint": "Normaal ongeveer 4 – bekijk de logboeken",
    "setupName": "Integraties instellen",
    "setupState": "40 fouten in het afgelopen uur",
    "setupHint": "Normaal geen – bekijk de logboeken",
    "appStopped": "Gestopt",
    "appError": "Gestopt met een fout",
    "appHint": "Hoort bij het opstarten te starten – start hem via Instellingen › Apps",
    "reason": "Tuya registreerde het afgelopen uur 312 fouten (normaal ongeveer 4) – bekijk de logboeken. Integraties instellen registreerde het afgelopen uur 40 fouten (normaal geen) – bekijk de logboeken. De app Mosquitto broker is gestopt (hij hoort bij het opstarten te starten) – start hem via Instellingen › Apps. Een app is gestopt (hij hoort bij het opstarten te starten) – start hem via Instellingen › Apps"
  },
  "fr": {
    "spikeState": "312 erreurs dans la dernière heure",
    "spikeHint": "Habituellement environ 4 – consultez ses journaux",
    "setupName": "Configuration des intégrations",
    "setupState": "40 erreurs dans la dernière heure",
    "setupHint": "Habituellement aucune – consultez ses journaux",
    "appStopped": "Arrêtée",
    "appError": "Arrêtée sur une erreur",
    "appHint": "Elle devrait démarrer avec le système – démarrez-la dans Paramètres › Applications",
    "reason": "Tuya a enregistré 312 erreurs au cours de la dernière heure (habituellement environ 4) – consultez ses journaux. Configuration des intégrations a enregistré 40 erreurs au cours de la dernière heure (habituellement aucune) – consultez ses journaux. L’application Mosquitto broker est arrêtée (elle devrait démarrer avec le système) – démarrez-la dans Paramètres › Applications. Une application est arrêtée (elle devrait démarrer avec le système) – démarrez-la dans Paramètres › Applications"
  },
  "pl": {
    "spikeState": "312 błędów w ostatniej godzinie",
    "spikeHint": "Zwykle około 4 – sprawdź logi",
    "setupName": "Konfiguracja integracji",
    "setupState": "40 błędów w ostatniej godzinie",
    "setupHint": "Zwykle żadnych – sprawdź logi",
    "appStopped": "Zatrzymana",
    "appError": "Zatrzymana z błędem",
    "appHint": "Powinna uruchamiać się przy starcie systemu – uruchom ją w Ustawienia › Aplikacje",
    "reason": "Tuya: 312 błędów w ostatniej godzinie (zwykle około 4) – sprawdź logi. Konfiguracja integracji: 40 błędów w ostatniej godzinie (zwykle żadnych) – sprawdź logi. Aplikacja Mosquitto broker jest zatrzymana (powinna uruchamiać się przy starcie systemu) – uruchom ją w Ustawienia › Aplikacje. Jedna z aplikacji jest zatrzymana (powinna uruchamiać się przy starcie systemu) – uruchom ją w Ustawienia › Aplikacje"
  },
  "es": {
    "spikeState": "312 errores en la última hora",
    "spikeHint": "Normalmente unos 4: revisa sus registros",
    "setupName": "Configuración de integraciones",
    "setupState": "40 errores en la última hora",
    "setupHint": "Normalmente ninguno: revisa sus registros",
    "appStopped": "Detenida",
    "appError": "Detenida por un error",
    "appHint": "Debería iniciarse con el sistema: iníciala en Configuración › Aplicaciones",
    "reason": "Tuya registró 312 errores en la última hora (normalmente unos 4): revisa sus registros. Configuración de integraciones registró 40 errores en la última hora (normalmente ninguno): revisa sus registros. La aplicación Mosquitto broker está detenida (debería iniciarse con el sistema): iníciala en Configuración › Aplicaciones. Una aplicación está detenida (debería iniciarse con el sistema): iníciala en Configuración › Aplicaciones"
  },
  "pt": {
    "spikeState": "312 erros na última hora",
    "spikeHint": "Normalmente cerca de 4 – verifique os registos",
    "setupName": "Configuração de integrações",
    "setupState": "40 erros na última hora",
    "setupHint": "Normalmente nenhum – verifique os registos",
    "appStopped": "Parado",
    "appError": "Parado com um erro",
    "appHint": "Devia iniciar com o sistema – inicie-o em Configurações › Aplicativos",
    "reason": "Tuya registou 312 erros na última hora (normalmente cerca de 4) – verifique os registos. Configuração de integrações registou 40 erros na última hora (normalmente nenhum) – verifique os registos. O aplicativo Mosquitto broker está parado (devia iniciar com o sistema) – inicie-o em Configurações › Aplicativos. Um aplicativo está parado (devia iniciar com o sistema) – inicie-o em Configurações › Aplicativos"
  },
  "pt-BR": {
    "spikeState": "312 erros na última hora",
    "spikeHint": "Normalmente cerca de 4 – verifique os logs",
    "setupName": "Configuração de integrações",
    "setupState": "40 erros na última hora",
    "setupHint": "Normalmente nenhum – verifique os logs",
    "appStopped": "Parado",
    "appError": "Parado com um erro",
    "appHint": "Deveria iniciar com o sistema – inicie-o em Configurações › Aplicativos",
    "reason": "Tuya registrou 312 erros na última hora (normalmente cerca de 4) – verifique os logs. Configuração de integrações registrou 40 erros na última hora (normalmente nenhum) – verifique os logs. O aplicativo Mosquitto broker está parado (deveria iniciar com o sistema) – inicie-o em Configurações › Aplicativos. Um aplicativo está parado (deveria iniciar com o sistema) – inicie-o em Configurações › Aplicativos"
  }
};
// Watch ids of the scenarios → their built-in or suggested kind.
const WATCH_KIND = { alive: "alive", backups: "backups", "w-backups": "backups", device_health: "device_health", "w-devices": "device_health", system_health: "system_health", "w-system": "system_health", zigbee: "zigbee", water: "water", smoke: "smoke", door: "door", appliance: "appliance" };

export function createHass({ scenario = "demo", dark = false, language = "en", admin = true, pushMs = 15000, count = 500, rateLimit = false, variant = "" } = {}) {
  let budget = [];
  // 0.7.3: as the integration (history.py): the card's bars may use 14 of the minute's 20 reads, what a person opens
  // (a server's charts, a check's details, a dialog's history, a watch's incidents) all 20. ?ratelimit=1 turns it on;
  // ?busy=N: the first N reads a person makes find the minute full (a 3 s wait each), for the countdown.
  let busy = Number(new URLSearchParams(typeof location === "undefined" ? "" : location.search).get("busy") || 0);
  const spend = (onDemand) => {
    if (onDemand && busy > 0) {
      busy--;
      return 3;
    }
    if (!rateLimit) return null;
    const tNow = now();
    budget = budget.filter((x) => tNow - x < 60_000).sort((a, b) => a - b);
    const limit = onDemand ? 20 : 14;
    if (budget.length >= limit) return Math.max(1, Math.ceil((60_000 - (tNow - budget[budget.length - limit])) / 1000));
    budget.push(tNow);
    return null;
  };
  // 0.7.4: ?helpseen=1: this person opened How it works before (no first-visit ring).
  const userData = new URLSearchParams(location.search).get("helpseen") === "1" ? { watchfor_help_seen: true } : {};
  const state = { subs: 0, pushes: 0, callWS: 0, history: 0, services: [] };
  let entries = scenario === "big" ? bigEntries(count) : scenario === "owner" ? ownerEntries(variant) : demoEntries(scenario);
  // 0.7: the machine Home Assistant runs on (?host=ok|disk|cpu|none|off|denied).
  const hostKind = typeof location !== "undefined" ? new URLSearchParams(location.search).get("host") : null;
  if (hostKind) for (const e of entries) e.host = hostFor(hostKind);
  // 0.7, one mode: ?access=home_only|read (a limited connection), ?overlimit=N (watches over the home's 64 checks),
  // ?homesoff=1 (WatchFor Homes not available for the organization: no home, nothing sent).
  const qs = typeof location !== "undefined" ? new URLSearchParams(location.search) : new URLSearchParams();
  // 0.7.4: ?v074=two_servers: two organizations on two WatchFor servers, each with its open incident 101 on its API
  // monitor (as the integration sends them: test/fixtures/v074-known.json, written by tests/test_v074_known_card.py).
  if (qs.get("v074") === "two_servers") entries = JSON.parse(JSON.stringify(V074_KNOWN.two_servers.entries));
  const access = qs.get("access");
  const over = Number(qs.get("overlimit") || 0);
  // Batch 2: ?homeblocked=1 (POST /homes said 403: Repairs offers Reconnect), ?sysrows=1 (System health's own rows:
  // the recorder, unexpected restarts, a reboot required), ?bignums=1 (Device health: 123 offline, 37 low, 4 critical).
  const blocked = qs.get("homeblocked") === "1";
  // ?homeremoved=1: the home was removed in WatchFor (Repairs offers to add it again).
  const removed = qs.get("homeremoved") === "1";
  // 0.7.1: WatchFor servers with their charts.
  if (qs.get("servers") === "1") for (const e of entries) e.hosts = serverHosts(now(), qs.get("newservers") === "1");
  // QA 0.7.1 (rc): &halang=<lang>, Home Assistant in another language than the card's profile: what the integration
  // names and says is in Home Assistant's (the QA shot: a Lithuanian card, Home Assistant in English).
  const haLanguage = qs.get("halang") || language;
  const words = BACKEND_WORDS[haLanguage] ?? BACKEND_WORDS.en;
  for (const e of entries) {
    // The names as the integration sends them in Home Assistant's language (a renamed watch keeps its own).
    for (const w of e.watches ?? []) {
      const kind = WATCH_KIND[w.id];
      if (kind && words[kind] && w.name === BACKEND_WORDS.en[kind]) w.name = words[kind];
    }
    if (access) e.access = access;
    // 0.7 QA: ?slot=1, the home waits for a slot in the plan (nothing watches it from outside yet).
    if (qs.get("slot") === "1" && e.home) {
      e.home = { ...e.home, state: "waiting_for_slot", slots_url: "https://watchfor.io/dashboard/organization/homes", plans_url: "https://watchfor.io/pricing" };
      // As the integration sends it: pinged, but WatchFor quiet until the slot.
      for (const w of e.watches ?? []) {
        if (w.id === "alive") Object.assign(w, { state: "unknown", pending: "waiting_for_slot", reason: null });
      }
    }
    // ?homesoff=new: the same for a new install (never told to stay on 0.6.x).
    const homesOff = qs.get("homesoff") === "1" || qs.get("homesoff") === "new";
    if (access === "read" || homesOff || blocked || removed) e.home = null;
    if (homesOff) e.homes_unavailable = true;
    if (qs.get("homesoff") === "new") e.upgraded = false;
    else if (homesOff) e.upgraded = true;
    if (blocked) e.home_blocked = true;
    if (removed) e.home_removed = true;
    if (!e.home) {
      // No home: nothing reports "Home Assistant online" to WatchFor (never "OK · Last ping just now").
      for (const w of e.watches ?? []) {
        if (w.id === "alive") Object.assign(w, { state: "unknown", pending: "no_home", reason: null, last_ping_at: null, ping_every_s: null, alert_after_s: null });
      }
    }
    // 0.7.1: ?alertsoff=1, a leak (Safety, critical) whose check is turned off in WatchFor (Alerting): no incident, red
    // as ever, "Alerts off in WatchFor" where it shows; the home's Alerting page for administrators only (as sent).
    if (qs.get("alertsoff") === "1") {
      if (e.home) e.home = { ...e.home, alerting_url: admin ? "https://watchfor.io/dashboard/organization/homes/home-1?tab=alerting" : null };
      const water = (e.watches ?? []).find((w) => w.id === "water");
      const lt = qs.get("lang") === "lt";
      const sensor = lt ? "Vonios nuotėkio jutiklis" : "Bathroom leak sensor";
      const wet = lt ? "Šlapia" : "Wet";
      if (water) {
        Object.assign(water, {
          state: "failing",
          severity: "critical",
          safety: true,
          alerts_off: true,
          reason: `${sensor}: ${wet.toLowerCase()}`,
          problems: 1,
          items: [{ kind: "entity", ok: false, name: sensor, since: new Date(Date.now() - 3 * 60_000).toISOString(), state: wet, entity_id: "binary_sensor.bathroom_leak" }],
          check_keys: ["water"],
          missing: [],
          sensors_gone: [],
          cant_check: [],
        });
      }
    }
    // QA 0.7.1 (real HA): ?backup=not_set_up|never|failed|too_old, Backups failing as the integration sends it (the
    // real payload's watch, its item's state code; watches.py), a warning as every built-in check.
    // &backupinc=1: its open incident on the home's monitor (as Home health's checks have theirs).
    // QA 0.7.1 (rc): ?binarybattery=1, Device health with a binary battery sensor low (watches.py: kind battery, state
    // "low", no level; card_items drops the empty fields), beside its numeric ones.
    if (qs.get("binarybattery") === "1") {
      const dh = (e.watches ?? []).find((w) => w.id === "device_health");
      if (dh) {
        dh.state = "failing";
        dh.items = [...(dh.items ?? []), { kind: "battery", ok: false, name: "Hall door", since: new Date(Date.now() - 30 * 60_000).toISOString(), state: "low", entity_id: "binary_sensor.hall_door_battery_low" }];
        dh.problems = (dh.problems ?? 0) + 1;
      }
    }
    const backupCode = qs.get("backup");
    if (backupCode) {
      const bw = (e.watches ?? []).find((w) => w.id === "backups");
      if (bw) {
        Object.assign(bw, realBackupWatch(backupCode, haLanguage));
        // Its row is named after the watch (watches.py: the evaluator's name, preset_label in Home Assistant's language).
        bw.items = bw.items.map((x) => ({ ...x, name: bw.name }));
      }
      const homeMon = (e.monitors ?? []).find((m) => m.type === "home");
      if (bw && homeMon && qs.get("backupinc") === "1") {
        e.incidents = [
          ...(e.incidents ?? []),
          { id: 5133, title: "Backups", rule_name: "Backups", check_key: "backups", monitor_id: homeMon.id, monitor_name: homeMon.name, severity: "warning", acknowledged: false, started_at: new Date(Date.now() - 20 * 60_000).toISOString(), reason: bw.reason, url: "https://watchfor.io/dashboard/organization/incidents/5133" },
        ];
      }
    }
    // QA 0.7.1 batch 10: ?zigbee=offline|unavailable, the Zigbee coordinator failing as the integration sends it (its
    // problem row with the state code, zigbee.py), a warning; &zigbeeinc=1 its open incident. ?foreigninc: one more
    // open incident on a monitor this dashboard doesn't show (the hero names nothing of it).
    const zigbeeCode = qs.get("zigbee");
    if (zigbeeCode) {
      const homeMon = (e.monitors ?? []).find((m) => m.type === "home");
      const fields = realZigbeeWatch(zigbeeCode, language);
      const zw = (e.watches ?? []).find((w) => w.id === "zigbee");
      if (zw) Object.assign(zw, fields);
      else e.watches = [...(e.watches ?? []), { id: "zigbee", name: words.zigbee ?? "Zigbee coordinator", kind: "preset", check_names: [words.zigbee ?? "Zigbee coordinator"], ...fields, entity_id: "binary_sensor.watchfor_zigbee", device_id: "dev-org", last_ping_at: new Date(Date.now() - 4 * 60_000).toISOString(), ping_every_s: 600, alert_after_s: null }];
      if (homeMon && qs.get("zigbeeinc") === "1") {
        e.incidents = [
          ...(e.incidents ?? []),
          { id: 5132, title: "Zigbee coordinator", rule_name: "Zigbee coordinator", check_key: "zigbee", monitor_id: homeMon.id, monitor_name: homeMon.name, severity: "warning", acknowledged: false, started_at: new Date(Date.now() - 45 * 60_000).toISOString(), reason: fields.reason, url: "https://watchfor.io/dashboard/organization/incidents/5132" },
        ];
      }
    }
    // ?foreigninc=1 (critical, nobody on it: the dot red), =warning (amber), =acked (critical, acknowledged), =2 (two
    // critical, nobody on them: the newest leads, the older one counted).
    const foreign = qs.get("foreigninc");
    if (foreign === "1" || foreign === "2" || foreign === "warning" || foreign === "acked") {
      e.incidents = [
        ...(e.incidents ?? []),
        { id: 5303, title: "Payments API: Down", monitor_id: "not-shown", monitor_name: "Payments API", rule_name: "Down", check_key: null, severity: foreign === "warning" ? "warning" : "critical", acknowledged: foreign === "acked", started_at: new Date(Date.now() - 12 * 60_000).toISOString(), reason: "HTTP 503 from 3 locations", url: "https://watchfor.io/dashboard/organization/incidents/5303" },
        ...(foreign === "2"
          ? [{ id: 5304, title: "Checkout API: Down", monitor_id: "not-shown-2", monitor_name: "Checkout API", rule_name: "Down", check_key: null, severity: "critical", acknowledged: false, started_at: new Date(Date.now() - 40 * 60_000).toISOString(), reason: "Timeout from 2 locations", url: "https://watchfor.io/dashboard/organization/incidents/5304" }]
          : []),
      ];
    }
    // 0.7.4: ?v074=thread|network|matter_down|matter_back: Device health with Matter devices offline, as the
    // integration sends it (test/fixtures/v074-matter.json, written by tests/test_v074_matter.py; its times moved to
    // now). ?v074=app_not_started|app_stopped|app_two: System health checking an app that should start at boot
    // (test/fixtures/v074-app-grace.json, tests/test_v074_app_grace.py; its minutes from now).
    const v074 = qs.get("v074");
    if (v074) {
      const lt = language === "lt" ? "lt" : "en";
      const app = { app_not_started: `not_started_${lt}`, app_stopped: "stopped_en", app_two: "two_en" }[v074];
      if (app) {
        const sys = (e.watches ?? []).find((w) => w.id === "system_health");
        const { id: _id, pending_until, grace_until, ...fields } = V074_APPS[app];
        const at = (min) => new Date(Date.now() + min * 60_000).toISOString();
        if (sys) Object.assign(sys, { ...fields, severity: "warning", pending_until: at(pending_until), grace_until: at(grace_until) });
      } else {
        const dh = (e.watches ?? []).find((w) => w.id === "device_health");
        const real = V074_MATTER[`${v074}_${lt}`];
        if (dh && real) {
          // The fixture's look was 16 minutes after its devices went (17 for "back"): now.
          const looked = Date.parse("2026-12-11T12:00:00Z") + (v074 === "matter_back" ? 18 : v074.startsWith("matter") ? 17 : 16) * 60_000;
          const moved = (iso) => (iso ? new Date(Date.parse(iso) - looked + Date.now()).toISOString() : iso);
          const { id: _id, name: _name, kind: _kind, icon: _icon, icon_hint: _hint, ...fields } = real;
          Object.assign(dh, { ...fields, items: real.items.map((x) => ({ ...x, since: moved(x.since) })) });
        }
      }
    }
    if (qs.get("sysrows") === "1") {
      const sys = (e.watches ?? []).find((w) => w.id === "system_health");
      if (sys) {
        const at = Date.now();
        Object.assign(sys, {
          state: "failing",
          // As the integration sends it: a preset is a warning (amber), so its status reads "Warning".
          severity: "warning",
          reason: words.sysReason,
          problems: 2,
          items: [
            // Batch 3: the recorder's own card kind, and the restarts row with its count.
            { kind: "recorder", ok: false, name: "Recorder", state: words.recorderState, integration: "recorder", icon: "mdi:database-off", since: new Date(at - 24 * 60_000).toISOString() },
            { kind: "restarts", ok: false, name: "Home Assistant", state: words.restartsState, value: 2, detail: words.restartsHint, icon: "mdi:restart-alert", since: new Date(at - 5 * 3_600_000).toISOString() },
            { kind: "repair", ok: true, quiet: true, name: "Home Assistant Supervisor", state: words.reboot, icon: "mdi:restart" },
          ],
        });
      }
    }
    // 0.7.2: ?sys072=1 (two error spikes, two stopped apps; Ignored & paused has one of each), ?sys072=long (long
    // names), ?sys072=one (one error spike only).
    const sys072 = qs.get("sys072");
    if (sys072) {
      const sys = (e.watches ?? []).find((w) => w.id === "system_health");
      const w72 = SYS072_WORDS[language] ?? SYS072_WORDS.en;
      const long = sys072 === "long";
      if (sys) {
        const at = Date.now();
        const items = [
          { kind: "error_spike", ok: false, name: long ? "Local Tuya (custom, two gateways in the garage and the attic)" : "Tuya", state: w72.spikeState, value: 312, detail: w72.spikeHint, icon: "mdi:text-box-remove-outline", integration: "tuya", key: "tuya", since: new Date(at - 2 * 3_600_000).toISOString() },
          { kind: "error_spike", ok: false, name: w72.setupName, state: w72.setupState, value: 40, detail: w72.setupHint, icon: "mdi:text-box-remove-outline", key: "setup", since: new Date(at - 3 * 3_600_000).toISOString() },
          { kind: "addon_stopped", ok: false, name: long ? "Mosquitto broker (MQTT for the Zigbee2MQTT bridge and the solar inverter)" : "Mosquitto broker", state: w72.appStopped, detail: w72.appHint, icon: "mdi:puzzle-remove-outline", key: "core_mosquitto", since: new Date(at - 25 * 60_000).toISOString() },
          { kind: "addon_stopped", ok: false, name: "Grandma's location tracker", state: w72.appError, detail: w72.appHint, icon: "mdi:puzzle-remove-outline", key: "local_grandma_tracker", since: new Date(at - 40 * 60_000).toISOString() },
        ];
        const shown = sys072 === "one" ? items.slice(0, 1) : items;
        Object.assign(sys, { state: "failing", severity: "warning", reason: w72.reason, problems: shown.length, items: shown });
      }
      const D = 86_400_000;
      e.silenced = {
        rows: [
          ...(e.silenced?.rows ?? []),
          { group: "muted", kind: "errors", key: "snr:zha", name: "Zigbee Home Automation", action: "unsnooze_error_log", id: "zha", until: "until_calm", since: new Date(Date.now() - 3_600_000).toISOString(), stale: false },
          { group: "ignored", kind: "addon", key: "exa:local_frigate", name: "Frigate (beta, local build)", action: "unignore_addon", id: "local_frigate", since: new Date(Date.now() - 4 * D).toISOString(), by: "Anna", stale: false },
        ],
        reminder: e.silenced?.reminder ?? null,
      };
    }
    // 0.7.2: ?zh072=1, the Zigbee2MQTT bridge away. Device health holds its last verdict (a plug offline before the
    // bridge went) with the card's muted "last known state shown" line; one more open incident, on a monitor this
    // dashboard doesn't show, keeps the integration's 24-hour "(since 22:16)" as WatchFor stores it: the bridge went 10
    // minutes before the incident opened, 30 minutes ago (QA final: on another day, the card dates it).
    if (qs.get("zh072") === "1") {
      const lt = language === "lt";
      const dh = (e.watches ?? []).find((w) => w.id === "device_health");
      if (dh) {
        const since = new Date(Date.now() - 50 * 60_000).toISOString();
        Object.assign(dh, {
          state: "failing",
          severity: "warning",
          reason: lt ? "Kitchen plug: nėra ryšio (nuo 22:16)" : "Kitchen plug: unavailable (since 22:16)",
          problems: 1,
          items: [{ kind: "offline", name: "Kitchen plug", since, device_id: "dev-kitchen-plug" }],
          zigbee_held: [{ name: "Zigbee2MQTT Bridge", count: 5, unit: "devices" }],
        });
      }
      const opened = Date.now() - 30 * 60_000;
      const went = Math.floor((opened - 10 * 60_000) / 60_000) * 60_000;
      globalThis.__zh072Went = went;
      const hhmm = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(went));
      e.incidents = [
        ...(e.incidents ?? []),
        { id: 7202, title: "Garage bridge", monitor_id: "not-shown-z", monitor_name: "Garage bridge", rule_name: "Down", check_key: null, severity: "warning", acknowledged: false, started_at: new Date(opened).toISOString(), reason: lt ? `Garage bridge – nėra ryšio (nuo ${hhmm})` : `Garage bridge offline (since ${hhmm})`, url: "https://watchfor.io/dashboard/organization/incidents/7202" },
      ];
    }
    // 0.7.2 review (round 3): ?zh072=tz, one open incident on a monitor this dashboard doesn't show, opened 20 hours
    // ago, its reason's time written by the integration in Home Assistant's zone (?srvtz=, Pacific/Kiritimati by
    // default) without its date, as describe.format_time writes a time on the day it writes it.
    if (qs.get("zh072") === "tz") {
      const zone = qs.get("srvtz") || "Pacific/Kiritimati";
      const started = Date.now() - 20 * 3_600_000;
      globalThis.__zh072Started = started;
      const hhmm = new Intl.DateTimeFormat("en-GB", { timeZone: zone, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(started - 10 * 60_000));
      e.incidents = [
        { id: 7203, title: "Garage bridge", monitor_id: "not-shown-z", monitor_name: "Garage bridge", rule_name: "Down", check_key: null, severity: "warning", acknowledged: false, started_at: new Date(started).toISOString(), reason: `Garage bridge offline (since ${hhmm})`, url: "https://watchfor.io/dashboard/organization/incidents/7203" },
      ];
    }
    // 0.7.2 QA: ?zh072=partly, Device health otherwise fine while 5 of its 7 devices are behind the bridge that is
    // away (never a green "OK ✓"); ?zh072=none, the Zigbee coordinator watch with every coordinator left out (as
    // watches.py's ZigbeeEvaluator sends it: unknown, settled, no incident).
    if (qs.get("zh072") === "partly") {
      const dh = (e.watches ?? []).find((w) => w.id === "device_health");
      // 0.7.2 QA final: its reason as the integration writes it, and what it checked alone (`reason_checked`).
      if (dh) Object.assign(dh, { state: "ok", problems: 0, items: [], zigbee_held: [{ name: "Zigbee2MQTT Bridge", count: 5, unit: "devices" }], zigbee_total: 7, reason: "2 devices online, no low batteries. While Zigbee2MQTT Bridge is offline, devices not checked: 5", reason_checked: "2 devices online, no low batteries" });
    }
    // 0.7.2 QA final: ?zh072=alone, no Zigbee watch: Device health alone reports the bridge away, counting down to its
    // own line (a grace: "Checking Zigbee2MQTT Bridge — offline, waiting 13 min"); ?zh072=alone-over, past its offline
    // time: its problem "Zigbee2MQTT Bridge offline (since …), devices unreachable: 5", as watches.py writes it.
    // 0.7.2 review (round 4): ?zh072=alone-held, all Device health checks is behind the bridge: the same countdown,
    // never a quiet "Not checked".
    if (qs.get("zh072") === "alone" || qs.get("zh072") === "alone-over" || qs.get("zh072") === "alone-held") {
      e.watches = (e.watches ?? []).filter((w) => w.id !== "zigbee");
      const dh = (e.watches ?? []).find((w) => w.id === "device_health");
      const since = new Date(Date.now() - 4 * 60_000);
      const p2 = (n) => String(n).padStart(2, "0");
      const held = { zigbee_held: [{ name: "Zigbee2MQTT Bridge", count: 5, unit: "devices" }], zigbee_total: 7 };
      if (dh && qs.get("zh072") === "alone") {
        const until = new Date(since.getTime() + 15 * 60_000).toISOString();
        Object.assign(dh, { state: "unknown", problems: 0, items: [], ...held, reason: "2 devices online, no low batteries. While Zigbee2MQTT Bridge is offline, devices not checked: 5", pending: "grace", pending_until: until, grace_until: until, grace_name: "Zigbee2MQTT Bridge", grace_what: "offline" });
      } else if (dh && qs.get("zh072") === "alone-held") {
        const until = new Date(since.getTime() + 15 * 60_000).toISOString();
        Object.assign(dh, { state: "unknown", problems: 0, items: [], batteries: [], zigbee_held: [{ name: "Zigbee2MQTT Bridge", count: 5, unit: "devices" }], zigbee_total: 5, reason: "While Zigbee2MQTT Bridge is offline, devices not checked: 5", pending: "grace", pending_until: until, grace_until: until, grace_name: "Zigbee2MQTT Bridge", grace_what: "offline" });
      } else if (dh) {
        const went = new Date(Date.now() - 20 * 60_000);
        Object.assign(dh, { state: "failing", severity: "warning", problems: 1, ...held, reason: `Zigbee2MQTT Bridge offline (since ${p2(went.getHours())}:${p2(went.getMinutes())}), devices unreachable: 5`, items: [{ kind: "coordinator", ok: false, name: "Zigbee2MQTT Bridge", since: went.toISOString(), state: "offline", value: 5, icon: "mdi:zigbee" }] });
      }
    }
    if (qs.get("zh072") === "none") {
      const zw = { state: "unknown", severity: "warning", reason: language === "lt" ? "Šiame stebėjime nepasirinktas nė vienas Zigbee koordinatorius" : "No Zigbee coordinator selected in this watch", pending: "none_selected", problems: 0, items: [] };
      const have = (e.watches ?? []).find((w) => w.id === "zigbee");
      if (have) Object.assign(have, zw);
      else e.watches = [...(e.watches ?? []), { id: "zigbee", name: words.zigbee ?? "Zigbee coordinator", kind: "preset", check_names: [words.zigbee ?? "Zigbee coordinator"], ...zw, entity_id: "binary_sensor.watchfor_zigbee", device_id: "dev-org", last_ping_at: new Date(Date.now() - 4 * 60_000).toISOString(), ping_every_s: 600, alert_after_s: null }];
    }
    if (qs.get("bignums") === "1") {
      const dh = (e.watches ?? []).find((w) => w.id === "device_health");
      if (dh) {
        const off = Array.from({ length: 123 }, (_, i) => ({ kind: "offline", name: `Zigbee plug ${i + 1}`, since: new Date(Date.now() - (60 + i) * 60_000).toISOString(), device_id: `dev-plug-${i + 1}` }));
        const low = Array.from({ length: 41 }, (_, i) => ({ kind: "battery", name: `Door sensor ${i + 1}`, value: i < 4 ? 3 : 14, unit: "%" }));
        Object.assign(dh, { state: "failing", problems: off.length + low.length, items: [...off, ...low] });
      }
    }
    // Batch 3: ?longnames=1, long names where a KPI line names one (the soonest expiry, the incident's monitor).
    if (qs.get("longnames") === "1") {
      const cert = "checkout-eu-west-1.shop.maplestreet.studio certificate";
      for (const m of e.monitors ?? []) {
        if (m.id === "cert-shop") m.name = cert;
        if (m.id === "shop") m.name = "Shop checkout (EU west, behind the CDN)";
        if (m.type === "home") m.name = "Maple Street summer house by the lake";
      }
      for (const x of e.expiring ?? []) if (x.monitor_id === "cert-shop") x.name = cert;
    }
    // QA: ?certonly=1, the Shop's own certificate isn't close to expiry (only the certificate monitor is).
    if (qs.get("certonly") === "1") for (const m of e.monitors ?? []) if (m.id === "shop") m.ssl_days_left = 120;
    // QA batch 9, texts that split from their unit on real HA: ?qa9=1, the hero "Updated 1 min ago" (without it,
    // "Updated just now"); ?qa9=down, also the Booking calendar down for 39 min ("Down · 39 min" on its tile, "39 Min."
    // in German), its incident open (one more problem: the headline's count is checked with qa9=1).
    const qa9 = qs.get("qa9");
    if (qa9 === "1" || qa9 === "down") e.updated_at = new Date(Date.now() - 65_000).toISOString();
    if (qa9 === "down") {
      const started = new Date(Date.now() - 39 * 60_000 - 20_000).toISOString();
      const m = (e.monitors ?? []).find((x) => x.id === "booking");
      if (m) {
        const inc = { id: 9390, title: `${m.name}: Availability Check`, started_at: started, acknowledged: false, severity: "critical" };
        Object.assign(m, { status: "down", response_time_ms: null, open_incident: inc });
        e.incidents = [...(e.incidents ?? []), { ...inc, monitor_id: m.id, monitor_name: m.name, rule_name: "Availability Check", reason: "Down", url: "https://watchfor.io/dashboard/organization/incidents/9390" }];
        e.open_incidents = (e.open_incidents ?? 0) + 1;
      }
    }
    // QA batch 10: ?acked=1, every open incident acknowledged (someone's on it), its severity as it was.
    if (qs.get("acked") === "1") {
      for (const x of e.incidents ?? []) x.acknowledged = true;
      for (const m of e.monitors ?? []) if (m.open_incident) m.open_incident.acknowledged = true;
    }
    // 0.7.1, a section's header in each state: ?servers=hot|down|paused, ?monitors=paused (every monitor), ?hold=all
    // (every watch held after a start, nothing judged yet).
    const servers = qs.get("servers");
    if (servers === "hot") e.hosts = (e.hosts ?? []).map((h, i) => (i === 0 ? { ...h, disk_pct: 93 } : h));
    // QA 0.7.1: ?servers=cpu, a server listed for its CPU (its reason in the hero's lists, as its own row says it).
    if (servers === "cpu") e.hosts = (e.hosts ?? []).map((h, i) => (i === 0 ? { ...h, cpu_pct: 97 } : h));
    if (servers === "down") e.hosts = (e.hosts ?? []).map((h, i) => (i === 0 ? { ...h, status: "offline" } : h));
    if (servers === "paused") e.hosts = (e.hosts ?? []).map((h) => ({ ...h, status: "paused" }));
    if (qs.get("monitors") === "paused") e.monitors = (e.monitors ?? []).map((m) => (m.type === "home" ? m : { ...m, status: "paused", open_incident: null }));
    // 0.7.1: ?longrow=1, a Needs attention row and a Recently row long enough to wrap in a wide panel.
    if (qs.get("longrow") === "1") {
      const long = "checkout, payment confirmation and order tracking for every region (EU west, US east, Asia Pacific), behind the CDN";
      for (const m of e.monitors ?? []) if (m.id === "shop" || m.id === "shop-api") m.name = `${m.id === "shop" ? "Shop" : "Shop API"} ${long}`;
      if (e.extras?.last_resolved) e.extras.last_resolved.monitor_name = `Shop API ${long}`;
    }
    if (qs.get("hold") === "all") {
      const until = new Date(Date.now() + 4 * 60_000).toISOString();
      for (const w of e.watches ?? []) Object.assign(w, { state: "unknown", reason: null, problems: 0, items: [], pending: "starting", pending_until: until });
    }
    // QA 0.7.1 (f1, one rule during the start hold): ?hold=fresh, a fresh install (three watches whose sensors aren't
    // back yet, the rest judged OK); ?hold=some, just restarted (Device health and System health held, the rest OK).
    if (qs.get("hold") === "fresh" || qs.get("hold") === "some") {
      const fresh = qs.get("hold") === "fresh";
      const until = new Date(Date.now() + 4 * 60_000).toISOString();
      for (const w of e.watches ?? []) {
        const id = String(w.id).replace(/^watch_/, "");
        if (fresh && ["water", "smoke", "door"].includes(id))
          Object.assign(w, { state: "unknown", reason: "Can't report right now (1): a sensor", problems: 0, items: [], pending: "sensors_unavailable" });
        if (!fresh && ["device_health", "system_health"].includes(id)) Object.assign(w, { state: "unknown", reason: null, problems: 0, items: [], pending: "starting", pending_until: until });
      }
    }
    if (over && e.home) {
      const names = ["Pool pump", "Garage freezer", "Attic humidity", "Shed door", "Greenhouse heater", "Aquarium filter", "Boiler room leak"];
      e.home.over_limit = names.slice(0, over);
      e.home.check_limit = 64;
    }
  }
  // 0.6.7: "Administrators only" and a user who isn't one: the integration sends the home's health only.
  const hidden = new URLSearchParams(location.search).get("monitorshidden") === "1";
  const healthOnly = (e) => ({ ...e, organization: null, open_incidents: 0, monitors_total: 0, expiry_pending: 0, monitors: [], hosts: [], incidents: [], expiring: [], monitors_hidden: true });
  // The entries as the integration sends them (real-shapes.js): status ids "watch_<12 hex>", every always-sent field.
  const payload = () => ({ entries: hidden ? realEntries(entries).map(healthOnly) : realEntries(entries) });
  // "Ignore" in the harness: the reload drops the lines (Undo puts them back); the last one
  // gone, Home Assistant reports OK and WatchFor closes the incident a moment later.
  let ignoredLines = [];
  // 0.7: watches whose unavailable sensors were ignored, and how they were (for Undo).
  const ignoredWatches = new Map();
  // 0.7.2: System health rows ignored here (key → row), for Undo.
  const sysIgnored = new Map();
  // 0.6.5: a failing integration ignored (for good, until it's back, for 24 h): it leaves every watch.
  const applyEntryIgnore = (changes) => {
    const id = changes.exclude_config_entry ?? changes.snooze_config_entry;
    if (!id) return null;
    for (const w of entries.flatMap((e) => e.watches ?? [])) {
      if (!Array.isArray(w.items) || !w.items.some((x) => x.entry_id === id)) continue;
      w.items = w.items.filter((x) => x.entry_id !== id);
      w.problems = w.items.length;
      if (!w.items.length) w.state = "ok";
    }
    for (const e of entries) if (Array.isArray(e.long_offline)) e.long_offline = e.long_offline.filter((x) => x.entry_id !== id);
    return changes.exclude_config_entry ? { include_config_entry: id } : { unsnooze_config_entry: id };
  };
  const applyIgnore = (changes) => {
    const dh = entries.flatMap((e) => e.watches ?? []).find((w) => w.id === "device_health" && Array.isArray(w.items));
    if (!dh) return null;
    let undo = null;
    // The card sends Undo's change back as it got it (settings.py: the inverse change, never a token).
    const undoKey = JSON.stringify(changes);
    if (ignoredLines.some((x) => x.token === undoKey)) {
      const back = ignoredLines.filter((x) => x.token === undoKey);
      ignoredLines = ignoredLines.filter((x) => x.token !== undoKey);
      dh.items = [...dh.items, ...back.map((x) => x.item)];
    } else {
      const drop = (x) =>
        (changes.exclude_device && x.device_id === changes.exclude_device) ||
        (changes.snooze_device && x.device_id === changes.snooze_device) ||
        (changes.exclude_entity && x.entity_id === changes.exclude_entity) ||
        (changes.snooze_battery && x.entity_id === changes.snooze_battery) ||
        (changes.ignore_media_devices && x.hint) ||
        (changes.exclude_device_integration && x.integration === changes.exclude_device_integration) ||
        (typeof changes.battery_threshold === "number" && x.kind === "battery" && x.value >= changes.battery_threshold);
      const gone = dh.items.filter(drop);
      if (!gone.length) return null;
      undo = undoFor(changes, { battery_threshold: dh.battery_threshold ?? 20, ignore_media_devices: scenario === "mediaquiet", unavailable_minutes: 15 });
      const token = JSON.stringify(undo);
      ignoredLines.push(...gone.map((item) => ({ token, item })));
      dh.items = dh.items.filter((x) => !drop(x));
    }
    dh.problems = dh.items.length;
    const wasFailing = dh.state === "failing";
    dh.state = dh.items.length ? "failing" : "ok";
    dh.reason = dh.items.length ? dh.reason : "24 devices online, no low batteries";
    // One mode (0.7): the home reports OK and WatchFor closes the home monitor's Device health incident a moment later.
    const homeId = entries.find((e) => e.home)?.home?.monitor_id;
    const checks = new Set(dh.check_names ?? []);
    if (!dh.items.length && wasFailing && homeId) {
      setTimeout(() => {
        for (const e of entries) {
          for (const m of e.monitors) if (m.id === homeId && checks.has(m.open_incident?.title)) m.open_incident = null;
          e.incidents = (e.incidents ?? []).filter((x) => !(x.monitor_id === homeId && checks.has(x.title)));
          e.open_incidents = e.incidents.length;
        }
        entries = JSON.parse(JSON.stringify(entries));
        listeners.forEach((l) => l());
      }, 3000);
    }
    entries = JSON.parse(JSON.stringify(entries));
    setTimeout(() => listeners.forEach((l) => l()), 600);
    return undo;
  };
  // 0.7.1: the Batteries view's rows follow a change (the entry reloads; its next report says it), graded as Home
  // Assistant does (critical at 5 %, Safety 10 %, low at the threshold).
  const applyBatteryStatus = (changes) => {
    let hit = false;
    for (const w of entries.flatMap((e) => e.watches ?? [])) {
      if (w.id !== "device_health" || !Array.isArray(w.batteries)) continue;
      for (const b of w.batteries) {
        let next = null;
        if (changes.snooze_battery === b.entity_id) next = "snoozed";
        else if (changes.exclude_entity === b.entity_id) next = "not_checked";
        else if ((changes.unsnooze_battery === b.entity_id && b.status === "snoozed") || (changes.include_entity === b.entity_id && b.status === "not_checked")) {
          if (b.binary) next = b.low ? (b.safety ? "critical" : "low") : "ok";
          else if (typeof b.level !== "number") next = "offline";
          else next = b.level <= (b.safety ? 10 : 5) ? "critical" : b.level <= (w.battery_threshold ?? 20) ? "low" : "ok";
        }
        if (next) {
          b.status = next;
          hit = true;
        }
      }
    }
    if (!hit) return;
    entries = JSON.parse(JSON.stringify(entries));
    setTimeout(() => listeners.forEach((l) => l()), 600);
  };
  const listeners = new Set();
  // Tests: a report now, as it is (a periodic one: nothing changed yet).
  state.report = () => {
    entries = JSON.parse(JSON.stringify(entries));
    listeners.forEach((l) => l());
  };
  // 0.7.1 review: the first WatchFor servers, in a report that lands after the registry change they came with.
  state.addServers = () => {
    for (const e of entries) e.hosts = serverHosts(now());
    entries = JSON.parse(JSON.stringify(entries));
    listeners.forEach((l) => l());
  };
  // QA 0.7.1: the start's hold ends (every watch not judged yet is judged OK), as the next report says it.
  state.endHold = () => {
    const done = { state: "ok", reason: null, pending: undefined, pending_until: undefined, back: undefined, total: undefined, back_unit: undefined };
    for (const e of entries) for (const w of e.watches ?? []) if (w.state === "unknown" && !w.waiting) Object.assign(w, done);
    // The host's first reading, too.
    for (const e of entries) if (e.host && !e.host.reading && !e.host.unavailable && e.host.status === "unknown") e.host = { ...hostFor("ok"), check: e.host.check };
    state.report();
  };
  // 0.7.1: watches of your own as saved from the editor (by id).
  const edited = new Map();

  function mutate() {
    const t = now();
    for (const e of entries) {
      e.updated_at = iso(t);
      for (const m of e.monitors) {
        if (typeof m.response_time_ms === "number") m.response_time_ms = Math.max(5, Math.round(m.response_time_ms * (0.9 + Math.random() * 0.2)));
        m.last_check_at = iso(t - Math.random() * 50_000);
      }
      for (const h of e.hosts) h.last_seen_at = iso(t - Math.random() * 30_000);
    }
    // New object identity each push, like a real websocket message.
    entries = JSON.parse(JSON.stringify(entries));
  }

  const notSetUp = scenario === "notsetup";
  const unknown = () => Promise.reject({ code: "unknown_command", message: "Unknown command." });
  const failing = scenario === "error";
  const failure = () => Promise.reject({ code: "home_assistant_error", message: "WatchFor API is not reachable (timeout)." });

  const connection = {
    subscribeMessage(cb, msg) {
      if (failing) return failure();
      if (notSetUp || msg.type !== "watchfor/subscribe_status") return unknown();
      if (scenario === "loading") return new Promise(() => {});
      state.subs++;
      const emit = () => {
        state.pushes++;
        cb(payload());
      };
      const first = setTimeout(emit, 30);
      const timer = pushMs > 0 ? setInterval(() => {
        mutate();
        emit();
      }, pushMs) : undefined;
      listeners.add(emit);
      return Promise.resolve(() => {
        state.subs--;
        clearTimeout(first);
        if (timer) clearInterval(timer);
        listeners.delete(emit);
      });
    },
  };

  const hass = {
    connection,
    callWS(msg) {
      state.callWS++;
      if (notSetUp) return unknown();
      if (failing) return failure();
      if (msg.type === "watchfor/settings/get" || msg.type === "watchfor/settings/set") {
        const late = msg.__late === true;
        if (!late) state.settings = [...(state.settings ?? []), msg];
        if (new URLSearchParams(location.search).get("nosettings") === "1") return unknown();
        if (!admin) return Promise.reject({ code: "unauthorized", message: "Unauthorized" });
        // ?settings=slow: Home Assistant answers a change after 4 s (and only then reports it); ?settings=fail: it
        // refuses it (nothing changes); ?settings=stale: it answers, but its reports don't say it yet.
        const mode = new URLSearchParams(location.search).get("settings");
        if (msg.type === "watchfor/settings/set" && mode === "fail") {
          return new Promise((_, rej) => setTimeout(() => rej({ code: "home_assistant_error", message: "Couldn't save the settings (timeout)" }), 400));
        }
        if (msg.type === "watchfor/settings/set" && mode === "slow" && !late) {
          return new Promise((res, rej) => setTimeout(() => hass.callWS({ ...msg, __late: true }).then(res, rej), 4000));
        }
        if (msg.type === "watchfor/settings/set" && msg.changes.host_resources) {
          // 0.7: the host's limits; the entry reloads and the card follows.
          const c = msg.changes.host_resources;
          for (const e of entries) {
            if (!e.host) continue;
            e.host.enabled = c.enabled;
            e.host.limits = { cpu_pct: c.cpu_pct, cpu_for_s: c.cpu_for_min * 60, mem_pct: c.mem_pct, mem_for_s: c.mem_for_min * 60, disk_pct: c.disk_pct, disk_free_min_bytes: c.disk_free_min_gb * GIB, db_max_bytes: c.db_max_gb === null ? null : c.db_max_gb * GIB };
          }
          entries = JSON.parse(JSON.stringify(entries));
          setTimeout(() => listeners.forEach((l) => l()), 300);
          return new Promise((res) => setTimeout(() => res({ changed: ["host_resources"], undo: { restore_if: { host_resources: { expect: {}, value: null } } }, skipped: [] }), 200));
        }
        // 0.7.2: an error spike (until it calms down, for good) or a stopped app (until it runs, for good), and Undo.
        const sysKey = msg.changes ? ["snooze_error_log", "ignore_error_log", "snooze_addon", "ignore_addon", "unsnooze_error_log", "unignore_error_log", "unsnooze_addon", "unignore_addon"].find((k) => k in msg.changes) : undefined;
        if (msg.type === "watchfor/settings/set" && sysKey) {
          const key = msg.changes[sysKey];
          const back = sysKey.startsWith("un");
          for (const w of entries.flatMap((e) => e.watches ?? [])) {
            if (w.id !== "system_health" || !Array.isArray(w.items)) continue;
            if (back && sysIgnored.has(key)) w.items = [...w.items, sysIgnored.get(key)];
            else if (!back) {
              const item = w.items.find((x) => x.key === key);
              if (item) sysIgnored.set(key, item);
              w.items = w.items.filter((x) => x.key !== key);
            }
            w.problems = w.items.length;
            w.state = w.items.length ? "failing" : "ok";
            if (!w.items.length) w.reason = "Everything up to date";
          }
          if (back) sysIgnored.delete(key);
          entries = JSON.parse(JSON.stringify(entries));
          setTimeout(() => listeners.forEach((l) => l()), 600);
          const undo = back ? { [sysKey.slice(2)]: key } : { [`un${sysKey}`]: key };
          return new Promise((res) => setTimeout(() => res({ changed: [sysKey], undo, skipped: [] }), 150));
        }
        const sensorKey = msg.changes ? ["snooze_sensor", "ignore_sensor", "unsnooze_sensor", "unignore_sensor"].find((k) => k in msg.changes) : undefined;
        if (msg.type === "watchfor/settings/set" && sensorKey) {
          // 0.7: a watch's sensors ignored while they can't report (the entry reloads; the watch has nothing to check).
          const ids = [msg.changes[sensorKey]].flat();
          const back = sensorKey.startsWith("un");
          for (const w of entries.flatMap((e) => e.watches ?? [])) {
            if (back && ignoredWatches.has(w.id) && ignoredWatches.get(w.id).ids.some((id) => ids.includes(id))) {
              Object.assign(w, ignoredWatches.get(w.id).was);
              ignoredWatches.delete(w.id);
            } else if (!back && (w.cant_check ?? []).some((x) => ids.includes(x.entity_id))) {
              ignoredWatches.set(w.id, { ids, was: { state: w.state, reason: w.reason, pending: w.pending, cant_check: w.cant_check } });
              Object.assign(w, { state: "unknown", reason: "Nothing to check", pending: "nothing_to_check", cant_check: [] });
            }
          }
          entries = JSON.parse(JSON.stringify(entries));
          setTimeout(() => listeners.forEach((l) => l()), 600);
          const undo = back ? { [sensorKey.slice(2)]: ids } : { [`un${sensorKey}`]: ids };
          return new Promise((res) => setTimeout(() => res({ changed: [sensorKey.includes("snooze") ? "snoozed_sensors" : "ignored_sensors"], undo, skipped: [] }), 150));
        }
        if (msg.type === "watchfor/settings/set") {
          if (mode !== "stale") applyBatteryStatus(msg.changes);
          // 0.7.4: a battery entity left out ("Don't watch this battery") or back ("Watch again"): a line in Ignored &
          // paused, as settings.py lists CONF_EXCLUDE_ENTITIES, and the inverse change as its Undo (an OK battery too).
          const exe = msg.changes.exclude_entity ?? msg.changes.include_entity;
          if (typeof exe === "string" && Object.keys(msg.changes).length === 1) {
            const bat = entries.flatMap((e) => e.watches ?? []).flatMap((w) => w.batteries ?? []).find((b) => b.entity_id === exe);
            for (const e of entries) {
              if (!(e.watches ?? []).some((w) => (w.batteries ?? []).some((b) => b.entity_id === exe))) continue;
              e.silenced = e.silenced ?? { rows: [], reminder: null };
              const rows = (e.silenced.rows ?? []).filter((r) => r.key !== `exe:${exe}`);
              if (msg.changes.exclude_entity) rows.push({ group: "ignored", kind: "entity", key: `exe:${exe}`, name: `${bat?.name ?? exe} battery`, action: "include_entity", id: exe, since: new Date(now()).toISOString(), by: "Demo", stale: false });
              e.silenced = { ...e.silenced, rows };
            }
            const undo = applyIgnore(msg.changes) ?? (msg.changes.exclude_entity ? { include_entity: exe } : { exclude_entity: exe });
            entries = JSON.parse(JSON.stringify(entries));
            setTimeout(() => listeners.forEach((l) => l()), 600);
            return new Promise((res) => setTimeout(() => res({ changed: ["exclude_entities"], undo, skipped: [] }), 200));
          }
          // The list's own lines (0.4.5): each has its way back.
          const back = {
            include_device: "exclude_device",
            unsnooze_device: "snooze_device",
            count_media_device: "uncount_media_device",
            uncount_media_device: "count_media_device",
            include_config_entry: "exclude_config_entry",
            unsnooze_config_entry: "snooze_config_entry",
          };
          const key = Object.keys(msg.changes).find((k) => k in back);
          if (key && ignoredLines.some((x) => x.token === JSON.stringify(msg.changes))) {
            const undo = applyIgnore(msg.changes);
            return new Promise((res) => setTimeout(() => res({ changed: [key], undo, skipped: [] }), 200));
          }
          if (key) return new Promise((res) => setTimeout(() => res({ changed: [key], undo: { [back[key]]: msg.changes[key] }, skipped: [] }), 200));
          const undo = applyEntryIgnore(msg.changes) ?? applyIgnore(msg.changes);
          return new Promise((res) => setTimeout(() => res({ changed: Object.keys(msg.changes), undo, skipped: [] }), 200));
        }
        return Promise.resolve({
          entry_id: "entry_owner",
          device_health: {
            integrations: [
              { domain: "mqtt", label: "MQTT (Zigbee2MQTT) · 41 devices" },
              { domain: "zha", label: "Zigbee Home Automation · 12 devices" },
              { domain: "shelly", label: "Shelly · 6 devices" },
              { domain: "mobile_app", label: "Mobile App · 2 devices" },
              { domain: "hue", label: "Philips Hue · 9 devices" },
              // 0.7.4: ?longints=1: long names (the owner's: two columns wrapped them in a 600 px dialog).
              ...(new URLSearchParams(location.search).get("longints") === "1"
                ? [
                    { domain: "hassio", label: "Home Assistant Supervisor · 12 devices" },
                    { domain: "ipp", label: "Internet Printing Protocol (IPP) · 1 device" },
                    { domain: "google_translate", label: "Google Translate text-to-speech · 1 device" },
                  ]
                : []),
            ],
            devices: ["mqtt", "zha", "shelly", "mobile_app", "hue"],
            batteries: ["mqtt", "zha", "shelly", "hue"],
            battery_threshold: 20,
            excluded_devices: scenario === "mediaquiet" ? [{ id: "dev-tam", name: "Philips TAM6805" }] : [{ id: "dev-old", name: "Old kitchen plug" }],
            excluded_entities: [],
            kept: scenario === "mediaquiet" ? [] : [{ domain: "shelly", name: "Shelly" }],
            snoozed: scenario === "mediaquiet" ? [] : [{ kind: "device", id: "dev-garage", name: "Garage door sensor", until: "until_online" }],
            not_counted: scenario === "mediaquiet" ? [{ id: "dev-tv", name: "Samsung Q77AA 75 TV", kind: "tv" }] : [],
            counted_media: [],
            ignore_media: scenario === "mediaquiet",
            unavailable_minutes: 15,
          },
          monitors: { scope: "all", tags: ["home-assistant"], show_hosts: true },
          system_health: {
            update_days: 7,
            integration_grace_minutes: 10,
            ignored: [
              { id: "ent-sonos", name: "Bedroom speaker (Sonos)", until: null },
              { id: "ent-tado", name: "Tado (tado°)", until: "until_loaded" },
            ],
          },
          // The integration always sends it (no host to read: available false).
          host: hostSettingsFor(hostKind ?? "none", entries[0]?.host),
        });
      }
      if (msg.type === "watchfor/status") return Promise.resolve(payload());
      // 0.7: Home Assistant's own 5-minute statistics of the host sensors.
      if (msg.type === "recorder/statistics_during_period") {
        state.statistics = [...(state.statistics ?? []), msg];
        if (new URLSearchParams(location.search).get("nostats") === "1") return Promise.resolve({});
        return new Promise((res) => setTimeout(() => res(hostStats(msg.statistic_ids, hostKind)), 120));
      }
      // 0.7.1: a watch of your own, read and saved from the panel's editor (?watchget=fail: it can't be read).
      if (msg.type === "watchfor/watches/get") {
        state.watchGets = [...(state.watchGets ?? []), msg];
        if (qs.get("watchget") === "fail") return Promise.reject({ code: "home_assistant_error", message: "WatchFor isn't loaded" });
        const found = customWatch(entries, keyOf(msg.watch_id));
        if (!found) return Promise.reject({ code: "not_found", message: "No such watch" });
        const cfg = { ...editedWatch(found.w, edited), id: statusId(found.w.id) };
        const readOnly = access === "read";
        return new Promise((res) =>
          setTimeout(
            () =>
              res({
                entry_id: found.e.entry_id,
                watch: cfg,
                choices: REAL_CHOICES,
                can_edit: admin && !readOnly,
                reason: !admin ? "admin_only" : readOnly ? "read_only" : null,
                entities: (cfg.target.entity_id ?? []).map((id) => ({ entity_id: id, name: hass.states[id]?.attributes?.friendly_name ?? REMEMBERED_NAMES[id] ?? id })),
                states: stateChoices(cfg.target.entity_id ?? [], hass.states, SERVER_LANGUAGE()),
                // QA 0.7.1: how urgent is WatchFor's, per group (water, smoke and door are Safety here).
                urgency: { group: ["water", "smoke", "door"].includes(found.w.id) ? "safety" : "watches", url: admin ? "https://watchfor.io/dashboard/organization/homes/home-1?tab=alerting" : null },
              }),
            120,
          ),
        );
      }
      // What the editor's chosen sensors can be (asked again whenever they change).
      if (msg.type === "watchfor/watches/states") {
        state.watchStates = [...(state.watchStates ?? []), msg];
        const ids = msg.target?.entity_id ?? [];
        return new Promise((res) =>
          setTimeout(() => res({ entities: ids.map((id) => ({ entity_id: id, name: hass.states[id]?.attributes?.friendly_name ?? REMEMBERED_NAMES[id] ?? id })), ...stateChoices(ids, hass.states, SERVER_LANGUAGE()) }), 80),
        );
      }
      if (msg.type === "watchfor/watches/update") {
        state.watchUpdates = [...(state.watchUpdates ?? []), msg];
        if (!admin) return Promise.reject({ code: "unauthorized", message: "Unauthorized" });
        if (access === "read") return Promise.reject({ code: "read_only", message: "The WatchFor connection is read-only" });
        const found = customWatch(entries, keyOf(msg.watch_id));
        if (!found) return Promise.reject({ code: "not_found", message: "No such watch" });
        const { watch, errors } = checkWatch({ ...editedWatch(found.w, edited), ...msg.watch, id: statusId(found.w.id) });
        if (Object.keys(errors).length) return new Promise((res) => setTimeout(() => res({ saved: false, errors }), 150));
        edited.set(found.w.id, watch);
        // The integration reloads quietly, with a real home's timings (QA 0.7.1, stage): a renamed watch's sensor is
        // renamed in the entity registry (+450 ms: Home Assistant hands every card a new hass and may regenerate the
        // dashboard), a report from before the reload still has the old name (+600 ms), and once the entry is loaded
        // again the new one comes (+1100 ms). The mock used to apply it at once and hid the editor vanishing.
        const renamed = found.w.name !== watch.name;
        if (renamed) setTimeout(() => globalThis.__registryChanged?.(), 450);
        setTimeout(() => listeners.forEach((l) => l()), 600);
        setTimeout(() => {
          const again = customWatch(entries, keyOf(msg.watch_id));
          if (again) {
            again.w.name = watch.name;
            again.w.severity = watch.severity;
          }
          entries = JSON.parse(JSON.stringify(entries));
          state.reloads = (state.reloads ?? 0) + 1;
          listeners.forEach((l) => l());
        }, 1100);
        return new Promise((res) => setTimeout(() => res({ saved: true, watch }), 150));
      }
      // 0.6.5: the watches dialog.
      if (msg.type === "watchfor/watches/catalog") {
        if (!admin) return Promise.reject({ code: "unauthorized", message: "Unauthorized" });
        return Promise.resolve({
          entry_id: "entry_owner",
          found: [
            // 0.7.1 QA: as Home Assistant sends them (its own language: English here).
            { key: "leak", label: "Water leak", found: "leak sensors: 3", preview: "Bathroom leak, Kitchen leak, Boiler room leak", count: 3 },
            { key: "freezer", label: "Freezer too warm", found: "freezer thermometers: 1", preview: "Garage freezer", count: 1 },
          ],
          builtin: [{ key: "zigbee", label: "Zigbee coordinator" }],
          can_write: new URLSearchParams(location.search).get("readonly") !== "1",
        });
      }
      if (msg.type === "watchfor/watches/add") {
        state.watchesAdd = [...(state.watchesAdd ?? []), msg];
        return new Promise((res) => setTimeout(() => res({ added: msg.suggestion ?? msg.preset }), 150));
      }
      // 0.6.6: a home watch's own incidents (the owner's day: two System health warnings, one still open).
      if (msg.type === "watchfor/watch/incidents") {
        const DASH = "https://watchfor.io/dashboard/organization/incidents/";
        const home = entries.find((e) => e.home)?.home;
        if (!home) return Promise.resolve({ watch: msg.watch, supported: false, incidents: [], total: 0 });
        const wait = spend(true);
        if (wait !== null) return Promise.resolve({ watch: msg.watch, supported: true, error: "rate_limited", retry_after: wait, incidents: [], total: 0 });
        const tNow = now();
        const rows =
          msg.watch === "system_health"
            ? [
                { id: 6256, title: "System health", rule_name: "System health", check_key: "system_health", reason: "1 integration failing", severity: "warning", status: "firing", started_at: iso(tNow - 52 * 60_000), resolved_at: null, url: `${DASH}6256` },
                { id: 6248, title: "System health", rule_name: "System health", check_key: "system_health", reason: "1 update waiting", severity: "warning", status: "resolved", started_at: iso(tNow - 9 * 3_600_000), resolved_at: iso(tNow - 9 * 3_600_000 + 445 * 60_000), url: `${DASH}6248` },
              ]
            : keyOf(msg.watch) === "door" && new URLSearchParams(location.search).get("winc") === "1"
              ? [
                  // 0.7.3 (0.7.2 Known): WatchFor's rule named in English the day it was made, on a Lithuanian card;
                  // its check's key says it is the watch's own: what happened leads, never that name.
                  { id: 5120, title: "Door or window left open", rule_name: "Door or window left open", check_key: "door_window", reason: new URLSearchParams(location.search).get("lang") === "lt" ? "Durų kontaktas: atidaryta" : "Hall door Contact: open", severity: "critical", status: "firing", started_at: iso(tNow - 9 * 60_000), resolved_at: null, url: `${DASH}5120` },
                  // An older WatchFor (no key), named after another rule: its name, as before.
                  { id: 6268, title: "Home Assistant offline", rule_name: "Home Assistant offline", check_key: null, reason: "No heartbeat for 5 min", severity: "critical", status: "resolved", started_at: iso(tNow - 5 * 3_600_000), resolved_at: iso(tNow - 5 * 3_600_000 + 12 * 60_000), url: `${DASH}6268` },
                ]
            : keyOf(msg.watch) === "watch_bins" && binsMissed(entries)
              ? [
                  // 0.7.3 QA: as the integration sends them, with the deadline they missed (missed_time): the card words
                  // both itself, open or closed (the integration's sentence is Home Assistant's, 24 hours).
                  { id: 7301, title: "Bins out by 7", rule_name: "Bins out by 7", check_key: statusId("watch_bins"), reason: "Did not happen by 07:00", home_words: true, lang: "en", missed_time: "07:00", severity: "warning", status: "firing", started_at: iso(binsMissed(entries) + 60_000), resolved_at: null, url: `${DASH}7301` },
                  { id: 7288, title: "Bins out by 7", rule_name: "Bins out by 7", check_key: statusId("watch_bins"), reason: "Did not happen by 07:00", home_words: true, lang: "en", missed_time: "07:00", severity: "warning", status: "resolved", started_at: iso(binsMissed(entries) - 7 * 86_400_000 + 60_000), resolved_at: iso(binsMissed(entries) - 7 * 86_400_000 + 95 * 60_000), url: `${DASH}7288` },
                ]
            : msg.watch === "device_health" && new URLSearchParams(location.search).get("openinc") === "2"
              ? [
                  // 0.7.3 (B1): two open, one from today and one from yesterday, and a closed one.
                  { id: 6264, title: "Devices offline", rule_name: "Devices offline", check_key: "devices_offline", reason: "3 devices offline", severity: "critical", status: "firing", started_at: iso(tNow - 25 * 60_000), resolved_at: null, url: `${DASH}6264` },
                  { id: 6260, title: "Low batteries", rule_name: "Low batteries", check_key: "batteries_low", reason: "1 low battery", severity: "info", status: "firing", started_at: iso(tNow - 26 * 3_600_000), resolved_at: null, url: `${DASH}6260` },
                  { id: 6259, title: "Low batteries", rule_name: "Low batteries", check_key: "batteries_low", reason: "1 low battery", severity: "info", status: "resolved", started_at: iso(tNow - 30 * 3_600_000), resolved_at: iso(tNow - 30 * 3_600_000 + 72 * 60_000), url: `${DASH}6259` },
                ]
            : msg.watch === "device_health"
              ? [
                  // QA batch 8 (real HA): a low battery is an "info" incident.
                  { id: 6262, title: "Low batteries", rule_name: "Low batteries", check_key: "batteries_low", reason: "1 low battery", severity: "info", status: "firing", started_at: iso(tNow - 57 * 60_000), resolved_at: null, url: `${DASH}6262` },
                  { id: 6259, title: "Low batteries", rule_name: "Low batteries", check_key: "batteries_low", reason: "1 low battery", severity: "info", status: "resolved", started_at: iso(tNow - 2 * 3_600_000), resolved_at: iso(tNow - 2 * 3_600_000 + 72 * 60_000), url: `${DASH}6259` },
                ]
              : [];
        state.watchIncidents = [...(state.watchIncidents ?? []), msg];
        return new Promise((res) => setTimeout(() => res({ watch: msg.watch, supported: true, incidents: rows, total: rows.length, all_url: `${home.url}?tab=incidents` }), 80));
      }
      if (msg.type === "blueprint/list") {
        return Promise.resolve(
          new URLSearchParams(location.search).get("blueprints") === "1"
            ? { "watchfor-io/flash_lights.yaml": { metadata: { name: "Flash lights", source_url: "https://github.com/watchfor-io/home-assistant/blob/v0.7.2/blueprints/automation/watchfor/flash_lights.yaml" } } }
            : {},
        );
      }
      if (msg.type === "watchfor/sensors/candidates") {
        return new Promise((res) =>
          setTimeout(
            () =>
              res({
                candidates: [
                  { entity_id: "binary_sensor.water_leak_2_water_leak", name: "Water leak 2", reason: "same_device", strong: true, integration: "mqtt" },
                  { entity_id: "binary_sensor.bathroom_leak_water_leak", name: "Bathroom leak", reason: "new", strong: false, integration: "mqtt" },
                  { entity_id: "binary_sensor.kitchen_leak_water_leak", name: "Kitchen leak", reason: "similar_name", strong: false, integration: "mqtt" },
                ],
              }),
            150,
          ),
        );
      }
      if (msg.type === "watchfor/sensors/fix") return new Promise((res) => setTimeout(() => res({ changed: [`${msg.watch}: ${msg.action}`] }), 200));
      if (msg.type === "watchfor/z2m/availability") return new Promise((res) => setTimeout(() => res({ restart_required: msg.action === "enable" }), 200));
      if (msg.type === "watchfor/silenced/dismiss") return Promise.resolve({ dismissed: msg.signature });
      if (msg.type === "watchfor/dashboard_opened") return Promise.resolve({ dismissed: "add_dashboard" });
      if (msg.type === "watchfor/tips/dismiss") {
        if (!admin) return Promise.reject({ code: "unauthorized", message: "Unauthorized" });
        state.dismissed = [...(state.dismissed ?? []), msg.tip];
        for (const e of entries) if (e.extras) e.extras.tips_dismissed = [...(e.extras.tips_dismissed ?? []), msg.tip];
        entries = JSON.parse(JSON.stringify(entries));
        setTimeout(() => listeners.forEach((l) => l()), 300);
        return Promise.resolve({ dismissed: msg.tip });
      }
      if (msg.type === "frontend/get_user_data") return Promise.resolve({ value: userData[msg.key] ?? null });
      if (msg.type === "frontend/set_user_data") {
        userData[msg.key] = msg.value;
        state.userData = { ...userData };
        return Promise.resolve(null);
      }
      // 0.7.1: a server's charts, read when its dialog opens.
      if (msg.type === "watchfor/host/metrics") {
        state.hostMetrics = [...(state.hostMetrics ?? []), msg];
        const wait = spend(true);
        if (wait !== null) {
          state.limited = (state.limited ?? 0) + 1;
          return new Promise((res) => setTimeout(() => res({ host_id: msg.host_id, range: msg.range ?? "24h", error: "rate_limited", retry_after: wait }), 80));
        }
        return serverMetricsCall(msg, new URLSearchParams(location.search));
      }
      if (msg.type === "watchfor/latest") {
        state.latest = (state.latest ?? 0) + 1;
        const wait = spend(true);
        if (wait !== null) return Promise.resolve({ monitor_id: msg.monitor_id, error: "rate_limited", retry_after: wait });
        const m = entries.flatMap((e) => e.monitors).find((x) => x.id === msg.monitor_id);
        if (!m) return Promise.reject({ code: "not_found", message: "Unknown monitor" });
        return new Promise((res) => setTimeout(() => res({ monitor_id: m.id, type: m.type, checked_at: iso(now() - 40_000), metrics: latestFor(m) }), 250));
      }
      if (msg.type === "watchfor/history") {
        state.history++;
        state.historyMsgs = [...(state.historyMsgs ?? []), { monitor_id: msg.monitor_id, range: msg.range, on_demand: msg.on_demand === true }];
        const wait = spend(msg.on_demand === true);
        if (wait !== null) {
          state.limited = (state.limited ?? 0) + 1;
          return Promise.resolve({ monitor_id: msg.monitor_id, range: msg.range, error: "rate_limited", retry_after: wait });
        }
        return new Promise((res) => setTimeout(() => res(demoHistory(msg.monitor_id, msg.range || "24h")), 60));
      }
      return unknown();
    },
    callService(domain, service, data) {
      state.services.push({ domain, service, data });
      if (domain === "watchfor" && service === "acknowledge_incident") {
        for (const e of entries) {
          for (const m of e.monitors) if (m.open_incident && String(m.open_incident.id) === String(data.incident_id)) m.open_incident.acknowledged = true;
          for (const x of e.incidents ?? []) if (String(x.id) === String(data.incident_id)) x.acknowledged = true;
        }
        entries = JSON.parse(JSON.stringify(entries));
        setTimeout(() => listeners.forEach((l) => l()), 400);
      }
      if (domain === "watchfor" && service === "resolve_incident") {
        for (const e of entries) {
          for (const m of e.monitors) if (m.open_incident && String(m.open_incident.id) === String(data.incident_id)) m.open_incident = null;
          e.incidents = (e.incidents ?? []).filter((x) => String(x.id) !== String(data.incident_id));
          e.open_incidents = e.incidents.length;
        }
        entries = JSON.parse(JSON.stringify(entries));
        setTimeout(() => listeners.forEach((l) => l()), 400);
      }
      return new Promise((res) => setTimeout(res, 300));
    },
    user: { is_admin: admin, name: "Demo" },
    locale: { language, number_format: "language", time_format: "24" },
    language,
    config: { language: SERVER_LANGUAGE() },
    states: {},
    entities: {},
    themes: { darkMode: dark },
    hassUrl: (p = "") => p,
    // 0.7.1 QA: Home Assistant's own state words (hass.formatEntityState), from its translations (binary_sensor,
    // cover) in the user's language; a state it has no word for comes back as it is.
    formatEntityState: (stateObj, state) => {
      const raw = state ?? stateObj.state;
      const domain = String(stateObj.entity_id).split(".")[0];
      const dc = stateObj.attributes?.device_class ?? "_";
      const words = HA_STATE_WORDS[language] ?? HA_STATE_WORDS.en;
      return words[domain]?.[dc]?.[raw] ?? words[domain]?._?.[raw] ?? raw;
    },
  };
  // A home with lights, a speaker and battery sensors (the all-clear tips need them).
  if (/^allclear-(tip|many)/.test(variant)) {
    hass.states["light.kitchen"] = { entity_id: "light.kitchen", state: "off", attributes: { friendly_name: "Kitchen" } };
    hass.states["media_player.living_room"] = { entity_id: "media_player.living_room", state: "idle", attributes: { friendly_name: "Living room speaker" } };
    hass.states["sensor.front_door_battery"] = { entity_id: "sensor.front_door_battery", state: "76", attributes: { device_class: "battery", friendly_name: "Front door battery" } };
  }
  if (hostKind) Object.assign(hass.states, hostSensorStates(entries[0]?.host));
  // 0.7.1: the sensors and automations the watch editor finds ("Add a sensor"), an area and a device it names.
  Object.assign(hass.states, EDITOR_STATES);
  // ?gone=1: the freezer's sensor removed from Home Assistant (the integration remembers its name).
  if (new URLSearchParams(location.search).get("gone") === "1") delete hass.states["sensor.garage_freezer_temperature"];
  hass.areas = { basement: { area_id: "basement", name: "Basement" } };
  hass.devices = { "dev-garage-door": { id: "dev-garage-door", name: "Garage door opener", name_by_user: null } };
  for (const e of entries) {
    for (const m of e.monitors) if (m.entity_id) {
      hass.states[m.entity_id] = { entity_id: m.entity_id, state: m.status === "down" ? "on" : "off", attributes: { friendly_name: m.name } };
      hass.entities[m.entity_id] = { platform: "watchfor", device_id: `dev-${m.id}` };
    }
  }
  // The states in this user's language (Home Assistant 2023.9+); ?noformat=1: an HA without it.
  // (The base hass above has one too since the words round: ?noformat=1 removes it, as an older HA.)
  if (new URLSearchParams(location.search).get("noformat") === "1") delete hass.formatEntityState;
  else hass.formatEntityState = (stateObj, raw) => stateWord(stateObj, raw ?? stateObj.state, hass.locale.language);
  return { hass, state, push: () => { mutate(); listeners.forEach((l) => l()); } };
}

/* ------------------------------------------------------------------ */
/* 0.7.1: the watch editor (the integration's watch_edit.py: the settings it keeps, its checks). */

const st = (id, state, name, extra = {}) => ({ entity_id: id, state, attributes: { friendly_name: name, ...extra } });
const EDITOR_STATES = Object.fromEntries(
  [
    st("binary_sensor.bathroom_leak_water_leak", "off", "Bathroom leak sensor", { device_class: "moisture" }),
    st("binary_sensor.kitchen_leak_water_leak", "off", "Kitchen leak sensor", { device_class: "moisture" }),
    st("binary_sensor.boiler_room_leak_water_leak", "off", "Boiler room leak sensor", { device_class: "moisture" }),
    st("binary_sensor.water_leak_2_water_leak", "off", "Water leak 2", { device_class: "moisture" }),
    st("binary_sensor.hallway_smoke_smoke", "off", "Hallway smoke detector", { device_class: "smoke" }),
    st("binary_sensor.front_door_contact", "off", "Front door", { device_class: "door" }),
    st("binary_sensor.back_door_contact", "off", "Back door", { device_class: "door" }),
    st("binary_sensor.washing_machine_problem", "off", "Washing machine problem", { device_class: "problem" }),
    st("sensor.garage_freezer_temperature", "-18.4", "Garage freezer temperature", { device_class: "temperature", unit_of_measurement: "°C" }),
    st("sensor.attic_humidity", "54", "Attic humidity", { device_class: "humidity", unit_of_measurement: "%" }),
    st("sensor.washing_machine_status", "idle", "Washing machine status", { device_class: "enum", options: ["idle", "washing", "rinsing", "spinning", "finished", "error"] }),
    st("sensor.router_wan_status", "connected", "Router internet"),
    st("automation.nightly_backup", "on", "Nightly backup"),
    st("automation.water_the_garden", "on", "Water the garden"),
  ].map((x) => [x.entity_id, x]),
);
// The integration's choices (fixtures/real: watches/get), order included.
const EDIT_CHOICES = REAL_CHOICES;
const EDIT_DEFAULTS = { condition: "unavailable", target: {}, integration: "", value: "", attribute: "", for_minutes: 0, stale_hours: 24, stale_basis: "last_reported", deadline: "07:00", trigger: "state", event_type: "", severity: "warning", gone_action: "default" };
// The demo homes' watches of your own, as Configure › Add a watch keeps them.
const EDIT_WATCHES = {
  water: { condition: "state_is", value: "on", severity: "critical", target: { entity_id: ["binary_sensor.bathroom_leak_water_leak", "binary_sensor.kitchen_leak_water_leak"], area_id: ["basement"] } },
  smoke: { condition: "state_is", value: "on", severity: "critical", gone_action: "critical", target: { entity_id: ["binary_sensor.hallway_smoke_smoke"] } },
  door: { condition: "state_is", value: "on", for_minutes: 10, target: { entity_id: ["binary_sensor.front_door_contact", "binary_sensor.back_door_contact"], device_id: ["dev-garage-door"] } },
  appliance: { condition: "state_is", value: "on", target: { entity_id: ["binary_sensor.washing_machine_problem"] } },
  freezer: { condition: "above", value: "-12", for_minutes: 20, target: { entity_id: ["sensor.garage_freezer_temperature"] } },
  "w-garage": { condition: "below", value: "20", target: { entity_id: ["sensor.garage_door_battery"] } },
};

/** QA 0.7.1: a sensor removed from Home Assistant, by the name the integration remembers (watch_edit.entity_names). */
const REMEMBERED_NAMES = { "sensor.garage_freezer_temperature": "Garage freezer temperature" };

/** QA 0.7.1: the integration words states in the server's language (?server=lt), English by default. */
const SERVER_LANGUAGE = () => new URLSearchParams(location.search).get("server") || "en";

// Home Assistant's words for the states (the integration sends them in its language).
const STATE_WORDS = {
  moisture: { en: ["Wet", "Dry"], lt: ["Šlapias", "Sausas"], de: ["Nass", "Trocken"] },
  door: { en: ["Open", "Closed"], lt: ["Atidaryta", "Uždaryta"], de: ["Offen", "Geschlossen"] },
  smoke: { en: ["Detected", "Clear"], lt: ["Aptikta", "Švaru"], de: ["Erkannt", "Frei"] },
  problem: { en: ["Problem", "OK"], lt: ["Problema", "Gerai"], de: ["Problem", "OK"] },
  default: { en: ["On", "Off"], lt: ["Įjungta", "Išjungta"], de: ["An", "Aus"] },
};
const ENUM_WORDS = {
  en: { idle: "Idle", washing: "Washing", rinsing: "Rinsing", spinning: "Spinning", finished: "Finished", error: "Error" },
  lt: { idle: "Neveikia", washing: "Skalbia", rinsing: "Skalauja", spinning: "Gręžia", finished: "Baigta", error: "Klaida" },
  de: { idle: "Leerlauf", washing: "Waschen", rinsing: "Spülen", spinning: "Schleudern", finished: "Fertig", error: "Fehler" },
};

/** Home Assistant's word for a state, in a language (hass.formatEntityState in the browser; the server's own). */
function stateWord(stateObj, raw, language) {
  const lang = ["lt", "de"].includes(language) ? language : "en";
  const attrs = stateObj?.attributes ?? {};
  if (attrs.device_class === "enum") return ENUM_WORDS[lang][raw] ?? raw;
  if (!String(stateObj?.entity_id ?? "").startsWith("binary_sensor.")) return raw === "on" || raw === "off" ? STATE_WORDS.default[lang][raw === "on" ? 0 : 1] : raw;
  const words = (STATE_WORDS[attrs.device_class] ?? STATE_WORDS.default)[lang];
  return raw === "on" ? words[0] : raw === "off" ? words[1] : raw;
}

/** watch_edit.async_state_choices: the states every sensor shares, labelled ("Wet / Open" for a mix) in the server's language. */
function stateChoices(ids, states, language) {
  const known = (id) => {
    const domain = id.split(".")[0];
    const opts = states[id]?.attributes?.options;
    if (Array.isArray(opts) && opts.length) return opts;
    return ["binary_sensor", "automation", "switch", "input_boolean"].includes(domain) ? ["on", "off"] : null;
  };
  const label = (id, raw) => stateWord(states[id] ?? { entity_id: id }, raw, language);
  let shared = null;
  for (const id of ids) {
    const k = known(id);
    if (k === null) {
      shared = null;
      break;
    }
    shared = shared === null ? [...k] : shared.filter((x) => k.includes(x));
  }
  const options = (shared ?? []).map((raw) => ({ value: raw, label: [...new Set(ids.map((id) => label(id, raw)))].slice(0, 3).join(" / ") }));
  const units = new Set(ids.map((id) => states[id]?.attributes?.unit_of_measurement).filter(Boolean));
  const numeric = ids.length > 0 && ids.every((id) => !!states[id]?.attributes?.unit_of_measurement || (states[id] && Number.isFinite(Number(states[id].state))));
  const present = ids.filter((id) => states[id]);
  return { options, entity_ids: present, none_shared: Array.isArray(shared) && shared.length === 0, numeric, unit: units.size === 1 ? [...units][0] : null };
}

/** Home Assistant's own state translations (core binary_sensor and cover strings) the card asks hass for. */
const HA_STATE_WORDS = {
  en: { binary_sensor: { moisture: { on: "Wet", off: "Dry" }, door: { on: "Open", off: "Closed" }, _: { on: "On", off: "Off" } }, cover: { _: { closed: "Closed", open: "Open" } } },
  lt: { binary_sensor: { moisture: { on: "Šlapias", off: "Sausas" }, door: { on: "Atidaryta", off: "Uždaryta" }, _: { on: "Įjungta", off: "Išjungta" } }, cover: { _: { closed: "Uždaryta", open: "Atidaryta" } } },
  de: { binary_sensor: { moisture: { on: "Nass", off: "Trocken" }, door: { on: "Offen", off: "Geschlossen" }, _: { on: "An", off: "Aus" } }, cover: { _: { closed: "Geschlossen", open: "Offen" } } },
};

/** watches_ws._watch: the card's "watch_<id>" or the options' "<id>", either finds it. */
function customWatch(entries, id) {
  const raw = String(id).startsWith("watch_") ? String(id).slice("watch_".length) : String(id);
  for (const e of entries) for (const w of e.watches ?? []) if (w.id === raw && w.kind === "custom") return { e, w };
  return null;
}

/** The editor's view of a watch: its id as the card knows it ("watch_<id>"). */
function editedWatch(w, edited) {
  return { ...EDIT_DEFAULTS, ...(EDIT_WATCHES[w.id] ?? {}), ...(edited.get(w.id) ?? {}), id: statusId(w.id), name: edited.get(w.id)?.name ?? w.name };
}

/** watch_edit.check_watch: the settings as kept, and what is wrong ({field: code}). */
function checkWatch(f) {
  const errors = {};
  const num = (v) => {
    const n = Number(String(v ?? "").trim().replace(",", "."));
    return String(v ?? "").trim() !== "" && Number.isFinite(n) ? n : null;
  };
  const name = String(f.name ?? "").split(/\s+/).filter(Boolean).join(" ");
  if (!name) errors.name = "name_required";
  // QA 0.7.1: refused over 80, never cut and saved.
  else if (name.length > 80) errors.name = "too_long";
  const condition = String(f.condition ?? "");
  if (!EDIT_CHOICES.conditions.includes(condition)) errors.condition = "condition_invalid";
  const target = {};
  for (const k of ["entity_id", "device_id", "area_id", "label_id"]) {
    const list = [...new Set((f.target?.[k] ?? []).filter((x) => typeof x === "string" && x))];
    if (list.length) target[k] = list;
  }
  const integration = String(f.integration ?? "").trim();
  if (!Object.keys(target).length && !integration && condition !== "happens_by") errors.target = "target_required";
  // Review 0.7.1: over-long input is a field error (a state is at most 255 characters; an event type, a domain 64).
  for (const k of ["entity_id", "device_id", "area_id", "label_id"]) {
    const list = f.target?.[k] ?? [];
    if (list.length > 500) errors.target = "too_many";
    else if (list.some((x) => typeof x === "string" && x.length > 255)) errors.target = "too_long";
  }
  if (integration.length > 64) errors.integration = "too_long";
  let value = String(f.value ?? "").trim();
  const attribute = String(f.attribute ?? "").trim();
  if (condition === "above" || condition === "below") {
    if (!value) errors.value = "value_required";
    else if (num(value) === null) errors.value = "value_number";
  } else if ((condition === "state_is" || condition === "state_not") && !value) errors.value = "value_required";
  else if (condition === "attribute_is") {
    if (["latitude", "longitude", "gps_accuracy", "location", "address", "altitude"].includes(attribute.toLowerCase())) errors.attribute = "attribute_private";
    else if (!attribute) errors.attribute = "value_required";
  }
  if (value.length > 255) errors.value = "too_long";
  if (attribute.length > 255) errors.attribute = "too_long";
  const minutes = num(f.for_minutes ?? 0);
  if (minutes === null || minutes < 0 || minutes > 1440) errors.for_minutes = "for_minutes_range";
  const hours = num(f.stale_hours ?? 24);
  if (condition === "stale" && (hours === null || hours < 0.25 || hours > 720)) errors.stale_hours = "stale_hours_range";
  const deadline = String(f.deadline || "07:00").slice(0, 5);
  if (condition === "happens_by" && !/^([01]\d|2[0-3]):[0-5]\d$/.test(deadline)) errors.deadline = "deadline_invalid";
  const trigger = EDIT_CHOICES.triggers.includes(f.trigger) ? f.trigger : "state";
  let eventType = String(f.event_type ?? "").trim();
  if (condition === "happens_by") {
    if (trigger === "event") {
      value = "";
      delete errors.value;
      if (!eventType) errors.event_type = "event_type_required";
      else if (eventType.length > 64) errors.event_type = "too_long";
    } else {
      eventType = "";
      if (trigger === "automation") {
        value = "";
        delete errors.value;
      }
    }
  }
  const severity = String(f.severity || "warning");
  if (!EDIT_CHOICES.severities.includes(severity)) errors.severity = "severity_invalid";
  const gone = String(f.gone_action || "default");
  if (!EDIT_CHOICES.gone_actions.includes(gone)) errors.gone_action = "gone_action_invalid";
  const watch = {
    id: f.id,
    name,
    target,
    integration,
    condition,
    value,
    attribute,
    for_minutes: minutes ?? 0,
    stale_hours: hours ?? 24,
    stale_basis: EDIT_CHOICES.stale_bases.includes(f.stale_basis) ? f.stale_basis : "last_reported",
    deadline,
    trigger,
    event_type: eventType,
    severity,
    gone_action: gone,
  };
  return { watch, errors };
}

/* ------------------------------------------------------------------ */
/* 0.7: the machine Home Assistant runs on (the integration's websocket.py `host` and its sensors). */

const GIB = 1024 ** 3;
const HOST_SENSORS = {
  host_cpu: "sensor.home_assistant_host_cpu",
  host_memory: "sensor.home_assistant_host_memory",
  host_disk: "sensor.home_assistant_host_disk",
  host_disk_free: "sensor.home_assistant_host_free_disk_space",
  host_database: "sensor.home_assistant_host_database_size",
};

/** ok: all within limits; disk: 92 % full (a problem); cpu: 96 % for 6 min (past it, not long enough);
 *  none: no source (no tile); off: switched off; denied: Home Assistant can't read them; container: psutil.
 *  Any of them with "-local" (disk-local): not one of the home's checks in WatchFor. */
export function hostFor(hostKind) {
  // "-local": WatchFor doesn't take it as a check (an older server): the card's own information only.
  const local = hostKind.endsWith("-local");
  const kind = hostKind.replace(/-local$/, "");
  const t = now();
  const disk = kind === "disk";
  const cpu = kind === "cpu" ? 96.2 : 12.4;
  const base = {
    source: "supervisor",
    unavailable: null,
    enabled: kind !== "off",
    status: kind === "off" ? "paused" : disk ? "problem" : kind === "denied" ? "unknown" : "ok",
    installation: "Home Assistant OS",
    hardware_page: "/config/hardware",
    limits: { cpu_pct: 90, cpu_for_s: 900, mem_pct: 90, mem_for_s: 900, disk_pct: 90, disk_free_min_bytes: 2 * GIB, db_max_bytes: null },
    verdicts: { host_cpu: kind === "cpu" ? "over" : "ok", host_memory: "ok", host_disk: disk ? "problem" : "ok" },
    over_since: kind === "cpu" ? { host_cpu: iso(t - 6 * 60_000) } : disk ? { host_disk: iso(t - 42 * 60_000) } : {},
    reading: {
      cpu_pct: cpu,
      mem_pct: disk ? 44.1 : 41.3,
      disk_pct: disk ? 92.3 : 63.2,
      disk_free_bytes: Math.round((disk ? 2.4 : 11.4) * GIB),
      disk_total_bytes: 31 * GIB,
      mem_used_bytes: Math.round((disk ? 3.53 : 3.3) * GIB),
      mem_total_bytes: 8 * GIB,
      db_bytes: Math.round(1.2 * GIB),
      sampled_at: iso(t - 40_000),
    },
    sensors: { ...HOST_SENSORS },
    // One of the home's checks in WatchFor (Home health counts it); never while off.
    check: !local && kind !== "off",
  };
  if (kind === "none") return { source: null, unavailable: "no_source", enabled: true, status: null, installation: "Home Assistant Core", hardware_page: null, limits: base.limits, verdicts: {}, over_since: {}, reading: null, sensors: {}, check: false };
  if (kind === "denied") return { ...base, unavailable: "permission", verdicts: {}, reading: null };
  // QA 0.7.1: ?host=first, just set up (or Home Assistant just started): no reading yet, nothing stops one.
  if (kind === "first") return { ...base, status: "unknown", verdicts: {}, over_since: {}, reading: null, sensors: {} };
  // QA 2: ?host=db, the database over its 1 GB limit (the dialog marks it as the disk).
  if (kind === "db") return { ...base, status: "problem", limits: { ...base.limits, db_max_bytes: GIB }, verdicts: { ...base.verdicts, host_database: "problem" } };
  // QA batch 8: ?host=smalldb, a database under a gigabyte (a fresh install: 38 MiB) — "under 1 GB", never "0 GB".
  if (kind === "smalldb") return { ...base, reading: { ...base.reading, db_bytes: 38 * 1024 ** 2 } };
  // Container or Core: psutil, no Hardware page to open.
  if (kind === "container") return { ...base, source: "psutil", installation: "Home Assistant Container", hardware_page: null };
  return base;
}

export function hostSettingsFor(kind, host) {
  const l = host?.limits ?? {};
  return {
    enabled: host?.enabled !== false,
    available: kind !== "none",
    unavailable: host?.unavailable ?? null,
    cpu_pct: l.cpu_pct ?? 90,
    cpu_for_min: Math.round((l.cpu_for_s ?? 900) / 60),
    mem_pct: l.mem_pct ?? 90,
    mem_for_min: Math.round((l.mem_for_s ?? 900) / 60),
    disk_pct: l.disk_pct ?? 90,
    disk_free_min_gb: Math.round((l.disk_free_min_bytes ?? 2 * GIB) / GIB),
    db_max_gb: l.db_max_bytes ? Math.round(l.db_max_bytes / GIB) : null,
    db_bytes: host?.reading?.db_bytes ?? null,
  };
}

/** The sensors as Home Assistant shows them (free space in GiB, the database in MiB). */
export function hostSensorStates(host) {
  const r = host?.reading;
  if (!r) return {};
  const st = (id, state, unit, extra = {}) => ({ entity_id: id, state: String(state), attributes: { unit_of_measurement: unit, state_class: "measurement", ...extra } });
  return {
    [HOST_SENSORS.host_cpu]: st(HOST_SENSORS.host_cpu, r.cpu_pct, "%"),
    [HOST_SENSORS.host_memory]: st(HOST_SENSORS.host_memory, r.mem_pct, "%", { total_bytes: r.mem_total_bytes }),
    [HOST_SENSORS.host_disk]: st(HOST_SENSORS.host_disk, r.disk_pct, "%", { total_bytes: r.disk_total_bytes }),
    [HOST_SENSORS.host_disk_free]: st(HOST_SENSORS.host_disk_free, (r.disk_free_bytes / GIB).toFixed(2), "GiB"),
    [HOST_SENSORS.host_database]: st(HOST_SENSORS.host_database, (r.db_bytes / 1024 ** 2).toFixed(1), "MiB"),
  };
}

/** 24 hours of 5-minute buckets: a calm CPU with one peak, a flat memory, a disk that fills slowly. */
export function hostStats(ids, kind) {
  const t = now();
  const start = Math.floor((t - 86_400_000) / 300_000) * 300_000;
  const out = {};
  for (const id of ids ?? []) {
    const r = rng(hash(id));
    const rows = [];
    for (let i = 0; i < 288; i++) {
      const at = start + i * 300_000;
      let mean;
      if (id.endsWith("_cpu")) mean = 9 + r() * 6 + (i > 170 && i < 176 ? 22 : 0) + (kind === "cpu" && i > 280 ? 80 : 0);
      else if (id.endsWith("_memory")) mean = 40 + r() * 2.5;
      else mean = (kind === "disk" ? 88 : 62) + (i / 288) * (kind === "disk" ? 4.3 : 1.2) + r() * 0.2;
      mean = Math.min(99.5, mean);
      rows.push({ start: at, end: at + 300_000, mean: +mean.toFixed(1), max: +(mean + r() * 3).toFixed(1) });
    }
    out[id] = rows;
  }
  return out;
}

// 0.7.1: WatchFor servers with their charts (?servers=1): a bursty CPU (edge-eu-1, a 40-minute gap after an agent
// restart), a disk near full (home-nas), an offline box (its last values), an older agent that doesn't send memory
// (pi-garage, 0.6.1), and one whose first read fails (staging-2: "Try again" reads it). ?serversdenied=1: every read
// is refused ("Administrators only" set while the panel was open). Each bucket carries its highest sample, as WatchFor
// sends it since www #604 (home-nas: a 30-second CPU spike to 88 % 9 hours ago that its 5-minute average hides);
// ?oldserver=1: a WatchFor from before, averages only.
// QA r6, ?newservers=1 adds two new servers: fresh-vm (its first reading 2 hours ago, a flat /boot) and just-added
// (20 minutes ago: one 7-day bucket). WatchFor buckets them as it does: 5 minutes for 24 hours, hourly rollups for 7 days.
const DASH_HOSTS = "https://watchfor.io/dashboard/organization/hosts/";
export function serverHosts(t = now(), fresh = false) {
  const H = (id, name, status, cpu, mem, disk, seenMin, extra = {}) => ({
    id, name, status, cpu_pct: cpu, mem_pct: mem, disk_pct: disk, last_seen_at: iso(t - seenMin * 60_000),
    entity_id: `binary_sensor.watchfor_${id.replace(/-/g, "_")}_online`, device_id: `dev-${id}`, triggers: ["offline", "online"], dashboard_url: `${DASH_HOSTS}${id}`, ...extra,
  });
  return [
    H("edge-1", "edge-eu-1", "online", 11, 27, 33, 0.5),
    H("nas", "home-nas", "online", 4, 41, 94, 0.4),
    H("backup", "backup-box", "offline", null, null, null, 187),
    H("pi", "pi-garage", "online", 23, null, 58, 0.7),
    H("staging", "staging-2", "online", 6, 35, 47, 0.6),
    ...(fresh ? [H("fresh", "fresh-vm", "online", 14, 38, 41, 0.4), H("newest", "just-added", "online", 90, 65, 66, 0.3)] : []),
  ];
}
const SERVER_AGENT = { "edge-1": "0.9.2", nas: "0.9.2", backup: "0.9.0", pi: "0.6.1", staging: "0.9.2", fresh: "0.9.2", newest: "0.9.2" };
// ?scenario=big's servers (node-01…): a current agent each (0.7.3, the budget suite opens one).
for (let i = 0; i < 24; i++) SERVER_AGENT[`h-${i}`] = "0.9.2";
// The new servers' first reading, seconds before now (never on a bucket's start, as in QA r6: 13:19 in the 13:15 one).
export const NEW_SERVER_FIRST_S = { fresh: 7200, newest: 1200 };
function newServerMetrics(hostId, range, t) {
  const to = Math.floor(t / 1000);
  const firstSample = to - NEW_SERVER_FIRST_S[hostId];
  // 24 h: 5-minute buckets; 7 d: WatchFor's hourly rollups (its 30-minute step leaves the half hours empty).
  const width = range === "7d" ? 3600 : 300;
  const r = rng(hash(`${hostId}|${range}|new`));
  const rows = { cpu: [], iowait: [], load: [], mem: [], swap: [], rx: [], tx: [], root: [], boot: [] };
  for (let at = Math.floor(firstSample / width) * width, i = 0; at < to; at += width, i++) {
    // just-added: one 7-day bucket (its first hour).
    if (hostId === "newest" && range === "7d" && i > 0) break;
    const P = (v, hi, digits = 2) => [at, +v.toFixed(digits), +Math.max(v, hi).toFixed(digits)];
    const cpu = hostId === "newest" ? 88 + r() * 3 : 9 + r() * 6 + (i === 9 ? 40 : 0);
    rows.cpu.push(P(cpu, hostId === "newest" ? 99 : cpu * 1.2 + 2));
    const io = 0.3 + r();
    rows.iowait.push(P(io, io * 1.5));
    const load = 0.2 + r() * 0.3;
    rows.load.push(P(load, load * 1.3));
    const mem = (hostId === "newest" ? 64 : 37) + r() * 1.5;
    rows.mem.push(P(mem, mem + 0.4));
    rows.swap.push(P(0, 0, 0));
    const rx = 120_000 + r() * 60_000;
    rows.rx.push(P(rx, rx * 2, 0));
    const tx = 30_000 + r() * 20_000;
    rows.tx.push(P(tx, tx * 1.7, 0));
    const root = (hostId === "newest" ? 66 : 40.5 + i * 0.02) + r() * 0.1;
    rows.root.push(P(root, root + 0.05));
    rows.boot.push(P(8, 8));
  }
  return {
    host_id: hostId,
    range,
    step_s: range === "7d" ? 1800 : 300,
    from: iso((to - (range === "7d" ? 7 * 86_400 : 86_400)) * 1000),
    to: iso(to * 1000),
    agent_version: SERVER_AGENT[hostId],
    url: `${DASH_HOSTS}${hostId}`,
    series: {
      cpu: rows.cpu,
      iowait: rows.iowait,
      load: rows.load,
      mem: rows.mem,
      swap: rows.swap,
      net_rx: rows.rx,
      net_tx: rows.tx,
      disks: [
        { mount: "/", points: rows.root },
        { mount: "/boot", points: rows.boot },
      ],
    },
  };
}
const serverReads = new Map();
export function serverMetrics(hostId, range, t = now(), oldServer = false) {
  if (hostId in NEW_SERVER_FIRST_S) return newServerMetrics(hostId, range, t);
  const step = range === "7d" ? 1800 : 300;
  const span = range === "7d" ? 7 * 86_400 : 86_400;
  const to = Math.floor(t / 1000);
  const first = Math.ceil((to - span) / step) * step;
  const r = rng(hash(`${hostId}|${range}`));
  // backup-box went offline 3 h 7 min ago: nothing after.
  const end = hostId === "backup" ? to - 187 * 60 : to;
  const rows = { cpu: [], iowait: [], load: [], mem: [], swap: [], rx: [], tx: [], root: [], media: [], boot: [] };
  let i = 0;
  for (let at = first; at < end; at += step, i++) {
    const age = (to - at) / 3600; // hours ago
    // edge-eu-1: an agent restart 6 h ago left 40 minutes without data.
    if (hostId === "edge-1" && range === "24h" && age > 5.5 && age < 6.2) continue;
    const burst = hostId === "edge-1" ? (Math.abs(age - 3.1) < 0.09 ? 86 : Math.abs(age - 11.4) < 0.13 ? 53 : Math.abs(age - 19.8) < 0.06 ? 67 : 0) : 0;
    const base = { "edge-1": 9, nas: 3, backup: 18, pi: 21, staging: 5 }[hostId] ?? 10;
    // [t, average, highest sample] (an older WatchFor: [t, average]).
    const P = (v, hi, digits = 2) => (oldServer ? [at, +v.toFixed(digits)] : [at, +v.toFixed(digits), +Math.max(v, hi).toFixed(digits)]);
    const cpu = Math.min(99.4, base + r() * 5 + burst + (range === "7d" && hostId === "edge-1" && i % 97 === 40 ? 70 : 0));
    // The bucket nearest 9 hours ago (half a bucket either side: always exactly one in 24 hours).
    const spike = hostId === "nas" && (range === "7d" ? Math.abs(age - 9) < 0.04 : Math.abs(to - at - 9 * 3600) <= 150) ? 88 : 0;
    rows.cpu.push(P(cpu, Math.min(100, spike || cpu * 1.15 + 2)));
    const io = 0.4 + r() * 1.2 + (burst ? burst / 10 : 0);
    rows.iowait.push(P(io, io * 1.6));
    const load = 0.15 + r() * 0.35 + burst / 26;
    rows.load.push(P(load, load * 1.3));
    const mem = { "edge-1": 26, nas: 40, backup: 55, pi: 0, staging: 34 }[hostId] + r() * 2.5;
    rows.mem.push(P(mem, mem + 0.6));
    rows.swap.push(P(hostId === "nas" ? 125_829_120 : 0, hostId === "nas" ? 125_829_120 : 0, 0));
    const rx = 180_000 + r() * 90_000 + burst * 140_000;
    rows.rx.push(P(rx, rx * 2.2, 0));
    const tx = 40_000 + r() * 30_000 + burst * 9_000;
    rows.tx.push(P(tx, tx * 1.8, 0));
    const climb = (span - (to - at)) / span;
    const root = { "edge-1": 33, nas: 91.2 + climb * 3.3, backup: 48, pi: 58, staging: 47 }[hostId] + r() * 0.15;
    rows.root.push(P(root, root + 0.05));
    rows.media.push(P(61 + r() * 0.2, 61.3));
    rows.boot.push(P(22.4, 22.4));
  }
  const old = hostId === "pi";
  const disks = [{ mount: "/", points: rows.root }];
  if (hostId === "nas") disks.unshift({ mount: "/boot", points: rows.boot }, { mount: "/srv/media", points: rows.media });
  return {
    host_id: hostId,
    range,
    step_s: step,
    from: iso((to - span) * 1000),
    to: iso(to * 1000),
    agent_version: SERVER_AGENT[hostId] ?? null,
    url: `${DASH_HOSTS}${hostId}`,
    series: {
      cpu: rows.cpu,
      iowait: old ? null : rows.iowait,
      load: old || hostId === "backup" ? null : rows.load,
      mem: old ? null : rows.mem,
      swap: old ? null : rows.swap,
      net_rx: old || hostId === "backup" ? null : rows.rx,
      net_tx: old || hostId === "backup" ? null : rows.tx,
      disks,
    },
  };
}
export function serverMetricsCall(msg, qs) {
  if (qs.get("serversdenied") === "1") return Promise.reject({ code: "unauthorized", message: "Only Home Assistant administrators can see this organization's WatchFor monitors, hosts and incidents here." });
  const key = `${msg.host_id}|${msg.range ?? "24h"}`;
  const n = (serverReads.get(key) ?? 0) + 1;
  serverReads.set(key, n);
  if (msg.host_id === "staging" && n === 1) return new Promise((res) => setTimeout(() => res({ host_id: msg.host_id, range: msg.range ?? "24h", error: "unavailable" }), 120));
  if (!SERVER_AGENT[msg.host_id]) return Promise.reject({ code: "not_found", message: "Unknown host" });
  return new Promise((res) => setTimeout(() => res(serverMetrics(msg.host_id, msg.range ?? "24h", now(), qs.get("oldserver") === "1")), 180));
}
