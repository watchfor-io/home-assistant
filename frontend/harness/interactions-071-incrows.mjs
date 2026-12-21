// 0.7.1 in a real browser (mock hass): a detail dialog's "Recent incidents" rows (a home's watch: System health; a
// monitor: its last 30 days) never break a title letter by letter ("S y s t e m" at 390 px, since 0.7.0). The title
// wraps at words; on a phone its times go under it. 390 / 768 / 1440, English, Lithuanian, German. And System health's
// dialog shows Home Assistant's own words whole (0.7.1), nothing in it cut off.
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
let failed = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? ` — ${extra}` : ""}`);
  if (!ok) failed++;
};
const card = (pg, n) => pg.locator("watchfor-panel-card").nth(n); // 0 hero, 1 incidents, 2 attention+health, 3 monitors

// Every incident row of the open dialog: its words whole, its title not squeezed, nothing out of the row, and where
// its times are (under the title, or beside it).
const rowsOf = (det) =>
  det.evaluate((host) => {
    const root = host.shadowRoot;
    const out = [];
    for (const li of root?.querySelectorAll("dialog[open] li.inc") ?? []) {
      const n = li.querySelector(".n");
      const s = li.querySelector(".s");
      if (!n) continue;
      const split = [];
      const walker = document.createTreeWalker(n, NodeFilter.SHOW_TEXT);
      for (let t = walker.nextNode(); t; t = walker.nextNode()) {
        for (const m of t.data.matchAll(/\S+/g)) {
          if (m[0].length > 24) continue; // a URL may break; a word never
          const r = document.createRange();
          r.setStart(t, m.index);
          r.setEnd(t, m.index + m[0].length);
          if (new Set([...r.getClientRects()].filter((x) => x.width > 0).map((x) => Math.round(x.top))).size > 1) split.push(m[0]);
        }
      }
      const lr = li.getBoundingClientRect();
      const out1 = [...li.querySelectorAll("*")].filter((el) => {
        const e = el.getBoundingClientRect();
        return e.width > 0 && (e.right > lr.right + 1 || e.left < lr.left - 1);
      });
      const nr = n.getBoundingClientRect();
      const sr = s?.getBoundingClientRect();
      out.push({ title: n.textContent.trim(), split, nWidth: Math.round(nr.width), outside: out1.length, below: !!sr && sr.top >= nr.bottom - 1, scrolls: li.scrollWidth > li.clientWidth + 1 });
    }
    return out;
  });

const DIALOGS = [
  ["System health", "scenario=owner&variant=sysint", (pg) => card(pg, 2).locator("button.wtile", { hasText: /System health|Sistemos būklė|Systemzustand/ }).first(), (pg) => card(pg, 2).locator("watchfor-detail")],
  ["a monitor (Website)", "scenario=demo", (pg) => card(pg, 3).locator(".mtile", { hasText: "Website" }).first(), (pg) => card(pg, 3).locator("watchfor-detail")],
];
for (const [what, q, tile, det] of DIALOGS) {
  for (const lang of ["en", "lt", "de"]) {
    for (const width of [390, 768, 1440]) {
      const pg = await browser.newPage({ viewport: { width, height: 1000 } });
      pg.on("pageerror", (e) => check(`no page errors (${q} ${lang} ${width})`, false, e.message));
      await pg.goto(`${base}?view=v2&push=0&${q}&lang=${lang}&theme=light`);
      await pg.waitForFunction(() => window.__wf?.ready === true);
      await pg.waitForTimeout(500);
      await tile(pg).click();
      await pg.waitForTimeout(900);
      const rows = await rowsOf(det(pg));
      const label = `${what} ${lang} ${width}`;
      const bad = rows.filter((r) => r.split.length || r.outside || r.scrolls || r.nWidth < 100);
      check(
        `${label}: ${rows.length} incident rows, titles wrap at words (none split, none squeezed), nothing out of its row`,
        rows.length > 0 && !bad.length,
        bad.map((r) => `"${r.title}" split [${r.split.join(", ")}] width ${r.nWidth} outside ${r.outside}`).join("; ") || rows.map((r) => `${r.nWidth} px`).join("/"),
      );
      if (width === 390) check(`${label}: on a phone, when and how long go under the title`, rows.every((r) => r.below), rows.map((r) => String(r.below)).join("/"));
      await pg.close();
    }
  }
}

// ---------------------------------------------------------------- System health's dialog: Home Assistant's words whole
// (0.7.1: "HA says: Error communicating with the bri…" was one line cut with …). Nothing in its rows ends in … or is
// clamped or cut by a parent (a scrolling body scrolls, it doesn't cut): 390 and 1440, English, Lithuanian, German.
for (const variant of ["sysint", "sysint-long"]) {
  for (const lang of ["en", "lt", "de"]) {
    for (const width of [390, 1440]) {
      const pg = await browser.newPage({ viewport: { width, height: 1000 } });
      pg.on("pageerror", (e) => check(`no page errors (${variant} ${lang} ${width})`, false, e.message));
      await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=${variant}&lang=${lang}&theme=light`);
      await pg.waitForFunction(() => window.__wf?.ready === true);
      await pg.waitForTimeout(500);
      await card(pg, 2).locator("button.wtile", { hasText: /System health|Sistemos būklė|Systemzustand/ }).first().click();
      await pg.waitForTimeout(900);
      const found = await card(pg, 2)
        .locator("watchfor-detail")
        .evaluate((host) => {
          const dlg = host.shadowRoot?.querySelector("dialog[open]");
          const out = [];
          const ha = [];
          let seen = 0;
          const all = (root) => [...root.querySelectorAll("*")].flatMap((el) => [el, ...(el.shadowRoot ? all(el.shadowRoot) : [])]);
          const parentOf = (el) => el.parentElement ?? el.getRootNode()?.host ?? null;
          for (const el of dlg ? all(dlg) : []) {
            const r = el.getBoundingClientRect();
            if (!r.width || !r.height) continue;
            if (![...el.childNodes].some((n) => n.nodeType === Node.TEXT_NODE && n.data.trim())) continue;
            if (el.closest(".visually-hidden")) continue;
            seen++;
            const cs = getComputedStyle(el);
            const clips = cs.overflowX === "hidden" || cs.overflowX === "clip" || cs.overflowY === "hidden" || cs.overflowY === "clip";
            const text = el.textContent.trim().slice(0, 60);
            if (cs.textOverflow === "ellipsis" && clips && el.scrollWidth > el.clientWidth + 1) out.push(`"${text}" ends in …`);
            else if (cs.webkitLineClamp && cs.webkitLineClamp !== "none" && el.scrollHeight > el.clientHeight + 1) out.push(`"${text}" is clamped`);
            else if (clips && (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1)) out.push(`"${text}" is clipped`);
            else {
              for (let a = parentOf(el); a && a !== host; a = parentOf(a)) {
                const as = getComputedStyle(a);
                if (!["hidden", "clip"].includes(as.overflowX) && !["hidden", "clip"].includes(as.overflowY)) continue;
                const ar = a.getBoundingClientRect();
                if (r.right > ar.right + 1 || r.bottom > ar.bottom + 1 || r.left < ar.left - 1) {
                  out.push(`"${text}" is cut by ${a.className || a.tagName}`);
                  break;
                }
              }
            }
            if (el.classList.contains("ha")) ha.push({ text: el.textContent.trim(), ws: cs.whiteSpace, tag: el.tagName });
          }
          return { out, seen, ha };
        });
      const label = `System health dialog ${variant} ${lang} ${width}`;
      check(`${label}: ${found.seen} lines, none ends in …, none clamped or cut`, found.seen > 0 && !found.out.length, found.out.slice(0, 4).join("; "));
      check(
        `${label}: Home Assistant's words whole, wrapped (${found.ha.length})`,
        found.ha.length > 0 && found.ha.every((h) => h.ws === "normal" && h.tag === "SPAN") && found.ha.some((h) => /Error communicating with the bridge at 192\.168\.1\.20: 403 Forbidden \(.+set the integration up again\)$/.test(h.text)),
        found.ha.map((h) => `${h.tag} ${h.ws} "${h.text.slice(-40)}"`).join("; "),
      );
      await pg.close();
    }
  }
}

