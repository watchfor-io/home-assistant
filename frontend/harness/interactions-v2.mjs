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
const card = (n) => page.locator("watchfor-panel-card").nth(n); // 0 hero, 1 needs attention (0.7.5: the incidents in it), 2 Home health, 3 monitors, 4 servers+certs
const tiles = () => card(3).locator("button.mtile").count();

const headline = (await card(0).locator(".headline").textContent()) ?? "";
// 0.7 QA: the incident's state sits on its item ("someone's on it").
// QA 0.7.1 (real shapes): Device health is always a warning (heartbeats._severity), never "1 problem".
const heroText = ((await card(0).locator(".headline").evaluate((e) => e.parentElement?.parentElement?.innerText)) ?? "").replace(/\s+/g, " ");
// 0.7.5 (owner): "Needs attention" and the block's badge (amber: only warnings), no names; the incident's state is on
// its row in Needs attention.
const heroBadge = (await card(0).locator(".headline .count").getAttribute("class")) ?? "";
check("hero says 'Needs attention' with the block's badge (amber, only warnings), no names", /Needs attention \d+$/.test(headline.trim()) && /tone-warning/.test(heroBadge) && !/Device health|Shop/.test(heroText), `${heroText} | ${heroBadge}`);
// 0.7: the home's incident is the failing watch's (its rule carries the check's name), acknowledged: calm amber.
check("status pulse is calm amber with a text label", (await card(0).locator(".pulse.s-warning").getAttribute("aria-label")) === "Needs attention");
// 0.7.5: the incident is a row of Needs attention: its pill, where it comes from (the watch, no home name) and its state.
const incRow = card(1).locator("li.na-row.inc").first();
const incText = ((await incRow.textContent()) ?? "").replace(/\s+/g, " ");
check("Needs attention lists the incident: its pill, its source (the watch) and state", /Incident · Warning/i.test(incText) && /Device health · open for/.test(incText) && !/Maple Street|Monitors ›/.test(incText) && (await incRow.locator(".na-acts .done", { hasText: "Acknowledged" }).count()) === 1, incText.slice(0, 200));
const all = await tiles();
check("all 37 monitors as tiles (the home's own monitor is Home health, never a tile)", all === 37, String(all));

