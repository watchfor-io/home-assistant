// 0.7.4 known: with two entries on different WatchFor servers, incident numbers can collide. A Needs attention row's
// "Incident open" chip shows its own entry's incident in Open incidents (found by entry and number), from the mouse and
// from the keyboard; never the other server's row with the same number. The payload is the integration's
// (?v074=two_servers: test/fixtures/v074-known.json, written by tests/test_v074_known_card.py).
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
const focused = (pg) =>
  pg.evaluate(() => {
    let a = document.activeElement;
    while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
    if (!a) return null;
    const r = a.getBoundingClientRect();
    return { tag: a.tagName.toLowerCase(), inc: a.getAttribute("data-inc"), visible: a.matches(":focus-visible"), inView: r.top >= 0 && r.bottom <= window.innerHeight };
  });

const pg = await browser.newPage({ viewport: { width: 1440, height: 700 } });
pg.on("pageerror", (e) => check("no page errors", false, e.message));
await pg.goto(`${base}?view=v2&push=0&scenario=owner&v074=two_servers`);
await pg.waitForFunction(() => window.__wf?.ready === true);
await pg.waitForTimeout(700);

const rows = pg.locator("watchfor-panel-card li.inc-row");
const keys = await rows.evaluateAll((els) => els.map((el) => el.getAttribute("data-inc")));
check("Open incidents lists both, each by its entry and number", JSON.stringify([...keys].sort()) === JSON.stringify(["entry-cloud|101", "entry-self|101"]), JSON.stringify(keys));
const chips = pg.locator("watchfor-panel-card li.att-row button.chip.go-inc");
const n = await chips.count();
check("two Needs attention rows with an incident chip (one per server)", n === 2, String(n));

const byMouse = [];
for (let k = 0; k < n; k++) {
  await pg.evaluate(() => window.scrollTo(0, 0));
  await chips.nth(k).click();
  await pg.waitForTimeout(900);
  const f = await focused(pg);
  byMouse.push(f?.inc ?? null);
  check(`chip ${k + 1} (mouse): its incident focused, in view, no ring`, f?.tag === "li" && !!f.inc && f.inView && f.visible === false, JSON.stringify(f));
}
check("…each chip its own entry's incident (never the same row twice)", new Set(byMouse).size === 2 && byMouse.every(Boolean), JSON.stringify(byMouse));

const byKeys = [];
for (let k = 0; k < n; k++) {
  await pg.evaluate(() => window.scrollTo(0, 0));
  await chips.nth(k).focus();
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(900);
  const f = await focused(pg);
  byKeys.push(f?.inc ?? null);
  check(`chip ${k + 1} (keyboard): its incident focused, with its ring`, f?.tag === "li" && !!f.inc && f.inView && f.visible === true, JSON.stringify(f));
}
check("…the same incidents from the keyboard as from the mouse", JSON.stringify(byKeys) === JSON.stringify(byMouse), JSON.stringify(byKeys));

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exit(failed ? 1 : 0);
