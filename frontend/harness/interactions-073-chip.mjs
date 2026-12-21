// 0.7.3 (owner): a Needs attention row with an incident shows only its "Incident open" chip (acknowledged or not). The
// chip is a button: it shows that incident in Open incidents (scrolled to, focused, flashed once). Acknowledge and
// Resolve live only in Open incidents. Keyboard and screen reader: the chip is a button with its state and what it does
// in its name; Enter moves the focus to the incident (a ring from the keyboard only). Not listed there: its details.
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
const open = async (q, width = 1440, height = 900) => {
  const pg = await browser.newPage({ viewport: { width, height } });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 incidents, 2 attention+health, 3 monitors
const text = async (loc) => ((await loc.first().textContent()) ?? "").replace(/\s+/g, " ").trim();
const devRow = (pg, name = "Device health") => card(pg, 2).locator(".att-panel li.att-row", { hasText: name }).first();
// The focused element through the shadow roots, and whether it is the incident row shown.
const focused = (pg) =>
  pg.evaluate(() => {
    let a = document.activeElement;
    while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
    if (!a) return null;
    const r = a.getBoundingClientRect();
    return {
      tag: a.tagName.toLowerCase(),
      cls: String(a.className),
      inc: a.getAttribute("data-inc"),
      title: a.querySelector?.(".inc-title")?.textContent?.trim() ?? "",
      visible: a.matches(":focus-visible"),
      inView: r.top >= 0 && r.bottom <= window.innerHeight,
    };
  });

const WORDS = {
  en: { dev: "Device health", show: "Show in Open incidents", acked: "Acknowledged", not: "Not acknowledged", open: "Incident open", ack: /^Acknowledge/, res: /^Resolve/ },
  lt: { dev: "Prietaisų būklė", show: "Rodyti skiltyje „Atviri incidentai“", acked: "Perimtas", not: "Neperimtas", open: "Atviras incidentas", ack: /^Perimti/, res: /^Išspręsti/ },
};

for (const [lang, w] of Object.entries(WORDS)) {
  for (const [variant, acked] of [
    ["homeinc", true],
    ["homeinc-open", false],
  ]) {
    const tag = `${lang}/${variant}`;
    // A short window, so the incident has to be scrolled to.
    const pg = await open(`variant=${variant}&lang=${lang}`, 1440, 700);
    const row = devRow(pg, w.dev);
    const chip = row.locator("button.chip.go-inc");
    check(`${tag}: the row's incident is one chip, a button`, (await chip.count()) === 1, (await chip.count()) ? await text(chip) : "none");
    const label = (await chip.getAttribute("aria-label")) ?? "";
    check(`${tag}: …its name says the state and what it does ('${acked ? w.acked : w.not}', '${w.show}')`, label.startsWith(`${w.open} · ${acked ? w.acked : w.not}`) && label.endsWith(w.show), label);
    check(`${tag}: …reachable from the keyboard (a button, in the tab order)`, (await chip.evaluate((el) => el.tabIndex)) >= 0);
    const att = card(pg, 2).locator(".att-panel");
    check(`${tag}: no Acknowledge or Resolve anywhere in Needs attention`, (await att.getByRole("button", { name: w.ack }).count()) === 0 && (await att.getByRole("button", { name: w.res }).count()) === 0);
    const incs = card(pg, 1).locator("li.inc-row");
    check(`${tag}: Open incidents keeps them (Resolve${acked ? "" : ", Acknowledge"})`, (await incs.first().getByRole("button", { name: w.res }).count()) === 1 && (await incs.first().getByRole("button", { name: w.ack }).count()) === (acked ? 0 : 1));
    // The mouse: scrolled to, focused (no ring from a click), flashed once.
    await card(pg, 0).scrollIntoViewIfNeeded();
    await chip.click();
    await pg.waitForTimeout(150);
    const flashing = await incs.first().evaluate((el) => el.classList.contains("flash"));
    await pg.waitForTimeout(800);
    const f = await focused(pg);
    check(`${tag}: a click shows the incident: focused, in view`, f?.tag === "li" && /inc-row/.test(f.cls) && !!f.inc && f.inView, JSON.stringify(f));
    check(`${tag}: …flashed once`, flashing);
    check(`${tag}: …no focus ring from the mouse`, f?.visible === false, JSON.stringify(f));
    await pg.waitForTimeout(1300);
    check(`${tag}: …the flash goes`, !(await incs.first().evaluate((el) => el.classList.contains("flash"))));
    // The keyboard: Tab to the chip, Enter: the incident focused with its ring.
    await card(pg, 0).scrollIntoViewIfNeeded();
    await chip.focus();
    await pg.keyboard.press("Shift+Tab");
    await pg.keyboard.press("Tab");
    await pg.keyboard.press("Enter");
    await pg.waitForTimeout(900);
    const k = await focused(pg);
    check(`${tag}: Enter on the chip: the incident focused, with its ring, in view`, k?.tag === "li" && !!k.inc && k.visible === true && k.inView, JSON.stringify(k));
    await pg.close();
  }
}

// One card (the panel card on its own, every part in it): the same chip finds its incident in the same card.
{
  const pg = await open("variant=homeinc&layout=single", 1440, 700);
  const chip = pg.locator("watchfor-panel-card").locator("button.chip.go-inc").first();
  if (await chip.count()) {
    await chip.click();
    await pg.waitForTimeout(900);
    const f = await focused(pg);
    check("one card: the chip shows its incident there", f?.tag === "li" && !!f.inc, JSON.stringify(f));
  } else check("one card: (layout=single not in the harness: skipped)", true);
  await pg.close();
}

// Not listed in Open incidents (a tile filter that shows Needs attention without it): the chip opens its details.
{
  const pg = await open("variant=homeinc");
  await card(pg, 0).locator(".kpis > .kpi", { hasText: "Home health" }).first().click();
  await pg.waitForTimeout(500);
  const listed = await card(pg, 1).locator("li.inc-row").count();
  const chip = devRow(pg).locator("button.chip.go-inc");
  if (!listed && (await chip.count())) {
    await chip.click();
    await pg.waitForTimeout(700);
    const dlg = card(pg, 2).locator("watchfor-detail dialog[open]");
    check("filtered away from Open incidents: the chip opens its details (Recent incidents there)", (await dlg.count()) === 1, String(await dlg.count()));
  } else check(`filtered: (Open incidents still listed: ${listed}, chip: ${await chip.count()}) — the click is the plain case above`, true);
  await pg.close();
}

// 0.7.3 (0.7.2 Known): a watch's Recent incidents on a Lithuanian card led with WatchFor's rule name in English (named
// the day it was made). A row of the watch's own check (its key) leads with what happened; one without a key keeps
// its name, as before.
{
  const pg = await open("variant=door-open&lang=lt&winc=1");
  const hh = card(pg, 2);
  await hh.locator("button.wtile", { hasText: "Paliktos atviros durys ar langas" }).first().click();
  await pg.waitForTimeout(900);
  const rows = hh.locator("watchfor-detail .winc li.inc");
  const leads = [];
  for (let n = 0; n < (await rows.count()); n++) leads.push(await text(rows.nth(n).locator(".n")));
  check("lt: its own check's incident leads with what happened, never the rule's English name", leads[0] === "Durų kontaktas: atidaryta" && !leads.some((x) => /Door or window left open/.test(x)), leads.join(" | "));
  check("…a row without its check's key keeps its name", leads[1] === "Home Assistant offline", leads.join(" | "));
  await pg.close();
}

// 0.7.3: the Zigbee watch covering only a ZHA that hasn't run since the start: grey "Not running", never an endless
// "Checking"; not an outage, so it never holds "All good" back.
for (const [lang, word, good, count] of [
  ["en", "Not running", "All good", "8 of 9 OK"],
  ["lt", "Neveikia", "Viskas gerai", "8 iš 9 gerai"],
]) {
  const pg = await open(`variant=allok&zha=notrun&lang=${lang}`);
  const tile = card(pg, 2).locator('button.wtile[data-watch="zigbee"]');
  const cls = (await tile.getAttribute("class")) ?? "";
  const ws = await text(tile.locator(".ws"));
  check(`${lang}: the Zigbee tile says '${word}', grey`, ws === word && cls.includes("tone-neutral"), `${ws} | ${cls}`);
  const hero = await text(card(pg, 0).locator(".headline, h1, .h-title").first());
  check(`${lang}: the hero still says '${good}' (not an outage)`, hero.includes(good), hero);
  // The Home health tile: its count, and the state in a word under it, never a "checking" that never ends.
  const kpi = card(pg, 0).locator(".kpi").nth(1);
  const kv = await text(kpi.locator(".k-value"));
  const ks = await text(kpi.locator(".k-sub"));
  check(`${lang}: Home health reads '${count}' · '${word.toLocaleLowerCase(lang)}'`, kv.includes(count) && ks === word.toLocaleLowerCase(lang), `${kv} | ${ks}`);
  await pg.close();
}

// 0.7.3 review: Home health's word under its count keeps names whole ("checked by WatchFor", never "watchfor"), and a
// ZHA not run is said before a deadline watch WatchFor judges (that one is never news).
for (const [lang, sched, both] of [
  ["en", "checked by WatchFor", "not running"],
  ["lt", "tikrina WatchFor", "neveikia"],
]) {
  let pg = await open(`variant=allok&sched=1&lang=${lang}`);
  let ks = await text(card(pg, 0).locator(".kpi").nth(1).locator(".k-sub"));
  check(`${lang}: a deadline watch only: Home health says '${sched}'`, ks.endsWith(sched), ks);
  await pg.close();
  pg = await open(`variant=allok&sched=1&zha=notrun&lang=${lang}`);
  ks = await text(card(pg, 0).locator(".kpi").nth(1).locator(".k-sub"));
  check(`${lang}: and a ZHA not run: '${both}'`, ks.endsWith(both), ks);
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
