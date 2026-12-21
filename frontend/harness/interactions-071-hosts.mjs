// 0.7.1 in a real browser (mock hass, ?servers=1): a WatchFor server's charts in its dialog. The Servers row stays as
// it was (nothing read until a server is opened); opening reads 24 hours once (never in the poll); CPU, memory, each
// disk (the fullest first), load and network with what they are now, their peak and its time, a tooltip per bucket
// (mouse, tap, arrow keys, the user's time format); 24 h / 7 d; Open in WatchFor; Escape, ×, a click outside. The
// states: a bursty CPU with a gap, a disk near full, an offline server (its last values), an older agent without
// memory, a failed read (Try again), "Administrators only". LT and DE; nothing sticks out or is cut at 390–2560 px.
// www #604: the peaks are each bucket's highest sample (a short spike the average hides), the tooltip says the average
// and the highest; an older WatchFor (?oldserver=1) without them: the averages, as before. QA r6 (?newservers=1): a new
// server's window starts at its first reading ("Since 13:15", filled from the left), one 7-day bucket is a dot, and no
// peak or tooltip says a time before the first reading.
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
  check("LT: daugiausia … and the time", new RegExp(`^24 val\\. · daugiausia \\d+ % (?:\\d\\d-\\d\\d )?\\d\\d:\\d\\d$`).test(cap), cap);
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

// ---------------------------------------------------------------- QA r6: a new server, from its first reading
// fresh-vm: its first reading 2 hours ago (not on a bucket's start); just-added: 20 minutes ago, one 7-day bucket.
// The card knows WatchFor's buckets: "Since" is the first 5-minute bucket with a reading, and no time before it.
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
// "13:45", "yesterday 23:00", "Dec 18, 23:00", "01:45 PM" → ms (today unless it says otherwise).
const msOf = (words, ref = Date.now()) => {
  const m = words.match(/(\d{1,2}):(\d\d)(?:\s?([AP]M))?$/);
  if (!m) return Number.NaN;
  const d = new Date(ref);
  d.setHours((+m[1] % 12) + (m[3] === "PM" ? 12 : m[3] === "AM" ? 0 : +m[1] >= 12 ? 12 : 0), +m[2], 0, 0);
  if (/^yesterday /.test(words)) d.setDate(d.getDate() - 1);
  const md = words.match(/^([A-Z][a-z]{2}) (\d{1,2}),/);
  if (md) {
    d.setMonth(MONTHS.indexOf(md[1]), +md[2]);
    // On Jan 1, "Dec 31, 22:50" is last year's (0.7.2 review): never a date ahead.
    if (d.getTime() > ref + 86_400_000) d.setFullYear(d.getFullYear() - 1);
  }
  return d.getTime();
};
// The 5-minute bucket of a reading `ago` seconds before now (as the mock's WatchFor buckets it).
// Just after midnight a time from yesterday reads "yesterday 22:50" in a heading and "Dec 19, 22:50" in a tooltip: the
// same moment.
const sameMoment = (a, b) => !Number.isNaN(msOf(a)) && msOf(a) === msOf(b);
const bucketOf = (ago) => Math.floor((Math.floor(Date.now() / 1000) - ago) / 300) * 300 * 1000;
const sinceOf = async (pg) => (await text(charts(pg).locator(".srv-head h3"))).replace(/^Since /, "");
// Each card: its caption, its foot, and what its plot draws (the line's x's, the dots' left %).
const drawn = (pg) =>
  cards(pg).evaluateAll((cs) =>
    cs.map((c) => {
      const d = c.querySelector("svg.line path")?.getAttribute("d") ?? "";
      return {
        title: c.querySelector("h3")?.textContent.trim(),
        cap: c.querySelector(".cap")?.textContent.replace(/\s+/g, " ").trim() ?? "",
        foot: c.querySelector(".mfoot")?.textContent.replace(/\s+/g, " ").trim() ?? "",
        xs: [...d.matchAll(/[ML]([\d.]+),/g)].map((m) => +m[1]),
        lines: (d.match(/L/g) ?? []).length,
        dots: [...c.querySelectorAll(".pt")].map((p) => parseFloat(p.style.left)),
      };
    }),
  );
