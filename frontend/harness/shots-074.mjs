// 0.7.4 screenshots: Matter and Thread in Device health (Needs attention and its dialog), System health checking an
// app that should start at boot (the tile, Home health, its dialog); light and dark, 1440 and 390, English and
// Lithuanian. The payloads are the integration's own (test/fixtures/v074-*.json).
// Usage: OUT=/path [CASES=a,b] [WIDTHS=1440,390] [THEMES=light,dark] [LANGS=en,lt] node harness/shots-074.mjs
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { serve } from "./serve.mjs";

const out = process.env.OUT;
if (!out) throw new Error("OUT=/path");
mkdirSync(out, { recursive: true });
const only = (process.env.CASES ?? "").split(",").filter(Boolean);
const widths = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);
const themes = (process.env.THEMES ?? "light,dark").split(",");
const langs = (process.env.LANGS ?? "en,lt").split(",");
const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();

const card = (pg) => pg.locator("watchfor-panel-card").nth(2);
const open = (watch) => async (pg) => {
  await card(pg).locator(`button.wtile[data-watch="${watch}"]`).click();
  await pg.waitForTimeout(500);
};
const attention = async (pg) => {
  const row = card(pg).locator("li.att-row").first();
  await row.scrollIntoViewIfNeeded();
  await pg.waitForTimeout(300);
};
const expand = async (pg) => {
  await attention(pg);
  const grp = card(pg).locator(".dev-list li.grp summary").first();
  if (await grp.count()) await grp.click();
  await pg.waitForTimeout(300);
};

// name → [query, steps]
const CASES = {
  "thread-attention": ["v074=thread", expand],
  "thread-dialog": ["v074=thread", open("device_health")],
  "network-attention": ["v074=network", attention],
  "matter-down-attention": ["v074=matter_down", attention],
  "matter-down-dialog": ["v074=matter_down", open("device_health")],
  "matter-back-attention": ["v074=matter_back", attention],
  "app-grace-top": ["v074=app_not_started", async () => {}],
  "app-grace-dialog": ["v074=app_not_started", open("system_health")],
  "app-stopped-dialog": ["v074=app_stopped", open("system_health")],
  "app-two-dialog": ["v074=app_two", open("system_health")],
};

for (const [name, [q, steps]] of Object.entries(CASES)) {
  if (only.length && !only.includes(name)) continue;
  for (const lang of langs) {
    if (lang !== "en" && (name === "app-stopped-dialog" || name === "app-two-dialog")) continue;
    for (const theme of themes) {
      for (const width of widths) {
        const pg = await browser.newPage({ viewport: { width, height: width < 600 ? 1100 : 1000 } });
        await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=allok&${q}&lang=${lang}&theme=${theme}`);
        await pg.waitForFunction(() => window.__wf?.ready === true);
        await pg.waitForTimeout(700);
        await steps(pg);
        const file = `${out}/074-${name}-${lang}-${theme}-${width}.png`;
        await pg.screenshot({ path: file });
        console.log(file);
        await pg.close();
      }
    }
  }
}
await browser.close();
server.close();
