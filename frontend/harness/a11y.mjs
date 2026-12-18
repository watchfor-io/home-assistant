// Accessibility check of the harness with axe-core (WCAG 2.2 A/AA), light + dark, shadow DOM included.
import { chromium } from "@playwright/test";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { serve } from "./serve.mjs";

const require = createRequire(import.meta.url);
const axeSource = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let total = 0;
for (const view of ["overview", "layouts", "states", "tiles", "v2", "v2certs", "v2dialog", "v2unack", "v2resolve", "v2settings", "v2abandoned", "v2automate", "v2allclear", "v2leftout", "v2review"]) {
  for (const theme of ["light", "dark"]) {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(`${base}?view=${["v2dialog", "v2unack", "v2resolve", "v2settings", "v2abandoned", "v2automate", "v2allclear", "v2leftout", "v2review"].includes(view) ? "v2" : view}${view === "v2allclear" ? "&scenario=owner&variant=allclear-tip" : view === "v2leftout" ? "&scenario=mediaquiet" : ""}${view === "v2review" ? "&scenario=owner&variant=gone050" : view === "v2unack" ? "&scenario=owner&variant=unack" : view === "v2resolve" ? "&scenario=owner&variant=twoinc" : view === "v2abandoned" ? "&scenario=owner&variant=abandoned" : view === "v2settings" || view === "v2automate" ? "&scenario=owner" : ""}&theme=${theme}&push=0`);
    await page.waitForFunction(() => window.__wf?.ready === true);
    await page.waitForTimeout(900);
    if (view === "v2dialog") {
      await page.locator("watchfor-panel-card").nth(3).locator("button.mtile").first().click();
      await page.waitForTimeout(500);
    }
    if (view === "v2review") {
      // 0.6.4: Ignored & paused, reviewed from Home health's footer.
      await page.locator("watchfor-panel-card .pf-sil").getByRole("button", { name: "Review" }).click();
      await page.waitForTimeout(400);
    }
    if (view === "v2settings") {
      await page.locator("watchfor-panel-card").first().getByRole("button", { name: "WatchFor settings" }).click();
      await page.waitForTimeout(300);
      await page.locator("watchfor-panel-card").first().locator("watchfor-settings .mi").first().click();
      await page.waitForTimeout(300);
    }
    if (view === "v2automate") {
      await page.locator("watchfor-panel-card").nth(3).locator("button.mtile", { hasText: "Website" }).first().click();
      await page.waitForTimeout(600);
      await page.locator("watchfor-panel-card").nth(3).locator("watchfor-detail").getByRole("button", { name: "Automate…" }).click();
      await page.waitForTimeout(300);
    }
    if (view === "v2leftout") {
      // 0.4.5: "Ignored: 1 · Not counted: 1" opens the list, one line counted anyway (inline Undo).
      await page.locator("button.wtile", { hasText: "Device health" }).first().click();
      await page.waitForTimeout(500);
      await page.locator("a.chip.ignored").first().click();
      await page.waitForTimeout(500);
      await page.locator("div.ex", { hasText: "Samsung" }).getByRole("button").click();
      await page.waitForTimeout(400);
    }
    if (view === "v2resolve") {
      await page.locator("watchfor-panel-card").nth(1).getByRole("button", { name: /^Resolve: / }).first().click();
      await page.waitForTimeout(400);
    }
    await page.addScriptTag({ content: axeSource });
    const res = await page.evaluate(async () => {
      // Only our cards (the harness chrome is not shipped).
      const r = await window.axe.run(
        { include: [["watchfor-status-card"], ["watchfor-monitor-card"], ["watchfor-panel-card"], ["watchfor-confirm"], ["watchfor-settings"]] },
        { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] } },
      );
      return r.violations.map((v) => ({ id: v.id, impact: v.impact, n: v.nodes.length, sample: v.nodes.slice(0, 2).map((n) => n.failureSummary?.split("\n").slice(0, 2).join(" ") + " @ " + n.target.join(" ")) }));
    });
    total += res.reduce((a, v) => a + v.n, 0);
    console.log(`${view}/${theme}: ${res.length ? res.map((v) => `${v.id}(${v.impact})×${v.n}`).join(", ") : "no violations"}`);
    for (const v of res) for (const s of v.sample) console.log("   ", s.slice(0, 260));
    await page.close();
  }
}
await browser.close();
server.close();
console.log(`total violating nodes: ${total}`);
process.exitCode = total ? 1 : 0;
