// Harness: mounts the WatchFor cards with a mock `hass`. Query: ?view=overview|layouts|states|big|tiles|strategy&theme=light|dark&lang=en|lt
import "./ha-icon.js";
import "../watchfor-card.js";
import { createHass } from "./mock.js";
import { statusId } from "./real-shapes.js";

const q = new URLSearchParams(location.search);
const view = q.get("view") || "overview";
const dark = q.get("theme") === "dark";
const lang = q.get("lang") || "en";
const pushMs = Number(q.get("push") ?? 15000);
document.documentElement.dataset.theme = dark ? "dark" : "light";
document.getElementById("sub").textContent = `harness · ${view} · ${dark ? "dark" : "light"} · ${lang}`;

const root = document.getElementById("view");
const toastEl = document.getElementById("toast");
let toastTimer;
function showToast(msg) {
  toastEl.textContent = msg;
  toastEl.style.display = "block";
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (toastEl.style.display = "none"), 2500);
}
document.addEventListener("hass-notification", (e) => showToast(e.detail.message));
document.addEventListener("hass-more-info", (e) => showToast(`more-info → ${e.detail.entityId}`));
if (new URLSearchParams(location.search).get("noeditor") !== "1") document.addEventListener("hass-automation-editor", (e) => { window.__automations = [...(window.__automations ?? []), e.detail]; history.pushState(null, "", "/config/automation/edit/new"); showToast(`automation editor ← ${e.detail.data.alias}`); });

const hassCache = new Map();
function hassFor(scenario, opts = {}) {
  const key = `${scenario}|${opts.language ?? lang}|${opts.admin ?? true}`;
  if (!hassCache.has(key)) hassCache.set(key, createHass({ scenario, dark, language: opts.language ?? lang, admin: opts.admin ?? true, pushMs, count: Number(q.get("count") || 500), rateLimit: q.get("ratelimit") === "1", variant: q.get("variant") || "" }));
  return hassCache.get(key);
}

function card(type, config, scenario = "demo", opts) {
  const el = document.createElement(type);
  // ?search=1: the status cards show their search field too (its placeholder is checked for fit).
  el.setConfig({ type: `custom:${type}`, ...config, ...(type === "watchfor-status-card" && q.get("search") === "1" ? { show_search: true } : {}) });
  el.hass = hassFor(scenario, opts).hass;
  return el;
}
const status = (config, scenario, opts) => card("watchfor-status-card", config, scenario, opts);
const tile = (config, scenario, opts) => card("watchfor-monitor-card", config, scenario, opts);
function col(children, cls = "") {
  const c = document.createElement("div");
  c.className = `col ${cls}`;
  for (const ch of children) c.append(ch);
  return c;
}
function heading(text) {
  const h = document.createElement("h2");
  h.className = "heading";
  h.textContent = text;
  return h;
}
function grid(children, cls = "") {
  const g = document.createElement("div");
  g.className = `tiles ${cls}`;
  for (const ch of children) g.append(ch);
  return g;
}

// HA-like chrome (sidebar + toolbar with view tabs) so v2 screenshots show real proportions.
function haChrome(active, tabs) {
  document.body.classList.add("ha-chrome");
  // ?sidebar=0: Home Assistant's sidebar "always hidden" (the view gets the window's whole width).
  if (q.get("sidebar") === "0") document.body.classList.add("no-sidebar");
  const side = document.createElement("nav");
  side.className = "ha-sidebar";
  side.setAttribute("aria-hidden", "true");
  side.innerHTML = `<div class="ha-brand">Home Assistant</div>` +
    [["mdi:view-dashboard", "Overview"], ["mdi:map", "Map"], ["mdi:lightning-bolt", "Energy"], ["mdi:pulse", "WatchFor", true], ["mdi:format-list-bulleted", "Activity"], ["mdi:chart-box", "History"], ["mdi:play-box-multiple", "Media"]]
      .map(([i, n, on]) => `<div class="ha-item${on ? " on" : ""}"><ha-icon icon="${i}"></ha-icon><span>${n}</span></div>`).join("") +
    `<div class="ha-spacer"></div><div class="ha-item"><ha-icon icon="mdi:cog"></ha-icon><span>Settings</span></div><div class="ha-item"><span class="ha-avatar">D</span><span>Demo</span></div>`;
  document.body.prepend(side);
  for (const el of side.querySelectorAll("ha-icon")) el.icon = el.getAttribute("icon");
  const bar = document.querySelector(".toolbar");
  bar.innerHTML = `<span class="ha-title">WatchFor</span><div class="ha-tabs">${tabs.map((t, i) => `<span class="ha-tab${i === active ? " on" : ""}">${t}</span>`).join("")}</div>`;
}

