// 0.7.4 (owner, item 4: B): an Open incidents row (0.7.5: an incident's row in Needs attention) says how long its incident has been open ("open for 52 min",
// "atidarytas jau 52 min."), as its watch's dialog says it, never when it opened ("opened 17:18"); when it opened is
// on hover. English and Lithuanian, 1440 and 390 px: on one line, nothing wider than the screen, and the same words
// as the watch's dialog for the same incident.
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
const OPEN = { en: /^open for (<1|\d)/u, lt: /^atidarytas jau (<1|\d)/u };
const OPENED = { en: /\bopened\b/u, lt: /^atidarytas (?!jau)/u };

for (const lang of ["en", "lt"]) {
  for (const width of [1440, 390]) {
    const tag = `${lang} ${width}`;
    const pg = await browser.newPage({ viewport: { width, height: width < 600 ? 1400 : 1000 } });
    pg.on("pageerror", (e) => check(`${tag}: no page errors`, false, e.message));
    await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=homeinc&foreigninc=1&lang=${lang}`);
    await pg.waitForFunction(() => window.__wf?.ready === true);
    await pg.waitForTimeout(700);
    const rows = pg.locator("watchfor-panel-card").nth(1).locator("li.na-row.inc");
    const n = await rows.count();
    check(`${tag}: Needs attention has incident rows`, n >= 2, String(n));
    const said = await rows.evaluateAll((els) =>
      els.map((el) => {
        // 0.7.5: after its source on the row's second line ("Device health · open for 8 h 32 min").
        const s = el.querySelector(".na-ctx .na-src > .since");
        return { text: (s?.textContent ?? "").replace(/\u00a0/g, " "), title: s?.getAttribute("title") ?? "", lines: s ? s.getClientRects().length : 0 };
      }),
    );
    check(`${tag}: every row says how long it has been open`, said.every((x) => OPEN[lang].test(x.text)), JSON.stringify(said.map((x) => x.text)));
    check(`${tag}: …never when it opened`, said.every((x) => !OPENED[lang].test(x.text)), JSON.stringify(said.map((x) => x.text)));
    check(`${tag}: …when it opened on hover (a time)`, said.every((x) => /\d{1,2}:\d{2}/u.test(x.title)), JSON.stringify(said.map((x) => x.title)));
    check(`${tag}: …on one line`, said.every((x) => x.lines === 1), JSON.stringify(said.map((x) => x.lines)));
    check(`${tag}: nothing wider than the screen`, await pg.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1));
    // The watch's dialog words an open incident the same way (the harness's Recent incidents are its own invented
    // history, so the minutes differ; on Home Assistant both come from the same incident).
    const go = rows.locator("button.na-hit").first();
    if (await go.count()) {
      await go.click();
      await pg.waitForTimeout(700);
      const open = (await pg.locator("watchfor-detail dialog[open] .open-now").allTextContents()).map((x) => x.replace(/\u00a0/g, " "));
      check(`${tag}: the watch's dialog words an open incident the same way`, open.length > 0 && open.every((x) => OPEN[lang].test(x)), JSON.stringify(open));
    }
    await pg.close();
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exit(failed ? 1 : 0);
