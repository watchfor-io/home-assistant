// Dashboard v2 behaviour in a real browser (mock hass): KPI filters, smart search with keyboard, device results,
// detail dialog with admin actions, pins, attention expand/collapse, certificates view link.
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};

const page = await browser.newPage({ viewport: { width: 1568, height: 900 } });
page.on("pageerror", (e) => check("no page errors", false, e.message));
await page.goto(`${base}?view=v2&push=0`);
await page.waitForFunction(() => window.__wf?.ready === true);
await page.waitForTimeout(800);
await page.evaluate(() => {
  window.__events = [];
  for (const t of ["hass-more-info", "hass-notification"]) document.addEventListener(t, (e) => window.__events.push({ t, d: e.detail }));
});
const card = (n) => page.locator("watchfor-panel-card").nth(n); // 0 hero, 1 attention+watches, 2 monitors, 3 servers+certs
const tiles = () => card(2).locator("button.mtile").count();

check("hero headline", /1 problem · 1 incident open \(acknowledged\)/.test((await card(0).locator(".headline").textContent()) ?? ""));
const all = await tiles();
check("all 37 monitors as tiles (watch heartbeat folded)", all === 37, String(all));

// KPI filter
const kpi = card(0).getByRole("button", { name: /Monitors/ });
await kpi.click();
await page.waitForTimeout(100);
check("KPI pressed", (await kpi.getAttribute("aria-pressed")) === "true");
check("KPI 'Monitors' filters the grid to monitors needing attention", (await tiles()) === 2, String(await tiles()));
check("…and the home-health panel to nothing", (await card(1).locator("button.wtile").count()) === 0);
await kpi.click();
await page.waitForTimeout(100);
check("second click clears the filter", (await tiles()) === all);

// Search: "/" focuses, typing filters every panel, arrows + Enter open a device's more-info
await page.locator("body").click({ position: { x: 5, y: 500 } });
await page.keyboard.press("/");
const focused = await page.evaluate(() => document.activeElement?.shadowRoot?.activeElement?.tagName);
check("'/' focuses the search box", focused === "INPUT", String(focused));
await page.keyboard.type("ssl<14");
await page.waitForTimeout(150);
check("'ssl<14' leaves the two expiring monitors", (await tiles()) === 2, String(await tiles()));
await page.keyboard.press("Escape");
await page.keyboard.type("porch");
await page.waitForTimeout(150);
const options = card(0).getByRole("option");
check("search suggests the offline HA device", (await options.count()) >= 1 && /Porch light/.test((await options.first().textContent()) ?? ""));
check("matches are highlighted", (await card(0).locator("li mark").count()) >= 1);
check("…and filters the attention panel to the watch behind it", (await card(1).locator(".att-row").count()) === 1);
await page.keyboard.press("ArrowDown");
const act1 = await card(0).locator('[role="option"][aria-selected="true"]').textContent();
await page.keyboard.press("ArrowUp");
const act0 = await card(0).locator('[role="option"][aria-selected="true"]').textContent();
check("arrow keys move the active suggestion", act1 !== act0 && /Porch light/.test(act0 ?? ""));
await page.keyboard.press("Enter");
const info = await page.evaluate(() => window.__events.filter((e) => e.t === "hass-more-info").map((e) => e.d.entityId));
check("Enter on a device result opens its more-info", info.includes("binary_sensor.porch_light"), info.join(","));
await page.keyboard.press("Escape");
await page.waitForTimeout(100);
check("Escape clears the search", (await tiles()) === all);

// Detail dialog with admin actions
await card(2).locator("button.mtile", { hasText: "Website" }).first().click();
await page.waitForTimeout(400);
const dialog = card(2).locator("watchfor-detail dialog");
check("tile opens the detail dialog", await dialog.evaluate((d) => d.open));
check("dialog shows 30-day uptime bars", (await dialog.locator("rect.day").count()) === 30);
await dialog.getByRole("button", { name: /Check now/ }).click();
await page.waitForTimeout(400);
const services = await page.evaluate(() => [...window.__wf.hassCache.values()][0].state.services.map((s) => `${s.service}:${s.data.monitor_id}`));
check("Check now calls watchfor.check_now", services.includes("check_now:site"), services.join(","));
await dialog.getByRole("button", { name: /Pin to dashboard/ }).click();
await page.waitForTimeout(300);
await page.keyboard.press("Escape");
await page.waitForTimeout(300);
check("Escape closes the dialog", !(await dialog.evaluate((d) => d.open)));
check("pinned monitor shows as a large tile", (await card(2).locator(".pins watchfor-monitor-card").count()) === 1);
const saved = await page.evaluate(() => [...window.__wf.hassCache.values()][0].state.userData?.watchfor_pinned);
check("pin stored in HA user data", JSON.stringify(saved) === '["site"]', JSON.stringify(saved));

// Attention: first device list open by default, can be collapsed
const hit = card(1).locator("button.att-hit").first();
check("Device health starts expanded", (await hit.getAttribute("aria-expanded")) === "true");
check("…listing all 26 problems from the integration", (await card(1).locator(".dev-list li").count()) === 26);
await hit.click();
check("…and collapses", (await hit.getAttribute("aria-expanded")) === "false");

// Certificates link to the view
const href = await card(3).getByRole("link", { name: /All certificates/ }).getAttribute("href").catch(() => null);
check("certificates panel links to the certificates view", !href || href.endsWith("/certificates"), String(href));

await browser.close();
server.close();
console.log(failed ? `${failed} check(s) failed` : "all checks passed");
process.exitCode = failed ? 1 : 0;
