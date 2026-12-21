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
  // (Its time today, or dated when the mock's "changed" falls before midnight: "Dec 20, 23:14", as the card dates it.)
  check("…a row: its name and area, level with a bar, when it changed, its state", (await text(first.locator(".b-area"))) === "Bathroom" && (await text(first.locator(".b-v"))) === "0 %" && (await first.locator(".b-bar").count()) === 1 && /^(?:[A-Z][a-z]{2} \d{1,2}, )?\d{2}:\d{2}$/.test(await text(first.locator(".b-changed .b-wide"))) && (await text(first.locator(".b-state"))) === "Critical", await text(first));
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
  await kitchen.locator("watchfor-ignore button.ign:not(.more)").click();
  await pg.waitForTimeout(300);
  const items = (await kitchen.locator("watchfor-ignore [role=menuitem]").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  check("Ignore on a low battery: the same menu as Device health's (until replaced …)", items.some((x) => /Until the battery is replaced|until it's replaced/i.test(x)), items.join(" | "));
  await kitchen.locator("watchfor-ignore [role=menuitem]", { hasText: /replaced/i }).first().click();
  await pg.waitForTimeout(500);
  check("…sends snooze_battery for it, and an Undo line shows", JSON.stringify((await settings(pg)).at(-1)) === JSON.stringify({ snooze_battery: "sensor.kitchen_motion_sensor_battery" }) && (await dialog(pg).locator(".bat-ghosts li").count()) === 1, `${JSON.stringify((await settings(pg)).at(-1))} | ${await text(dialog(pg).locator(".bat-ghosts"))}`);
  // OK and not checked rows: nothing to ignore (0.7.4: OK and offline ones have only the ⋯ with Don't watch; Mi 10's
  // integration isn't ticked, so it has nothing).
  check("…no Ignore on an OK, offline or not-checked battery", (await rows(pg).filter({ hasText: "Remote" }).locator("watchfor-ignore:not([more])").count()) === 0 && (await garden.locator("watchfor-ignore:not([more])").count()) === 0 && (await rows(pg).filter({ hasText: "Mi 10" }).locator("watchfor-ignore").count()) === 0)
  check("…OK and offline ones have only the ⋯ (Don't watch)", (await rows(pg).filter({ hasText: "Remote" }).locator("watchfor-ignore[more]").count()) === 1 && (await garden.locator("watchfor-ignore[more]").count()) === 1);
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

// ---------------------------------------------------------------- QA: Ignore / Stop ignoring show at once
// Home Assistant answers a change after 4 s here (?settings=slow) and reports it only then: the row's state and the
// filter counts change within 300 ms of the click, before any report, and the report never flips them back. A
// change Home Assistant refuses (?settings=fail) puts the row back, with its error.
{
  const countsOf = async (pg) => (await dialog(pg).locator(".bat-filter button").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim()).join(" · ");
  const stateOf = (pg, name) => rows(pg).filter({ hasText: name }).locator(".b-state");
  const within = async (pg, name, want, ms = 300) => {
    try {
      await pg.waitForFunction(
        ([n, w]) => {
          for (const c of document.querySelectorAll("watchfor-panel-card")) {
            const row = [...(c.shadowRoot?.querySelectorAll("dialog.bat-dlg .brow") ?? [])].find((r) => r.querySelector(".b-name")?.textContent?.trim() === n);
            if (row) return row.querySelector(".b-state")?.textContent?.trim() === w;
          }
          return false;
        },
        [name, want],
        { timeout: ms, polling: 20 },
      );
      return true;
    } catch {
      return false;
    }
  };
  // Every 100 ms for a while (with a stale report now and then, as Home Assistant's periodic ones): never anything else.
  const report = (pg) => pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.report());
  const holds = async (pg, name, want, ms) => {
    const seen = new Set();
    for (let t = 0; t < ms; t += 100) {
      if (t % 700 === 0) await report(pg);
      seen.add(await text(stateOf(pg, name)));
      await pg.waitForTimeout(100);
    }
    return { ok: seen.size === 1 && seen.has(want), seen: [...seen].join(", ") };
  };

  // Ignore (until replaced), Home Assistant slow to answer.
  {
    const pg = await open("settings=slow");
    await openFromTile(pg);
    check("slow: before — All 11 · Low 4 · Offline 1 · Ignored 2", (await countsOf(pg)) === "All 11 · Low 4 · Offline 1 · Ignored 2", await countsOf(pg));
    const kitchen = rows(pg).filter({ hasText: "Kitchen motion sensor" });
    await kitchen.locator("watchfor-ignore button.ign:not(.more)").click();
    await pg.waitForTimeout(200);
    await kitchen.locator("watchfor-ignore [role=menuitem]", { hasText: /replaced/i }).first().click();
    const fast = await within(pg, "Kitchen motion sensor", "Ignored until replaced");
    const counts = await countsOf(pg);
    const sent = JSON.stringify((await settings(pg)).at(-1));
    check("Ignore: the row says 'Ignored until replaced' within 300 ms, before Home Assistant answers", fast && sent === JSON.stringify({ snooze_battery: "sensor.kitchen_motion_sensor_battery" }) && (await dialog(pg).locator(".bat-ghosts li").count()) === 0, `${await text(stateOf(pg, "Kitchen motion sensor"))} | ${sent}`);
    check("…the counts with it: Low 3 · Ignored 3", counts === "All 11 · Low 3 · Offline 1 · Ignored 3", counts);
    const stop = rows(pg).filter({ hasText: "Kitchen motion sensor" }).getByRole("button", { name: "Stop ignoring: Kitchen motion sensor" });
    check("…its button is Stop ignoring now, waiting while the answer is on its way", (await stop.count()) === 1 && (await stop.isDisabled()));
    // Until Home Assistant answers and reports it (4 s + its report): never back to Low.
    const held = await holds(pg, "Kitchen motion sensor", "Ignored until replaced", 5200);
    check("…stale reports in between never flip it back (5 s, sampled every 100 ms)", held.ok, held.seen);
    check("…answered: the Undo line shows, the state and counts stay", (await dialog(pg).locator(".bat-ghosts li").count()) === 1 && (await text(stateOf(pg, "Kitchen motion sensor"))) === "Ignored until replaced" && (await countsOf(pg)) === "All 11 · Low 3 · Offline 1 · Ignored 3", await countsOf(pg));
    check("…and Stop ignoring can be pressed again", !(await stop.isDisabled()));
    await pg.close();
  }

  // Stop ignoring, Home Assistant slow to answer.
  {
    const pg = await open("settings=slow");
    await openFromTile(pg);
    await rows(pg).filter({ hasText: "Front door lock" }).getByRole("button", { name: "Stop ignoring: Front door lock" }).click();
    const fast = await within(pg, "Front door lock", "Low");
    check("Stop ignoring: the row is Low again within 300 ms (9 %, alert below 20 %), before Home Assistant answers", fast, await text(stateOf(pg, "Front door lock")));
    check("…the counts with it: Low 5 · Ignored 1", (await countsOf(pg)) === "All 11 · Low 5 · Offline 1 · Ignored 1", await countsOf(pg));
    check("…its Ignore is back", (await rows(pg).filter({ hasText: "Front door lock" }).locator("watchfor-ignore button.ign:not(.more)").count()) === 1);
    const held = await holds(pg, "Front door lock", "Low", 5200);
    check("…stale reports never flip it back while Home Assistant catches up", held.ok, held.seen);
    await pg.close();
  }

  // Home Assistant refuses: the row goes back, the error is said.
  {
    const pg = await open("settings=fail");
    await pg.evaluate(() => {
      window.__toasts = [];
      document.addEventListener("hass-notification", (e) => window.__toasts.push(e.detail.message));
    });
    await openFromTile(pg);
    const kitchen = rows(pg).filter({ hasText: "Kitchen motion sensor" });
    await kitchen.locator("watchfor-ignore button.ign:not(.more)").click();
    await pg.waitForTimeout(200);
    await kitchen.locator("watchfor-ignore [role=menuitem]", { hasText: /replaced/i }).first().click();
    check("fails: Ignore still shows at once", await within(pg, "Kitchen motion sensor", "Ignored until replaced"));
    check("…then the row is Low again", await within(pg, "Kitchen motion sensor", "Low", 2000), await text(stateOf(pg, "Kitchen motion sensor")));
    await pg.waitForTimeout(150);
    const toasts = await pg.evaluate(() => window.__toasts);
    check("…the counts as before, its error said (the row's Ignore had re-rendered away)", (await countsOf(pg)) === "All 11 · Low 4 · Offline 1 · Ignored 2" && toasts.some((x) => /timeout/i.test(x)), `${await countsOf(pg)} | ${JSON.stringify(toasts)}`);
    check("…no Undo line (nothing changed)", (await dialog(pg).locator(".bat-ghosts li").count()) === 0);
    await rows(pg).filter({ hasText: "Front door lock" }).getByRole("button", { name: "Stop ignoring: Front door lock" }).click();
    check("fails: Stop ignoring shows Low at once", await within(pg, "Front door lock", "Low"));
    check("…then 'Ignored until replaced' again", await within(pg, "Front door lock", "Ignored until replaced", 2000), await text(stateOf(pg, "Front door lock")));
    await pg.waitForTimeout(150);
    const toasts2 = await pg.evaluate(() => window.__toasts);
    check("…the counts as before, its error said", (await countsOf(pg)) === "All 11 · Low 4 · Offline 1 · Ignored 2" && toasts2.length >= 2, `${await countsOf(pg)} | ${JSON.stringify(toasts2)}`);
    await pg.close();
  }

  // Answered, but the reports don't say it yet: the row keeps its new state, and its Undo line stays (it never
  // leaves before the row is really updated).
  {
    const pg = await open("settings=stale");
    await openFromTile(pg);
    const kitchen = rows(pg).filter({ hasText: "Kitchen motion sensor" });
    await kitchen.locator("watchfor-ignore button.ign:not(.more)").click();
    await pg.waitForTimeout(200);
    await kitchen.locator("watchfor-ignore [role=menuitem]", { hasText: /replaced/i }).first().click();
    await pg.waitForTimeout(600);
    check("stale reports: answered, the Undo line shows", (await dialog(pg).locator(".bat-ghosts li").count()) === 1);
    const held = await holds(pg, "Kitchen motion sensor", "Ignored until replaced", 9500);
    check("…10 s on (past the Undo's 8 s): the row still says it, its Undo line still there", held.ok && (await dialog(pg).locator(".bat-ghosts li").count()) === 1, `${held.seen} | ${await dialog(pg).locator(".bat-ghosts li").count()}`);
    await pg.close();
  }

  // The action column's header is read out as what it holds, whichever button a row has.
  {
    const pg = await open("");
    await openFromTile(pg);
    const head = await dialog(pg).locator(".b-head [role=columnheader]").last().textContent();
    check("the action column's header: 'Actions' (not 'Stop ignoring')", head?.trim() === "Actions", head ?? "");
    await pg.close();
    const lt = await open("lang=lt");
    await openFromTile(lt);
    const ltHead = await dialog(lt).locator(".b-head [role=columnheader]").last().textContent();
    check("lt: 'Veiksmai'", ltHead?.trim() === "Veiksmai", ltHead ?? "");
    await lt.close();
  }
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
  // QA 0.7.1: no actions, so no action column at all: no empty cells, no "Actions" header for a screen reader; the
  // four columns fill the table (an administrator gets five). The level is two tracks (its bar and its value), and
  // every row and the header stay on one line (QA batch 8: the state had wrapped under the name).
  const cols = await dialog(ro).evaluate((d) => {
    const t = d.querySelector(".btable");
    return {
      act: d.querySelectorAll(".b-act").length,
      headers: [...d.querySelectorAll('[role="columnheader"]')].map((h) => h.textContent.trim()),
      cells: [...d.querySelectorAll('.brow')].map((r) => r.querySelectorAll('[role="cell"]').length),
      tracks: getComputedStyle(t).gridTemplateColumns.split(" ").length,
      // Each row on one line: its state beside its name, never wrapped under it.
      wrapped: [...d.querySelectorAll(".brow")].filter((r) => r.querySelector(".b-state").getBoundingClientRect().top >= r.querySelector(".b-n").getBoundingClientRect().bottom).length,
      // Each cell starts within the row's first line (the header's too).
      oneLine: [...d.querySelectorAll(".brow, .b-head")].every((r) => {
        const top = r.getBoundingClientRect().top;
        return [...r.children].every((c) => c.getBoundingClientRect().top - top < 24);
      }),
      text: d.textContent,
    };
  });
  // The level is two columns (its bar, its value on the right): four headers over five tracks.
  check(
    "not an administrator: no action column (no cells, no \"Actions\" header), four columns, each row on one line",
    cols.act === 0 && cols.headers.length === 4 && !cols.headers.includes("Actions") && !/\bActions\b/.test(cols.text) && cols.cells.every((n) => n === 4) && cols.tracks === 5 && cols.wrapped === 0 && cols.oneLine,
    JSON.stringify({ ...cols, text: undefined }),
  );
  {
    // An administrator: the fifth column with its screen-reader header.
    const ad = await open("");
    await openFromTile(ad);
    const a = await dialog(ad).evaluate((d) => ({ headers: d.querySelectorAll('[role="columnheader"]').length, tracks: getComputedStyle(d.querySelector(".btable")).gridTemplateColumns.split(" ").length, sr: d.querySelector(".b-head .b-act .visually-hidden")?.textContent }));
    // Five headers over six tracks (the level's bar and value).
    check("an administrator: five columns, the last one's header \"Actions\" for a screen reader", a.headers === 5 && a.tracks === 6 && a.sr === "Actions", JSON.stringify(a));
    await ad.close();
  }
  // Narrow (a phone) without actions: name, level and when stacked, the state beside; nothing sticks out.
  {
    const nr = await open("admin=0", { width: 390, height: 900 });
    await openFromTile(nr);
    const out = await dialog(nr).evaluate((d) => {
      const bad = [];
      for (const row of d.querySelectorAll(".brow")) {
        const box = row.getBoundingClientRect();
        for (const el of row.querySelectorAll("*")) {
          const r = el.getBoundingClientRect();
          if (r.width && (r.right > box.right + 1 || r.left < box.left - 1)) bad.push(`${el.className || el.tagName}`);
        }
      }
      return { bad, tracks: getComputedStyle(d.querySelector(".btable")).gridTemplateColumns.split(" ").length };
    });
    check("not an administrator at 390: two columns, nothing sticks out", out.tracks === 2 && !out.bad.length, JSON.stringify(out).slice(0, 200));
    await nr.close();
  }
  // QA: Home Assistant sends a user who isn't an administrator from /config back to the Overview: a name opens the
  // battery's own dialog (more-info) instead, and the page stays.
  await ro.evaluate(() => {
    window.__info = [];
    document.addEventListener("hass-more-info", (e) => window.__info.push(e.detail.entityId));
  });
  const startRo = await ro.evaluate(() => location.pathname);
  await rows(ro).filter({ hasText: "Remote" }).locator(".b-name").click();
  await ro.waitForTimeout(300);
  const roAt = await ro.evaluate(() => ({ path: location.pathname, info: window.__info }));
  check("not an administrator: a name opens the battery's dialog in Home Assistant, never /config (the page stays)", roAt.path === startRo && JSON.stringify(roAt.info) === JSON.stringify(["sensor.remote_battery"]) && !(await isOpen(ro)), JSON.stringify(roAt));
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
      // QA batch 8: where the column headers are hidden, a time never stands bare ("Last changed 15:16").
      const head = d.querySelector(".b-head");
      const narrow = !head || getComputedStyle(head).display === "none";
      const times = [...d.querySelectorAll(".b-changed")].map((c) => c.innerText.trim()).filter(Boolean);
      const bare = narrow ? times.filter((x) => /^[\d:.\s]+(AM|PM)?$/.test(x)) : [];
      if (bare.length) bad.push(`bare time: ${bare[0]}`);
      // …on one line with its words (never "Paskutinį kartą keitėsi" over "11:34").
      if (narrow) {
        const split = [...d.querySelectorAll(".b-narrow")].filter((n) => new Set([...n.getClientRects()].filter((r) => r.width).map((r) => Math.round(r.top))).size > 1);
        if (split.length) bad.push(`time on two lines: ${split[0].textContent}`);
      }
      return { bad: [...new Set(bad)].slice(0, 6), rows: d.querySelectorAll(".brow").length, narrow, time: times[0] ?? "" };
    });
    check(`batteries/${lang}/${width}: ${found.rows} rows, nothing cut or wider than the dialog`, found.rows === 61 && !found.bad.length, found.bad.join("; "));
    if (found.narrow) check(`batteries/${lang}/${width}: no column headers, so each time says what it is ("${found.time}")`, !!found.time && !/^[\d:.\s]+$/.test(found.time), found.time);
    await pg.close();
  }
}

