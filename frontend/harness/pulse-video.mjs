// Short WebM clips of the headline's status pulse in every state (harness, invented data).
// Usage: OUT=/path node harness/pulse-video.mjs
import { mkdirSync, renameSync } from "node:fs";
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const out = process.env.OUT;
if (!out) throw new Error("OUT=<dir> is required");
mkdirSync(out, { recursive: true });
const STATES = {
  "red-problem": "scenario=owner&variant=unack",
  "amber-warning": "scenario=owner&variant=warn",
  "amber-expiring": "scenario=owner",
  "blue-acknowledged": "scenario=owner&variant=acked",
  "green-all-clear": "scenario=owner&variant=allok",
};
const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
for (const [name, q] of Object.entries(STATES)) {
  for (const theme of ["light", "dark"]) {
    const size = { width: 1100, height: 330 };
    const ctx = await browser.newContext({ viewport: size, recordVideo: { dir: out, size } });
    const page = await ctx.newPage();
    await page.goto(`${base}?view=v2&${q}&theme=${theme}&push=0`);
    await page.waitForFunction(() => window.__wf?.ready === true);
    await page.waitForTimeout(4200);
    await page.screenshot({ path: `${out}/pulse-${name}-${theme}.png` });
    const video = page.video();
    await ctx.close();
    renameSync(await video.path(), `${out}/pulse-${name}-${theme}.webm`);
  }
}
await browser.close();
server.close();
console.log("videos written to", out);