// KPI filter: a tile shows its whole domain, problems first; other panels step aside
const kpi = card(0).getByRole("button", { name: /^Monitors/ });
await kpi.click();
await page.waitForTimeout(150);
check("KPI pressed", (await kpi.getAttribute("aria-pressed")) === "true");
check("KPI 'Monitors' shows all 37 monitors", (await tiles()) === all, String(await tiles()));
// 0.7.1: the Shop's certificate monitor is folded into the Shop's row: counted once, as the tile says.
check("…with a plain count", /37 monitors · 1 needs attention · 34 up · 1 paused/.test((await card(0).locator(".active-filter").textContent()) ?? ""), (await card(0).locator(".active-filter").textContent()) ?? "");
check("…and hides home health, servers and incidents (no 'Nothing matches')", (await card(2).locator("button.wtile").count()) === 0 && (await card(4).locator(".hrow").count()) === 0 && (await card(1).locator("li.na-row.inc").count()) === 0);
check("no 'Nothing matches' anywhere", !/Nothing matches/.test(await page.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot?.textContent ?? "").join(" "))));
await kpi.click();
await page.waitForTimeout(100);
check("second click clears the filter", (await tiles()) === all && (await kpi.getAttribute("aria-pressed")) === "false");
for (const [name, sel, n] of [[/^Servers/, ".hrow", 2], [/^Home health/, "button.wtile", 8], [/^Home Assistant/, "button.wtile", 1], [/^Open incidents/, "li.na-row.inc", 1]]) {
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
check("…and filters the attention panel to the watch behind it", (await card(1).locator("ul.na > li").count()) === 1, String(await card(1).locator("ul.na > li").count()));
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

// 0.7.5: Device health is a row per check (offline, critical batteries, low battery), its devices always under it:
// five, then "Show all N" (no expand/collapse of the row any more; the row's words open its details).
const offRow = card(1).locator("li.na-row", { hasText: "23 devices offline" });
const dhLines = () => card(1).locator("li.na-row").evaluateAll((rows) => rows.filter((r) => /Device health|batter/i.test(r.textContent ?? "")).length);
check("Device health's problems are three rows: offline (the incident), critical batteries, a low battery", (await dhLines()) === 3 && (await offRow.count()) === 1 && (await card(1).locator("li.na-row", { hasText: "2 batteries critical" }).count()) === 1 && (await card(1).locator("li.na-row", { hasText: "Kitchen motion sensor battery low" }).count()) === 1, String(await dhLines()));
check("…the 23 offline devices: five lines, then Show all 23", (await offRow.locator("li.na-line").count()) === 5 && /Show all 23/.test((await offRow.locator("li.more-note").textContent()) ?? ""), String(await offRow.locator("li.na-line").count()));
await offRow.locator("li.more-note button").click();
await page.waitForTimeout(150);
check("…Show all lists all 23 (with the 2 + 1 battery rows: the integration's 26 problems)", (await offRow.locator("li.na-line").count()) === 23 && (await card(1).locator("li.na-row", { hasText: "2 batteries critical" }).locator("li.na-line").count()) === 2);
check("…the incident is this row's (the home's incident is this watch's), no home name", /Incident · Warning/i.test((await offRow.locator(".na-ctx").textContent()) ?? "") && (await card(1).locator("li.na-row", { hasText: "Maple Street" }).count()) === 0);
await offRow.locator("li.more-note button").click();
await page.waitForTimeout(150);
check("…and Show less goes back to five", (await offRow.locator("li.na-line").count()) === 5);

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
check("lone incident outside the dashboard: counted, never named (0.7.5: 'Needs attention 1')", /Needs attention 1$/.test(h3.trim()) && !/Payments/.test(h3), h3);
check("…and the pulse is red", (await p3.locator("watchfor-panel-card").first().locator(".pulse.s-problem").count()) === 1);
await p3.close();

// Two open incidents on one monitor: every button acts on its own row's incident.
{
  const p4 = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await p4.goto(`${base}?view=v2&scenario=owner&variant=twoinc&push=0`);
  await p4.waitForFunction(() => window.__wf?.ready === true);
  await p4.waitForTimeout(600);
  const inc = p4.locator("watchfor-panel-card").nth(1);
  const svc = () => p4.evaluate(() => [...window.__wf.hassCache.values()][0].state.services.map((s) => `${s.service}:${s.data.incident_id}`));
  const head = (await p4.locator("watchfor-panel-card").first().locator(".headline").textContent()) ?? "";
  check("headline never says acknowledged while another incident of it isn't", !/Shop API[^·]*(· incident open, acknowledged|\(someone's on it\))/.test(head), head);
  // 0.7.5: two incidents on one monitor: each row says its rule ("Shop API — Response time"), never the same name twice.
  const rowOf = (rule) => inc.locator("li.na-row.inc", { hasText: rule });
  const twins = (await inc.locator("li.na-row.inc .na-title").allTextContents()).filter((x) => x.includes("Shop API"));
  check("two incidents on one monitor: each row names its rule, never one name twice", twins.length === 2 && new Set(twins.map((x) => x.trim())).size === 2 && twins.some((x) => x.includes("Shop API — Response time")), twins.join(" | "));
  const ackB = rowOf("Response time").getByRole("button", { name: /^Acknowledge/ });
  check("the unacknowledged row has Acknowledge; the acknowledged one doesn't", (await ackB.count()) === 1 && (await rowOf("Status code").getByRole("button", { name: /^Acknowledge/ }).count()) === 0 && (await rowOf("Status code").locator(".na-acts .done").count()) === 1);
  await ackB.click();
  await p4.waitForTimeout(80);
  check("busy state on the clicked row only", /Acknowledging/.test((await ackB.textContent()) ?? "") && (await inc.locator("button", { hasText: "Acknowledging" }).count()) === 1);
  await p4.waitForTimeout(700);
  check("Acknowledge sends that row's incident id (not the monitor's current one)", (await svc()).includes("acknowledge_incident:5302"), (await svc()).join(","));
  // Resolve asks first, and says the check is still failing.
  await rowOf("Status code").getByRole("button", { name: /^Resolve/ }).click();
  await p4.waitForTimeout(300);
  const dlg = inc.locator("watchfor-confirm dialog");
  check("Resolve asks for confirmation", await dlg.evaluate((d) => d.open));
  const body = (await dlg.textContent()) ?? "";
  // 0.7.5: the incident as its row names it: two on one monitor each say their rule ("Shop API — Status code"; 0.7.4
  // said "Shop API: Status code").
  check("…naming the incident and that a still-failing check opens a new one", /"Shop API — Status code" will be closed/.test(body) && /still failing/.test(body), body.replace(/\s+/g, " ").slice(0, 200));
  await dlg.getByRole("button", { name: "Cancel" }).click();
  await p4.waitForTimeout(300);
  check("Cancel resolves nothing", !(await svc()).some((s) => s.startsWith("resolve_incident")));
  await rowOf("Status code").getByRole("button", { name: /^Resolve/ }).click();
  await p4.waitForTimeout(300);
  await dlg.getByRole("button", { name: "Resolve", exact: true }).click();
  await p4.waitForTimeout(900);
  check("Resolve sends that row's incident id", (await svc()).includes("resolve_incident:5301"), (await svc()).join(","));
  check("…and the row goes away", (await rowOf("Status code").count()) === 0);
  // The detail dialog lists the item's open incidents with the same actions.
  await p4.locator("watchfor-panel-card").nth(3).locator("button.mtile", { hasText: "Shop API" }).first().click();
  await p4.waitForTimeout(500);
  const det = p4.locator("watchfor-panel-card").nth(3).locator("watchfor-detail");
  check("detail shows the open incident with Resolve", (await det.getByRole("button", { name: /^Resolve: Shop API/ }).count()) >= 1);
  await p4.keyboard.press("Escape");
  await p4.close();
  // Not an admin: no Acknowledge, no Resolve.
  const p5 = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await p5.goto(`${base}?view=v2&scenario=owner&variant=twoinc&admin=0&push=0`);
  await p5.waitForFunction(() => window.__wf?.ready === true);
  await p5.waitForTimeout(600);
  const cnt = await p5.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].reduce((a, c) => a + [...(c.shadowRoot?.querySelectorAll("button") ?? [])].filter((b) => /^(Acknowledge|Resolve)/.test(b.textContent?.trim() ?? "")).length, 0));
  check("non-admins see no Acknowledge or Resolve", cnt === 0, String(cnt));
  await p5.close();
}

// A Resolve confirmation never leaves an invisible modal behind.
{
  const p8 = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await p8.goto(`${base}?view=v2&scenario=owner&variant=twoinc&push=0`);
  await p8.waitForFunction(() => window.__wf?.ready === true);
  await p8.waitForTimeout(600);
  // 0.7.5: Resolve is on the incident's row in Needs attention.
  const idx = await p8.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].findIndex((c) => c._config.part === "attention" || (c._config.parts ?? []).includes("attention")));
  const row = p8.locator("watchfor-panel-card").nth(idx);
  await row.locator("li.na-row.inc .na-acts button", { hasText: /^Resolve$/ }).first().click();
  await p8.waitForTimeout(300);
  check("(setup) confirm open in Needs attention", await row.locator("watchfor-confirm dialog").evaluate((d) => d.open));
  // Data/filter change empties the card while asking.
  await p8.evaluate((i) => { const c = [...document.querySelectorAll("watchfor-panel-card")][i]; c._vs = { query: "", filter: "expiring" }; }, idx);
  await p8.waitForTimeout(300);
  check("a card with an open confirmation stays visible", await row.evaluate((c) => !c.hasAttribute("hidden")));
  await row.locator("watchfor-confirm dialog").getByRole("button", { name: "Cancel" }).click();
  await p8.waitForTimeout(300);
  check("…and hides once it is answered", await row.evaluate((c) => c.hasAttribute("hidden")));
  let clickable = true;
  try { await p8.locator("watchfor-panel-card").first().locator("button.kpi").first().click({ timeout: 1500 }); } catch { clickable = false; }
  check("…and the page is never left inert", clickable);
  await p8.close();

  // The incident is resolved elsewhere while asking: the confirmation goes away.
  const p9 = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await p9.goto(`${base}?view=v2&scenario=owner&variant=twoinc&push=0`);
  await p9.waitForFunction(() => window.__wf?.ready === true);
  await p9.waitForTimeout(600);
  const inc9 = p9.locator("watchfor-panel-card").nth(1);
  await inc9.locator("li.na-row.inc", { hasText: "Status code" }).getByRole("button", { name: /^Resolve/ }).click();
  await p9.waitForTimeout(300);
  await p9.evaluate(() => [...window.__wf.hassCache.values()][0].hass.callService("watchfor", "resolve_incident", { incident_id: 5301 }));
  await p9.waitForTimeout(900);
  check("a confirmation about an incident that went away closes itself", !(await inc9.locator("watchfor-confirm dialog").evaluate((d) => d.open)));
  // Removed while asking (e.g. Lit re-render): settles as a cancel.
  await inc9.getByRole("button", { name: /^Resolve: / }).first().click();
  await p9.waitForTimeout(300);
  await inc9.locator("watchfor-confirm").evaluate((el) => el.remove());
  await p9.waitForTimeout(100);
  check("…and one removed while asking settles as a cancel", await p9.evaluate(() => document.querySelectorAll("watchfor-panel-card")[1]._confirming === ""));
  await p9.close();
}

