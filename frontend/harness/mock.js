// Mock Home Assistant runtime for the harness: ha-card, a fake `hass` with a fake websocket, demo data.
// Demo names are invented (no real customers).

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
    // The heartbeat behind the "Garage battery" watch (folds into the watch row in the card).
    mon({
      id: "hb-garage",
      name: "Maple Street · Garage battery",
      type: "heartbeat",
      target: "/p/demo-token",
      status: "down",
      response_time_ms: 0,
      uptime_pct_30d: 99.2,
      tags: ["home-assistant"],
      open_incident: { id: 4823, title: "Garage battery: run failed", started_at: iso(t - 9 * MIN), acknowledged: false },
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
    { id: "w-online", name: "This Home Assistant is online", kind: "preset", state: "ok", reason: null, monitor_id: "hb-online" },
    { id: "w-backups", name: "Backups", kind: "preset", state: "ok", reason: null, monitor_id: "hb-backups" },
    { id: "w-devices", name: "Device health", kind: "preset", state: "ok", reason: null, monitor_id: "hb-devices" },
    { id: "w-system", name: "System health", kind: "preset", state: "ok", reason: null, monitor_id: "hb-system" },
    { id: "w-garage", name: "Garage battery", kind: "custom", state: "failing", reason: "Garage door sensor battery at 12 % (alert below 20 %)", monitor_id: "hb-garage" },
  ];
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
  const open = monitors.filter((m) => m.open_incident).length;
  return [{ entry_id: "entry_demo", organization: ORG, updated_at: iso(t - 35_000), open_incidents: open, monitors, hosts, watches }];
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
  return { monitor_id: monitorId, range, uptime_pct: range === "30d" ? 99.9 : 99.95, bucket_seconds: range === "30d" ? null : 720, points, bars };
}

/* ------------------------------------------------------------------ */
/* Fake hass */
export function createHass({ scenario = "demo", dark = false, language = "en", admin = true, pushMs = 15000, count = 500, rateLimit = false } = {}) {
  let budget = [];
  const state = { subs: 0, pushes: 0, callWS: 0, history: 0, services: [] };
  let entries = scenario === "big" ? bigEntries(count) : demoEntries(scenario);
  const payload = () => ({ entries });
  const listeners = new Set();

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
      if (msg.type === "watchfor/status") return Promise.resolve(payload());
      if (msg.type === "watchfor/history") {
        state.history++;
        if (rateLimit) {
          const tNow = now();
          budget = budget.filter((x) => tNow - x < 60_000);
          if (budget.length >= 10) return Promise.resolve({ monitor_id: msg.monitor_id, range: msg.range, error: "rate_limited", retry_after: Math.ceil((60_000 - (tNow - budget[0])) / 1000) });
          budget.push(tNow);
        }
        return new Promise((res) => setTimeout(() => res(demoHistory(msg.monitor_id, msg.range || "24h")), 60));
      }
      return unknown();
    },
    callService(domain, service, data) {
      state.services.push({ domain, service, data });
      if (domain === "watchfor" && service === "acknowledge_incident") {
        for (const e of entries) for (const m of e.monitors) if (m.open_incident && String(m.open_incident.id) === String(data.incident_id)) m.open_incident.acknowledged = true;
        entries = JSON.parse(JSON.stringify(entries));
        setTimeout(() => listeners.forEach((l) => l()), 400);
      }
      return new Promise((res) => setTimeout(res, 300));
    },
    user: { is_admin: admin, name: "Demo" },
    locale: { language, number_format: "language", time_format: "24" },
    language,
    states: {},
    entities: {},
    themes: { darkMode: dark },
    hassUrl: (p = "") => p,
  };
  for (const e of entries) {
    for (const m of e.monitors) if (m.entity_id) {
      hass.states[m.entity_id] = { entity_id: m.entity_id, state: m.status === "down" ? "on" : "off", attributes: { friendly_name: m.name } };
      hass.entities[m.entity_id] = { platform: "watchfor", device_id: `dev-${m.id}` };
    }
  }
  return { hass, state, push: () => { mutate(); listeners.forEach((l) => l()); } };
}
