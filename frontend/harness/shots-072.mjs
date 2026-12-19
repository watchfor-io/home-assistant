// 0.7.2 screenshots: System health's error spikes and stopped apps. The System health dialog, Needs attention with
// an Ignore menu open, the line just ignored (Undo), Ignored & paused, and a user who isn't an admin; light and dark,
// 1440 and 390, in English, Lithuanian and German.
// Usage: OUT=/path [CASES=a,b] [WIDTHS=1440,390] [THEMES=light,dark] [LANGS=en,lt,de] node harness/shots-072.mjs
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { serve } from "./serve.mjs";

const out = process.env.OUT;
if (!out) throw new Error("OUT=/path");
mkdirSync(out, { recursive: true });
const only = (process.env.CASES ?? "").split(",").filter(Boolean);
const widths = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);
const themes = (process.env.THEMES ?? "light,dark").split(",");
const langs = (process.env.LANGS ?? "en,lt,de").split(",");
const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();

const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n);
const sysRow = (pg) => card(pg, 2).locator("li.att-row").first();
const dialog = async (pg) => {
  await card(pg, 2).locator('button.wtile[data-watch="system_health"]').click();
  await pg.waitForTimeout(500);
};
const menu = async (pg) => {
  const row = sysRow(pg).locator(".dev-list li.said").nth(2);
  await row.hover();
  await row.locator("watchfor-ignore button.ign").click();
  await pg.waitForTimeout(300);
};
const ignored = async (pg) => {
  await menu(pg);
  await sysRow(pg).locator(".dev-list li.said").nth(2).locator('[data-choice="addon_running"]').click();
  await pg.waitForTimeout(1000);
};
const review = async (pg) => {
  await card(pg, 2).locator(".pf-sil button").first().click();
  await pg.waitForTimeout(500);
};

// name → [query, steps]
const CASES = {
  dialog: ["sys072=1", dialog],
  "dialog-long": ["sys072=long", dialog],
  attention: ["sys072=1", menu],
  ignored: ["sys072=1", ignored],
  review: ["sys072=1", review],
  viewer: ["sys072=1&admin=0", dialog],
};

for (const [name, [q, steps]] of Object.entries(CASES)) {
  if (only.length && !only.includes(name)) continue;
  for (const lang of langs) {
    for (const theme of themes) {
      for (const width of widths) {
        const pg = await browser.newPage({ viewport: { width, height: width < 600 ? 1100 : 1000 } });
        await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=allok&${q}&lang=${lang}&theme=${theme}`);
        await pg.waitForFunction(() => window.__wf?.ready === true);
        await pg.waitForTimeout(700);
        await steps(pg);
        const file = `${out}/072-${name}-${lang}-${theme}-${width}.png`;
        await pg.screenshot({ path: file });
        console.log(file);
        await pg.close();
      }
    }
  }
}
await browser.close();
server.close();