// Automate…: start an automation with this monitor's device trigger already filled in.
{
  const pa = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await pa.goto(`${base}?view=v2&scenario=owner&push=0`);
  await pa.waitForFunction(() => window.__wf?.ready === true);
  await pa.waitForTimeout(600);
  const grid = pa.locator("watchfor-panel-card").nth(3);
  await grid.locator("button.mtile", { hasText: "Website" }).first().click();
  await pa.waitForTimeout(400);
  const det = grid.locator("watchfor-detail");
  await det.getByRole("button", { name: "Automate…" }).click();
  await pa.waitForTimeout(200);
  const items = await det.getByRole("menuitem").allTextContents();
  check("Automate… lists the monitor's triggers", items.map((x) => x.trim()).join("|") === "goes down|recovers|certificate has 14 days or fewer left|gets a new incident|All triggers, conditions and actions…", items.join("|"));
  check("…with focus on the first one", await det.evaluate((d) => d.shadowRoot.activeElement?.getAttribute("role") === "menuitem"));
  await pa.keyboard.press("Escape");
  await pa.waitForTimeout(200);
  check("Esc closes the menu, not the dialog", (await det.getByRole("menuitem").count()) === 0 && (await det.locator("dialog").evaluate((d) => d.open)));
  await det.getByRole("button", { name: "Automate…" }).click();
  await pa.waitForTimeout(200);
  await det.getByRole("menuitem", { name: /certificate has 14 days/ }).click();
  await pa.waitForTimeout(300);
  const sent = await pa.evaluate(() => window.__automations?.[0]?.data);
  check("opens Home Assistant's automation editor with the device trigger", JSON.stringify(sent?.triggers) === JSON.stringify([{ trigger: "device", domain: "watchfor", device_id: "dev-site", type: "certificate_expires", days: 14 }]) && sent?.alias === "Website: certificate has 14 days or fewer left", JSON.stringify(sent));
  check("…and closes the dialog", !(await det.locator("dialog").evaluate((d) => d.open)));
  await pa.close();
  // An older Home Assistant without the editor event: the device page instead.
  const pb = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await pb.goto(`${base}?view=v2&scenario=owner&push=0&noeditor=1`);
  await pb.waitForFunction(() => window.__wf?.ready === true);
  await pb.waitForTimeout(600);
  const hosts = pb.locator("watchfor-panel-card").nth(4);
  await hosts.locator(".hrow, button", { hasText: "home-nas" }).first().click();
  await pb.waitForTimeout(400);
  const d2 = pb.locator("watchfor-panel-card").nth(4).locator("watchfor-detail");
  await d2.getByRole("button", { name: "Automate…" }).click();
  await pb.waitForTimeout(200);
  const hostItems = (await d2.getByRole("menuitem").allTextContents()).map((x) => x.trim());
  check("servers offer offline / online / disk", hostItems.slice(0, 3).join("|") === "goes offline|comes back online|disk use goes above 90 %", hostItems.join("|"));
  await d2.getByRole("menuitem", { name: "goes offline" }).click();
  await pb.waitForTimeout(900);
  check("without the editor event it falls back to the device page", (await pb.evaluate(() => location.pathname)) === "/config/devices/device/dev-nas", await pb.evaluate(() => location.pathname));
  await pb.close();
  // Not an admin: no Automate… (the automation editor is admin-only).
  const pc = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await pc.goto(`${base}?view=v2&scenario=owner&admin=0&push=0`);
  await pc.waitForFunction(() => window.__wf?.ready === true);
  await pc.waitForTimeout(600);
  await pc.locator("watchfor-panel-card").nth(3).locator("button.mtile", { hasText: "Website" }).first().click();
  await pc.waitForTimeout(400);
  check("non-admins see no Automate…", (await pc.locator("watchfor-panel-card").nth(3).locator("watchfor-detail").getByRole("button", { name: "Automate…" }).count()) === 0);
  await pc.close();
}

// A tile clicked on the WatchFor dashboard never filters panels elsewhere: leaving clears it.
{
  const p6 = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await p6.goto(`${base}?view=v2&scenario=owner&variant=unack&push=0`);
  await p6.waitForFunction(() => window.__wf?.ready === true);
  await p6.waitForTimeout(600);
  const c6 = (n) => p6.locator("watchfor-panel-card").nth(n);
  await c6(0).getByRole("button", { name: /^Servers/ }).click();
  await p6.waitForTimeout(150);
  check("(setup) Servers tile hides the monitor grid", (await c6(3).evaluate((e) => e.hasAttribute("hidden"))) === true);
  // Esc with focus outside our cards leaves the filter alone.
  await p6.evaluate(() => document.activeElement?.blur?.());
  await p6.evaluate(() => { for (const c of document.querySelectorAll("watchfor-panel-card")) c.shadowRoot?.activeElement?.blur?.(); });
  await p6.keyboard.press("Escape");
  await p6.waitForTimeout(150);
  check("Esc outside our cards doesn't clear the tile", (await c6(3).evaluate((e) => e.hasAttribute("hidden"))) === true);
  // Pulses on open-incident rows rest when scrolled away.
  await p6.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await p6.waitForTimeout(100);
  await c6(0).evaluate((el) => el.remove());
  await p6.waitForTimeout(200);
  check("removing the headline (leaving the page) clears the filter", (await c6(2).evaluate((e) => e.hasAttribute("hidden"))) === false && (await c6(2).locator("button.mtile").count()) > 30);
  await p6.close();
  const p7 = await browser.newPage({ viewport: { width: 1300, height: 700 } });
  await p7.goto(`${base}?view=v2&scenario=owner&variant=unack&push=0`);
  await p7.waitForFunction(() => window.__wf?.ready === true);
  await p7.waitForTimeout(600);
  // 0.7.5 (owner's mockup): an incident's row carries a still status icon and a filled pill, no pulse of its own
  // (the hero's pulse is the one that moves, and it rests: above).
  const att7 = p7.locator("watchfor-panel-card").nth(1);
  check("incident rows have no pulse of their own", (await att7.locator("li.na-row .pulse").count()) === 0 && (await att7.locator("li.na-row.inc .status-icon").count()) >= 1);
  check("…the unacknowledged one says it with a filled pill", (await att7.locator("li.na-row.inc:not(.acked) .pill.fill").count()) === 1);
  await p7.close();
}

