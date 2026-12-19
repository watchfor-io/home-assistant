// 0.7.1 in a real browser (mock hass, ?servers=1): a WatchFor server's charts in its dialog. The Servers row stays as
// it was (nothing read until a server is opened); opening reads 24 hours once (never in the poll); CPU, memory, each
// disk (the fullest first), load and network with what they are now, their peak and its time, a tooltip per bucket
// (mouse, tap, arrow keys, the user's time format); 24 h / 7 d; Open in WatchFor; Escape, ×, a click outside. The
// states: a bursty CPU with a gap, a disk near full, an offline server (its last values), an older agent without
// memory, a failed read (Try again), "Administrators only". LT and DE; nothing sticks out or is cut at 390–2560 px.
// www #604: the peaks are each bucket's highest sample (a short spike the average hides), the tooltip says the average
// and the highest; an older WatchFor (?oldserver=1) without them: the averages, as before.
// SHOTS=/path also saves screenshots there.
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
const SHOTS = process.env.SHOTS || "";
if (SHOTS) mkdirSync(SHOTS, { recursive: true });
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};
const open = async (q = "", viewport = { width: 1440, height: 1000 }, ctx = {}) => {
  const context = await browser.newContext({ viewport, ...ctx });
  const pg = await context.newPage();
  pg.on("pageerror", (e) => check(`no page errors (${q})`, false, e.message));
  await pg.goto(`${base}?view=v2&scenario=owner&variant=allok&servers=1&${q.includes("push=") ? "" : "push=0&"}${q}`);
  await pg.waitForFunction(() => window.__wf?.ready === true);
  await pg.waitForTimeout(600);
  return pg;
};
const done = async (pg) => pg.context().close();
const panel = (pg) => pg.locator("watchfor-panel-card").filter({ has: pg.locator("ul.hlist") }).first();
const row = (pg, name) => panel(pg).locator("button.hrow", { hasText: name });
const dialog = (pg) => panel(pg).locator("watchfor-detail dialog");
const charts = (pg) => dialog(pg).locator("watchfor-server-charts");
const cards = (pg) => charts(pg).locator("section.metric");
const isOpen = (loc) => loc.evaluate((d) => d.open).catch(() => false);
const text = async (loc) => ((await loc.textContent()) ?? "").replace(/\s+/g, " ").trim();
const reads = (pg) => pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.hostMetrics ?? []);
const openServer = async (pg, name) => {
  await row(pg, name).click();
  await pg.waitForTimeout(450);
};
const titles = async (pg) => (await cards(pg).locator("h3").allTextContents()).map((x) => x.trim());
const shot = async (pg, file) => {
  if (SHOTS) await pg.screenshot({ path: `${SHOTS}/${file}` });
};
// The CPU line's highest point (its burst): where to point at it.
const burstX = (pg) =>
  charts(pg)
    .locator(".plot")
    .first()
    .evaluate((el) => {
      const d = el.querySelector("path")?.getAttribute("d") ?? "";
      let best = { x: 0, y: Infinity };
      for (const m of d.matchAll(/[ML]([\d.]+),([\d.]+)/g)) if (+m[2] < best.y) best = { x: +m[1], y: +m[2] };
      const r = el.getBoundingClientRect();
      return { x: r.left + (best.x / 300) * r.width, y: r.top + r.height / 2 };
    });
const TIME = "([A-Z][a-z]{2} \\d{1,2}, )?\\d\\d:\\d\\d";

