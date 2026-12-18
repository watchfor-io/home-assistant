// 0.6.4 screenshots (harness, invented demo data): Ignored & paused as a line in Home health's footer
// and its Review dialog. Usage: OUT=/path [WIDTHS=1440,390] node harness/shots-064.mjs
import { mkdirSync } from "node:fs";
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const out = process.env.OUT;
if (!out) throw new Error("OUT=<dir> is required");
mkdirSync(out, { recursive: true });
const WIDTHS = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);
const card = (page) => page.locator("watchfor-panel-card").nth(2);
const fail = (msg) => {
  console.error("FAIL", msg);
  process.exitCode = 1;
};

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
for (const theme of ["light", "dark"]) {
  for (const width of WIDTHS) {
    const narrow = width < 600;
    const page = await browser.newPage({ viewport: { width, height: narrow ? 900 : 1000 }, deviceScaleFactor: narrow ? 2 : 1 });
    await page.goto(`${base}?view=v2&scenario=owner&variant=gone050&theme=${theme}&push=0`);
    await page.waitForTimeout(1200);
    const tag = `${theme}-${width}`;
    // No card of its own any more.
    if ((await page.locator("watchfor-panel-card").count()) && (await page.locator("#wf-silenced").count())) fail(`${tag}: the separate card is still there`);
    const foot = card(page).locator(".pfoot").last();
    await foot.scrollIntoViewIfNeeded();
    const line = foot.locator(".pf-sil");
    if (!(await line.count())) fail(`${tag}: no footer line`);
    const text = await line.innerText();
    if (!/7 ignored or paused/.test(text)) fail(`${tag}: footer says ${JSON.stringify(text)}`);
    await card(page).locator("section.panel").filter({ has: page.locator(".pfoot") }).first().screenshot({ path: `${out}/footer-${tag}.png` });
    // Review (mouse): the dialog, no focus ring on its close button.
    await line.getByRole("button", { name: "Review" }).click();
    await page.waitForTimeout(500);
    const dialog = card(page).locator("dialog.sil-dlg");
    if (!(await dialog.evaluate((d) => d.open))) fail(`${tag}: Review did not open the dialog`);
    const groups = await dialog.locator(".sil-group").evaluateAll((els) => els.map((e) => e.dataset.group));
    if (groups.join(",") !== "waiting,paused,ignored,muted") fail(`${tag}: sections ${groups}`);
    const unnamed = dialog.locator(".sil-name", { hasText: "Unnamed device (0xa4c1…)" });
    if ((await unnamed.getAttribute("title")) !== "0xa4c1384d7725cec9") fail(`${tag}: unnamed device title`);
    const ring = await dialog.locator(".sd-close").evaluate((b) => getComputedStyle(b).outlineStyle);
    if (ring !== "none") fail(`${tag}: a focus ring after a mouse click (${ring})`);
    await page.screenshot({ path: `${out}/dialog-${tag}.png` });
    // Esc closes it.
    await page.keyboard.press("Escape");
    await page.waitForTimeout(300);
    if (await dialog.evaluate((d) => d.open)) fail(`${tag}: Escape did not close the dialog`);
    // Keyboard: Review by Enter, the ring shows.
    await line.getByRole("button", { name: "Review" }).focus();
    await page.keyboard.press("Enter");
    await page.waitForTimeout(400);
    if (!(await dialog.evaluate((d) => d.open))) fail(`${tag}: Enter on Review did not open the dialog`);
    if (!narrow && theme === "light") {
      await page.keyboard.press("Tab");
      await page.waitForTimeout(150);
      await page.screenshot({ path: `${out}/dialog-keyboard-${tag}.png` });
    }
    // Choose sensors: the dialog closes, the watch opens.
    await dialog.getByRole("button", { name: "Choose sensors" }).click();
    await page.waitForTimeout(600);
    if (await dialog.evaluate((d) => d.open)) fail(`${tag}: the dialog stayed open over the watch`);
    if (!(await card(page).locator("watchfor-detail").count())) fail(`${tag}: Choose sensors did not open the watch`);
    if (!narrow) await page.screenshot({ path: `${out}/choose-sensors-${tag}.png` });
    await page.close();
  }
}
// Nothing ignored or paused: no line.
{
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await page.goto(`${base}?view=v2&scenario=owner&variant=allclear-empty&theme=light&push=0`);
  await page.waitForTimeout(1200);
  if (await page.locator("watchfor-panel-card .pf-sil").count()) fail("allclear-empty: a footer line at 0");
  await page.close();
}
await browser.close();
server.close();
console.log(process.exitCode ? "shots-064: FAILED" : "shots-064: ok");
