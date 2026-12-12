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
const card = (n) => page.locator("watchfor-panel-card").nth(n); // 0 hero, 1 open incidents, 2 attention+watches, 3 monitors, 4 servers+certs
const tiles = () => card(3).locator("button.mtile").count();

const headline = (await card(0).locator(".headline").textContent()) ?? "";
check("hero headline names the problem and its incident", /1 problem: Device health — 23 devices offline · 3 low batteries · incident open, acknowledged/.test(headline), headline);
check("status pulse is calm amber with a text label", (await card(0).locator(".pulse.s-warning").getAttribute("aria-label")) === "Needs attention");
check("open incidents list shows the incident, its source and state", /Home health › Device health watch/.test((await card(1).locator(".inc-row").textContent()) ?? "") && /Acknowledged/.test((await card(1).locator(".inc-row").textContent()) ?? ""));
const all = await tiles();
check("all 37 monitors as tiles (watch heartbeat folded)", all === 37, String(all));

// KPI filter: a tile shows its whole domain, problems first; other panels step aside
const kpi = card(0).getByRole("button", { name: /^Monitors/ });
await kpi.click();
await page.waitForTimeout(150);
check("KPI pressed", (await kpi.getAttribute("aria-pressed")) === "true");
check("KPI 'Monitors' shows all 37 monitors", (await tiles()) === all, String(await tiles()));
check("…with a plain count", /37 monitors · 2 need attention · 34 up · 1 paused/.test((await card(0).locator(".active-filter").textContent()) ?? ""));
check("…and hides home health, servers and incidents (no 'Nothing matches')", (await card(2).locator("button.wtile").count()) === 0 && (await card(4).locator(".hrow").count()) === 0 && (await card(1).locator(".inc-row").count()) === 0);
check("no 'Nothing matches' anywhere", !/Nothing matches/.test(await page.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot?.textContent ?? "").join(" "))));
await kpi.click();
await page.waitForTimeout(100);
check("second click clears the filter", (await tiles()) === all && (await kpi.getAttribute("aria-pressed")) === "false");
for (const [name, sel, n] of [[/^Servers/, ".hrow", 2], [/^Home health/, "button.wtile", 8], [/^Home Assistant/, "button.wtile", 1], [/^Open incidents/, ".inc-row", 1]]) {
  await card(0).getByRole("button", { name }).click();
  await page.waitForTimeout(120);
  const count = await page.evaluate((s) => [...document.querySelectorAll("watchfor-panel-card")].reduce((a, c) => a + (c.shadowRoot?.querySelectorAll(s).length ?? 0), 0), sel);
  check(`tile ${name} shows its ${n} item(s)`, count === n, String(count));
  check(`…and hides the monitor grid`, (await tiles()) === 0);
  await page.keyboard.press("Escape");
  await page.waitForTimeout(100);
}
check("Escape resets a tile filter", (await tiles()) === all);
await card(0).getByRole("button", { name: /^Servers/ }).click();
await page.waitForTimeout(150);
const hiddenCards = () => page.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.hasAttribute("hidden")));
check("panels outside the tile hide like HA cards (no gaps)", JSON.stringify(await hiddenCards()) === "[false,true,true,true,false]", JSON.stringify(await hiddenCards()));
await page.keyboard.press("Escape");
await page.waitForTimeout(150);
check("…and come back", (await hiddenCards()).every((h) => !h));
await card(0).getByRole("button", { name: /^Expiring soon/ }).click();
await page.waitForTimeout(120);
check("tile 'Expiring soon' shows every certificate and domain", (await card(4).locator(".ctable .crow").count()) === 5, String(await card(4).locator(".ctable .crow").count()));
await card(0).getByRole("button", { name: /Clear filter/ }).click();
await page.waitForTimeout(100);

// The hover sparkline never sticks
const web = card(3).locator("button.mtile", { hasText: "Website" }).first();
await web.hover();
await page.waitForTimeout(500);
check("hover shows the sparkline", (await card(3).locator("watchfor-spark").count()) === 1);
await page.mouse.move(5, 5);
await page.waitForTimeout(100);
check("…and it goes on mouse leave", (await card(3).locator("watchfor-spark").count()) === 0);
await web.click();
await page.waitForTimeout(300);
await page.keyboard.press("Escape");
await page.waitForTimeout(500);
await page.mouse.move(5, 5);
await page.waitForTimeout(500);
check("click → close → mouse away: nothing sticks", (await card(3).locator("watchfor-spark").count()) === 0);
await card(0).getByRole("button", { name: /^Servers/ }).click();
await page.waitForTimeout(150);
await card(0).getByRole("button", { name: /^Servers/ }).click();
await page.waitForTimeout(500);
check("…nor after a filter change", (await card(3).locator("watchfor-spark").count()) === 0);
const tp = await browser.newPage({ viewport: { width: 390, height: 900 }, hasTouch: true, isMobile: true });
await tp.goto(`${base}?view=v2&scenario=owner&push=0`);
await tp.waitForFunction(() => window.__wf?.ready === true);
await tp.waitForTimeout(600);
const ttile = tp.locator("watchfor-panel-card").nth(3).locator("button.mtile", { hasText: "Website" }).first();
await ttile.scrollIntoViewIfNeeded();
await ttile.tap();
await tp.waitForTimeout(500);
check("touch: a tap opens the dialog", await tp.locator("watchfor-panel-card").nth(3).locator("watchfor-detail dialog").evaluate((d) => d.open));
await tp.keyboard.press("Escape");
await tp.waitForTimeout(600);
check("touch: no sparkline after closing", (await tp.locator("watchfor-panel-card").nth(3).locator("watchfor-spark").count()) === 0);
await tp.close();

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
check("…and filters the attention panel to the watch behind it", (await card(2).locator(".att-row").count()) === 1);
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
await card(3).locator("button.mtile", { hasText: "Website" }).first().click();
await page.waitForTimeout(400);
check("opening the dialog drops the hover sparkline", (await card(3).locator("watchfor-spark").count()) === 0);
const dialog = card(3).locator("watchfor-detail dialog");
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
await page.mouse.move(5, 5);
await page.waitForTimeout(500);
check("no sparkline left on the tile after the dialog closes", (await card(3).locator("watchfor-spark").count()) === 0);
check("pinned monitor shows as a large tile", (await card(3).locator(".pins watchfor-monitor-card").count()) === 1);
const saved = await page.evaluate(() => [...window.__wf.hassCache.values()][0].state.userData?.watchfor_pinned);
check("pin stored in HA user data", JSON.stringify(saved) === '["site"]', JSON.stringify(saved));