async function renderStrategy(viewIdx) {
  const Strategy = customElements.get("ll-strategy-dashboard-watchfor");
  const { hass } = hassFor(q.get("scenario") || "owner", { admin: q.get("admin") !== "0" });
  await new Promise((r) => setTimeout(r, 80));
  const cfg = await Strategy.generate({ type: "custom:watchfor" }, hass);
  // The Certificates tab stays once it was generated, even if every certificate monitor is later deleted.
  const view = cfg.views[viewIdx] ?? { title: "Certificates & domains", sections: [{ cards: [{ type: "custom:watchfor-panel-card", part: "certificates" }] }] };
  haChrome(viewIdx, [...cfg.views.map((v) => v.title), ...(cfg.views[viewIdx] ? [] : [view.title])]);
  root.className = q.get("wide") === "1" ? "sections-view wide" : "sections-view";
  const mount = (view) => {
    for (const section of view.sections) {
      for (const cc of section.cards) {
        const el = document.createElement(cc.type.replace("custom:", ""));
        el.setConfig(cc);
        el.hass = hass;
        root.append(el);
      }
    }
  };
  mount(view);
  window.__strategyConfig = cfg;
  // As Home Assistant's dashboard panel (2026.12): every change hands it a new hass; it asks the strategy's
  // shouldRegenerate (2026.7+), else compares its registry dependencies (?nohook=1: an HA without the hook), and 200 ms
  // later builds every card anew, an open dialog in one of them gone with it.
  let regen;
  globalThis.__hassChanged = (patch) => {
    const old = { ...hass };
    Object.assign(hass, patch);
    window.__hassChecks = (window.__hassChecks ?? 0) + 1;
    const again = Strategy.shouldRegenerate && q.get("nohook") !== "1"
      ? Strategy.shouldRegenerate({ type: "custom:watchfor" }, old, hass)
      : Strategy.registryDependencies.some((k) => old[k] !== hass[k]);
    for (const el of root.children) el.hass = hass;
    if (!again) return;
    clearTimeout(regen);
    regen = setTimeout(async () => {
      const next = await Strategy.generate({ type: "custom:watchfor" }, hass);
      window.__regenerated = (window.__regenerated ?? 0) + 1;
      root.replaceChildren();
      mount(next.views[viewIdx] ?? view);
      window.__strategyConfig = next;
    }, 200);
  };
  // An entity renamed or added anywhere in Home Assistant (this panel, another tab, an integration).
  globalThis.__registryChanged = () => {
    window.__registryChanges = (window.__registryChanges ?? 0) + 1;
    globalThis.__hassChanged({ entities: { ...hass.entities } });
  };
}

