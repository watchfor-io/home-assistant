// 0.6.6 in a real browser (mock hass): every "‹" returns to the step the person came from (a stack, and back to a
// watch's Details); every dialog closes on an outside click and on Escape, and one with unsaved edits asks first
// ("Unsaved changes · Discard · Save"); a home watch lists its own incidents (warnings too) even when it still
// names the monitor it had before the home; "What's checked" when a watch is OK.
import { chromium } from "@playwright/test";
// QA 0.7.1 (real shapes): watches, device health, system health, monitors, host (settings/get always sends it), all.
const MENU_ITEMS = 6;
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};
const open = async (q = "scenario=owner&variant=sysint") => {
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n);
const sent = (pg) => pg.evaluate(() => ([...window.__wf.hassCache.values()][0].state.settings ?? []).filter((m) => m.type === "watchfor/settings/set").map((m) => m.changes));
const isOpen = (loc) => loc.evaluate((d) => d.open).catch(() => false);
const title = async (dlg) => ((await dlg.locator("h2").first().textContent()) ?? "").trim();
/** A click on the dimmed page around a modal dialog. */
const outside = async (pg) => {
  await pg.mouse.click(8, 990);
  await pg.waitForTimeout(250);
};

// ---------------------------------------------------------------- "‹" goes back to where the person came from
{
  const pg = await open();
  const hh = card(pg, 2);
  const s = hh.locator("watchfor-settings dialog");

  await hh.locator(".pfoot").getByRole("button", { name: "Edit watches" }).click();
  await pg.waitForTimeout(400);
  await s.getByRole("button", { name: "Change: System health" }).click();
  await pg.waitForTimeout(200);
  check("Edit watches › System health: its page", (await title(s)) === "System health: what's counted");
  await s.getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(200);
  check("…‹ returns to Watches (not the settings menu)", (await title(s)) === "Watches", await title(s));
  await s.getByRole("button", { name: "Change: Device health" }).click();
  await pg.waitForTimeout(200);
  await s.getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(200);
  check("Edit watches › Device health › ‹ returns to Watches", (await title(s)) === "Watches");
  check("…the first step has no ‹ (opened from the panel)", (await s.getByRole("button", { name: "Back" }).count()) === 0);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);

  // The gear: menu › a section › ‹ → menu.
  await card(pg, 0).getByRole("button", { name: "WatchFor settings" }).click();
  await pg.waitForTimeout(400);
  const gs = card(pg, 0).locator("watchfor-settings dialog");
  await gs.locator(".mi", { hasText: "System health" }).click();
  await pg.waitForTimeout(200);
  await gs.getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(200);
  check("gear › System health › ‹ returns to the menu", (await gs.locator(".mi").count()) === MENU_ITEMS);
  await gs.locator(".mi", { hasText: "Add or edit watches" }).click();
  await pg.waitForTimeout(300);
  await gs.getByRole("button", { name: "Change: System health" }).click();
  await pg.waitForTimeout(200);
  await gs.getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(200);
  check("gear › watches › System health › ‹ → watches", (await title(gs)) === "Watches");
  await gs.getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(200);
  check("…‹ again → the menu", (await gs.locator(".mi").count()) === MENU_ITEMS);
  await gs.getByRole("button", { name: "Close" }).click();
  await pg.waitForTimeout(200);
  await card(pg, 0).getByRole("button", { name: "WatchFor settings" }).click();
  await pg.waitForTimeout(400);
  check("closing closes the whole stack (it opens at the menu again)", (await gs.locator(".mi").count()) === MENU_ITEMS);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);

  // A watch's Details › Edit this watch › ‹ → back to the Details.
  await hh.locator("button.wtile", { hasText: "System health" }).first().click();
  await pg.waitForTimeout(500);
  const det = hh.locator("watchfor-detail");
  await det.getByRole("button", { name: "Edit this watch" }).click();
  await pg.waitForTimeout(400);
  const ds = det.locator("watchfor-settings dialog");
  check("Details › Edit this watch: System health's page", (await title(ds)) === "System health: what's counted");
  await ds.getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(500);
  check("…‹ returns to System health's Details", (await isOpen(det.locator("dialog").first())) && ((await det.locator("#wf-d-title").textContent()) ?? "").trim() === "System health" && !(await isOpen(ds)));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);

  // Device health's Details › Change (its scope) › ‹ → its Details.
  await hh.locator("button.wtile", { hasText: "Device health" }).first().click();
  await pg.waitForTimeout(500);
  await det.locator(".scope").getByRole("link", { name: "Change" }).click();
  await pg.waitForTimeout(400);
  check("Details › Change: Device health's page", ((await title(ds)) ?? "").includes("Device health"));
  await ds.getByRole("button", { name: "Back" }).click();
  await pg.waitForTimeout(500);
  check("…‹ returns to Device health's Details", ((await det.locator("#wf-d-title").textContent()) ?? "").trim() === "Device health");
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);

  // Footer Change / Add a watch: opened from the panel, nothing to go back to.
  await hh.locator(".pfoot").getByRole("button", { name: "Change" }).click();
  await pg.waitForTimeout(400);
  check("footer Change: no ‹ (came from the panel)", (await s.getByRole("button", { name: "Back" }).count()) === 0);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  await hh.locator(".pfoot").getByRole("button", { name: "Add a watch" }).click();
  await pg.waitForTimeout(400);
  check("Add a watch: no ‹", (await s.getByRole("button", { name: "Back" }).count()) === 0);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  await pg.close();
}