// Device health says what it covers and links to where it's changed.
{
  const ps = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await ps.goto(`${base}?view=v2&scenario=owner&push=0`);
  await ps.waitForFunction(() => window.__wf?.ready === true);
  await ps.waitForTimeout(600);
  const row = ps.locator("watchfor-panel-card").nth(2);
  await row.locator("button.wtile", { hasText: "Device health" }).first().click();
  await ps.waitForTimeout(500);
  const det = row.locator("watchfor-detail");
  const scope = ((await det.locator(".scope").textContent()) ?? "").replace(/\s+/g, " ").trim();
  check("device health shows its scope", scope === "Watching 5 of 7 integrations for offline devices, 4 for low batteries · Change", scope);
  await det.getByRole("link", { name: "Change" }).click();
  await ps.waitForTimeout(400);
  check("…Change opens the device health settings", ((await det.locator("watchfor-settings h2").textContent()) ?? "").includes("Device health"));
  await ps.close();
}

// Settings from the dashboard (admins): every entry point lands in the right place.
{
  const open = async (q = "") => {
    const pg = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
    await pg.goto(`${base}?view=v2&scenario=owner&push=0${q}`);
    await pg.waitForFunction(() => window.__wf?.ready === true);
    await pg.waitForTimeout(600);
    return pg;
  };
  const sent = (pg) => pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
  const dlg = (pg, n = 0) => pg.locator("watchfor-panel-card").nth(n).locator("watchfor-settings dialog");

  let pg = await open();
  await pg.locator("watchfor-panel-card").first().getByRole("button", { name: "WatchFor settings" }).click();
  await pg.waitForTimeout(300);
  // QA 0.7.1 (real shapes): settings/get always has the host section, so the menu always lists Host.
  check("headline gear opens the settings menu (watches, device health, system health, monitors, host, all)", (await dlg(pg).evaluate((d) => d.open)) && (await dlg(pg).locator(".mi").count()) === 6, String(await dlg(pg).locator(".mi").count()));
  await dlg(pg).locator(".mi", { hasText: "Device health" }).click();
  await pg.waitForTimeout(200);
  check("…Device health: two lists, every integration", (await dlg(pg).locator("fieldset").first().locator("input[type=checkbox]").count()) === 5);
  check("…phones are not in the battery list", !(await dlg(pg).locator("fieldset").nth(1).locator("label", { hasText: "Mobile App" }).locator("input").isChecked()));
  await dlg(pg).getByRole("button", { name: "Only MQTT" }).click();
  await dlg(pg).getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(500);
  check("…Only MQTT + Save sends both lists and the threshold", JSON.stringify((await sent(pg))[0]) === JSON.stringify({ device_integrations: ["mqtt"], battery_integrations: ["mqtt"], battery_threshold: 20, unavailable_minutes: 15, ignore_media_devices: false }), JSON.stringify(await sent(pg)));
  check("…and closes", !(await dlg(pg).evaluate((d) => d.open)));

  // Home health footer: scope + Change → device health section; Add a watch → the card's own "Add a watch" (0.6.5).
  const hh = pg.locator("watchfor-panel-card").nth(2);
  check("Home health says whose scope it is", /Device health watches 5 of 7 integrations/.test((await hh.locator(".pfoot").textContent()) ?? ""), (await hh.locator(".pfoot").textContent()) ?? "");
  await hh.locator(".pfoot").getByRole("button", { name: "Change" }).click();
  await pg.waitForTimeout(300);
  check("…Change opens the device health settings", (await dlg(pg, 2).locator("h2").textContent())?.includes("Device health"));
  await dlg(pg, 2).getByRole("button", { name: "Ask again" }).click();
  await pg.waitForTimeout(400);
  check("…a kept integration can be suggested again", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ unkeep: "shelly" }));
  // 0.6.5: in place, with Undo (it used to save and close the whole dialog).
  check("…the dialog stays open and the line offers Undo", (await dlg(pg, 2).evaluate((d) => d.open)) && /Shelly · checked again/.test((await dlg(pg, 2).textContent()) ?? ""));
  await dlg(pg, 2).getByRole("button", { name: "Undo" }).click();
  await pg.waitForTimeout(400);
  check("…Undo keeps watching it again", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ keep_watching: "shelly" }), JSON.stringify((await sent(pg)).at(-1)));
  await dlg(pg, 2).getByRole("button", { name: "Include again" }).first().click();
  await pg.waitForTimeout(400);
  check("…an excluded device can be included again", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ include_device: "dev-old" }));
  // 0.4.5: the list stays open; the line says so and offers an Undo (the way back is sent as given).
  check("…the line says it's checked again, with an Undo", /Old kitchen plug · checked again/.test((await dlg(pg, 2).textContent()) ?? ""));
  await dlg(pg, 2).getByRole("button", { name: "Undo" }).click();
  await pg.waitForTimeout(400);
  check("…Undo excludes it again", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ exclude_device: "dev-old" }));
  check("…and the line is back", /Old kitchen plug · excluded by you/.test((await dlg(pg, 2).textContent()) ?? ""));
  await dlg(pg, 2).getByRole("button", { name: "Close" }).click();
  await pg.waitForTimeout(200);
  await hh.locator(".pfoot").getByRole("button", { name: "Change" }).click();
  await pg.waitForTimeout(300);
  check("…snoozed ones are listed with what ends them", /Garage door sensor · until back online/.test((await dlg(pg, 2).textContent()) ?? ""));
  check("…with Count as offline after and TVs and speakers", (await dlg(pg, 2).locator("select").count()) === 1 && /Don't count TVs, speakers and consoles as offline/.test((await dlg(pg, 2).textContent()) ?? ""));
  await dlg(pg, 2).getByRole("button", { name: "Include again" }).nth(1).click();
  await pg.waitForTimeout(400);
  check("…and can be checked again", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ unsnooze_device: "dev-garage" }));
  await dlg(pg, 2).getByRole("button", { name: "Close" }).click();
  await pg.waitForTimeout(200);
  await hh.locator(".pfoot").getByRole("button", { name: "Add a watch" }).click();
  await pg.waitForTimeout(300);
  check("…Add a watch opens the card's own Add a watch (stays in the panel)", (await dlg(pg, 2).locator("h2").textContent())?.trim() === "Add a watch" && (await pg.evaluate(() => location.pathname)) !== "/config/integrations/integration/watchfor");
  await pg.close();

  // Monitors: choose what's shown, with tags.
  pg = await open();
  const mon = pg.locator("watchfor-panel-card").nth(3);
  await mon.getByRole("button", { name: "Choose what's shown" }).click();
  await pg.waitForTimeout(300);
  await dlg(pg, 3).getByRole("radio", { name: "Only monitors with these tags" }).check();
  await dlg(pg, 3).getByRole("textbox", { name: "Tags" }).fill("Prod");
  await dlg(pg, 3).getByRole("textbox", { name: "Tags" }).press("Enter");
  await dlg(pg, 3).getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(500);
  check("Monitors: choose what's shown → tags saved", JSON.stringify((await sent(pg))[0]) === JSON.stringify({ monitor_scope: "tags", monitor_tags: ["home-assistant", "prod"], show_hosts: true }), JSON.stringify(await sent(pg)));
  check("Servers panel has the same entry", (await pg.locator("watchfor-panel-card").nth(4).getByRole("button", { name: "Choose what's shown" }).count()) === 1);

  // Device health detail: open a device in Home Assistant, exclude one, edit the watch.
  const row = pg.locator("watchfor-panel-card").nth(2);
  await row.locator("button.wtile", { hasText: "Device health" }).first().click();
  await pg.waitForTimeout(500);
  const det = row.locator("watchfor-detail");
  const dline = det.locator("li.line").filter({ has: pg.locator("watchfor-ignore") }).first();
  await dline.hover();
  await dline.locator("watchfor-ignore button.ign").click();
  await pg.waitForTimeout(200);
  await dline.locator("watchfor-ignore .mi[data-choice=device]").click();
  await pg.waitForTimeout(400);
  check("detail: Ignore → stop checking a device", Object.keys((await sent(pg)).at(-1) ?? {})[0] === "exclude_device", JSON.stringify((await sent(pg)).at(-1)));
  check("detail: …the line offers Undo in place", (await det.locator("li.ghost").getByRole("button", { name: "Undo" }).count()) === 1);
  check("detail: each device opens in Home Assistant", (await det.getByRole("link", { name: /^Open in Home Assistant: / }).count()) > 0);
  await det.getByRole("button", { name: "Edit this watch" }).click();
  await pg.waitForTimeout(400);
  check("detail: Edit this watch (Device health) → its own settings here", ((await det.locator("watchfor-settings h2").textContent()) ?? "").includes("Device health"));
  await pg.close();

  // Without the settings commands (older integration): the gear goes to the integration page.
  pg = await open("&nosettings=1");
  await pg.locator("watchfor-panel-card").first().getByRole("button", { name: "WatchFor settings" }).click();
  await pg.waitForTimeout(400);
  check("no settings commands → the integration's page", (await pg.evaluate(() => location.pathname)) === "/config/integrations/integration/watchfor");
  await pg.close();

  // Not an admin: none of it.
  pg = await open("&admin=0");
  const n = await pg.evaluate(() => [...document.querySelectorAll("watchfor-panel-card")].reduce((a, c) => a + (c.shadowRoot?.querySelectorAll(".gear, .pfoot, .choose").length ?? 0), 0));
  check("non-admins see no settings entry points", n === 0, String(n));
  await pg.close();
}

