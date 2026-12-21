// 0.7.3 (owner on real HA): a big dashboard spent the minute's reads on monitors' 24 h bars, and the one server the
// owner then opened said "Many charts were read in the last minute. Try again in 42 s." with Try again. Now (mock hass
// as the integration, ?ratelimit=1: the bars may use 14 of the minute's 20 reads, what a person opens all 20):
//  - a dashboard with 30 monitors whose bars are all read (each tile's sparkline, the bars' own share spent), then a
//    server opened: its charts, never the error box;
//  - a monitor's details then: its history read as the person's (on_demand), shown;
//  - ?busy=1 (the minute full even for a click): the charts' loading state says why, counting down, and the charts
//    come by themselves; never an error box, never Try again. LT too.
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
const open = async (q) => {
  const pg = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&push=0&scenario=big&count=30&ratelimit=1&${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(700);
  return pg;
};
const mock = (pg) => pg.evaluate(() => {
  const st = [...window.__wf.hassCache.values()][0].state;
  return { history: st.historyMsgs ?? [], limited: st.limited ?? 0, hostMetrics: (st.hostMetrics ?? []).length };
});
const text = async (loc) => ((await loc.first().textContent().catch(() => "")) ?? "").replace(/\s+/g, " ").trim();
const panel = (pg) => pg.locator("watchfor-panel-card").filter({ has: pg.locator("ul.hlist") }).first();
const dialog = (pg) => pg.locator("watchfor-detail dialog[open]").first();
const charts = (pg) => pg.locator("watchfor-detail watchfor-server-charts").first();
// Every monitor's sparkline read, as a dashboard of bars does on load (one 24 h read per monitor, the bars' share).
const readEveryBar = async (pg) => {
  const tiles = pg.locator("watchfor-panel-card button.mtile");
  const n = await tiles.count();
  for (let i = 0; i < n; i++) {
    await tiles.nth(i).hover();
    // The sparkline shows after the hover's short delay (HOVER_MS), then reads its 24 h.
    await pg.waitForTimeout(450);
  }
  await pg.mouse.move(5, 5);
  await pg.waitForTimeout(600);
  return n;
};
// What the charts' area shows over `ms`: an error box ever, the wait note's texts, charts at the end.
const watchCharts = async (pg, ms) => {
  const seen = { err: false, notes: [], retry: false };
  const until = Date.now() + ms;
  while (Date.now() < until) {
    const c = charts(pg);
    if ((await c.locator(".note.err").count()) > 0) seen.err = true;
    if ((await c.locator("button", { hasText: /Try again|Bandyti dar kartą/ }).count()) > 0) seen.retry = true;
    const note = await text(c.locator(".note.wait"));
    if (note && seen.notes.at(-1) !== note) seen.notes.push(note);
    await pg.waitForTimeout(150);
  }
  seen.cards = await charts(pg).locator("section.metric").count();
  return seen;
};

{
  const pg = await open("");
  const tiles = await readEveryBar(pg);
  const before = await mock(pg);
  const bars = before.history.filter((h) => !h.on_demand);
  check("a dashboard of 30 monitors: every running tile's 24 h bars asked (paused ones have none)", tiles >= 30 && new Set(bars.map((h) => h.monitor_id)).size >= 28, `${tiles} tiles, ${bars.length} reads`);
  check("…more than the bars' share of the minute: some wait (the owner's case)", before.limited >= 10, `${before.limited} waited`);
  // A server opened now.
  await panel(pg).locator("button.hrow").nth(1).click();
  await pg.waitForTimeout(300);
  check("a server opened after it: its dialog", (await dialog(pg).count()) === 1);
  const seen = await watchCharts(pg, 2500);
  check("…its charts load (what a person opens comes first)", seen.cards >= 4, `${seen.cards} charts`);
  check("…never an error box, never Try again", !seen.err && !seen.retry, JSON.stringify(seen));
  check("…no wait needed (the clicks' own share)", seen.notes.length === 0, seen.notes.join(" | "));
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(400);
  // A monitor's details: its history read as the person's.
  await pg.locator("watchfor-panel-card button.mtile").nth(3).click();
  await pg.waitForTimeout(1500);
  const after = await mock(pg);
  const mine = after.history.filter((h) => h.on_demand);
  check("a monitor's details then: its history asked as the person's (on_demand)", mine.length >= 1 && mine.every((h) => h.range === "24h" || h.range === "30d"), JSON.stringify(mine));
  const d = pg.locator("watchfor-detail");
  check("…and shown (its 30 days, no placeholder left)", (await d.locator(".ph").count()) === 0, String(await d.locator(".ph").count()));
  await pg.close();
}

// The minute full even for a click (?busy=1: the first read a person makes waits 3 s): loading, why, counting down,
// then the charts by themselves.
for (const [lang, words] of [
  ["en", /^WatchFor is loading a lot at once\. The charts follow in (\d) s\.$/],
  ["lt", /^WatchFor vienu metu įkelia daug duomenų\. Grafikai atsiras po (\d) s\.$/],
]) {
  const pg = await open(`busy=1&lang=${lang}`);
  await panel(pg).locator("button.hrow").nth(2).click();
  const seen = await watchCharts(pg, 4800);
  const secs = seen.notes.map((n) => Number(n.match(words)?.[1] ?? NaN));
  check(`${lang}: a short wait says why, in plain words`, seen.notes.length > 0 && secs.every((n) => Number.isFinite(n)), seen.notes.join(" | "));
  check(`${lang}: …counting down (3, 2, 1)`, secs.length >= 2 && secs.every((n, i) => i === 0 || n < secs[i - 1]) && secs[0] <= 3, secs.join(","));
  check(`${lang}: …then the charts by themselves`, seen.cards >= 4, `${seen.cards} charts`);
  check(`${lang}: …never an error box, never Try again`, !seen.err && !seen.retry, JSON.stringify({ err: seen.err, retry: seen.retry }));
  check(`${lang}: …read twice (the wait, then the charts)`, (await mock(pg)).hostMetrics === 2, String((await mock(pg)).hostMetrics));
  // Closed while waiting: nothing read after it.
  await pg.keyboard.press("Escape");
  await pg.close();
}
{
  const pg = await open("busy=1");
  await panel(pg).locator("button.hrow").nth(2).click();
  await pg.waitForTimeout(600);
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(3500);
  check("closed while waiting: not read again after it", (await mock(pg)).hostMetrics === 1, String((await mock(pg)).hostMetrics));
  await pg.close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