// ---------------------------------------------------------------- the row, then the dialog
{
  const pg = await open();
  const rows = panel(pg).locator("button.hrow");
  check("the Servers section lists 5 servers", (await rows.count()) === 5);
  check("…the row stays clean: no sparkline", (await panel(pg).locator("ul.hlist svg.spark, ul.hlist watchfor-spark").count()) === 0);
  check("…nothing is read until a server is opened", (await reads(pg)).length === 0);
  if (SHOTS) await panel(pg).screenshot({ path: `${SHOTS}/servers-row-1440.png` });

  await openServer(pg, "edge-eu-1");
  const d = dialog(pg);
  check("a click opens the server's dialog", await isOpen(d));
  const r = await reads(pg);
  check("…one read: 24 hours of this server", r.length === 1 && r[0].host_id === "edge-1" && r[0].range === "24h" && r[0].entry_id === "entry_owner", JSON.stringify(r));
  check("…the heading says the range", (await text(charts(pg).locator(".srv-head h3"))) === "Last 24 hours");
  check("…CPU, memory, the disk, load and network", JSON.stringify(await titles(pg)) === JSON.stringify(["CPU", "Memory", "Disk /", "Load", "Network"]), JSON.stringify(await titles(pg)));
  const cpu = cards(pg).first();
  const cap = await text(cpu.locator(".cap"));
  check("CPU: its peak and the time", new RegExp(`^24 h · peak (9\\d|100)% at ${TIME}$`).test(cap), cap);
  check("…what it is now (the poll's 11%)", (await text(cpu.locator(".mv"))) === "11%");
  check("…its I/O wait's peak underneath", new RegExp(`^I/O wait peak \\d+(\\.\\d)?% at ${TIME}$`).test(await text(cpu.locator(".mfoot"))), await text(cpu.locator(".mfoot")));
  const pieces = await cpu.locator("svg.line path").evaluate((p) => (p.getAttribute("d").match(/M/g) ?? []).length);
  check("…the agent's 40 minutes without data break the line", pieces === 2, String(pieces));
  check("memory: no swap used", (await text(cards(pg).nth(1).locator(".mfoot"))) === "no swap used");
  check("load: a number, what it is", /^\d\.\d\d$/.test(await text(cards(pg).nth(3).locator(".mv"))) && (await text(cards(pg).nth(3).locator(".mfoot"))) === "average over 1 minute");
  check("network: now, received and sent", /^[\d.]+ (kB|MB)\/s$/.test(await text(cards(pg).nth(4).locator(".mv"))) && /^in [\d.]+ (kB|MB)\/s · out [\d.]+ (kB|MB)\/s$/.test(await text(cards(pg).nth(4).locator(".mfoot"))), await text(cards(pg).nth(4)));

  // A tooltip per bucket: the mouse.
  const at = await burstX(pg);
  await pg.mouse.move(at.x, at.y);
  await pg.waitForTimeout(150);
  const tip = cpu.locator(".tip");
  const tipText = await text(tip);
  check("hovering the burst shows its bucket: time · average · highest · I/O wait", new RegExp(`^${TIME} · average (9\\d|100)% · highest (9\\d|100)% · I/O wait \\d+(\\.\\d)?%$`).test(tipText), tipText);
  check("…with a guide and a dot", (await cpu.locator(".guide").count()) === 1 && (await cpu.locator(".dot").count()) === 1);
  await shot(pg, "dialog-1440-light.png");
  await pg.mouse.move(5, 5);
  await pg.waitForTimeout(150);
  check("…the mouse leaving hides it", (await cpu.locator(".tip").count()) === 0);
  // Over the gap: no data there.
  const gapAt = await cpu.locator(".plot").evaluate((el) => {
    const r = el.getBoundingClientRect();
    return { x: r.left + r.width * (1 - 5.85 / 24), y: r.top + r.height / 2 };
  });
  await pg.mouse.move(gapAt.x, gapAt.y);
  await pg.waitForTimeout(150);
  check("…over the gap: the time and no data", new RegExp(`^${TIME} · no data$`).test(await text(cpu.locator(".tip"))), await text(cpu.locator(".tip")));
  await pg.mouse.move(5, 5);

  // The keyboard: a slider over the buckets.
  const plot = cpu.locator(".plot");
  await plot.focus();
  await pg.waitForTimeout(100);
  const max = Number(await plot.getAttribute("aria-valuemax"));
  check("the line takes focus as a slider (the last bucket)", (await plot.getAttribute("role")) === "slider" && Number(await plot.getAttribute("aria-valuenow")) === max && (await plot.getAttribute("aria-label")) === "CPU, Last 24 hours", `${await plot.getAttribute("aria-valuenow")}/${max}`);
  check("…its tooltip shows", (await cpu.locator(".tip").count()) === 1);
  await pg.keyboard.press("ArrowLeft");
  await pg.keyboard.press("ArrowLeft");
  check("…← moves one bucket back", Number(await plot.getAttribute("aria-valuenow")) === max - 2);
  const vt = await plot.getAttribute("aria-valuetext");
  check("…a screen reader hears the bucket", new RegExp(`^${TIME} · average \\d+% · highest \\d+% · I/O wait`).test(vt ?? "") && (await text(cpu.locator(".tip"))) === vt, vt ?? "");
  await pg.keyboard.press("Home");
  check("…Home: the first bucket", (await plot.getAttribute("aria-valuenow")) === "0");
  await pg.keyboard.press("End");
  check("…End: the last", Number(await plot.getAttribute("aria-valuenow")) === max);
  await pg.keyboard.press("Tab");
  await pg.waitForTimeout(100);
  check("…leaving it hides the tooltip", (await cpu.locator(".tip").count()) === 0);

  // 24 h / 7 d.
  const btn7 = charts(pg).getByRole("button", { name: "7 d" });
  const btn24 = charts(pg).getByRole("button", { name: "24 h" });
  check("24 h is on", (await btn24.getAttribute("aria-pressed")) === "true" && (await btn7.getAttribute("aria-pressed")) === "false");
  check("…a named group", (await charts(pg).locator(".range[role=group]").getAttribute("aria-label")) === "Time range");
  await btn7.click();
  await pg.waitForTimeout(450);
  const r7 = await reads(pg);
  check("7 d reads 7 days (once)", r7.length === 2 && r7[1].range === "7d", JSON.stringify(r7.map((x) => x.range)));
  check("…the heading and the captions follow", (await text(charts(pg).locator(".srv-head h3"))) === "Last 7 days" && (await text(cards(pg).first().locator(".cap"))).startsWith("7 d · peak "));
  check("…7 d is on", (await btn7.getAttribute("aria-pressed")) === "true");
  await shot(pg, "dialog-7d-1440-light.png");
  await btn24.click();
  await pg.waitForTimeout(200);
  check("back to 24 h: kept while open (no read)", (await reads(pg)).length === 2 && (await text(cards(pg).first().locator(".cap"))).startsWith("24 h · peak "));

  // Open in WatchFor: the server's page, from the integration's own link.
  const link = d.locator("footer a.btn", { hasText: "Open in WatchFor" });
  check("Open in WatchFor: the server's page, a new tab", (await link.getAttribute("href")) === "https://watchfor.io/dashboard/organization/hosts/edge-1" && (await link.getAttribute("target")) === "_blank" && (await link.getAttribute("rel"))?.includes("noopener"));

  // Escape, a click outside, ×.
  await cpu.locator(".plot").focus();
  await pg.keyboard.press("Escape");
  await pg.waitForTimeout(200);
  check("Escape closes it (from the chart too)", !(await isOpen(d)));
  await openServer(pg, "edge-eu-1");
  check("opened again: read again (WatchFor's answer is kept a minute)", (await reads(pg)).length === 3 && (await text(charts(pg).locator(".srv-head h3"))) === "Last 24 hours");
  await pg.mouse.click(8, 990);
  await pg.waitForTimeout(250);
  check("a click outside closes it", !(await isOpen(d)));
  await openServer(pg, "edge-eu-1");
  await d.getByRole("button", { name: "Close" }).click();
  await pg.waitForTimeout(200);
  check("× closes it", !(await isOpen(d)));
  await done(pg);
}

