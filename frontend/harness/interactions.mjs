// Behaviour checks on the harness (real browser, mock hass): acknowledge, tap → more-info, keyboard, folding, admin-only.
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

async function open(view, extra = "") {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on("pageerror", (e) => check(`no page errors (${view})`, false, e.message));
  await page.goto(`${base}?view=${view}&push=0${extra}`);
  await page.waitForFunction(() => window.__wf?.ready === true);
  await page.waitForTimeout(600);
  await page.evaluate(() => {
    window.__events = [];
    for (const t of ["hass-more-info", "hass-notification"]) document.addEventListener(t, (e) => window.__events.push({ t, d: e.detail }));
  });
  return page;
}
const firstCard = "watchfor-status-card >> nth=0";

// 1) Acknowledge on the home's row (0.7, one mode: a check's incident is the home monitor's) — admin
{
  const page = await open("overview");
  const card = page.locator(firstCard);
  const headline = await card.locator(".headline").textContent();
  // QA 0.7.1: one severity per problem, WatchFor's: the Garage battery's incident nobody acknowledged is a warning, so the
  // watch is amber too (it was red only because the demo's watch sends no severity).
  check("summary headline", /3 need attention · 2 incidents open \(1 acknowledged\)/.test(headline ?? ""), headline ?? "");
  const btn = card.getByRole("button", { name: /Acknowledge: Garage battery/ });
  check("acknowledge button on the home's row", (await btn.count()) === 1);
  await btn.click();
  await page.waitForTimeout(900);
  const services = await page.evaluate(() => [...window.__wf.hassCache.values()][0].state.services);
  const call = services.find((s) => s.service === "acknowledge_incident");
  check("calls watchfor.acknowledge_incident with incident + entry", call?.data?.incident_id === 4823 && call?.data?.config_entry_id === "entry_demo", JSON.stringify(call?.data));
  const toast = await page.evaluate(() => window.__events.filter((e) => e.t === "hass-notification").map((e) => e.d.message));
  check("success toast", toast.includes("Incident acknowledged"), toast.join(" | "));
  check("button replaced by 'Acknowledged'", (await card.getByRole("button", { name: /Acknowledge: Garage battery/ }).count()) === 0);
  // 2) Tap → more-info with the right entity
  await card.getByRole("button", { name: /^Website/ }).first().click();
  const info = await page.evaluate(() => window.__events.filter((e) => e.t === "hass-more-info").map((e) => e.d.entityId));
  check("tap opens more-info for the monitor entity", info.includes("binary_sensor.watchfor_website_problem"), info.join(","));
  // 3) Keyboard: focus a row and press Enter
  await card.getByRole("button", { name: /^DNS/ }).focus();
  await page.keyboard.press("Enter");
  const info2 = await page.evaluate(() => window.__events.filter((e) => e.t === "hass-more-info").map((e) => e.d.entityId));
  check("keyboard Enter on a row opens more-info", info2.includes("binary_sensor.watchfor_dns_problem"));
  const ring = await card.getByRole("button", { name: /^DNS/ }).evaluate((el) => getComputedStyle(el).outlineStyle);
  check("visible focus ring for keyboard focus", ring !== "none", ring);
  await page.close();
}

// 4) Non-admins never see Acknowledge
{
  const page = await open("states");
  const n = await page.locator("watchfor-status-card >> nth=-1").getByRole("button", { name: /^Acknowledge/ }).count();
  check("no acknowledge for non-admins", n === 0);
  await page.close();
}

// 4b) 0.7: a connection limited to this home (or read-only): no Acknowledge, and one line says why
for (const [access, why] of [["home_only", "The WatchFor connection can change only this home."], ["read", "The WatchFor connection is read-only."]]) {
  const page = await open("overview", `&access=${access}`);
  const card = page.locator(firstCard);
  check(`${access}: no Acknowledge on the status card`, (await card.getByRole("button", { name: /^Acknowledge/ }).count()) === 0);
  check(`${access}: one line says why`, (await card.locator(".access-note").count()) === 1 && ((await card.locator(".access-note").textContent()) ?? "").trim() === why, (await card.locator(".access-note").textContent()) ?? "");
  await page.close();
}

// 5) Large org: fold, expand, page
{
  const page = await open("big");
  const card = page.locator(firstCard);
  const fold = card.locator("button.fold").first();
  const label = (await fold.textContent())?.replace(/\s+/g, " ").trim();
  check("healthy items folded", /482 more up · 9 paused/.test(label ?? ""), label ?? "");
  check("fold collapsed (aria-expanded=false)", (await fold.getAttribute("aria-expanded")) === "false");
  const before = await card.locator("li").count();
  await fold.click();
  await page.waitForTimeout(200);
  const after = await card.locator("li").count();
  check("expand renders a page of 50", after - before === 50 + 0 || after - before === 50, `${before} → ${after}`);
  check("fold expanded (aria-expanded=true)", (await card.locator("button.fold").first().getAttribute("aria-expanded")) === "true");
  await card.locator("button.more").first().click();
  await page.waitForTimeout(200);
  check("'Show 50 more' adds 50 rows", (await card.locator("li").count()) === after + 50);
  await card.locator("button.fold").first().click();
  await page.waitForTimeout(200);
  check("collapse returns to problems only", (await card.locator("li").count()) === before);
  await page.close();
}

// 6) Monitor tile: tap + open link
{
  const page = await open("tiles");
  const tile = page.locator("watchfor-monitor-card >> nth=0");
  await tile.getByRole("button", { name: /Website/ }).click();
  const info = await page.evaluate(() => window.__events.filter((e) => e.t === "hass-more-info").map((e) => e.d.entityId));
  check("tile tap opens more-info", info.includes("binary_sensor.watchfor_website_problem"));
  const href = await tile.getByRole("link", { name: /Open in WatchFor/ }).getAttribute("href");
  check("tile links to the monitor in WatchFor", /\/monitors\/website$/.test(href ?? ""), href ?? "");
  const bars = await tile.locator("rect.day").count();
  check("30 uptime bars drawn", bars === 30, String(bars));
  await page.close();
}

// 7) 0.7: a monitor tile with an open incident and a limited connection: no Acknowledge, a lock says why
{
  const page = await open("tiles", "&access=home_only");
  const booking = page.locator("watchfor-monitor-card >> nth=1");
  check("limited tile: no Acknowledge", (await booking.getByRole("button", { name: /Acknowledge/ }).count()) === 0);
  const lock = booking.locator(".incident .access-note");
  check("limited tile: the lock says why", (await lock.getAttribute("title")) === "The WatchFor connection can change only this home.");
  check("…a keyboard reaches it, read out as its words", (await lock.getAttribute("tabindex")) === "0" && (await lock.getAttribute("role")) === "img" && (await lock.getAttribute("aria-label")) === "The WatchFor connection can change only this home.");
  await page.keyboard.press("Tab");
  await lock.focus();
  check("…with a ring when focused from the keyboard", await lock.evaluate((el) => el.matches(":focus-visible") && getComputedStyle(el).boxShadow !== "none"));
  const full = await open("tiles");
  check("full access tile: Acknowledge as before", (await full.locator("watchfor-monitor-card >> nth=1").getByRole("button", { name: /Acknowledge/ }).count()) === 1);
  await page.close();
  await full.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} check(s) failed` : "all checks passed");
process.exitCode = failed ? 1 : 0;
