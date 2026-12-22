// 0.7.5 screenshots: Needs attention as one block with its open incidents in it (the owner's final mockup), Home
// health full width under it. Shaped as the integration sends it (mock.js variant v075: fixtures/real/status.json).
// Usage: OUT=/path [CASES=a,b] [WIDTHS=2560,1440,390] [THEMES=light,dark] [LANGS=en] [FULL=1] node harness/shots-075.mjs
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { serve } from "./serve.mjs";

const out = process.env.OUT;
if (!out) throw new Error("OUT=/path");
mkdirSync(out, { recursive: true });
const only = (process.env.CASES ?? "").split(",").filter(Boolean);
const widths = (process.env.WIDTHS ?? "2560,1440,390").split(",").map(Number);
const themes = (process.env.THEMES ?? "light,dark").split(",");
const langs = (process.env.LANGS ?? "en").split(",");
const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();

// name → query
const CASES = {
  current: "variant=v075",
  acknowledged: "variant=v075&ack=1",
  mixed: "variant=v075&dev=2&batt=1",
  "mixed-acked": "variant=v075&dev=2&batt=1&ack=1",
  monitor: "variant=v075&dev=2&batt=1&mon=1",
  many: "variant=v075&dev=7&batt=1",
  batteries: "variant=v075&dev=0&batt=1",
  empty: "variant=v075-clear",
};

for (const [name, q] of Object.entries(CASES)) {
  if (only.length && !only.includes(name)) continue;
  for (const lang of langs) {
    for (const theme of themes) {
      for (const width of widths) {
        const phone = width < 600;
        const pg = await browser.newPage({ viewport: { width, height: phone ? 1400 : width >= 2000 ? 1300 : 1000 }, ...(phone ? { hasTouch: true, isMobile: true } : {}) });
        await pg.goto(`${base}?view=v2&push=0&scenario=owner&${q}&lang=${lang}&theme=${theme}`);
        await pg.waitForFunction(() => window.__wf?.ready === true);
        await pg.waitForTimeout(800);
        const file = `${out}/075-${name}-${lang}-${theme}-${width}.png`;
        await pg.screenshot({ path: file, fullPage: process.env.FULL === "1" });
        // Nothing wider than the window (no horizontal scroll).
        const over = await pg.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
        console.log(file, over > 0 ? `HORIZONTAL SCROLL ${over}px` : "");
        await pg.close();
      }
    }
  }
}
await browser.close();
server.close();