// ---------------------------------------------------------------- the poll never reads charts
{
  const pg = await open("push=700");
  await openServer(pg, "edge-eu-1");
  const before = await pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.pushes);
  await pg.waitForTimeout(2600);
  const after = await pg.evaluate(() => [...window.__wf.hassCache.values()][0].state.pushes);
  check("new status pushes while it is open read no charts", after > before && (await reads(pg)).length === 1, `${before}→${after} pushes, ${(await reads(pg)).length} reads`);
  check("…the dialog stays as it was", (await isOpen(dialog(pg))) && (await cards(pg).count()) === 5);
  await done(pg);
}

// ---------------------------------------------------------------- a disk near full, mounts fullest first
{
  const pg = await open();
  await openServer(pg, "home-nas");
  check("each mount, the fullest first", JSON.stringify((await titles(pg)).filter((x) => x.startsWith("Disk"))) === JSON.stringify(["Disk /", "Disk /srv/media", "Disk /boot"]), JSON.stringify(await titles(pg)));
  const root = cards(pg).filter({ hasText: "Disk /" }).first();
  check("…the full one: amber, Almost full", ((await root.getAttribute("class")) ?? "").includes("tone-warning") && (await text(root.locator(".chip"))) === "Almost full");
  check("…its number and peak", /^9[45]%$/.test(await text(root.locator(".mv"))) && new RegExp(`^24 h · peak 9[45]% at ${TIME}$`).test(await text(root.locator(".cap"))), await text(root));
  check("memory: swap in use", (await text(cards(pg).nth(1).locator(".mfoot"))) === "swap: 120 MB used");
  await shot(pg, "disk-near-full-1440-light.png");
  // www #604: a 30-second spike to 88% 9 hours ago; its 5-minute average stays under 10%.
  const cpu = cards(pg).first();
  const cap = await text(cpu.locator(".cap"));
  check("the CPU's peak is its highest sample: 88%, 9 hours ago", new RegExp(`^24 h · peak 88% at ${TIME}$`).test(cap), cap);
  const peakAt = cap.replace(/^.* at /, "");
  // The keyboard to that bucket: the tooltip says both.
  const plot = cpu.locator(".plot");
  await plot.focus();
  let found = "";
  for (let i = 0; i < 400 && !found; i++) {
    const vt = (await plot.getAttribute("aria-valuetext")) ?? "";
    if (vt.startsWith(`${peakAt} ·`)) found = vt;
    else await pg.keyboard.press("ArrowLeft");
  }
  check("…its bucket: a low average, the highest 88%", /^.+ · average \d% · highest 88% · I\/O wait .+$/.test(found), found);
  await shot(pg, "peak-highest-sample-1440-light.png");
  await done(pg);
}