// An integration that looks abandoned: one grouped row, and a suggestion for admins.
{
  const pa = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await pa.goto(`${base}?view=v2&scenario=owner&variant=abandoned&push=0`);
  await pa.waitForFunction(() => window.__wf?.ready === true);
  await pa.waitForTimeout(600);
  const row = pa.locator("watchfor-panel-card").nth(2);
  const att = pa.locator("watchfor-panel-card").nth(1);
  const sg = row.locator(".suggest");
  check("suggestion is worded as a question, not a claim", /If you no longer use Zigbee Home Automation: its 23 devices have been offline/.test((await sg.textContent()) ?? ""), ((await sg.textContent()) ?? "").replace(/\s+/g, " ").slice(0, 120));
  check("…says Home Assistant's Delete/Disable also clears it", /WatchFor never removes or disables another integration/.test((await sg.textContent()) ?? ""));
  // 0.7.5: the group is a line under Device health's row in Needs attention.
  const offRow = att.locator("li.na-row", { hasText: "23 devices offline" }).first();
  const grp = offRow.locator(".na-lines .grp").first();
  check("the 23 devices are one row", (await offRow.locator(".na-lines > li").count()) === 1 && /23 devices offline/.test((await grp.locator("summary").textContent()) ?? ""));
  await grp.locator("summary").click();
  await pa.waitForTimeout(150);
  check("…that expands to the device list", (await grp.locator("details ul li").count()) === 23);
  await sg.getByRole("button", { name: "Keep watching" }).click();
  await pa.waitForTimeout(400);
  const changes = await pa.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
  check("Keep watching remembers the answer", JSON.stringify(changes.at(-1)) === JSON.stringify({ keep_watching: "zha" }), JSON.stringify(changes));
  const setCount = () => pa.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").length);
  const n0 = await setCount();
  await sg.getByRole("button", { name: "Stop watching Zigbee Home Automation" }).click();
  await pa.waitForTimeout(300);
  const conf = row.locator("watchfor-confirm dialog");
  check("Stop watching asks first", (await conf.evaluate((d) => d.open)) && /Its devices will no longer be checked/.test((await conf.textContent()) ?? ""));
  await conf.getByRole("button", { name: "Cancel" }).click();
  await pa.waitForTimeout(300);
  check("…Cancel changes nothing", (await setCount()) === n0);
  await sg.getByRole("button", { name: "Stop watching Zigbee Home Automation" }).click();
  await pa.waitForTimeout(300);
  await conf.getByRole("button", { name: "Stop watching", exact: true }).click();
  await pa.waitForTimeout(500);
  const changes2 = await pa.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
  check("…confirmed, it leaves device health", JSON.stringify(changes2.at(-1)) === JSON.stringify({ stop_watching: "zha" }));
  await sg.getByRole("link", { name: "Open Zigbee Home Automation" }).click();
  await pa.waitForTimeout(200);
  check("Open goes to the integration in Home Assistant", (await pa.evaluate(() => location.pathname)) === "/config/integrations/integration/zha");
  await pa.close();
  const pn = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await pn.goto(`${base}?view=v2&scenario=owner&variant=abandoned&admin=0&push=0`);
  await pn.waitForFunction(() => window.__wf?.ready === true);
  await pn.waitForTimeout(600);
  check("non-admins don't get the suggestion", (await pn.locator("watchfor-panel-card").nth(2).locator(".suggest").count()) === 0);
  await pn.close();
}

// Certificates: each row opens WatchFor directly; the row itself still opens the details.
{
  const pc = await browser.newPage({ viewport: { width: 1200, height: 900 } });
  await pc.goto(`${base}?view=v2certs&push=0`);
  await pc.waitForFunction(() => window.__wf?.ready === true);
  await pc.waitForTimeout(500);
  const card = pc.locator("watchfor-panel-card").first();
  const links = card.locator(".ctable .crow .c-go a");
  check("every certificate row has an Open in WatchFor link", (await links.count()) === (await card.locator(".ctable .crow").count()) && (await links.count()) > 0);
  const first = links.first();
  check("…named for the row, opening a new tab", /^Open .+ in WatchFor$/.test((await first.getAttribute("aria-label")) ?? "") && (await first.getAttribute("target")) === "_blank");
  const [popup] = await Promise.all([pc.waitForEvent("popup", { timeout: 3000 }).catch(() => null), first.click()]);
  await pc.waitForTimeout(300);
  check("…and the link doesn't open the detail dialog", !(await card.locator("watchfor-detail dialog").evaluate((d) => d.open).catch(() => false)) && !!popup);
  await popup?.close();
  await card.locator(".ctable .crow").first().locator(".c-kind").click();
  await pc.waitForTimeout(400);
  check("clicking the row still opens the details", await card.locator("watchfor-detail dialog").evaluate((d) => d.open));
  await pc.close();
  const pm = await browser.newPage({ viewport: { width: 390, height: 900 } });
  await pm.goto(`${base}?view=v2certs&push=0`);
  await pm.waitForFunction(() => window.__wf?.ready === true);
  await pm.waitForTimeout(500);
  check("…the link stays visible on a phone", await pm.locator("watchfor-panel-card").first().locator(".ctable .crow .c-go a").first().isVisible());
  await pm.close();
}

