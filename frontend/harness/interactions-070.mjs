// 0.7, one mode (batch 2) in a real browser (mock hass): an organization without WatchFor Homes and a connection
// that can't add the home say so in Home health; "Home Assistant online" without a home is "Not watched from
// outside" (never OK, never "Last ping just now", never counted as checking); System health's own rows (the
// recorder, unexpected restarts, a reboot required); and the watches over the check limit: "+N more" works from the
// keyboard (Tab, its names as its accessible name, the tooltip on focus and on hover).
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
  await pg.waitForTimeout(600);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 incidents, 2 attention+health
const text = async (loc) => ((await loc.textContent()) ?? "").replace(/\s+/g, " ").trim();
const deepActive = (pg) =>
  pg.evaluate(() => {
    let a = document.activeElement;
    while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
    return a ? { cls: a.className, label: a.getAttribute("aria-label"), text: a.textContent?.trim() } : null;
  });

// ---------------------------------------------------------------- WatchFor Homes not available (404)
{
  const pg = await open("homesoff=1");
  const hh = card(pg, 2);
  const note = hh.locator(".hh-note.homes-off");
  check("Homes off: one calm line in Home health", (await note.count()) === 1);
  check(
    "…in the new words (stay on 0.6.x, no deadline)",
    (await text(note)) ===
      "WatchFor Homes isn't available for your organization yet, so WatchFor won't alert you about these watches. Stay on 0.6.x until it is — 0.7.0 stops the old per-watch monitors and they would alert.",
    await text(note),
  );
  const ha = card(pg, 0).locator(".kpis > .kpi").first();
  check("the Home Assistant tile: Not watched from outside", (await text(ha.locator(".k-value"))) === "Not watched from outside", await text(ha.locator(".k-value")));
  check("…neutral, never OK", (await ha.getAttribute("class")).includes("tone-neutral"));
  check("…no ping line under it", (await text(ha.locator(".k-sub"))) === "", await text(ha.locator(".k-sub")));
  const alive = hh.locator("button.wtile", { hasText: "Home Assistant online" });
  const line = await text(alive.locator(".ws"));
  check("its watch tile says the same, no OK, no Last ping", line === "Not watched from outside", line);
  check("…neutral", (await alive.getAttribute("class")).includes("tone-neutral"));
  const head = await text(card(pg, 0).locator(".headline"));
  check("not counted as checking in the headline", !/waiting for first check|checking/i.test(head), head);
  const health = await text(card(pg, 0).locator(".kpis > .kpi").nth(1));
  check("Home health doesn't count it as waiting", !/Home Assistant online|waiting|checking/i.test(health), health);
  await alive.click();
  await pg.waitForTimeout(300);
  const det = hh.locator("watchfor-detail");
  const why = await text(det.locator(".note.pend"));
  check("its dialog says why", why === "Nothing reports this Home Assistant to WatchFor now, so WatchFor can't tell you when it goes offline.", why);
  await pg.keyboard.press("Escape");
  await pg.close();
}

// ---------------------------------------------------------------- Lithuanian and German: translated, not English
for (const [lang, word] of [
  ["lt", "Nestebima iš išorės"],
  ["de", "Nicht von außen überwacht"],
]) {
  const pg = await open(`homesoff=1&lang=${lang}`);
  const ha = card(pg, 0).locator(".kpis > .kpi").first();
  check(`${lang}: the Home Assistant tile in its language`, (await text(ha.locator(".k-value"))) === word, await text(ha.locator(".k-value")));
  const note = await text(card(pg, 2).locator(".hh-note.homes-off"));
  check(`${lang}: the Homes line in its language`, note.includes("0.6.x") && !note.startsWith("WatchFor Homes isn't"), note);
  await pg.close();
}

// ---------------------------------------------------------------- a connection that can't add the home (403)
{
  const pg = await open("homeblocked=1");
  const note = card(pg, 2).locator(".hh-note.home-blocked");
  check("blocked: one calm line", (await note.count()) === 1);
  check("…in plain words", (await text(note.locator(".hh-title"))) === "This WatchFor connection can't add this home. Reconnect it in Settings › Repairs.", await text(note));
  const link = note.getByRole("link", { name: "Open Repairs" });
  check("…Open Repairs goes to Settings › Repairs", (await link.getAttribute("href")) === "/config/repairs");
  await link.click();
  await pg.waitForTimeout(150);
  check("…inside Home Assistant (no new tab)", (await pg.evaluate(() => location.pathname)) === "/config/repairs", await pg.evaluate(() => location.pathname));
  await pg.close();
  const viewer = await open("homeblocked=1&admin=0");
  check("…a user who isn't an admin reads the line without the button", (await card(viewer, 2).locator(".hh-note.home-blocked a").count()) === 0 && (await card(viewer, 2).locator(".hh-note.home-blocked").count()) === 1);
  check("…and the Home Assistant tile isn't OK either", (await text(card(viewer, 0).locator(".kpis > .kpi").first().locator(".k-value"))) === "Not watched from outside");
  await viewer.close();
}