// ---------------------------------------------------------------- an older WatchFor: averages only
{
  const pg = await open("oldserver=1");
  await openServer(pg, "home-nas");
  const cpu = cards(pg).first();
  const cap = await text(cpu.locator(".cap"));
  check("an older WatchFor (no highest samples): the averages' peak, as before", new RegExp(`^24 h · peak [1-9]% at ${TIME}$`).test(cap), cap);
  await cpu.locator(".plot").focus();
  const tip = await text(cpu.locator(".tip"));
  check("…the tooltip: the value, no average or highest", new RegExp(`^${TIME} · \\d+% · I/O wait \\d+(\\.\\d)?%$`).test(tip), tip);
  await done(pg);
}

// ---------------------------------------------------------------- offline: its last values
{
  const pg = await open();
  await openServer(pg, "backup-box");
  const note = await text(charts(pg).locator(".note").first());
  check("offline: since when, its last values", new RegExp(`^Offline since ${TIME}\\. These are its last values\\.$`).test(note), note);
  check("…the last values, not dashes", /^\d+%$/.test(await text(cards(pg).first().locator(".mv"))) && /^\d+%$/.test(await text(cards(pg).nth(1).locator(".mv"))));
  check("…grey, never green", (await cards(pg).evaluateAll((cs) => cs.every((c) => c.classList.contains("tone-neutral")))) === true);
  const end = await cards(pg).first().locator("svg.line path").evaluate((p) => Math.max(...[...p.getAttribute("d").matchAll(/[ML]([\d.]+),/g)].map((m) => +m[1])));
  check("…the line stops when it went quiet (3 hours ago)", end > 250 && end < 270, String(end));
  check("…no load or network chart from its agent", JSON.stringify(await titles(pg)) === JSON.stringify(["CPU", "Memory", "Disk /"]));
  await shot(pg, "offline-1440-light.png");
  await done(pg);
}

// ---------------------------------------------------------------- an older agent: a metric it doesn't send
{
  const pg = await open("", { width: 390, height: 900 });
  await openServer(pg, "pi-garage");
  const mem = cards(pg).nth(1);
  check("memory not sent by agent 0.6.1: said, in words (never a bare dash)", (await text(mem.locator(".cap"))) === "Not sent by this agent (0.6.1); a newer agent sends it" && (await text(mem.locator(".mv"))) === "Not sent" && (await mem.locator(".noline").count()) === 1);
  check("…the rest as usual", (await text(cards(pg).first().locator(".mv"))) === "23%" && (await cards(pg).first().locator("svg.line").count()) === 1);
  await cards(pg).first().locator(".plot").focus();
  check("…CPU's tooltip without I/O wait (its agent doesn't send it)", new RegExp(`^${TIME} · average \\d+% · highest \\d+%$`).test(await text(cards(pg).first().locator(".tip"))), await text(cards(pg).first().locator(".tip")));
  await shot(pg, "missing-metric-390-light.png");
  await done(pg);
}