// ---------------------------------------------------------------- QA P3-8: each of Device health's incidents, its own check
// Device health with two open incidents, "Low batteries" and "Devices offline" (the real payload's shape: mock.js
// dh-checks). Both rows said the watch's combined "1 device offline · 1 low battery". Each says its own check's problems
// now, in the user's language; a check OK again while its incident is still open says so (dh-checks-ok).
const OWN = {
  // 0.7.3: each row's title is its check's label in the card's language (incident-lead.ts), WatchFor's English title only
  // in the Open in WatchFor tooltip.
  en: { off: "Coffee plug: offline", low: "Hallway motion: 15 %", closing: "OK again — closing the incident", dh: "Device health", offT: "Devices offline", lowT: "Low batteries" },
  lt: { off: "Coffee plug: be ryšio", low: "Hallway motion: 15 %", closing: "Vėl gerai — incidentas uždaromas", dh: "Prietaisų būklė", offT: "Prietaisai be ryšio", lowT: "Senkančios baterijos" },
  de: { off: "Coffee plug: offline", low: "Hallway motion: 15 %", closing: "Wieder OK — der Vorfall wird geschlossen", dh: "Gerätezustand", offT: "Geräte offline", lowT: "Schwache Batterien" },
};
const plain = (text) => (text ?? "").replace(/\s+/g, " ").trim();
for (const [lang, want] of Object.entries(OWN)) {
  for (const width of [1440, 390]) {
    for (const variant of ["dh-checks", "dh-checks-ok"]) {
      const pg = await browser.newPage({ viewport: { width, height: 1000 } });
      pg.on("pageerror", (e) => check(`no page errors (${variant} ${lang})`, false, e.message));
      await pg.goto(`${base}?view=v2&push=0&scenario=owner&variant=${variant}&lang=${lang}&theme=light`);
      await pg.waitForFunction(() => window.__wf?.ready === true);
      await pg.waitForTimeout(600);
      const why = async (rule) => {
        const row = card(pg, 1).locator(".inc-row").filter({ has: pg.locator(".inc-title", { hasText: new RegExp(`^\\s*${rule}\\s*$`) }) });
        return (await row.count()) === 1 ? plain(await row.locator(".inc-why").first().textContent()) : "(no row)";
      };
      const off = await why(want.offT);
      const low = await why(want.lowT);
      const att = card(pg, 2).locator(".att-row").filter({ has: pg.locator(".att-name", { hasText: want.dh }) });
      const combined = (await att.count()) ? plain(await att.locator(".att-sum").first().textContent()) : "";
      const label = `Open incidents ${variant} ${lang} ${width}`;
      check(`${label}: Devices offline names its own device`, off === want.off, off);
      check(
        `${label}: Low batteries ${variant === "dh-checks" ? "names its own battery" : "says it is OK again (its incident still open)"}`,
        low === (variant === "dh-checks" ? want.low : want.closing),
        low,
      );
      check(`${label}: neither row says the watch's combined line`, !!combined && off !== combined && low !== combined, combined);
      await pg.close();
    }
  }
}

await browser.close();
server.close();
console.log(failed ? `${failed} incident row check(s) failed` : "incident rows: titles wrap at words, times under them on a phone; System health's dialog: nothing cut off");
process.exitCode = failed ? 1 : 0;