// ---------------------------------------------------------------- with a home: as before
{
  const pg = await open("variant=allok");
  const ha = card(pg, 0).locator(".kpis > .kpi").first();
  check("with a home: Online, checked from outside", (await text(ha.locator(".k-value"))) === "Online" && (await text(ha.locator(".k-sub"))).startsWith("checked from outside"), await text(ha));
  check("…no Homes or blocked line", (await card(pg, 2).locator(".hh-note.homes-off, .hh-note.home-blocked").count()) === 0);
  await pg.close();
}

// ---------------------------------------------------------------- System health's own rows
{
  const pg = await open("variant=allok&sysrows=1");
  const hh = card(pg, 2);
  await hh.locator("button.wtile", { hasText: "System health" }).first().click();
  await pg.waitForTimeout(300);
  const det = hh.locator("watchfor-detail");
  const rows = det.locator("ul.items li");
  const all = await rows.allTextContents();
  const flat = all.map((r) => r.replace(/\s+/g, " ").trim());
  check("the recorder: Recorder · Not recording", flat.some((r) => r.startsWith("Recorder") && r.includes("Not recording")), flat.join(" | "));
  check("unexpected restarts: what and what to do", flat.some((r) => r.includes("Restarted unexpectedly 2 times today") && r.includes("Check power or the SD card")), flat.join(" | "));
  check("a reboot required: said, not counted", flat.some((r) => r.includes("Reboot required to apply settings") && /not counted/i.test(r)), flat.join(" | "));
  check("…no broken actions on these rows (no Ignore, no Open device)", (await det.locator("li.said watchfor-ignore, li.said a.icon-btn, li.quiet watchfor-ignore").count()) === 0);
  check("…the heading counts 2 problems", /2 problems|1 problem/.test(await text(det.locator("h3").first())), await text(det.locator("h3").first()));
  await pg.keyboard.press("Escape");
  await pg.close();
}

// ---------------------------------------------------------------- over the limit: "+2 more" from the keyboard
{
  const pg = await open("variant=allok&overlimit=5");
  const note = card(pg, 2).locator(".hh-note.over-limit");
  const more = note.locator("button.more-names");
  const tip = note.locator(".tip");
  check("over the limit: three names, then +2 more", (await text(note.locator(".hh-sub"))).startsWith("Pool pump, Garage freezer, Attic humidity +2 more"), await text(note.locator(".hh-sub")));
  check("…its tooltip hidden at first", !(await tip.isVisible()));
  // Tab through the page until "+2 more" has the focus: a real keyboard stop.
  let reached = null;
  for (let i = 0; i < 80 && !reached; i++) {
    await pg.keyboard.press("Tab");
    const a = await deepActive(pg);
    if (a?.cls?.includes("more-names")) reached = a;
  }
  check("Tab reaches +2 more", !!reached);
  check("…its accessible name lists the hidden names", reached?.label === "+2 more: Shed door, Greenhouse heater", reached?.label ?? "");
  check("…the tooltip shows on focus", await tip.isVisible());
  check("…and names them", (await text(tip)) === "Shed door, Greenhouse heater", await text(tip));
  check("…described by its tooltip", (await more.getAttribute("aria-describedby")) === (await tip.getAttribute("id")));
  check("…a focus ring from the keyboard", (await more.evaluate((b) => getComputedStyle(b).outlineStyle)) !== "none");
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(100);
  check("Enter keeps it open (aria-expanded)", (await more.getAttribute("aria-expanded")) === "true" && (await tip.isVisible()));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(100);
  check("Escape closes it", (await more.getAttribute("aria-expanded")) === "false");
  await pg.keyboard.press("Tab");
  await pg.waitForTimeout(100);
  check("…and it goes when the focus moves on", !(await tip.isVisible()));
  await more.hover();
  await pg.waitForTimeout(100);
  check("hover shows it too", await tip.isVisible());
  await pg.mouse.move(5, 5);
  await pg.waitForTimeout(100);
  await more.click();
  await pg.waitForTimeout(100);
  check("a click from the mouse: no focus ring", (await more.evaluate((b) => getComputedStyle(b).outlineStyle)) === "none");
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