// ---------------------------------------------------------------- a failed read, Try again
{
  const pg = await open("", { width: 390, height: 900 });
  await openServer(pg, "staging-2");
  const note = charts(pg).locator(".note");
  check("a failed read: said calmly, with Try again", (await text(note)).startsWith("Couldn't read the charts from WatchFor just now.") && (await note.getByRole("button", { name: "Try again" }).count()) === 1 && (await note.getAttribute("role")) === "status");
  const bars = dialog(pg).locator(".bars .bar-row");
  check("…the numbers now stay (CPU, RAM, Disk)", (await bars.count()) === 3 && (await bars.first().isVisible()));
  check("…no empty charts", (await cards(pg).count()) === 0);
  await shot(pg, "read-failed-390-light.png");
  await note.getByRole("button", { name: "Try again" }).click();
  await pg.waitForTimeout(450);
  check("Try again reads it again: the charts", (await reads(pg)).length === 2 && (await cards(pg).count()) === 5 && (await charts(pg).locator(".note").count()) === 0);
  check("…the numbers' bars step aside", !(await bars.first().isVisible()));
  await done(pg);
}

// ---------------------------------------------------------------- "Administrators only"
{
  const pg = await open("serversdenied=1");
  await openServer(pg, "edge-eu-1");
  const note = charts(pg).locator(".note");
  check("Administrators only: the reason, nothing else", (await text(note)) === "Only Home Assistant administrators can see this organization's WatchFor servers here." && (await cards(pg).count()) === 0 && (await charts(pg).locator(".range").count()) === 0 && (await charts(pg).getByRole("button", { name: "Try again" }).count()) === 0);
  await shot(pg, "admins-only-1440-light.png");
  await done(pg);
}

// ---------------------------------------------------------------- the keyboard opens it; a tap shows a tooltip
{
  const pg = await open("", { width: 390, height: 900 }, { hasTouch: true, isMobile: true });
  await row(pg, "edge-eu-1").focus();
  await pg.keyboard.press("Enter");
  await pg.waitForTimeout(450);
  const focused = await pg.evaluate(() => {
    let a = document.activeElement;
    while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
    return a?.closest?.("dialog") ? "in" : (a?.tagName ?? "none");
  });
  check("Enter on a server opens its dialog, focus inside", (await isOpen(dialog(pg))) && focused === "in", focused);
  const at = await burstX(pg);
  await pg.touchscreen.tap(at.x, at.y);
  await pg.waitForTimeout(250);
  check("a tap shows the bucket's tooltip, and it stays", new RegExp(`^${TIME} · average \\d+% · highest \\d+% · I/O wait`).test(await text(cards(pg).first().locator(".tip"))), await text(cards(pg).first().locator(".tip")));
  await shot(pg, "dialog-390-light.png");
  await pg.touchscreen.tap(30, (await charts(pg).locator(".srv-head").boundingBox()).y + 10);
  await pg.waitForTimeout(150);
  check("…a tap elsewhere hides it", (await cards(pg).first().locator(".tip").count()) === 0);
  await done(pg);
}

// ---------------------------------------------------------------- the user's time format (12 h)
{
  const pg = await open();
  await pg.evaluate(() => {
    [...window.__wf.hassCache.values()][0].hass.locale.time_format = "12";
  });
  await openServer(pg, "edge-eu-1");
  await cards(pg).first().locator(".plot").focus();
  const t = await text(cards(pg).first().locator(".tip"));
  check("a 12-hour user sees 12-hour times (tooltip and peak)", /\d{1,2}:\d\d\s?[AP]M/.test(t) && /[AP]M$/.test(await text(cards(pg).first().locator(".cap"))), `${t} | ${await text(cards(pg).first().locator(".cap"))}`);
  await done(pg);
}