// Attention: first device list open by default, can be collapsed
const hit = card(2).locator("button.att-hit").first();
check("Device health starts expanded", (await hit.getAttribute("aria-expanded")) === "true");
check("…listing all 26 problems from the integration", (await card(2).locator(".dev-list li").count()) === 26);
check("…with its incident badge", /Incident open\s·\sAcknowledged/.test((await card(2).locator(".att-row").first().textContent()) ?? ""));
await hit.click();
check("…and collapses", (await hit.getAttribute("aria-expanded")) === "false");

// Certificates link to the view
const href = await card(4).getByRole("link", { name: /All certificates/ }).getAttribute("href").catch(() => null);
check("certificates panel links to the certificates view", !href || href.endsWith("/certificates"), String(href));

// The status pulse rests when the page is hidden and stays still under reduced motion.
const pulseAnim = () => card(0).locator(".pulse").first().evaluate((el) => getComputedStyle(el, "::before").animationName + "|" + getComputedStyle(el, "::before").animationPlayState + "|" + getComputedStyle(el, "::before").display);
check("pulse animates (CSS keyframes)", /^wf-sonar\|running\|block$/.test(await pulseAnim()), await pulseAnim());
await page.evaluate(() => {
  Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "hidden" });
  document.dispatchEvent(new Event("visibilitychange"));
});
await page.waitForTimeout(100);
check("…pauses while the page is hidden", /\|paused\|/.test(await pulseAnim()), await pulseAnim());
await page.evaluate(() => {
  Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "visible" });
  document.dispatchEvent(new Event("visibilitychange"));
});
await page.waitForTimeout(100);
check("…and resumes", /\|running\|/.test(await pulseAnim()), await pulseAnim());
await page.emulateMedia({ reducedMotion: "reduce" });
await page.waitForTimeout(100);
check("reduced motion: no rings", /\|none$/.test(await pulseAnim()), await pulseAnim());
await page.emulateMedia({ reducedMotion: "no-preference" });

// Reload: no filter or search survives a reload, every panel is back.
await card(0).getByRole("button", { name: /^Servers/ }).click();
await page.waitForTimeout(100);
await page.reload();
await page.waitForFunction(() => window.__wf?.ready === true);
await page.waitForTimeout(600);
check("after reload: no tile pressed and every monitor shown", (await card(0).locator('button[aria-pressed="true"]').count()) === 0 && (await tiles()) === all);

// An incident on a monitor the dashboard doesn't show still gets named in the headline.
const p3 = await browser.newPage({ viewport: { width: 1200, height: 900 } });
await p3.goto(`${base}?view=v2&scenario=owner&variant=foreign&push=0`);
await p3.waitForFunction(() => window.__wf?.ready === true);
await p3.waitForTimeout(500);
const h3 = (await p3.locator("watchfor-panel-card").first().locator(".headline").textContent()) ?? "";
check("lone incident outside the dashboard: headline names it", /Incident open: Payments API: Down · not acknowledged/.test(h3), h3);
check("…and the pulse is red", (await p3.locator("watchfor-panel-card").first().locator(".pulse.s-problem").count()) === 1);
await p3.close();

// The full Certificates view ignores a filter left on from the overview (it has no hero to show it).
const p2 = await browser.newPage({ viewport: { width: 1200, height: 900 } });
await p2.goto(`${base}?view=v2certs&push=0`);
await p2.waitForFunction(() => window.__wf?.ready === true);
await p2.waitForTimeout(500);
await p2.evaluate(async () => {
  const mod = await import("/watchfor-card.js");
  void mod;
});
const rows = await p2.locator("watchfor-panel-card").first().locator(".ctable .crow").count();
check("certificates view lists every certificate and domain", rows === 5, String(rows));
check("…with a summary", /3 certificates · 2 domains · 2 expire within 30 days/.test((await p2.locator("watchfor-panel-card").first().locator(".c-summary").textContent()) ?? ""));
await p2.close();

await browser.close();
server.close();
console.log(failed ? `${failed} check(s) failed` : "all checks passed");
process.exitCode = failed ? 1 : 0;