// ---------------------------------------------------------------- every dialog: outside click and Escape close it
{
  const pg = await open();
  const hh = card(pg, 2);
  const cases = [
    ["Details", async () => hh.locator("button.wtile", { hasText: "Backups" }).first().click(), () => hh.locator("watchfor-detail dialog").first()],
    ["Watches", async () => hh.locator(".pfoot").getByRole("button", { name: "Edit watches" }).click(), () => hh.locator("watchfor-settings dialog")],
    ["Add a watch", async () => hh.locator(".pfoot").getByRole("button", { name: "Add a watch" }).click(), () => hh.locator("watchfor-settings dialog")],
    ["Device health settings", async () => hh.locator(".pfoot").getByRole("button", { name: "Change" }).click(), () => hh.locator("watchfor-settings dialog")],
    ["Ignored & paused", async () => hh.locator(".pfoot").getByRole("button", { name: "Review" }).click(), () => hh.locator("dialog.sil-dlg")],
    ["Settings menu", async () => card(pg, 0).getByRole("button", { name: "WatchFor settings" }).click(), () => card(pg, 0).locator("watchfor-settings dialog")],
  ];
  for (const [name, openIt, dlg] of cases) {
    await openIt();
    await pg.waitForTimeout(450);
    check(`${name}: opens`, await isOpen(dlg()));
    await outside(pg);
    check(`${name}: an outside click closes it`, !(await isOpen(dlg())));
    await openIt();
    await pg.waitForTimeout(450);
    await pg.keyboard.press("Escape");
    await pg.waitForTimeout(250);
    check(`${name}: Escape closes it`, !(await isOpen(dlg())));
  }
  // The confirm dialog (Resolve) as well.
  const p2 = await open("scenario=owner&variant=twoinc");
  const res = card(p2, 1).getByRole("button", { name: /^Resolve: / }).first();
  await res.click();
  await p2.waitForTimeout(300);
  const conf = p2.locator("watchfor-confirm dialog").first();
  check("Confirm: opens", await isOpen(conf));
  await outside(p2);
  check("Confirm: an outside click cancels it", !(await isOpen(conf)));
  await res.click();
  await p2.waitForTimeout(300);
  await p2.keyboard.press("Escape");
  await p2.waitForTimeout(250);
  check("Confirm: Escape cancels it", !(await isOpen(conf)));
  await p2.close();

  // Unsaved edits: never dropped silently.
  await hh.locator("button.wtile", { hasText: "System health" }).first().click();
  await pg.waitForTimeout(500);
  const det = hh.locator("watchfor-detail");
  await det.getByRole("button", { name: "Edit this watch" }).click();
  await pg.waitForTimeout(400);
  const s = det.locator("watchfor-settings dialog");
  await s.locator("input[type=number]").fill("14");
  for (const [how, act] of [
    ["Escape", () => pg.keyboard.press("Escape")],
    ["an outside click", () => outside(pg)],
    ["×", () => s.getByRole("button", { name: "Close" }).click()],
    ["‹", () => s.getByRole("button", { name: "Back" }).click()],
  ]) {
    await act();
    await pg.waitForTimeout(250);
    const bar = s.locator(".unsaved");
    check(`unsaved edits + ${how}: stays open and asks`, (await isOpen(s)) && /Unsaved changes/.test((await bar.textContent()) ?? "") && (await bar.getByRole("button", { name: "Discard" }).count()) === 1 && (await bar.getByRole("button", { name: "Save" }).count()) === 1);
  }
  await s.locator(".unsaved").getByRole("button", { name: "Save" }).click();
  await pg.waitForTimeout(500);
  check("…Save saves it and closes", JSON.stringify((await sent(pg)).at(-1)) === JSON.stringify({ update_days: 14 }) && !(await isOpen(s)));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  await hh.locator(".pfoot").getByRole("button", { name: "Change" }).click();
  await pg.waitForTimeout(400);
  // Two settings dialogs exist by now (the panel's, and the one opened from the Details): the open one.
  const hs = hh.locator("watchfor-settings dialog[open]");
  const before = (await sent(pg)).length;
  await hs.getByRole("button", { name: "Only MQTT" }).click();
  await outside(pg);
  check("Device health: changed + outside click asks", (await hs.count()) === 1 && (await hs.locator(".unsaved").count()) === 1);
  await hs.locator(".unsaved").getByRole("button", { name: "Discard" }).click();
  await pg.waitForTimeout(300);
  check("…Discard closes without saving", (await hs.count()) === 0 && (await sent(pg)).length === before);
  await hh.locator(".pfoot").getByRole("button", { name: "Change" }).click();
  await pg.waitForTimeout(400);
  check("…and it opens again as saved (nothing kept from the discarded edit)", !(await hs.locator(".unsaved").count()) && (await hs.locator("fieldset").first().locator("input[type=checkbox]:checked").count()) === 5);
  await pg.keyboard.press("Escape");
  await pg.close();
}