// Monitor tiles and server rows: Open in WatchFor on hover or keyboard focus, not on touch.
{
  const ph = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
  await ph.goto(`${base}?view=v2&scenario=owner&push=0`);
  await ph.waitForFunction(() => window.__wf?.ready === true);
  await ph.waitForTimeout(600);
  const tile = ph.locator("watchfor-panel-card").nth(3).locator("li.go-wrap", { hasText: "Website" }).first();
  const go = tile.locator("a.go");
  const opacity = () => go.evaluate((a) => getComputedStyle(a).opacity);
  check("tile link hidden until hover", (await opacity()) === "0");
  await tile.locator("button.mtile").hover();
  await ph.waitForTimeout(250);
  check("…shown on hover, named, new tab", (await opacity()) === "1" && /^Open Website in WatchFor$/.test((await go.getAttribute("aria-label")) ?? "") && (await go.getAttribute("target")) === "_blank");
  await ph.mouse.move(5, 5);
  await go.focus();
  await ph.keyboard.press("Shift+Tab");
  await ph.keyboard.press("Tab");
  await ph.waitForTimeout(250);
  check("…and on keyboard focus", (await opacity()) === "1");
  const host = ph.locator("watchfor-panel-card").nth(4).locator("li.go-row").first();
  await host.locator("button.hrow").hover();
  await ph.waitForTimeout(250);
  check("server rows too", (await host.locator("a.go").evaluate((a) => getComputedStyle(a).opacity)) === "1");
  await ph.close();
  const pt = await browser.newPage({ viewport: { width: 390, height: 900 }, hasTouch: true, isMobile: true });
  await pt.goto(`${base}?view=v2&scenario=owner&push=0`);
  await pt.waitForFunction(() => window.__wf?.ready === true);
  await pt.waitForTimeout(600);
  check("touch screens: no hover link (it's in the details)", (await pt.locator("watchfor-panel-card").nth(3).locator("a.go").first().evaluate((a) => getComputedStyle(a).display)) === "none");
  await pt.close();
}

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

// 0.3.1: colours by severity, the note after Resolve.
{
  const open = async (scenario, resolved) => {
    const pg = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
    if (resolved) {
      await pg.addInitScript((key) => localStorage.setItem("watchfor_resolved", JSON.stringify({ [key]: Date.now() })), resolved);
    }
    await pg.goto(`${base}?view=v2&scenario=${scenario}&push=0`);
    await pg.waitForFunction(() => window.__wf?.ready === true);
    await pg.waitForTimeout(600);
    return pg;
  };
  const pw = await open("warning");
  check("a warning-level problem is amber, not red", (await pw.locator(".headline-block.tone-warning").count()) === 1 && (await pw.locator(".kpi.tone-error").count()) === 0, String(await pw.locator(".kpi.tone-error").count()));
  // 0.7.5: no incident chips on the tiles any more; the row is amber, its pill too.
  check("…its incident row too", (await pw.locator("li.na-row.inc.tone-warning").count()) === 1 && (await pw.locator("li.na-row.tone-error, .pill.tone-error").count()) === 0);
  await pw.close();

  const pn = await open("resolvedstill");
  check("no note unless the incident was resolved here", (await pn.locator(".still").count()) === 0);
  await pn.close();
  const ps = await open("resolvedstill", "entry_demo:m:booking");
  const note = ps.locator(".still");
  check("after Resolve, the note says why it is still a problem", /Incident resolved · the check still fails — WatchFor opens a new incident if it continues/.test((await note.textContent()) ?? ""));
  // 0.7.5 (owner): the hero counts it ("Needs attention 1"); the note is on its row only.
  check("…the headline counts it, the note stays on its row", /Needs attention \d/.test((await ps.locator(".headline").textContent()) ?? "") && !/Incident resolved/.test((await ps.locator(".headline-block").textContent()) ?? ""));
  await ps.close();

  const pd = await open("allgood");
  await pd.locator("watchfor-panel-card").first().getByRole("button", { name: /^Monitors/ }).first().click();
  await pd.waitForTimeout(300);
  await pd.locator(".mtile", { hasText: "Website" }).first().click();
  await pd.waitForTimeout(1200);
  const inc = pd.locator("watchfor-detail li.inc");
  const first = ((await inc.first().textContent()) ?? "").replace(/\s+/g, " ");
  check("recent incidents name what happened, why and how bad", (await inc.count()) === 3 && /Critical: Status code/.test(first) && /HTTP 503 from 3 locations/.test(first), first);
  check("…with a link to each in WatchFor", (await inc.first().locator("a").getAttribute("href")) === "https://watchfor.io/dashboard/organization/incidents/4711");
  await pd.close();
}