// ---------------------------------------------------------------- Lithuanian and German
{
  const pg = await open("lang=lt");
  await openServer(pg, "home-nas");
  check("LT: the heading, the toggle", (await text(charts(pg).locator(".srv-head h3"))) === "Paskutinės 24 valandos" && (await charts(pg).getByRole("button", { name: "7 d." }).count()) === 1);
  check("LT: titles", JSON.stringify(await titles(pg)) === JSON.stringify(["CPU", "Atmintis", "Diskas /", "Diskas /srv/media", "Diskas /boot", "Apkrova", "Tinklas"]), JSON.stringify(await titles(pg)));
  const cap = await text(cards(pg).first().locator(".cap"));
  check("LT: daugiausia … and the time", new RegExp(`^24 val\\. · daugiausia \\d+ % ${TIME.replace("[A-Z][a-z]{2} \\d{1,2}", "\\S+ \\d{1,2}")}$`).test(cap), cap);
  check("LT: Beveik pilnas", (await text(cards(pg).nth(2).locator(".chip"))) === "Beveik pilnas");
  await cards(pg).first().locator(".plot").focus();
  check("LT: the tooltip", /· I\/O laukimas \d+(,\d)? %$/.test(await text(cards(pg).first().locator(".tip"))), await text(cards(pg).first().locator(".tip")));
  await shot(pg, "dialog-lt-1440-light.png");
  await done(pg);
}
{
  const pg = await open("lang=de", { width: 390, height: 900 });
  await openServer(pg, "backup-box");
  check("DE: offline, its last values", /^Offline seit .+\. Das sind seine letzten Werte\.$/.test(await text(charts(pg).locator(".note").first())), await text(charts(pg).locator(".note").first()));
  check("DE: Arbeitsspeicher, Datenträger /, Spitze", JSON.stringify(await titles(pg)) === JSON.stringify(["CPU", "Arbeitsspeicher", "Datenträger /"]) && (await text(cards(pg).first().locator(".cap"))).startsWith("24 Std. · Spitze "), JSON.stringify(await titles(pg)));
  await charts(pg).getByRole("button", { name: "7 Tage" }).click();
  await pg.waitForTimeout(450);
  check("DE: Letzte 7 Tage", (await text(charts(pg).locator(".srv-head h3"))) === "Letzte 7 Tage");
  await shot(pg, "dialog-de-390-light.png");
  await done(pg);
}

// ---------------------------------------------------------------- dark
{
  const pg = await open("theme=dark");
  await openServer(pg, "edge-eu-1");
  const at = await burstX(pg);
  await pg.mouse.move(at.x, at.y);
  await pg.waitForTimeout(150);
  const contrast = await cards(pg).first().locator(".tip").evaluate((el) => {
    const cs = getComputedStyle(el);
    return `${cs.color} on ${cs.backgroundColor}`;
  });
  check("dark: the tooltip stands out", (await cards(pg).first().locator(".tip").count()) === 1 && !/rgba\(0, 0, 0, 0\)/.test(contrast), contrast);
  await shot(pg, "dialog-1440-dark.png");
  await done(pg);
}

// ---------------------------------------------------------------- nothing sticks out or is cut, 390–2560
const CUT = [".mv", ".cap", ".metric h3", ".mfoot > span", ".note > span", ".tip", ".range button", ".srv-head h3", ".chip"];
for (const lang of (process.env.LANGS || "en,lt,de").split(",")) {
  for (const width of [390, 768, 1280, 1440, 2560]) {
    for (const name of ["edge-eu-1", "home-nas", "staging-2"]) {
      const pg = await open(`lang=${lang}`, { width, height: 1000 });
      await openServer(pg, name);
      // A tooltip at each end (it must stay inside), then the whole dialog.
      const bad = [];
      for (const where of [0.002, 0.998]) {
        const plot = cards(pg).first().locator(".plot");
        if (!(await plot.count())) break;
        const box = await plot.boundingBox();
        await pg.mouse.move(box.x + box.width * where, box.y + box.height / 2);
        await pg.waitForTimeout(80);
        bad.push(
          ...(await charts(pg).evaluate(
            (host, sels) => {
              const out = [];
              const root = host.shadowRoot;
              const wrap = host.closest(".wrap") ?? host.getRootNode().querySelector(".wrap");
              const w = wrap.getBoundingClientRect();
              if (w.right > window.innerWidth + 1 || w.left < -1) out.push(`dialog ${Math.round(w.left)}–${Math.round(w.right)} of ${window.innerWidth}`);
              for (const el of root.querySelectorAll("*")) {
                if (el.closest(".visually-hidden")) continue;
                const r = el.getBoundingClientRect();
                if (!r.width) continue;
                if (r.right > w.right + 1 || r.left < w.left - 1) out.push(`${el.className?.baseVal ?? el.className ?? el.tagName}: ${Math.round(r.left - w.left)}…${Math.round(r.right - w.right)}`);
              }
              for (const el of root.querySelectorAll(sels.join(","))) {
                if (el.scrollWidth > el.clientWidth + 1) out.push(`cut ${el.className}: ${el.textContent}`);
              }
              return out;
            },
            CUT,
          )),
        );
      }
      await pg.mouse.move(2, 2);
      check(`${lang}/${width}/${name}: nothing sticks out or is cut`, !bad.length, [...new Set(bad)].slice(0, 4).join("; "));
      await done(pg);
    }
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} FAILED` : "all passed");
process.exitCode = failed ? 1 : 0;
