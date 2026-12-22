// 0.7, one mode (batch 2) in a real browser (mock hass): an organization without WatchFor Homes and a connection
// that can't add the home say so in Home health; "Home Assistant online" without a home is "Not watched from
// outside" (never OK, never "Last ping just now", never counted as checking); System health's own rows (the
// recorder, unexpected restarts, a reboot required); and the watches over the check limit: "+N more" works from the
// keyboard (Tab, its names as its accessible name, the tooltip on focus and on hover).
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";
import { heroVsBlock } from "./hero-075.mjs";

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
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 needs attention (0.7.5: incidents in it), 2 Home health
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

// ---------------------------------------------------------------- a new install: never "stay on 0.6.x"
{
  const pg = await open("homesoff=new");
  const note = await text(card(pg, 2).locator(".hh-note.homes-off"));
  check(
    "new install: the Homes line in its own words",
    note === "WatchFor Homes isn't available for your organization yet — your watches still work in Home Assistant, but WatchFor can't alert you about them.",
    note,
  );
  await pg.close();
  const lt = await open("homesoff=new&lang=lt");
  const ltNote = await text(card(lt, 2).locator(".hh-note.homes-off"));
  check("…lt: in its language, no 0.6.x", ltNote.startsWith("WatchFor Homes funkcija") && !ltNote.includes("0.6"), ltNote);
  await lt.close();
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

// ---------------------------------------------------------------- a home removed in WatchFor
{
  const pg = await open("homeremoved=1");
  const note = card(pg, 2).locator(".hh-note.home-removed");
  check("removed: one calm line", (await note.count()) === 1);
  check(
    "…in plain words",
    (await text(note.locator(".hh-title"))) ===
      "This home was removed from WatchFor, so nothing watches it from outside. Add it again in Settings › Repairs.",
    await text(note),
  );
  const link = note.getByRole("link", { name: "Open Repairs" });
  check("…Open Repairs goes to Settings › Repairs", (await link.getAttribute("href")) === "/config/repairs");
  check("…the Home Assistant tile isn't OK", (await text(card(pg, 0).locator(".kpis > .kpi").first().locator(".k-value"))) === "Not watched from outside");
  check("…and says why", (await text(card(pg, 0).locator(".kpis > .kpi").first().locator(".k-sub"))) === "this home was removed in WatchFor");
  await link.click();
  await pg.waitForTimeout(150);
  check("…inside Home Assistant (no new tab)", (await pg.evaluate(() => location.pathname)) === "/config/repairs", await pg.evaluate(() => location.pathname));
  await pg.close();
  const lt = await open("homeremoved=1&lang=lt");
  const ltNote = await text(card(lt, 2).locator(".hh-note.home-removed .hh-title"));
  check("…lt: in its language", ltNote.startsWith("Šie namai pašalinti iš WatchFor"), ltNote);
  const ltSub = await text(card(lt, 0).locator(".kpis > .kpi").first().locator(".k-sub"));
  check("…lt: the tile says why", ltSub === "šie namai pašalinti iš WatchFor", ltSub);
  await lt.close();
  const viewer = await open("homeremoved=1&admin=0");
  check("…a user who isn't an admin reads the line without the button", (await card(viewer, 2).locator(".hh-note.home-removed a").count()) === 0 && (await card(viewer, 2).locator(".hh-note.home-removed").count()) === 1);
  await viewer.close();
}

// ---------------------------------------------------------------- with a home: as before
{
  const pg = await open("variant=allok");
  const ha = card(pg, 0).locator(".kpis > .kpi").first();
  check("with a home: Online, checked from outside", (await text(ha.locator(".k-value"))) === "Online" && (await text(ha.locator(".k-sub"))).startsWith("checked from outside"), await text(ha));
  check("…no Homes, blocked or removed line", (await card(pg, 2).locator(".hh-note.homes-off, .hh-note.home-blocked, .hh-note.home-removed").count()) === 0);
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
  check("unexpected restarts: what and what to do", flat.some((r) => r.includes("Restarted unexpectedly 2 times in the last 24 hours") && r.includes("Check the power supply or storage")), flat.join(" | "));
  check("a reboot required: said, not counted", flat.some((r) => r.includes("Reboot required to apply settings") && /not counted/i.test(r)), flat.join(" | "));
  check("…no broken actions on these rows (no Ignore, no Open device)", (await det.locator("li.said watchfor-ignore, li.said a.icon-btn, li.quiet watchfor-ignore").count()) === 0);
  // Batch 3: their own words, never "1 integration failing" or "1 problem".
  const heading = await text(det.locator("h3").first());
  check("…the heading: Recorder stopped saving history · 2 unexpected restarts in the last 24 hours", heading.endsWith("Recorder stopped saving history · 2 unexpected restarts in the last 24 hours"), heading);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(150);
  const generic = /integrations? failing|\b\d+ problems?\b(?! ·)/;
  const head = await text(card(pg, 0).locator(".headline"));
  // 0.7.5 (owner): "Needs attention" with the block's badge (amber), no names; their own words are in Needs attention
  // (below).
  const hv = await heroVsBlock(pg);
  check("the headline: 'Needs attention' with the block's amber badge, no names", hv.same && hv.tone === "warning" && !/Recorder|integration failing/.test(head), hv.text);
  const tile = card(pg, 0).locator(".kpis > .kpi", { hasText: "Home health" });
  const sub = await text(tile.locator(".k-sub"));
  // 0.7.3 (variant A1): the tile counts only.
  check("the Home health tile counts, never names", /^\d+ watches$/.test(sub), sub);
  const wtile = await text(hh.locator('button.wtile[data-watch="system_health"] .ws'));
  check("…and System health's own tile", wtile === "Recorder stopped saving history · 2 unexpected restarts in the last 24 hours", wtile);
  // 0.7.5: "<watch> — <what's wrong>", the phrase mid-line in lower case.
  const sysRow = card(pg, 1).locator("li.na-row", { hasText: "System health" }).first();
  const row = await text(sysRow);
  const said = await text(sysRow.locator(".na-status"));
  check("Needs attention says it the same way", said === "recorder stopped saving history · 2 unexpected restarts in the last 24 hours" && !generic.test(row.replace(said, "")), row);
  await pg.close();
  // In German and Lithuanian: the backend's names (Home Assistant's language) and the card's own words.
  for (const [lang, sys, words] of [
    ["de", "Systemzustand", "Recorder speichert keinen Verlauf mehr · 2 unerwartete Neustarts in den letzten 24 Stunden"],
    ["lt", "Sistemos būklė", "Istorijos įrašymas sustojo · 2 netikėti persikrovimai per paskutines 24 valandas"],
  ]) {
    const p = await open(`variant=allok&sysrows=1&lang=${lang}`);
    const name = await text(card(p, 2).locator('button.wtile[data-watch="system_health"] .wn'));
    const line = await text(card(p, 2).locator('button.wtile[data-watch="system_health"] .ws'));
    check(`${lang}: System health's tile named in Home Assistant's language`, name === sys, name);
    check(`${lang}: …and its line in the card's words`, line === words, line);
    const dh = await text(card(p, 2).locator('button.wtile[data-watch="device_health"] .wn'));
    check(`${lang}: Device health and the suggested watches too (no English left)`, !/Device health|Water leak|Appliance reports/.test(await text(card(p, 2).locator(".wgrid"))), dh);
    await p.close();
  }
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
  // (The NBSP batch keeps "+2 more" together with a no-break space: the same words.)
  check("…its accessible name lists the hidden names", reached?.label?.replace(/\u00a0/g, " ") === "+2 more: Shed door, Greenhouse heater", reached?.label ?? "");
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

// ---------------------------------------------------------------- "+N more" at phone width, light and dark
{
  const lum = (rgb) => {
    const [r, g, b] = rgb.match(/[\d.]+/g).slice(0, 3).map((v) => {
      const c = Number(v) / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const contrast = (a, b) => {
    const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
    return (x + 0.05) / (y + 0.05);
  };
  for (const theme of ["light", "dark"]) {
    for (const lang of ["en", "lt", "de"]) {
      const pg = await open(`variant=allok&overlimit=5&theme=${theme}&lang=${lang}`, { width: 390, height: 900 });
      const note = card(pg, 2).locator(".hh-note.over-limit");
      const more = note.locator("button.more-names");
      const tip = note.locator(".tip");
      await more.scrollIntoViewIfNeeded();
      await more.focus();
      await pg.waitForTimeout(150);
      const box = await tip.boundingBox();
      const title = await note.locator(".hh-title").boundingBox();
      const label = `${theme}/${lang}/390`;
      check(`${label}: the tooltip shows`, await tip.isVisible());
      check(`${label}: …fully inside the viewport`, !!box && box.x >= 0 && box.x + box.width <= 390 && box.y >= 0, JSON.stringify(box));
      const overlaps = !!box && !!title && box.y < title.y + title.height && box.y + box.height > title.y && box.x < title.x + title.width && box.x + box.width > title.x;
      check(`${label}: …never over the note's title`, !overlaps, JSON.stringify({ box, title }));
      const colors = await tip.evaluate((el) => ({ fg: getComputedStyle(el).color, bg: getComputedStyle(el).backgroundColor }));
      const ratio = contrast(colors.fg, colors.bg);
      check(`${label}: …readable (contrast ${ratio.toFixed(1)}:1)`, ratio >= 4.5, JSON.stringify(colors));
      const cardBg = await card(pg, 2).evaluate((el) => {
        const panel = el.shadowRoot?.querySelector(".panel, ha-card") ?? el;
        return getComputedStyle(panel).backgroundColor;
      });
      if (!/rgba\(0, 0, 0, 0\)|transparent/.test(cardBg)) check(`${label}: …and stands out on the card`, contrast(colors.bg, cardBg) >= 3, JSON.stringify({ tip: colors.bg, card: cardBg }));
      await pg.close();
    }
  }
  // Room above on a wide screen: it opens above as before.
  const pg = await open("variant=allok&overlimit=5", { width: 1440, height: 900 });
  const note = card(pg, 2).locator(".hh-note.over-limit");
  await note.locator("button.more-names").hover();
  await pg.waitForTimeout(150);
  const tb = await note.locator(".tip").boundingBox();
  const mb = await note.locator("button.more-names").boundingBox();
  check("1440: the tooltip inside the viewport", !!tb && tb.x >= 0 && tb.x + tb.width <= 1440, JSON.stringify(tb));
  check("1440: …and never over the title", !(await note.locator(".tip").evaluate((el) => el.classList.contains("below"))) || (!!tb && !!mb && tb.y >= mb.y), JSON.stringify({ tb, mb }));
  await pg.close();
}

// ---------------------------------------------------------------- QA: waiting for a slot, never "OK · Last ping"
{
  const pg = await open("scenario=owner&slot=1");
  const alive = card(pg, 2).locator("button.wtile", { hasText: /Home Assistant online/ }).first();
  const line = await text(alive.locator(".ws"));
  check("waiting for a slot: the online tile isn't OK", line === "Not watched from outside · waiting for a slot", line);
  check("…neutral, no Last ping", (await alive.getAttribute("class")).includes("tone-neutral") && !/Last ping/.test(await text(alive)));
  await pg.close();
}

// ---------------------------------------------------------------- QA: a watch of your own, edited in the panel
{
  // Its sensors are gone: the sensor picker stays in its dialog (Replace…); 0.7.1: "Edit this watch" opens its editor.
  const pg = await open("scenario=owner&variant=gone050");
  const hh = card(pg, 2);
  await hh.locator("button.wtile", { hasText: "Water leak" }).first().click();
  await pg.waitForTimeout(500);
  const det = hh.locator("watchfor-detail");
  await det.locator("watchfor-gone").getByRole("button", { name: "Replace…" }).first().click();
  await pg.waitForTimeout(500);
  const pick = det.locator("watchfor-gone .pick");
  check("gone sensors: the sensor picker, in its dialog", (await pick.count()) === 1 && (await pick.isVisible()));
  await det.getByRole("button", { name: "Edit this watch" }).click();
  await pg.waitForTimeout(700);
  const ed = hh.locator("watchfor-settings dialog[open] watchfor-watch-editor");
  check("…Edit this watch → its editor, still in the panel", (await ed.count()) === 1 && (await pg.evaluate(() => location.pathname)) === "/harness/index.html");
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  // The Watches list: that watch's row offers its sensor picker; only Something else leaves.
  await hh.locator(".pfoot").getByRole("button", { name: "Edit watches" }).click();
  await pg.waitForTimeout(500);
  const ws = hh.locator("watchfor-settings dialog");
  const yours = ws.locator("fieldset", { hasText: "Your watches" });
  check("…the list: no Home Assistant link on any watch's row", (await yours.locator("a").count()) === 0);
  await yours.getByRole("button", { name: "Choose sensors: Water leak" }).click();
  await pg.waitForTimeout(700);
  check("…its Choose sensors → the watch's sensor picker", (await det.locator("watchfor-gone .pick").count()) === 1 && (await det.locator("watchfor-gone .pick").isVisible()));
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