// 0.7.1 QA: a battery online whose level reads "nan": "No reading" (its last known level), its own filter; never
// "Offline". Without one there is no such filter.
{
  const pg = await open("batnan=1");
  await openFromTile(pg);
  const hall = rows(pg).filter({ hasText: "Hallway thermometer" });
  check("nan battery: 'No reading', its last known level ('31 %'), never 'Offline'", (await text(hall.locator(".b-state"))) === "No reading" && (await text(hall.locator(".b-v"))) === "31 %", await text(hall));
  const filters = (await dialog(pg).locator(".bat-filter button").allTextContents()).map((x) => x.replace(/\s+/g, " ").trim()).join(" · ");
  check("…its own filter: All 12 · Low 4 · Offline 1 · No reading 1 · Ignored 2", filters === "All 12 · Low 4 · Offline 1 · No reading 1 · Ignored 2", filters);
  await dialog(pg).locator(".bat-filter button", { hasText: "No reading" }).click();
  await pg.waitForTimeout(200);
  check("…'No reading': just it", (await names(pg)).join("|") === "Hallway thermometer", (await names(pg)).join("|"));
  await pg.close();
  const lt = await open("batnan=1&lang=lt");
  await openFromTile(lt);
  const ltHall = rows(lt).filter({ hasText: "Hallway thermometer" });
  check("…lt: 'Nėra duomenų' (never 'Be ryšio')", (await text(ltHall.locator(".b-state"))) === "Nėra duomenų", await text(ltHall));
  await lt.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
