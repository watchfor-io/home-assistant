// Screenshots of "Ignored: 1 · Not counted: 1" and its list (0.4.5): the chip in Device health's detail, the
// settings list with a reason per row, and a row after "Count it anyway" (inline Undo). Light/dark, en/lt,
// 1440 and 390. Usage: OUT=/path node harness/shots-leftout.mjs
import { mkdirSync } from "node:fs";
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const out = process.env.OUT;
if (!out) throw new Error("OUT=<dir> is required");
mkdirSync(out, { recursive: true });
const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
for (const lang of ["en", "lt"]) {
  for (const theme of ["light", "dark"]) {
    for (const width of [1440, 390]) {
      const page = await browser.newPage({ viewport: { width, height: width > 500 ? 1000 : 860 }, deviceScaleFactor: width > 500 ? 1 : 2 });
      await page.goto(`${base}?view=v2&scenario=mediaquiet&lang=${lang}&theme=${theme}&push=0`);
      await page.waitForFunction(() => window.__wf?.ready === true);
      await page.waitForTimeout(600);
      await page.locator("button.wtile", { hasText: lang === "lt" ? /Prietais|Device/ : "Device health" }).first().click();
      await page.waitForTimeout(500);
      const tag = `${lang}-${theme}-${width}`;
      await page.screenshot({ path: `${out}/leftout-1-chip-${tag}.png` });
      await page.locator("a.chip.ignored").first().click();
      await page.waitForTimeout(600);
      await page.locator("fieldset", { has: page.locator("div.ex") }).first().scrollIntoViewIfNeeded();
      await page.screenshot({ path: `${out}/leftout-2-list-${tag}.png` });
      await page.locator("div.ex", { hasText: "Samsung" }).getByRole("button").click();
      await page.waitForTimeout(500);
      await page.screenshot({ path: `${out}/leftout-3-counted-${tag}.png` });
      await page.close();
    }
  }
}
await browser.close();
server.close();
console.log("shots written to", out);
