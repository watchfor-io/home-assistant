// QA 0.7.1 (real HA): Home Assistant regenerates a strategy dashboard on every entity registry change, every card new,
// so an open WatchFor dialog vanished whenever an entity was renamed or added (a watch renamed in the editor, or any
// entity in another tab). The strategy's shouldRegenerate keeps the dashboard unless its layout or language changes.
// Here, as Home Assistant's panel does (harness.js): each dialog open, an entity registry change; the dialog stays, the
// cards are the same elements, the focus where it was. A language change still rebuilds; an HA without the hook
// (?nohook=1) rebuilds as before, without errors.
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
const open = async (q = "") => {
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  // Each card marked, to tell a rebuilt one from the same one.
  await pg.evaluate(() => [...document.querySelectorAll("#view > *")].forEach((el, i) => (el.__mark = `card-${i}`)));
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n);
const sameCards = (pg) => pg.evaluate(() => [...document.querySelectorAll("#view > *")].every((el, i) => el.__mark === `card-${i}`));
const regenerated = (pg) => pg.evaluate(() => window.__regenerated ?? 0);
const isOpen = (loc) => loc.evaluate((d) => d.open).catch(() => false);
const deepActive = (pg) =>
  pg.evaluate(() => {
    let a = document.activeElement;
    while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
    return a ? `${a.tagName}|${a.id}|${(a.getAttribute("aria-label") ?? a.textContent ?? "").replace(/\s+/g, " ").trim().slice(0, 30)}` : "none";
  });
/** An entity renamed in another tab, then Home Assistant's 200 ms and some. */
const renameElsewhere = async (pg) => {
  await pg.evaluate(() => window.__registryChanged());
  await pg.waitForTimeout(600);
};

const DIALOGS = [
  {
    name: "a watch's details",
    q: "",
    open: async (pg) => card(pg, 2).locator("button.wtile", { hasText: "Water leak" }).first().click(),
    dialog: (pg) => card(pg, 2).locator("watchfor-detail dialog"),
  },
  {
    name: "the watch editor",
    q: "",
    open: async (pg) => {
      await card(pg, 2).locator("button.wtile", { hasText: "Water leak" }).first().click();
      await pg.waitForTimeout(500);
      await card(pg, 2).locator("watchfor-detail").getByRole("button", { name: "Edit this watch" }).click();
      await pg.waitForTimeout(400);
      // A half-typed name: kept as typed.
      await card(pg, 2).locator("watchfor-watch-editor #we-name").fill("Water leak (half typed");
    },
    dialog: (pg) => card(pg, 2).locator("watchfor-settings dialog"),
    kept: async (pg) => (await card(pg, 2).locator("watchfor-watch-editor #we-name").inputValue()) === "Water leak (half typed",
  },
  {
    name: "WatchFor settings",
    q: "",
    open: async (pg) => card(pg, 0).getByRole("button", { name: "WatchFor settings" }).click(),
    dialog: (pg) => card(pg, 0).locator("watchfor-settings dialog"),
  },
  {
    name: "Batteries",
    q: "",
    open: async (pg) => card(pg, 2).locator("button.wlink").click(),
    dialog: (pg) => card(pg, 2).locator("dialog.bat-dlg"),
  },
  {
    name: "Review (ignored & paused)",
    q: "variant=cantcheck",
    open: async (pg) => card(pg, 2).locator(".pfoot").getByRole("button", { name: "Review" }).click(),
    dialog: (pg) => card(pg, 2).locator("dialog.sil-dlg"),
  },
  {
    name: "a server",
    q: "variant=allok&servers=1",
    open: async (pg) => pg.locator("watchfor-panel-card").filter({ has: pg.locator("ul.hlist") }).first().locator("button.hrow", { hasText: "edge-eu-1" }).click(),
    dialog: (pg) => pg.locator("watchfor-panel-card").filter({ has: pg.locator("ul.hlist") }).first().locator("watchfor-detail dialog"),
  },
  {
    name: "a monitor's details",
    q: "",
    open: async (pg) => card(pg, 3).locator("button.mtile").first().click(),
    dialog: (pg) => card(pg, 3).locator("watchfor-detail dialog"),
  },
];

for (const d of DIALOGS) {
  const pg = await open(d.q);
  await d.open(pg);
  await pg.waitForTimeout(500);
  const dlg = d.dialog(pg);
  const was = await isOpen(dlg);
  check(`${d.name}: open`, was);
  const focus = await deepActive(pg);
  await renameElsewhere(pg);
  await renameElsewhere(pg);
  check(`…an entity renamed elsewhere (twice): still open, nothing rebuilt`, was && (await isOpen(dlg)) && (await regenerated(pg)) === 0 && (await sameCards(pg)), `regenerated ${await regenerated(pg)}`);
  check("…the focus where it was", (await deepActive(pg)) === focus, `${focus} → ${await deepActive(pg)}`);
  if (d.kept) check("…what was typed kept", await d.kept(pg));
  // Closing still returns the focus into the page (not lost on a removed card).
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(400);
  if (d.name === "the watch editor") {
    // Unsaved edits: Escape asks first; Discard closes.
    const ask = card(pg, 2).locator("watchfor-settings").getByRole("button", { name: "Discard" });
    if (await ask.count()) await ask.click();
    await pg.waitForTimeout(400);
  }
  const after = await deepActive(pg);
  check("…Escape closes it, the focus back on the page (not on nothing)", !(await isOpen(dlg)) && after !== "none" && !after.startsWith("BODY"), after);
  await pg.close();
}

// ---------------------------------------------------------------- what still rebuilds
{
  const pg = await open();
  await card(pg, 2).locator("button.wtile", { hasText: "Water leak" }).first().click();
  await pg.waitForTimeout(500);
  await pg.evaluate(() => window.__hassChanged({ language: "lt", locale: { language: "lt", number_format: "language", time_format: "24" } }));
  await pg.waitForTimeout(600);
  check("the language changed: the dashboard is rebuilt in it (the dialog with it, as before)", (await regenerated(pg)) === 1 && !(await sameCards(pg)));
  await pg.close();
}
{
  // An HA without shouldRegenerate (before 2026.7, or if a later one drops it): registryDependencies, as before.
  const pg = await open("nohook=1");
  await card(pg, 2).locator("button.wtile", { hasText: "Water leak" }).first().click();
  await pg.waitForTimeout(500);
  await renameElsewhere(pg);
  check("without the hook: rebuilt on the registry change, as before (no errors)", (await regenerated(pg)) === 1 && !(await sameCards(pg)) && (await pg.locator("watchfor-panel-card").count()) >= 3);
  check("…the rebuilt dashboard shows WatchFor as before", (await card(pg, 2).locator("button.wtile", { hasText: "Water leak" }).count()) >= 1);
  await pg.close();
}
{
  // A state change only (the registry as it was): nothing to ask.
  const pg = await open();
  await pg.evaluate(() => window.__hassChanged({ states: { ...[...window.__wf.hassCache.values()][0].hass.states } }));
  await pg.waitForTimeout(500);
  check("a state change: never rebuilt", (await regenerated(pg)) === 0 && (await sameCards(pg)));
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exit(failed ? 1 : 0);