const peakTimes = (cs) => cs.flatMap((c) => [c.cap, c.foot].flatMap((x) => [...x.matchAll(/(?:[Pp]eak|peak) [\d.]+(?:%| [kMG]?B\/s)? at (.+?)(?: ·|$)/g)].map((m) => m[1])));
{
  const pg = await open("newservers=1");
  await openServer(pg, "fresh-vm");
  const since = await sinceOf(pg);
  const want = [bucketOf(7200), bucketOf(7205)];
  check("a new server (2 hours of readings): \"Since\" its first bucket, not \"Last 24 hours\"", /^Since (?:yesterday )?\d\d:\d\d$/.test(await text(charts(pg).locator(".srv-head h3"))) && want.includes(msOf(since)), `${since} (first reading 2 h ago)`);
  const cs = await drawn(pg);
  check("…every line starts at the plot's left edge (no empty left side) and reaches the right", cs.every((c) => c.xs.length && Math.min(...c.xs) <= 1 && Math.max(...c.xs) >= 297), JSON.stringify(cs.map((c) => [c.title, Math.min(...c.xs), Math.max(...c.xs)])));
  check("…its captions say the peak without \"24 h\" (the heading says the window)", cs.every((c) => /^Peak /.test(c.cap)), JSON.stringify(cs.map((c) => c.cap)));
  const times = peakTimes(cs);
  check("…no peak time before its first reading", times.length >= 7 && times.every((x) => msOf(x) >= msOf(since)), `since ${since}: ${times.join(", ")}`);
  const boot = cs.find((c) => c.title === "Disk /boot");
  check("…a flat /boot: its peak at the window's start, not the bucket before", /^Peak 8% at /.test(boot?.cap ?? "") && sameMoment(boot.cap.replace(/^Peak 8% at /, ""), since), boot?.cap);
  const plot = cards(pg).first().locator(".plot");
  await plot.focus();
  await pg.keyboard.press("Home");
  const first = (await plot.getAttribute("aria-valuetext")) ?? "";
  check("…the first bucket's tooltip says the window's start", sameMoment(first.split(" · ")[0], since) && (await plot.getAttribute("aria-label")) === `CPU, Since ${since}`, `${first} | ${await plot.getAttribute("aria-label")}`);
  await pg.keyboard.press("Tab");
  await shot(pg, "new-server-24h-1440-light.png");
  // 7 days: hourly buckets; the 24 hours' first bucket places the start.
  await charts(pg).getByRole("button", { name: "7 d" }).click();
  await pg.waitForTimeout(450);
  const since7 = await sinceOf(pg);
  const cs7 = await drawn(pg);
  check("7 d of the same server: the same \"Since\" (not its hourly bucket's start)", since7 === since, `${since7} vs ${since}`);
  check("…its lines from the left edge", cs7.every((c) => (c.xs.length || c.dots.length) && Math.min(...c.xs, ...c.dots.map((l) => (l / 100) * 300)) <= 1), JSON.stringify(cs7.map((c) => [c.title, c.xs.slice(0, 2), c.dots])));
  const times7 = peakTimes(cs7);
  check("…no peak time before its first reading", times7.length >= 7 && times7.every((x) => msOf(x) >= msOf(since)), `since ${since}: ${times7.join(", ")}`);
  await plot.focus();
  await pg.keyboard.press("Home");
  check("…its first hourly bucket's tooltip: the window's start", sameMoment(((await plot.getAttribute("aria-valuetext")) ?? "").split(" · ")[0], since), (await plot.getAttribute("aria-valuetext")) ?? "");
  await pg.keyboard.press("Tab");
  await shot(pg, "new-server-7d-1440-light.png");
  await done(pg);
}
{
  const pg = await open("newservers=1");
  await openServer(pg, "just-added");
  const since = await sinceOf(pg);
  check("20 minutes of readings: \"Since\" its first bucket", [bucketOf(1200), bucketOf(1205)].includes(msOf(since)), since);
  const cs = await drawn(pg);
  check("…a few buckets: lines across the width", cs.every((c) => c.lines >= 2 && Math.min(...c.xs) <= 1 && Math.max(...c.xs) >= 297), JSON.stringify(cs.map((c) => [c.title, c.xs])));
  await charts(pg).getByRole("button", { name: "7 d" }).click();
  await pg.waitForTimeout(450);
  const cs7 = await drawn(pg);
  check("7 d with one bucket: each chart shows it, a dot at the left edge (no line)", cs7.every((c) => c.lines === 0 && c.dots.length === 1 && c.dots[0] <= 0.5), JSON.stringify(cs7.map((c) => [c.title, c.lines, c.dots])));
  check("…said from when: the same \"Since\" as 24 h", (await sinceOf(pg)) === since, await sinceOf(pg));
  const cpu = cs7[0];
  check("…its peak is the drawn dot's, at the window's start (not 1 hour earlier)", cpu.cap === `Peak 99% at ${since}`, cpu.cap);
  const vis = await cards(pg).first().locator(".pt").evaluate((el) => {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return { w: r.width, h: r.height, bg: cs.backgroundColor };
  });
  check("…the dot is visible (6 px, the line's colour)", vis.w >= 5 && vis.h >= 5 && !/rgba\(0, 0, 0, 0\)/.test(vis.bg), JSON.stringify(vis));
  const plot = cards(pg).first().locator(".plot");
  await plot.focus();
  check("…its tooltip (the keyboard): the one bucket at the window's start", ((await plot.getAttribute("aria-valuetext")) ?? "").startsWith(`${since} · average `) && (await plot.getAttribute("aria-valuemax")) === "0", (await plot.getAttribute("aria-valuetext")) ?? "");
  await shot(pg, "one-bucket-7d-1440-light.png");
  await done(pg);
}
// Never a peak claimed for nothing drawn, and never a time before the window: every server, both ranges.
{
  const pg = await open("newservers=1");
  for (const name of ["edge-eu-1", "home-nas", "backup-box", "pi-garage", "fresh-vm", "just-added"]) {
    await openServer(pg, name);
    for (const range of ["24 h", "7 d"]) {
      await charts(pg).getByRole("button", { name: range }).click();
      await pg.waitForTimeout(450);
      const head = await text(charts(pg).locator(".srv-head h3"));
      const cs = await drawn(pg);
      const claimed = cs.filter((c) => /peak/i.test(c.cap));
      const bare = claimed.filter((c) => !c.lines && !c.dots.length);
      check(`${name} ${range}: every peak claimed is drawn (a line or a dot)`, claimed.length > 0 && !bare.length, JSON.stringify(bare.map((c) => c.title)));
      if (head.startsWith("Since ")) {
        const from = msOf(head.replace(/^Since /, ""));
        const early = peakTimes(cs).filter((x) => msOf(x) < from);
        check(`${name} ${range}: no time before "${head}"`, !early.length, early.join(", "));
      }
    }
    await pg.keyboard.press("Escape");
    await pg.waitForTimeout(200);
  }
  await done(pg);
}
// 12 hours, Lithuanian, dark, and nothing sticks out of the one-bucket view on a phone.
{
  const pg = await open("newservers=1");
  await pg.evaluate(() => {
    [...window.__wf.hassCache.values()][0].hass.locale.time_format = "12";
  });
  await openServer(pg, "just-added");
  const head = await text(charts(pg).locator(".srv-head h3"));
  check("12-hour user: \"Since 1:45 PM\" (0.7.3: never \"01:45 PM\") and the peaks the same way", /^Since (?:1[0-2]|[1-9]):\d\d\s?[AP]M$/.test(head) && /^Peak \d+% at (?:1[0-2]|[1-9]):\d\d\s?[AP]M$/.test(await text(cards(pg).first().locator(".cap"))), `${head} | ${await text(cards(pg).first().locator(".cap"))}`);
  await done(pg);
}
{
  const pg = await open("newservers=1&lang=lt&theme=dark", { width: 390, height: 900 });
  await openServer(pg, "just-added");
  const head = await text(charts(pg).locator(".srv-head h3"));
  check("LT: \"Nuo 13:45\", the caption \"Daugiausia …\"", /^Nuo \d\d:\d\d$/.test(head) && /^Daugiausia \d+ % \d\d:\d\d$/.test(await text(cards(pg).first().locator(".cap"))), `${head} | ${await text(cards(pg).first().locator(".cap"))}`);
  await charts(pg).getByRole("button", { name: "7 d." }).click();
  await pg.waitForTimeout(450);
  const out = await charts(pg).evaluate((host) => {
    const wrap = host.closest(".wrap") ?? host.getRootNode().querySelector(".wrap");
    const w = wrap.getBoundingClientRect();
    return [...host.shadowRoot.querySelectorAll(".pt, .cap, .srv-head h3")].filter((el) => {
      const r = el.getBoundingClientRect();
      return r.left < w.left - 1 || r.right > w.right + 1 || el.scrollWidth > el.clientWidth + 1;
    }).length;
  });
  check("LT 390 dark, one bucket: the dots and the texts stay inside", out === 0, String(out));
  await shot(pg, "one-bucket-7d-lt-390-dark.png");
  await done(pg);
}