// ---------------------------------------------------------------- a home watch's incidents; "What's checked"
{
  const pg = await open();
  const hh = card(pg, 2);
  await hh.locator("button.wtile", { hasText: "System health" }).first().click();
  await pg.waitForTimeout(700);
  const det = hh.locator("watchfor-detail");
  const rows = det.locator(".winc li.inc");
  const texts = (await rows.allTextContents()).map((x) => x.replace(/\s+/g, " ").trim());
  check("System health lists its own warnings, newest first", texts.length === 2 && /1 integration failing/.test(texts[0] ?? "") && /1 update waiting/.test(texts[1] ?? ""), texts.join(" | "));
  check("…the open one says so, the other how long it lasted", /open/.test(texts[0] ?? "") && /7 h 25 min/.test(texts[1] ?? ""), texts.join(" | "));
  check("…with severity for screen readers", (await rows.first().locator(".visually-hidden").textContent())?.includes("Warning"));
  check("…each links to its WatchFor incident", (await det.locator(".winc a[href$='/6256']").count()) === 1 && (await det.locator(".winc a[href$='/6248']").count()) === 1);
  check("…and All incidents opens the home's list", ((await det.locator(".winc a.all-inc").getAttribute("href")) ?? "").endsWith("?tab=incidents"));
  check("…never 'No downtime' (the retired monitor it still names isn't read)", !/No downtime/.test((await det.locator("dialog").first().textContent()) ?? ""));
  check("…read once, for this watch", (await pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.watchIncidents?.at(-1)?.watch)) === "system_health");
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  await hh.locator("button.wtile", { hasText: "Backups" }).first().click();
  await pg.waitForTimeout(500);
  const okText = (await det.locator("dialog").first().textContent()) ?? "";
  check("an OK watch: 'What's checked', never 'What's wrong'", /What's checked/.test(okText) && !/What's wrong/.test(okText));
  check("…and no incidents of its own says so", /No incidents in the last 30 days/.test(okText));
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} check(s) failed` : "all checks passed");
process.exit(failed ? 1 : 0);
