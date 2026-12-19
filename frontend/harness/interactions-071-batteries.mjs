// 0.7.1: the Batteries view, in a real browser (mock hass). Every battery device (local: the card's payload), lowest
// first, from Device health's tile and from search; a filter, a search box, the device page one click away (Back
// returns), Ignore / Stop ignoring where they apply. 60 batteries with long names: never cut, never wider than the
// dialog, at 1440/1280/768/390 in English, Lithuanian and German; the keyboard reaches the filter and every row.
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
const open = async (q, viewport = { width: 1440, height: 1000 }) => {
  const pg = await browser.newPage({ viewport });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 incidents, 2 attention+health
const text = async (loc) => ((await loc.first().textContent()) ?? "").replace(/\s+/g, " ").trim();
const dialog = (pg, n = 2) => card(pg, n).locator("dialog.bat-dlg");
const rows = (pg, n = 2) => dialog(pg, n).locator(".brow");
const names = async (pg, n = 2) => (await rows(pg, n).locator(".b-name").allTextContents()).map((x) => x.trim());
// Rendered only while open: not there is closed.
const isOpen = async (pg, n = 2) => (await dialog(pg, n).count()) > 0 && (await dialog(pg, n).evaluate((d) => d.open));
const settings = (pg) =>
  pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
const openFromTile = async (pg) => {
  await card(pg, 2).locator("button.wlink").click();
  await pg.waitForTimeout(400);
};

// ---------------------------------------------------------------- from the tile: every battery, lowest first
{
  const pg = await open("");
  const link = card(pg, 2).locator("button.wlink");
  check("Device health's tile: '11 batteries · see all', under the tile (its own button)", (await text(link)) === "11 batteries · see all" && (await card(pg, 2).locator("li.wcell.has-link button.wtile[data-watch='device_health']").count()) === 1, await text(link));
  await openFromTile(pg);
  check("…opens the Batteries view (a centered dialog): 'Batteries 11'", (await isOpen(pg)) && (await text(dialog(pg).locator(".sd-head"))).startsWith("Batteries 11"), await text(dialog(pg).locator(".sd-head")));
  const list = await names(pg);
  check("…every battery, lowest first (critical, then low, …, a binary OK, no reading last)", list[0] === "Bathroom TH sensor" && list[1] === "Mi T&H sensor" && list[2] === "Back door contact" && list.at(-1) === "Remote" && list.length === 11, list.join(" | "));
  const head = await dialog(pg).locator(".b-head [role=columnheader]").allTextContents();
  check("…sentence-case headers: Device, Level, Last changed, State", head.slice(0, 4).join("|") === "Device|Level|Last changed|State" && head.every((h) => h !== h.toUpperCase() || !h.trim()), head.join("|"));
  const first = rows(pg).first();
  check("…a row: its name and area, level with a bar, when it changed, its state", (await text(first.locator(".b-area"))) === "Bathroom" && (await text(first.locator(".b-v"))) === "0 %" && (await first.locator(".b-bar").count()) === 1 && /^\d{2}:\d{2}$/.test(await text(first.locator(".b-changed"))) && (await text(first.locator(".b-state"))) === "Critical", await text(first));
  const back = rows(pg).filter({ hasText: "Back door contact" });
  check("…a binary one: 'Low' (no percent), 'Low'", (await text(back.locator(".b-v"))) === "Low" && (await text(back.locator(".b-state"))) === "Low", await text(back));
  const states = await dialog(pg).locator(".b-state").allTextContents();
  check("…each state in words: Critical, Low, Ignored until replaced, Offline, Not checked, OK", ["Critical", "Low", "Ignored until replaced", "Offline", "Not checked", "OK"].every((s) => states.map((x) => x.trim()).includes(s)), [...new Set(states.map((x) => x.trim()))].join(", "));
  const garden = rows(pg).filter({ hasText: "Garden thermometer" });
  check("…offline keeps its last known level ('23 %', Offline)", (await text(garden.locator(".b-v"))) === "23 %" && (await text(garden.locator(".b-state"))) === "Offline", await text(garden));
  // Filters.
  const filter = (name) => dialog(pg).locator(".bat-filter button", { hasText: name });
  check("filters with counts: All 11 · Low 4 · Offline 1 · Ignored 2", (await dialog(pg).locator(".bat-filter button").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim()).join(" · ") === "All 11 · Low 4 · Offline 1 · Ignored 2");
  await filter("Low").click();
  await pg.waitForTimeout(200);
  check("Low: the four low or critical ones (pressed)", (await names(pg)).join("|") === "Bathroom TH sensor|Mi T&H sensor|Back door contact|Kitchen motion sensor" && (await filter("Low").getAttribute("aria-pressed")) === "true", (await names(pg)).join("|"));
  await filter("Ignored").click();
  await pg.waitForTimeout(200);
  check("Ignored: until replaced, and not checked", (await names(pg)).join("|") === "Front door lock|Mi 10", (await names(pg)).join("|"));
  await filter("Offline").click();
  await pg.waitForTimeout(200);
  check("Offline: the garden thermometer", (await names(pg)).join("|") === "Garden thermometer", (await names(pg)).join("|"));
  await filter("All").click();
  await dialog(pg).locator("input.bat-search").fill("hallway");
  await pg.waitForTimeout(200);
  check("the search box: 'hallway' → the three in the hallway", (await names(pg)).join("|") === "Back door contact|Front door lock|Smoke alarm hallway", (await names(pg)).join("|"));
  await dialog(pg).locator("input.bat-search").fill("nothing like this");
  await pg.waitForTimeout(200);
  check("…nothing: 'No batteries match'", (await text(dialog(pg).locator(".b-empty"))) === "No batteries match");
  await dialog(pg).locator("input.bat-search").fill("");
  await pg.waitForTimeout(150);
  // Stop ignoring (ignored until replaced), and Ignore on a low one.
  const lock = rows(pg).filter({ hasText: "Front door lock" });
  await lock.getByRole("button", { name: "Stop ignoring: Front door lock" }).click();
  await pg.waitForTimeout(500);
  check("Stop ignoring: the same change as Ignored & paused (unsnooze_battery)", JSON.stringify((await settings(pg)).at(-1)) === JSON.stringify({ unsnooze_battery: "sensor.front_door_lock_battery" }), JSON.stringify((await settings(pg)).at(-1)));
  const kitchen = rows(pg).filter({ hasText: "Kitchen motion sensor" });
  await kitchen.locator("watchfor-ignore button.ign").click();
  await pg.waitForTimeout(300);
  const items = (await kitchen.locator("watchfor-ignore [role=menuitem]").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  check("Ignore on a low battery: the same menu as Device health's (until replaced …)", items.some((x) => /Until the battery is replaced|until it's replaced/i.test(x)), items.join(" | "));
  await kitchen.locator("watchfor-ignore [role=menuitem]", { hasText: /replaced/i }).first().click();
  await pg.waitForTimeout(500);
  check("…sends snooze_battery for it, and an Undo line shows", JSON.stringify((await settings(pg)).at(-1)) === JSON.stringify({ snooze_battery: "sensor.kitchen_motion_sensor_battery" }) && (await dialog(pg).locator(".bat-ghosts li").count()) === 1, `${JSON.stringify((await settings(pg)).at(-1))} | ${await text(dialog(pg).locator(".bat-ghosts"))}`);
  // OK and not checked rows: nothing to ignore.
  check("…no Ignore on an OK, offline or not-checked battery", (await rows(pg).filter({ hasText: "Remote" }).locator("watchfor-ignore").count()) === 0 && (await garden.locator("watchfor-ignore").count()) === 0 && (await rows(pg).filter({ hasText: "Mi 10" }).locator("watchfor-ignore").count()) === 0);
  // The device page, Back to the panel.
  const start = await pg.evaluate(() => location.pathname);
  await rows(pg).filter({ hasText: "Remote" }).locator(".b-name").click();
  await pg.waitForTimeout(300);
  const at = await pg.evaluate(() => ({ path: location.pathname, from: history.state?.from }));
  check("a name opens its device page in Home Assistant (with where it came from), the dialog closes", at.path === "/config/devices/device/dev-bat-remote" && at.from === start && !(await isOpen(pg)), JSON.stringify(at));
  await pg.goBack();
  await pg.waitForTimeout(300);
  check("…Back returns to the panel", (await pg.evaluate(() => location.pathname)) === start);
  await pg.close();
}

// ---------------------------------------------------------------- search finds it
{
  const pg = await open("");
  const input = card(pg, 0).locator(".search input");
  await input.click();
  await input.fill("batteries");
  await pg.waitForTimeout(300);
  const firstResult = card(pg, 0).locator("#wf-results li").first();
  check("search 'batteries': the Batteries view first ('11 batteries · 4 low')", /^Batteries.*11 batteries · 4 low/.test(await text(firstResult)), await text(firstResult));
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(400);
  const host = (await card(pg, 0).locator("dialog.bat-dlg").count()) ? 0 : 2;
  check("…Enter opens it (every battery)", (await isOpen(pg, host)) && (await rows(pg, host).count()) === 11);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  check("…Esc closes it", !(await isOpen(pg, host)));
  await input.click();
  await input.fill("garden therm");
  await pg.waitForTimeout(300);
  await card(pg, 0).locator("#wf-results li").first().click();
  await pg.waitForTimeout(400);
  check("a battery's name: the view opens on it ('garden therm')", (await dialog(pg, host).locator("input.bat-search").inputValue()) === "garden therm" && (await names(pg, host)).join("|") === "Garden thermometer", (await names(pg, host)).join("|"));
  await pg.close();
  const lt = await open("lang=lt");
  const ltInput = card(lt, 0).locator(".search input");
  await ltInput.click();
  await ltInput.fill("baterij");
  await lt.waitForTimeout(300);
  check("lt: 'baterij' finds 'Baterijos'", /^Baterijos/.test(await text(card(lt, 0).locator("#wf-results li").first())), await text(card(lt, 0).locator("#wf-results li").first()));
  await lt.close();
}

// ---------------------------------------------------------------- the keyboard: filter, search, rows
{
  const pg = await open("batteries=many");
  await card(pg, 2).locator("button.wlink").focus();
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(400);
  check("Enter on the tile's link opens the view", await isOpen(pg));
  const focusName = () => pg.evaluate(() => {
    let el = document.activeElement;
    while (el?.shadowRoot?.activeElement) el = el.shadowRoot.activeElement;
    return `${el?.tagName}.${el?.className}|${(el?.getAttribute("aria-label") ?? el?.textContent ?? "").trim().slice(0, 40)}`;
  });
  // The first stop is the close button (the native dialog); then the filters, the search, the rows.
  const seen = [];
  for (let i = 0; i < 9; i++) {
    seen.push(await focusName());
    await pg.keyboard.press("Tab");
  }
  check("Tab: close, All, Low, Offline, Ignored, the search box, then the rows", /Close/.test(seen[0]) && /BUTTON.*\|All/.test(seen[1]) && /\|Low/.test(seen[2]) && /\|Offline/.test(seen[3]) && /\|Ignored/.test(seen[4]) && /INPUT\.bat-search/.test(seen[5]) && /BUTTON\.b-name/.test(seen[6]), seen.join(" → "));
  // Back to "Low" and press it with the keyboard.
  for (let i = 0; i < 7; i++) await pg.keyboard.press("Shift+Tab");
  check("…Shift+Tab back to 'Low'", /\|Low/.test(await focusName()), await focusName());
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(200);
  check("…Enter: only the low ones (14)", (await rows(pg).count()) === 14, String(await rows(pg).count()));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  check("Esc closes; focus goes back to the tile's link", !(await isOpen(pg)) && /wlink/.test(await focusName()), await focusName());
  await pg.close();
  // Not an administrator: the list, no Ignore or Stop ignoring (Device health is the home's: visible to all).
  const ro = await open("admin=0");
  await openFromTile(ro);
  check("not an administrator: every battery, no Ignore or Stop ignoring", (await rows(ro).count()) === 11 && (await dialog(ro).locator("watchfor-ignore, .b-act button").count()) === 0);
  await ro.close();
}

// ---------------------------------------------------------------- 60 batteries, long names: never cut, never wider
for (const width of [1440, 1280, 768, 390]) {
  for (const lang of ["en", "lt", "de"]) {
    const pg = await open(`batteries=many&lang=${lang}`, { width, height: 900 });
    await openFromTile(pg);
    const found = await dialog(pg).evaluate((d) => {
      const bad = [];
      const body = d.querySelector(".bat-body");
      if (body && body.scrollWidth > body.clientWidth + 1) bad.push(`body ${body.scrollWidth}>${body.clientWidth}`);
      if (d.getBoundingClientRect().right > window.innerWidth + 1) bad.push("dialog wider than the window");
      for (const row of d.querySelectorAll(".brow, .b-head, .bat-controls")) {
        if (row.scrollWidth > row.clientWidth + 1) bad.push(`${row.className} ${row.scrollWidth}>${row.clientWidth}`);
        for (const el of row.querySelectorAll("*")) {
          const cs = getComputedStyle(el);
          if (cs.textOverflow === "ellipsis" && el.scrollWidth > el.clientWidth + 1) bad.push(`cut: ${el.textContent.trim().slice(0, 30)}`);
          const r = el.getBoundingClientRect();
          const box = row.getBoundingClientRect();
          if (r.width && (r.right > box.right + 1 || r.left < box.left - 1)) bad.push(`out: ${el.className || el.tagName} "${el.textContent.trim().slice(0, 24)}"`);
        }
      }
      // A chip or a filter never breaks inside a word.
      for (const el of d.querySelectorAll(".chip, .bat-filter button")) {
        const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        for (let n = walker.nextNode(); n; n = walker.nextNode()) {
          for (const m of n.data.matchAll(/\S+/g)) {
            const range = document.createRange();
            range.setStart(n, m.index);
            range.setEnd(n, m.index + m[0].length);
            if (new Set([...range.getClientRects()].filter((x) => x.width > 0).map((x) => Math.round(x.top))).size > 1) bad.push(`split: ${m[0]}`);
          }
        }
      }
      return { bad: [...new Set(bad)].slice(0, 6), rows: d.querySelectorAll(".brow").length };
    });
    check(`batteries/${lang}/${width}: ${found.rows} rows, nothing cut or wider than the dialog`, found.rows === 61 && !found.bad.length, found.bad.join("; "));
    await pg.close();
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