// ---------------------------------------------------------------- the dialogs' footer: never a ragged wrap
// (QA: LT 390 wrapped raggedly, "Atidaryti WatchFor" alone on a second line). At every width: one line when they fit,
// else whole rows (TidyRow). The server's, a monitor's (the most buttons), a limited connection's (its note) and the
// Home Assistant host dialog's.
const footerOf = async (pg, which) => {
  if (which === "server") {
    await openServer(pg, "edge-eu-1");
    return dialog(pg).locator("footer");
  }
  if (which === "monitor") {
    await pg.locator("watchfor-panel-card").nth(3).locator("button.mtile").first().click();
    await pg.waitForTimeout(450);
    return pg.locator("watchfor-detail dialog[open] footer").first();
  }
  await pg.locator("watchfor-panel-card button.wtile.host-wtile").first().click();
  await pg.waitForTimeout(450);
  return pg.locator("watchfor-host-dialog dialog[open] footer").first();
};
const footerBoxes = (f) =>
  f.evaluate((el) =>
    [...el.children]
      .filter((c) => c.getBoundingClientRect().width > 0 && !c.classList.contains("spacer"))
      .map((c) => {
        const r = c.getBoundingClientRect();
        // Its label's lines: its text's boxes (not its icon's) by their top.
        const lines = new Set();
        const walk = document.createTreeWalker(c, NodeFilter.SHOW_TEXT);
        for (let n = walk.nextNode(); n; n = walk.nextNode()) {
          if (!n.textContent.trim()) continue;
          const range = document.createRange();
          range.selectNodeContents(n);
          for (const q of range.getClientRects()) if (q.width > 0) lines.add(Math.round(q.top / 4));
        }
        return { label: c.textContent.replace(/\s+/g, " ").trim(), note: c.classList.contains("access-note"), left: Math.round(r.left), right: Math.round(r.right), width: Math.round(r.width), top: Math.round(r.top), bottom: Math.round(r.bottom), wraps: lines.size > 1, cut: c.scrollWidth > c.clientWidth + 1 };
      })
      // As seen: by row, then left to right.
      .sort((a, b) => a.top - b.top || a.left - b.left),
  );
