// 0.7.4 known: with two entries on different WatchFor servers, incident numbers can collide. 0.7.5: each incident is
// its own row of Needs attention (found by entry and number), and its buttons act on its own entry's incident (the
// service call names the entry), from the mouse and from the keyboard; never the other server's with the same number.
// The payload is the integration's (?v074=two_servers: test/fixtures/v074-known.json, written by
// tests/test_v074_known_card.py).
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

const rows = pg.locator("watchfor-panel-card li.na-row.inc");
const keys = await rows.evaluateAll((els) => els.map((el) => el.getAttribute("data-inc")));
check("Needs attention lists both, each by its entry and number", JSON.stringify([...keys].sort()) === JSON.stringify(["entry-cloud|101", "entry-self|101"]), JSON.stringify(keys));
check("…never the same row twice (one row per incident)", new Set(keys).size === keys.length && (await pg.locator("watchfor-panel-card li.na-row").count()) === 2, String(await pg.locator("watchfor-panel-card li.na-row").count()));
const n = await rows.count();
await pg.close();
// One fresh page per row and per way (the harness's mock acknowledges a number in every entry).
const page = async () => {
  const p = await browser.newPage({ viewport: { width: 1440, height: 700 } });
  p.on("pageerror", (e) => check("no page errors", false, e.message));
  await p.goto(`${base}?view=v2&push=0&scenario=owner&v074=two_servers`);
  await p.waitForFunction(() => window.__wf?.ready === true);
  await p.waitForTimeout(700);
  return p;
};
const sentSince = (p, from) => p.evaluate((n) => [...window.__wf.hassCache.values()][0].state.services.slice(n).filter((x) => x.domain === "watchfor"), from);

const byMouse = [];
const byKeys = [];
for (const way of ["mouse", "keyboard"]) {
  for (let k = 0; k < n; k++) {
    const p = await page();
    const row = p.locator("watchfor-panel-card li.na-row.inc").nth(k);
    const entry = ((await row.getAttribute("data-inc")) ?? "").split("|")[0];
    const ack = row.getByRole("button", { name: /^Acknowledge/ });
    if (way === "mouse") await ack.click();
    else {
      await ack.focus();
      const f = await focused(p);
      check(`row ${k + 1} (keyboard): Acknowledge reached, with its ring`, f?.tag === "button" && f.visible === true, JSON.stringify(f));
      await p.keyboard.press("Enter");
    }
    await p.waitForTimeout(500);
    const sent = await sentSince(p, 0);
    (way === "mouse" ? byMouse : byKeys).push(sent[0]?.data?.config_entry_id ?? null);
    check(`row ${k + 1} (${way}): Acknowledge asks for incident 101 of its own entry (${entry})`, sent.length === 1 && sent[0].service === "acknowledge_incident" && String(sent[0].data.incident_id) === "101" && sent[0].data.config_entry_id === entry, JSON.stringify(sent));
    if (way === "mouse") {
      const f = await focused(p);
      check(`row ${k + 1} (mouse): no focus ring from the click`, f?.visible !== true, JSON.stringify(f));
    }
    await p.close();
  }
}
check("…each row its own entry's incident", new Set(byMouse).size === 2 && byMouse.every(Boolean), JSON.stringify(byMouse));
check("…the same entries from the keyboard as from the mouse", JSON.stringify(byKeys) === JSON.stringify(byMouse), JSON.stringify(byKeys));

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exit(failed ? 1 : 0);