const views = {
  async v2() {
    await renderStrategy(0);
  },
  async v2certs() {
    await renderStrategy(1);
  },
  // ?view=status: the status card on the requested scenario and variant (default owner), as on a home's dashboard.
  status() {
    document.getElementById("viewtitle").textContent = "Status card";
    const sc = q.get("scenario") || "owner";
    root.append(
      col([status({ title: "WatchFor" }, sc)]),
      col([status({ title: lang === "lt" ? "Namų būklė" : "Home health", show: ["watches"], show_header: false }, sc)]),
    );
  },
  overview() {
    document.getElementById("viewtitle").textContent = "Home";
    root.append(
      col([status({ title: "WatchFor" })]),
      col([
        heading(lang === "lt" ? "Svetainės ir API" : "Websites & APIs"),
        grid([
          tile({ monitor_id: "website", image: "/local/house.svg" }),
          tile({ monitor_id: "shop-api" }),
          tile({ monitor_id: "booking" }),
          tile({ monitor_id: "mail" }),
        ]),
        status({ title: lang === "lt" ? "Serveriai" : "Servers", show: ["hosts"], show_header: false }),
      ]),
      col([
        status({ title: lang === "lt" ? "Namų būklė" : "Home health", show: ["watches"], show_header: false }),
        status({ title: lang === "lt" ? "Visi monitoriai" : "All monitors", show: ["monitors"], layout: "compact", show_header: false }),
      ]),
    );
  },
  layouts() {
    document.getElementById("viewtitle").textContent = "Layouts";
    root.append(
      col([status({ title: "List + sparklines", show_sparklines: true }, "incident")]),
      col([status({ title: "Grid", layout: "grid" }, "incident")]),
      col([status({ title: "Compact", layout: "compact" }, "incident"), status({ title: "Problems only", status_filter: "problems" }, "incident")]),
    );
  },
  states() {
    document.getElementById("viewtitle").textContent = "States";
    root.append(
      col([status({ title: "WatchFor" }, "allgood"), status({ title: "Problems only", status_filter: "problems", show: ["monitors"] }, "allgood")]),
      col([status({ title: "WatchFor" }, "notsetup"), status({ title: "Shop" }, "empty"), status({ title: "Tagged", show: ["monitors"], tags: ["nothing-has-this"] })]),
      col([status({ title: "Loading" }, "loading"), status({ title: "Error" }, "error"), status({ title: "Not an admin" }, "incident", { admin: false })]),
    );
  },
  big() {
    document.getElementById("viewtitle").textContent = "Large organization";
    root.append(
      col([status({ title: "Fleet (500 monitors)" }, "big")]),
      col([status({ title: "Grid", layout: "grid", show: ["monitors"] }, "big")]),
      col([status({ title: "Compact", layout: "compact" }, "big")]),
    );
  },
  tiles() {
    document.getElementById("viewtitle").textContent = "Monitor tiles";
    root.append(
      col([tile({ monitor_id: "website", image: "/local/house.svg" }), tile({ monitor_id: "booking" }, "incident")]),
      col([tile({ monitor_id: "shop-api" }), tile({ monitor_id: "router", name: "Office internet", icon: "mdi:router-wireless" })]),
      col([tile({ monitor_id: "portal", tap_action: "open-watchfor" }), tile({ monitor_id: "does-not-exist" }), tile({})]),
    );
  },
  async strategy() {
    document.getElementById("viewtitle").textContent = "WatchFor dashboard (strategy)";
    const Strategy = customElements.get("ll-strategy-dashboard-watchfor");
    const { hass } = hassFor(q.get("scenario") || "demo");
    const cfg = await Strategy.generate({ type: "custom:watchfor" }, hass);
    root.style.gridTemplateColumns = "repeat(3, minmax(0, 1fr))";
    for (const section of cfg.views[0].sections) {
      const c = col([], section.column_span === 2 ? "span2" : "");
      const tilesBox = grid([], section.column_span === 2 ? "three" : "");
      for (const cc of section.cards) {
        if (cc.type === "heading") c.append(heading(cc.heading));
        else if (cc.type === "custom:watchfor-monitor-card") tilesBox.append(tile(cc, q.get("scenario") || "demo"));
        else c.append(status(cc, q.get("scenario") || "demo"));
      }
      if (tilesBox.children.length) c.append(tilesBox);
      root.append(c);
    }
    window.__strategyConfig = cfg;
  },
};

await views[view]?.();
// statusId: a watch of your own's status id ("watch_<12 hex>", real-shapes.js), for checks that run in the page.
window.__wf = { hassCache, ready: true, statusId };