// 0.3.2: "Ignore" on a device health line - menu, apply, inline Undo, last one gone → green.
{
  const sets = (pg) => pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
  const pg = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await pg.goto(`${base}?view=v2&scenario=ignore&push=0`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(600);
  // 0.7.5: Device health's incident row lists its devices; a device alone on its row (Mi 10's low battery) is the row.
  const att1 = pg.locator("watchfor-panel-card").nth(1);
  const att = att1.locator('li.na-row[data-row^="inc:"]').first();
  const line = (name) => att.locator(".na-lines li", { hasText: name });
  const lineIgn = (name) => line(name).locator("watchfor-ignore[look=line]");
  /** A device's Ignore: on its line, or on its row when it is the row's one device. */
  const ignoreOf = async (name) => {
    if (await lineIgn(name).count()) return { host: line(name), ign: lineIgn(name) };
    const r = att1.locator("li.na-row", { has: pg.locator(".na-title", { hasText: name }) }).first();
    return { host: r, ign: r.locator("watchfor-ignore[look=row]") };
  };
  check("a TV that's off says so", /TV — probably switched off/.test((await line("Samsung").textContent()) ?? ""));
  check("Ignore waits for hover on a desktop", Number(await lineIgn("Kitchen").evaluate((e) => getComputedStyle(e).opacity)) === 0);
  await line("Kitchen").hover();
  await pg.waitForTimeout(200);
  check("…and shows on hover", Number(await lineIgn("Kitchen").evaluate((e) => getComputedStyle(e).opacity)) === 1);
  // Keyboard: the button opens the menu, arrows move, Esc closes and returns focus.
  await lineIgn("Kitchen").locator("button.ign").focus();
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(200);
  const menuOpen = () => lineIgn("Kitchen").evaluate((e) => e.shadowRoot.querySelector(".menu").matches(":popover-open"));
  check("Enter opens the menu", await menuOpen());
  const focused = () => lineIgn("Kitchen").evaluate((e) => e.shadowRoot.activeElement?.textContent?.trim() ?? "");
  check("…on its first choice", (await focused()) === "Don't watch this device", await focused());
  await pg.keyboard.press("ArrowDown");
  check("…arrows move", (await focused()) === "Ignore until it's back online", await focused());
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(150);
  check("Esc closes it and focus goes back to the button", !(await menuOpen()) && /Ignore/.test(await focused()));
  // TV: TVs and speakers, applied at once.
  await line("Samsung").hover();
  await lineIgn("Samsung").locator("button.ign").click();
  await pg.waitForTimeout(200);
  const tvChoices = (await lineIgn("Samsung").locator(".mi").allTextContents()).map((x) => x.trim());
  check("the TV menu leads with TVs and speakers", JSON.stringify(tvChoices) === JSON.stringify(["Stop checking TVs, speakers and consoles", "Only this TV", "Ignore until it's back online"]), JSON.stringify(tvChoices));
  await lineIgn("Samsung").locator(".mi[data-choice=media]").click();
  await pg.waitForTimeout(300);
  check("…no confirmation: the change is sent", JSON.stringify((await sets(pg)).at(-1)) === JSON.stringify({ ignore_media_devices: true }));
  const ghost = att.locator(".na-lines li.ghost");
  check("…and the line says so, with Undo", (await ghost.count()) === 1 && /TVs, speakers and consoles — not checked any more/.test((await ghost.textContent()) ?? "") && (await ghost.getByRole("button", { name: "Undo" }).count()) === 1);
  await pg.waitForTimeout(800);
  check("…in place after the reload", /TVs, speakers and consoles/.test((await att.locator(".na-lines li").first().textContent()) ?? ""));
  await ghost.getByRole("button", { name: "Undo" }).click();
  await pg.waitForTimeout(900);
  check("Undo puts it back", (await att.locator(".na-lines li.ghost").count()) === 0 && (await line("Samsung").count()) === 1 &&
    // The real Undo (settings.py): the inverse change, sent back as it came.
    JSON.stringify((await sets(pg)).at(-1)) === JSON.stringify({ restore_if: { ignore_media_devices: { expect: true, value: false } } }));
  // All three ignored: the last one gone, the card goes green.
  // 0.7.5: with the TV gone the plug is the row's one device (its Ignore on the row); Mi 10's battery is its own row.
  for (const [name, choice] of [["Samsung", "only"], ["Kitchen", "snooze"], ["Mi 10", "replaced"]]) {
    const { host, ign } = await ignoreOf(name);
    await host.hover();
    await ign.locator("button.ign").click();
    await pg.waitForTimeout(150);
    await ign.locator(`.mi[data-choice=${choice}]`).click();
    await pg.waitForTimeout(800);
  }
  check("snooze and battery choices send their changes", JSON.stringify((await sets(pg)).slice(-3)) === JSON.stringify([{ exclude_device: "dev-tv" }, { snooze_device: "dev-plug" }, { snooze_battery: "sensor.mi_10_battery" }]), JSON.stringify((await sets(pg)).slice(-3)));
  // 0.7: the home's incident (on its own monitor) stays open until WatchFor closes it after the OK report.
  check("the last problem gone: only the home's incident is left until WatchFor closes it", (await pg.locator(".headline-block.tone-warning").count()) === 1 && (await att.count()) === 1 && (await att1.locator("li.na-row .na-lines li:not(.ghost)").count()) === 0);
  await pg.waitForTimeout(3300);
  check("…then all good", /s-ok/.test((await pg.locator(".pulse").first().getAttribute("class")) ?? "") && (await att1.locator(".na-panel .ph .count").count()) === 0);
  await pg.waitForTimeout(8000);
  check("the Undo lines slide away: one calm line, All clear", (await att1.locator("li.na-row, li.att-row").count()) === 0 && (await att1.locator(".na-clear").count()) === 1);
  await pg.close();

  // 0.3.3: by default a switched-off TV is listed in the details, not counted.
  const pq = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await pq.goto(`${base}?view=v2&scenario=mediaquiet&push=0`);
  await pq.waitForFunction(() => window.__wf?.ready === true);
  await pq.waitForTimeout(600);
  check("a switched-off TV needs no attention", (await pq.locator("li.na-row, li.att-row").count()) === 0 && /s-ok/.test((await pq.locator(".pulse").first().getAttribute("class")) ?? ""));
  await pq.locator("button.wtile", { hasText: "Device health" }).first().click();
  await pq.waitForTimeout(600);
  const quietLine = pq.locator("watchfor-detail li.quiet");
  check("…but the details list it, not counted", (await quietLine.count()) === 1 && /TV — probably switched off · not counted/.test((await quietLine.textContent()) ?? ""), (await quietLine.textContent()) ?? "");
  check("…with no Ignore on it, and no What's wrong", (await quietLine.locator("watchfor-ignore").count()) === 0 && !/What's wrong/.test((await pq.locator("watchfor-detail").textContent()) ?? ""));
  await pq.close();

  // Touch: always there. Not an admin: never there.
  const touch = await browser.newPage({ viewport: { width: 390, height: 900 }, hasTouch: true, isMobile: true });
  await touch.goto(`${base}?view=v2&scenario=ignore&push=0`);
  await touch.waitForFunction(() => window.__wf?.ready === true);
  await touch.waitForTimeout(600);
  const tl = touch.locator("li.na-row .na-lines li", { hasText: "Kitchen" });
  check("on touch Ignore is always visible", Number(await tl.locator("watchfor-ignore[look=line]").evaluate((e) => getComputedStyle(e).opacity)) === 1);
  const box = await tl.locator("watchfor-ignore[look=line] button.ign").evaluate((b) => { const r = b.getBoundingClientRect(); const s = getComputedStyle(b, "::before"); return { h: r.height + parseFloat(s.top === "auto" ? "0" : String(-parseFloat(s.top) * 2)) }; });
  check("…with a 44 px target", box.h >= 44, JSON.stringify(box));
  await touch.close();
  const viewer = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await viewer.goto(`${base}?view=v2&scenario=ignore&push=0&admin=0`);
  await viewer.waitForFunction(() => window.__wf?.ready === true);
  await viewer.waitForTimeout(600);
  // 0.7.5: a phone's ⋯ (hidden on a computer) still holds Open in WatchFor for everyone; never an Ignore choice.
  const viewerIgnores = await viewer.locator("watchfor-ignore").evaluateAll((els) => els.reduce((n, e) => n + e.shadowRoot.querySelectorAll("button.ign:not(.more), .mi[data-choice]").length, 0));
  check("not an admin: no Ignore", viewerIgnores === 0 && (await viewer.locator("watchfor-ignore[look]").evaluateAll((els) => els.filter((e) => e.getAttribute("look") && e.shadowRoot.querySelector("button")).length)) === 0, String(viewerIgnores));
  await viewer.close();
}

// 0.7, one mode: watches over the home's check limit, Homes not available, a limited connection.
{
  const open = async (q) => {
    const pg = await browser.newPage({ viewport: { width: 1300, height: 1000 } });
    pg.on("pageerror", (e) => check(`0.7: no page errors (${q})`, false, e.message));
    await pg.goto(`${base}?view=v2&scenario=owner&push=0&${q}`);
    await pg.waitForFunction(() => window.__wf?.ready === true);
    await pg.waitForTimeout(600);
    return pg;
  };
  const text = async (loc) => ((await loc.first().textContent()) ?? "").replace(/\s+/g, " ").trim();
  const allButtons = (pg, re) => pg.evaluate((src) => [...document.querySelectorAll("watchfor-panel-card")].reduce((a, c) => a + [...(c.shadowRoot?.querySelectorAll("button") ?? [])].filter((b) => new RegExp(src).test(b.textContent?.trim() ?? "")).length, 0), re.source);

  let pg = await open("overlimit=3");
  const health = pg.locator("watchfor-panel-card").nth(2);
  const over = health.locator(".hh-note.over-limit");
  check("over the limit: one honest line in Home health", (await over.count()) === 1 && /^3 watches over the 64-check limit aren't sent to WatchFor/.test(await text(over)), await text(over));
  check("…naming which ones and how to fix it", (await text(over.locator(".hh-sub"))) === "Pool pump, Garage freezer, Attic humidity · Remove or combine watches to send them.", await text(over.locator(".hh-sub")));
  check("…as a note, before the watches", (await over.getAttribute("role")) === "note" && (await health.locator(".hh-note + .wgrid, .hh-note ~ .wgrid").count()) === 1);
  await over.getByRole("button", { name: "Edit watches" }).click();
  await pg.waitForTimeout(400);
  check("…Edit watches opens the watches list", (await health.locator("watchfor-settings dialog").evaluate((d) => d.open)) && /Watches/.test(await text(health.locator("watchfor-settings h2"))));
  await pg.close();
  pg = await open("overlimit=5&lang=lt");
  const lt = pg.locator("watchfor-panel-card").nth(2).locator(".hh-note.over-limit");
  // Batch 2: the rest behind "+N more", a real button whose name (and tooltip) lists them (keyboard: interactions-070).
  check("over the limit: many names shortened, the rest named by +N more (LT)", /^5 patikros virš 64 patikrų ribos nesiunčiamos į WatchFor/.test(await text(lt)) && /ir dar 2/.test(await text(lt.locator(".hh-sub"))) && (await lt.locator("button.more-names").getAttribute("aria-label")) === "ir dar 2: Shed door, Greenhouse heater", await text(lt));
  await pg.close();
  pg = await open("overlimit=1&admin=0");
  const one = pg.locator("watchfor-panel-card").nth(2).locator(".hh-note.over-limit");
  check("over the limit: singular, and no button for someone who isn't an admin", /^1 watch over the 64-check limit isn't sent to WatchFor/.test(await text(one)) && (await one.locator("button").count()) === 0, await text(one));
  await pg.close();
  pg = await open("");
  check("within the limit: no line", (await pg.locator("watchfor-panel-card").nth(2).locator(".hh-note").count()) === 0);
  await pg.close();

  pg = await open("homesoff=1");
  const off = pg.locator("watchfor-panel-card").nth(2).locator(".hh-note.homes-off");
  check("Homes not available: one calm line in Home health", (await off.count()) === 1 && (await text(off)) === "WatchFor Homes isn't available for your organization yet, so WatchFor won't alert you about these watches. Stay on 0.6.x until it is — 0.7.0 stops the old per-watch monitors and they would alert.", await text(off));
  check("…no deadline anywhere", !/deadline|cut off|stop working|\b20\d\d\b/i.test(await text(off)));
  await pg.close();

  pg = await open("access=home_only&variant=unack");
  const incs = pg.locator("watchfor-panel-card").nth(1);
  check("only this home: no Acknowledge or Resolve anywhere", (await allButtons(pg, /^(Acknowledge|Resolve)/)) === 0);
  check("…Needs attention (the incidents' block) says why, once", (await incs.locator(".access-note").count()) === 1 && (await text(incs.locator(".access-note"))) === "The WatchFor connection can change only this home.", await text(incs.locator(".access-note")));
  // 0.7.5: Acknowledge and Resolve live on Needs attention's incident rows, so Home health has nothing to explain.
  check("…Home health says nothing of it (no actions there)", (await pg.locator("watchfor-panel-card").nth(2).locator(".access-note").count()) === 0);
  check("…Home Assistant's own actions stay (Add a watch, Edit watches)", (await pg.locator("watchfor-panel-card").nth(2).getByRole("button", { name: /Add a watch/ }).count()) === 1);
  await pg.locator("watchfor-panel-card").nth(3).locator("button.mtile", { hasText: "Website" }).first().click();
  await pg.waitForTimeout(500);
  const det = pg.locator("watchfor-panel-card").nth(3).locator("watchfor-detail");
  check("…a monitor's Details: no Check now or Pause, the reason in their place", (await det.getByRole("button", { name: /Check now|^Pause|^Resume/ }).count()) === 0 && /The WatchFor connection can change only this home\./.test(await text(det.locator("footer .access-note"))));
  check("…Pin and Open in WatchFor stay", (await det.getByRole("button", { name: /Pin to dashboard/ }).count()) === 1 && (await det.getByRole("link", { name: /Open in WatchFor/ }).count()) === 1);
  await pg.close();

  pg = await open("access=read&variant=unack");
  check("read-only: no Acknowledge or Resolve", (await allButtons(pg, /^(Acknowledge|Resolve)/)) === 0);
  check("…and it says so", (await text(pg.locator("watchfor-panel-card").nth(1).locator(".access-note"))) === "The WatchFor connection is read-only.");
  await pg.close();

  pg = await open("variant=unack");
  check("full access: Acknowledge as before, no reason line", (await allButtons(pg, /^Acknowledge/)) >= 1 && (await pg.locator(".access-note").count()) === 0);
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} check(s) failed` : "all checks passed");
process.exitCode = failed ? 1 : 0;
