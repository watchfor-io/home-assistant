// 0.5.0 screenshots (harness, invented demo data): sensors gone, waiting, paused, Ignored & paused, the
// Zigbee2MQTT tip. Usage: OUT=/path [CASES=a,b] [WIDTHS=1440,390] node harness/shots-050.mjs
import { mkdirSync } from "node:fs";
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const out = process.env.OUT;
if (!out) throw new Error("OUT=<dir> is required");
mkdirSync(out, { recursive: true });
const only = (process.env.CASES ?? "").split(",").filter(Boolean);
const WIDTHS = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);

const row = (page) => page.locator("watchfor-panel-card").nth(2);
const openWatch = async (page, name) => {
  await row(page).locator("button.wtile", { hasText: name }).first().click();
  await page.waitForTimeout(500);
};
// name → [query, action]
const CASES = {
  overview: ["variant=gone050", null],
  "overview-lt": ["variant=gone050&lang=lt", null],
  "detail-gone": ["variant=gone050", (p) => openWatch(p, "Water leak")],
  "detail-gone-lt": ["variant=gone050&lang=lt", (p) => openWatch(p, "Water leak")],
  "replace-picker": [
    "variant=gone050",
    async (p) => {
      await openWatch(p, "Water leak");
      await row(p).locator("watchfor-gone").getByRole("button", { name: "Replace…" }).first().click();
      await p.waitForTimeout(400);
    },
  ],
  "detail-waiting": ["variant=gone050", (p) => openWatch(p, "Smoke, gas or CO alarm")],
  "detail-paused": ["variant=gone050", (p) => openWatch(p, "Appliance reports a problem")],
  "z2m-confirm": [
    "variant=gone050",
    async (p) => {
      await row(p).getByRole("button", { name: "Turn on" }).first().click();
      await p.waitForTimeout(400);
    },
  ],
  "z2m-restart": ["variant=gone050-restart", null],
  "resume-confirm": [
    "variant=gone050",
    async (p) => {
      await p.locator("watchfor-panel-card").nth(3).getByRole("button", { name: "Resume" }).first().click();
      await p.waitForTimeout(400);
    },
  ],
  "empty-hidden": ["variant=allclear-empty", null],
};

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
for (const [name, [query, action]] of Object.entries(CASES)) {
  if (only.length && !only.includes(name)) continue;
  for (const theme of ["light", "dark"]) {
    for (const width of WIDTHS) {
      const page = await browser.newPage({ viewport: { width, height: width > 500 ? 1000 : 900 }, deviceScaleFactor: width > 500 ? 1 : 2 });
      await page.goto(`${base}?view=v2&scenario=owner&${query}&theme=${theme}&push=0`);
      await page.waitForFunction(() => window.__wf?.ready === true);
      await page.waitForTimeout(700);
      if (action) await action(page);
      await page.screenshot({ path: `${out}/${name}-${theme}-${width}.png`, fullPage: true });
      await page.close();
    }
  }
}
await browser.close();
server.close();
console.log("shots written to", out);
