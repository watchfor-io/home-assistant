// Memory / CPU soak: 500 monitors + 24 hosts, three cards on one connection, 2 hours of simulated time
// (Playwright fake clock): websocket push every 15 s, card ticker every 30 s, `hass` replaced 10×/s,
// fold expand/collapse + "show more", and a view switch (cards detached/re-attached) every 10 minutes.
// Prints heap (after forced GC), DOM nodes, listeners, subscription count and render timings.
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const MINUTES = Number(process.env.SOAK_MINUTES || 120);
const STEP_MIN = 10;
const server = await serve(0);
const V2 = process.env.SOAK_VIEW === "v2";
const url = `http://127.0.0.1:${server.address().port}/harness/index.html?view=${V2 ? "v2&scenario=big" : "big"}&push=15000&count=500`;
const CARD = V2 ? "watchfor-panel-card" : "watchfor-status-card";
const browser = await chromium.launch({ args: ["--js-flags=--expose-gc"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
await page.clock.install({ time: Date.now() });
const cdp = await page.context().newCDPSession(page);
await cdp.send("Performance.enable");

async function sample(label) {
  await cdp.send("HeapProfiler.collectGarbage");
  await cdp.send("HeapProfiler.collectGarbage");
  const heap = await cdp.send("Runtime.getHeapUsage");
  const { metrics } = await cdp.send("Performance.getMetrics");
  const m = Object.fromEntries(metrics.map((x) => [x.name, x.value]));
  const subs = await page.evaluate(() => [...window.__wf.hassCache.values()].reduce((n, h) => n + h.state.subs, 0));
  const pushes = await page.evaluate(() => [...window.__wf.hassCache.values()].reduce((n, h) => n + h.state.pushes, 0));
  const row = { label, heapMB: +(heap.usedSize / 1048576).toFixed(2), nodes: m.Nodes, listeners: m.JSEventListeners, subs, pushes };
  console.log(JSON.stringify(row));
  return row;
}

const t0 = Date.now();
await page.goto(url);
await page.waitForFunction(() => window.__wf?.ready === true);
await page.clock.runFor(1000);
const firstRender = await page.evaluate(async (CARD) => {
  const cards = [...document.querySelectorAll(CARD)];
  await Promise.all(cards.map((c) => c.updateComplete));
  return cards.map((c) => c.shadowRoot.querySelectorAll("li").length);
}, CARD);
console.log("rows rendered per card (of 524 items):", firstRender.join(", "), `· page ready in ${Date.now() - t0} ms (wall)`);

// Cost of one websocket push with 500 monitors (all three cards re-render).
const pushCost = await page.evaluate(async (CARD) => {
  const h = [...window.__wf.hassCache.values()][0];
  const cards = [...document.querySelectorAll(CARD)];
  const runs = [];
  for (let i = 0; i < 20; i++) {
    const t = performance.now();
    h.push();
    await Promise.all(cards.map((c) => c.updateComplete));
    runs.push(performance.now() - t);
  }
  runs.sort((a, b) => a - b);
  return { median: runs[10], p95: runs[18] };
}, CARD);
console.log(`push → re-render of 3 cards: median ${pushCost.median.toFixed(1)} ms, p95 ${pushCost.p95.toFixed(1)} ms`);

// Cost of HA replacing `hass` (happens on every entity state change in the house).
const hassCost = await page.evaluate(async (CARD) => {
  const h = [...window.__wf.hassCache.values()][0];
  const cards = [...document.querySelectorAll(CARD)];
  const t = performance.now();
  for (let i = 0; i < 10000; i++) {
    const next = { ...h.hass, states: { ...h.hass.states } };
    for (const c of cards) c.hass = next;
  }
  await Promise.all(cards.map((c) => c.updateComplete));
  return (performance.now() - t) / 10000;
}, CARD);
console.log(`hass replacement: ${(hassCost * 1000).toFixed(1)} µs per update for 3 cards (no re-render)`);

const rows = [await sample("t=0")];
for (let min = STEP_MIN; min <= MINUTES; min += STEP_MIN) {
  // 10 hass replacements per second for the whole step would be 6000 — do them in one go, then run the clock.
  await page.evaluate((CARD) => {
    const h = [...window.__wf.hassCache.values()][0];
    const cards = [...document.querySelectorAll(CARD)];
    for (let i = 0; i < 6000; i++) {
      const next = { ...h.hass, states: { ...h.hass.states } };
      for (const c of cards) c.hass = next;
    }
  }, CARD);
  // v2: search + KPI filter + a detail dialog every step.
  if (V2 && !process.env.SOAK_NO_UI) {
    await page.evaluate(async () => {
      const [hero, , monitors] = document.querySelectorAll("watchfor-panel-card");
      const input = hero.shadowRoot.querySelector("input");
      for (const q of ["store", "down", "ssl<14", ""]) {
        input.value = q;
        input.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
        await monitors.updateComplete;
      }
      const kpi = hero.shadowRoot.querySelector("button.kpi");
      kpi.click();
      await monitors.updateComplete;
      kpi.click();
      await monitors.updateComplete;
      monitors.shadowRoot.querySelector("button.mtile")?.click();
      await new Promise((r) => setTimeout(r, 0));
      monitors.shadowRoot.querySelector("watchfor-detail")?.close();
    });
  }
  // Exercise the UI: expand, page, collapse.
  if (!V2 && !process.env.SOAK_NO_UI) await page.evaluate(async () => {
    const card = document.querySelector("watchfor-status-card");
    const fold = card.shadowRoot.querySelector(".fold");
    fold?.click();
    await card.updateComplete;
    card.shadowRoot.querySelector(".more")?.click();
    await card.updateComplete;
    card.shadowRoot.querySelector(".fold")?.click();
    await card.updateComplete;
  });
  // View switch: detach every card, come back 3 s later (HA keeps the subscription alive in the grace period).
  if (!process.env.SOAK_NO_SWITCH) {
    await page.evaluate(() => {
      window.__parked = [...document.querySelectorAll(".col")].map((c) => [c, c.parentNode]);
      for (const [c] of window.__parked) c.remove();
    });
    await page.clock.runFor(3000);
    await page.evaluate(() => {
      for (const [c, p] of window.__parked) p.append(c);
      window.__parked = null;
    });
  }
  await page.clock.runFor(STEP_MIN * 60_000 - 3000);
  rows.push(await sample(`t=${min}min`));
}

// Leave the dashboard: every card detached → subscription must close after the grace period, timers stop.
await page.evaluate(() => document.getElementById("view").replaceChildren());
await page.clock.runFor(15_000);
const after = await sample("detached+15s");
const pushesBefore = after.pushes;
await page.clock.runFor(10 * 60_000);
const idle = await sample("detached+10min");

const first = rows[0];
const last = rows[rows.length - 1];
console.log("\nSUMMARY");
console.log(`heap: ${first.heapMB} MB at start → ${last.heapMB} MB after ${MINUTES} simulated minutes (Δ ${(last.heapMB - first.heapMB).toFixed(2)} MB)`);
console.log(`DOM nodes: ${first.nodes} → ${last.nodes}; JS listeners: ${first.listeners} → ${last.listeners}`);
console.log(`websocket pushes handled: ${last.pushes}`);
console.log(`after leaving the dashboard: subscriptions ${after.subs}, pushes during 10 idle min: ${idle.pushes - pushesBefore}`);
if (errors.length) console.log("page errors:", errors.slice(0, 5));
await browser.close();
server.close();
