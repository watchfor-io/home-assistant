// 0.7.1 screenshots: wide screens, and the section header icons in each state. The whole dashboard, as Home Assistant
// shows it (the sections view, 4 columns at most), in the all-clear case (Coming up, Recently, a tip), with problems
// and the header cases. The same cases run on an older build ("before").
// Usage: OUT=/path [PREFIX=after] [WIDTHS=2560] [THEMES=light,dark] [LANGS=en] [CASES=allclear,problems] node harness/shots-071-wide.mjs
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { serve } from "./serve.mjs";

const out = process.env.OUT;
if (!out) throw new Error("OUT=/path");
mkdirSync(out, { recursive: true });
const prefix = process.env.PREFIX ?? "after";
const widths = (process.env.WIDTHS ?? "2560").split(",").map(Number);
const themes = (process.env.THEMES ?? "light,dark").split(",");
const langs = (process.env.LANGS ?? "en").split(",");
const CASES = {
  allclear: "variant=allclear",
  problems: "variant=unack",
  many: "variant=allclear-many",
  wide: "variant=allclear&wide=1",
  // Section header icons: all OK, a warning, critical, can't check (Safety), paused, a start hold, a server over a limit.
  ok: "variant=allok",
  warn: "variant=warn",
  critical: "variant=unack",
  cantcheck: "variant=cantcheck",
  paused: "variant=allok&monitors=paused&servers=paused",
  hold: "variant=allok&hold=all",
  servers: "variant=allok&servers=hot",
};
const only = (process.env.CASES ?? "allclear,problems").split(",").filter((c) => c in CASES);
const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();

for (const name of only) {
  for (const lang of langs) {
    for (const theme of themes) {
      for (const width of widths) {
        const pg = await browser.newPage({ viewport: { width, height: 1400 } });
        await pg.goto(`${base}?view=v2&push=0&scenario=owner&${CASES[name]}&lang=${lang}&theme=${theme}`);
        await pg.waitForFunction(() => window.__wf?.ready === true);
        await pg.waitForTimeout(700);
        const file = `${out}/${prefix}-${name}-${width}-${lang}-${theme}.png`;
        await pg.screenshot({ path: file, fullPage: true });
        console.log(file);
        await pg.close();
      }
    }
  }
}
await browser.close();
server.close();