const show = (bs) => bs.map((b) => `${b.label} [${b.left}–${b.right}, ${b.top}${b.wraps ? " WRAPS" : ""}${b.cut ? " CUT" : ""}]`).join(" | ");
// QA 0.7.1 (TidyRow, the dialogs' one rule): one line while it fits; else whole rows of equal columns, each row from
// one left edge to one right edge (the last row's buttons share its width), never one button alone on its last row
// (unless one column), the note a row of its own. No label wrapped or cut.
const tidy = (bs) => {
  const btns = bs.filter((b) => !b.note);
  if (!btns.length || bs.some((b) => b.wraps || b.cut)) return false;
  const rows = [...new Set(btns.map((b) => b.top))];
  if (rows.length === 1) return true;
  const byRow = rows.map((t) => btns.filter((b) => b.top === t));
  const left = Math.min(...btns.map((b) => b.left));
  const right = Math.max(...btns.map((b) => b.right));
  const cols = byRow[0].length;
  const firstCells = byRow[0].map((b) => b.width);
  return (
    byRow.every((r) => Math.abs(r[0].left - left) <= 1 && Math.abs(r[r.length - 1].right - right) <= 1 && r.length <= cols) &&
    Math.max(...firstCells) - Math.min(...firstCells) <= 1 &&
    (cols === 1 || byRow[byRow.length - 1].length > 1)
  );
};
for (const lang of ["lt", "de", "en"]) {
  for (const which of ["server", "monitor", "hahost"]) {
    const pg = await open(`lang=${lang}${which === "hahost" ? "&host=cpu" : ""}`, { width: 390, height: 900 });
    const bs = await footerBoxes(await footerOf(pg, which));
    check(`${lang}/390 ${which} dialog footer: one line or whole rows, one left and right edge, no label wrapped or cut`, tidy(bs), show(bs));
    if (which === "server" && lang === "lt") await shot(pg, "footer-lt-390.png");
    await done(pg);
  }
}
for (const [lang, width, which, oneLine] of [
  ["en", 1440, "server", true],
  ["fr", 1440, "server", true],
  ["en", 1440, "hahost", true],
  ["en", 1440, "monitor", false],
  ["lt", 768, "monitor", false],
  ["fr", 600, "monitor", false],
  ["de", 600, "server", null],
]) {
  const pg = await open(`lang=${lang}${which === "hahost" ? "&host=cpu" : ""}`, { width, height: 1000 });
  const bs = await footerBoxes(await footerOf(pg, which));
  const rows = new Set(bs.map((b) => b.top)).size;
  const want = oneLine === true ? "one line" : oneLine === false ? "equal columns (they don't fit one line)" : "one line or equal columns";
  check(`${lang}/${width} ${which} dialog footer: ${want}, no label wrapped or cut`, tidy(bs) && (oneLine === null || (oneLine ? rows === 1 : rows > 1)), show(bs));
  if (which === "monitor" && lang === "fr") await shot(pg, "footer-fr-600.png");
  await done(pg);
}
{
  // A window resized: laid out again (columns → a phone's stack → columns).
  const pg = await open("", { width: 1440, height: 1000 });
  const f = await footerOf(pg, "monitor");
  const before = await footerBoxes(f);
  await pg.setViewportSize({ width: 390, height: 900 });
  await pg.waitForTimeout(250);
  const phone = await footerBoxes(f);
  await pg.setViewportSize({ width: 1440, height: 1000 });
  await pg.waitForTimeout(250);
  const after = await footerBoxes(f);
  check("resized: laid out again at each width, the same as before when back", tidy(before) && tidy(phone) && tidy(after) && show(after) === show(before), `${show(before)} || ${show(phone)} || ${show(after)}`);
  await done(pg);
}
for (const width of [390, 1440]) {
  // A limited connection: its note in the footer, a row of its own, the buttons aligned.
  const pg = await open("access=home_only", { width, height: 900 });
  const bs = await footerBoxes(await footerOf(pg, "monitor"));
  const note = bs.find((b) => b.note);
  const btns = bs.filter((b) => !b.note);
  const apart = btns.every((b) => b.top >= note?.bottom || b.bottom <= note?.top || b.left >= note?.right || b.right <= note?.left);
  check(`limited connection ${width}: the note first, the buttons aligned, nothing over another`, !!note && btns.length >= 2 && tidy(bs) && apart && bs.every((b) => b.note || b.top >= note.top), show(bs));
  await done(pg);
}

// ---------------------------------------------------------------- nothing sticks out or is cut, 390–2560
const CUT = [".mv", ".cap", ".metric h3", ".mfoot > span", ".note > span", ".tip", ".range button", ".srv-head h3", ".chip"];
for (const lang of (process.env.LANGS || "en,lt,de").split(",")) {
  for (const width of [390, 768, 1280, 1440, 2560]) {
    for (const name of ["edge-eu-1", "home-nas", "staging-2", "fresh-vm"]) {
      const pg = await open(`lang=${lang}&newservers=1`, { width, height: 1000 });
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
