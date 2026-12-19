// Nothing sticks out of its tile: every tile, light/dark, 390/768/1440/2560, every card language (LANGS=en,de to narrow).
// 0.7 batch 2: and nothing is cut off (no ellipsis, no clamp) where a tile or a Home health line says something.
import { chromium } from "@playwright/test";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
const TILES = [".wtile", ".mtile", ".kpi", ".att-row", ".inc-row", ".hrow", ".crow", ".hh-note"];
let failed = 0;
// 0.7: "&overlimit=5" (watches over the home's check limit, a line in Home health) next to the variants.
for (const variant of ["", "unack", "twoinc", "abandoned", "&overlimit=5"]) {
  for (const lang of (process.env.LANGS || "en,lt,de,nl,fr,pl,es,pt,pt-BR").split(",")) {
    for (const theme of ["light", "dark"]) {
      for (const width of [390, 768, 1440, 2560]) {
        const page = await browser.newPage({ viewport: { width, height: 1000 } });
        await page.goto(`${base}?view=v2&scenario=owner${variant.startsWith("&") ? variant : variant ? `&variant=${variant}` : ""}&lang=${lang}&theme=${theme}&push=0`);
        await page.waitForFunction(() => window.__wf?.ready === true);
        await page.waitForTimeout(500);
        const bad = await page.evaluate((sels) => {
          const out = [];
          for (const card of document.querySelectorAll("watchfor-panel-card")) {
            for (const tile of card.shadowRoot?.querySelectorAll(sels.join(",")) ?? []) {
              const r = tile.getBoundingClientRect();
              if (!r.width) continue;
              for (const el of tile.querySelectorAll("*")) {
                // Screen-reader-only text is clipped to 1 px on purpose.
                if (el.closest(".visually-hidden")) continue;
                const e = el.getBoundingClientRect();
                if (!e.width || !e.height) continue;
                // What is actually painted: cut by every ancestor (inside the tile) that clips its overflow.
                let right = e.right;
                let left = e.left;
                for (let a = el.parentElement; a && a !== tile; a = a.parentElement) {
                  const cs = getComputedStyle(a);
                  if (cs.overflowX !== "visible" || cs.overflow !== "visible") {
                    const ar = a.getBoundingClientRect();
                    right = Math.min(right, ar.right);
                    left = Math.max(left, ar.left);
                  }
                }
                if (right > r.right + 1 || left < r.left - 1) out.push(`${tile.className.split(" ")[0]} › ${el.className || el.tagName}: ${Math.round(right - r.right)} px`);
              }
            }
          }
          return out;
        }, TILES);
        const label = `${variant || "default"}/${lang}/${theme}/${width}`;
        if (bad.length) {
          failed++;
          console.log(`FAIL  ${label}: ${bad.slice(0, 4).join("; ")}`);
        } else console.log(`PASS  ${label}`);
        await page.close();
      }
    }
  }
}
// 0.7 batch 2: nothing cut off either ("23 devices offline · 3 l…"). Device health with big, realistic numbers (123
// offline, 37 low and 4 critical batteries), Homes off and a connection that can't add the home (the long Home health
// lines), in EN/LT/DE at 1440/1280/768/390: every watch tile's line, every KPI's value and line, every Home health
// note. Each fits its box: no ellipsis, no clamp, nothing clipped.
// Batch 3: every KPI tile's line (Home Assistant, Home health, Host, Monitors, Open incidents, Expiring) with long names
// and System health's own words, and cut by a parent too (a tile that clips what grows out of it).
// 0.7 QA: monitor tiles' and server / certificate rows' names and lines too.
const CUT = [".wtile .ws", ".wtile .wn", ".kpi .k-value", ".kpi .k-sub", ".kpi .hl", ".kpi .hv", ".att-sum", ".hh-note .hh-title", ".hh-note .hh-sub", ".mtile .mt-name", ".mtile .mt-meta", ".hrow .h-name", ".hrow .h-sub", ".crow .c-name", ".crow .c-sub", ".chip.inc .ct", ".chip.inc"];
let cut = 0;
for (const variant of ["&bignums=1", "&bignums=1&homesoff=1", "&bignums=1&homeblocked=1", "&bignums=1&homeremoved=1", "&bignums=1&overlimit=5", "&bignums=1&longnames=1&host=disk&variant=unack", "&variant=allok&sysrows=1&longnames=1&host=disk", "&bignums=1&sysrows=1&host=denied"]) {
  for (const lang of (process.env.CUT_LANGS || "en,lt,de").split(",")) {
    for (const width of [1440, 1280, 768, 390]) {
      const page = await browser.newPage({ viewport: { width, height: 1000 } });
      await page.goto(`${base}?view=v2&scenario=owner${variant}&lang=${lang}&theme=light&push=0`);
      await page.waitForFunction(() => window.__wf?.ready === true);
      await page.waitForTimeout(400);
      const found = await page.evaluate((sels) => {
        const out = [];
        const kpis = new Set();
        let seen = 0;
        for (const card of document.querySelectorAll("watchfor-panel-card")) {
          for (const el of card.shadowRoot?.querySelectorAll(sels.join(",")) ?? []) {
            if (!el.getBoundingClientRect().width) continue;
            seen++;
            const cs = getComputedStyle(el);
            const clipped = cs.overflow !== "visible" || cs.overflowX !== "visible" || cs.overflowY !== "visible";
            if (cs.textOverflow === "ellipsis" && clipped && el.scrollWidth > el.clientWidth + 1) out.push(`${el.className}: "${el.textContent}" ends in …`);
            else if (clipped && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) out.push(`${el.className}: "${el.textContent}" is clipped`);
            else {
              // Whole, but cut by a parent that clips (a fixed-height tile, a clamp on the row).
              const r = el.getBoundingClientRect();
              for (let a = el.parentElement; a; a = a.parentElement) {
                const as = getComputedStyle(a);
                if (as.overflow === "visible" && as.overflowX === "visible" && as.overflowY === "visible") continue;
                const ar = a.getBoundingClientRect();
                if (r.bottom > ar.bottom + 1 || r.right > ar.right + 1) {
                  out.push(`${el.className}: "${el.textContent}" is cut by ${a.className || a.tagName}`);
                  break;
                }
              }
            }
            if ((el.classList.contains("k-sub") || el.classList.contains("hv")) && el.textContent.trim()) kpis.add(el.closest(".kpi")?.querySelector(".k-title")?.textContent?.trim() ?? "?");
          }
        }
        return { out, seen, kpis: [...kpis] };
      }, CUT);
      const label = `cut${variant}/${lang}/${width}`;
      // Device health's line itself is there and says it short ("123 offline …").
      const dh = await page.evaluate(() => {
        for (const card of document.querySelectorAll("watchfor-panel-card")) {
          // By the watch's id: its name is in Home Assistant's language now (batch 3).
          for (const tile of card.shadowRoot?.querySelectorAll('.wtile[data-watch="device_health"]') ?? []) {
            return tile.querySelector(".ws")?.textContent ?? "";
          }
        }
        return "";
      });
      if (found.out.length || !found.seen || (variant.includes("bignums") && !dh.startsWith("123 "))) {
        cut++;
        console.log(`FAIL  ${label}: ${JSON.stringify(dh)} ${found.out.slice(0, 3).join("; ")}`);
      } else console.log(`PASS  ${label} (${found.seen} lines, Device health: ${dh}; KPI lines: ${found.kpis.join(", ")})`);
      await page.close();
    }
  }
}
failed += cut;

// QA: a Needs attention row keeps its "since" and, without an incident's buttons, its › on the row (1280/768/390).
let rowsBad = 0;
for (const width of [1280, 768, 390]) {
  for (const lang of ["en", "de"]) {
    const page = await browser.newPage({ viewport: { width, height: 1000 } });
    await page.goto(`${base}?view=v2&scenario=owner&variant=unack&lang=${lang}&theme=light&push=0`);
    await page.waitForFunction(() => window.__wf?.ready === true);
    await page.waitForTimeout(400);
    const found = await page.evaluate(() => {
      const out = [];
      let rows = 0;
      for (const card of document.querySelectorAll("watchfor-panel-card")) {
        for (const row of card.shadowRoot?.querySelectorAll(".att-panel li.att-row") ?? []) {
          rows++;
          const hit = row.querySelector(".att-hit")?.getBoundingClientRect();
          const since = row.querySelector(".att-hit .since");
          if (since && !since.getBoundingClientRect().width) out.push(`${row.querySelector(".att-name")?.textContent}: no since`);
          if (!row.classList.contains("heavy") && hit) {
            const chev = row.querySelector(".att-actions .icon-btn")?.getBoundingClientRect();
            if (chev && (chev.top > hit.bottom - 2 || chev.bottom < hit.top + 2)) out.push(`${row.querySelector(".att-name")?.textContent}: › on its own line`);
          }
        }
      }
      return { out, rows };
    });
    const label = `rows/${lang}/${width}`;
    if (found.out.length || !found.rows) {
      rowsBad++;
      console.log(`FAIL  ${label}: ${found.out.join("; ")}`);
    } else console.log(`PASS  ${label} (${found.rows} rows: since and › on the row)`);
    await page.close();
  }
}
failed += rowsBad;

// QA: a chip or a button never breaks inside a word ("Acknowledge / d"): every word sits on one line box.
let wordsBad = 0;
for (const width of [1280, 768, 390]) {
  for (const lang of ["en", "pl", "nl", "de", "pt-BR"]) {
    for (const variant of ["homeinc-open", "homeinc", "unack"]) {
      const page = await browser.newPage({ viewport: { width, height: 1000 } });
      await page.goto(`${base}?view=v2&scenario=owner&variant=${variant}&lang=${lang}&theme=light&push=0`);
      await page.waitForFunction(() => window.__wf?.ready === true);
      await page.waitForTimeout(400);
      const found = await page.evaluate(() => {
        const split = [];
        let words = 0;
        const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot).filter(Boolean);
        for (const root of roots) {
          for (const el of root.querySelectorAll(".chip, .btn")) {
            if (!el.getClientRects().length) continue;
            const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
            for (let n = walker.nextNode(); n; n = walker.nextNode()) {
              if (n.parentElement?.closest(".visually-hidden")) continue;
              for (const m of n.data.matchAll(/\S+/g)) {
                if (m[0].length > 24) continue; // a URL or a host may break; a word never
                const r = document.createRange();
                r.setStart(n, m.index);
                r.setEnd(n, m.index + m[0].length);
                const tops = new Set([...r.getClientRects()].filter((x) => x.width > 0).map((x) => Math.round(x.top)));
                words++;
                if (tops.size > 1) split.push(m[0]);
              }
            }
          }
        }
        return { split, words };
      });
      const label = `words/${variant}/${lang}/${width}`;
      if (found.split.length || !found.words) {
        wordsBad++;
        console.log(`FAIL  ${label}: split inside ${found.split.join(", ") || "(no words found)"}`);
      } else console.log(`PASS  ${label} (${found.words} words, none split)`);
      await page.close();
    }
  }
}
failed += wordsBad;

// 0.7: a search field's placeholder is never cut off ("Monitore, Server, Wächter, (…"): the long one where it fits,
// else the short one ("Suchen…"). The panel's field and the card's (show_search), every language, 4 widths.
let ph = 0;
const SHORT = { en: "Search…", lt: "Ieškoti…", de: "Suchen…", nl: "Zoeken…", fr: "Rechercher…", pl: "Szukaj…", es: "Buscar…", pt: "Procurar…", "pt-BR": "Pesquisar…" };
const LONG = {
  en: "Search monitors, servers, watches, devices…",
  lt: "Ieškoti monitorių, serverių, patikrų, prietaisų…",
  de: "Monitore, Server, Wächter, Geräte suchen…",
  nl: "Zoek monitors, servers, bewakingen, apparaten…",
  fr: "Moniteurs, serveurs, surveillances, appareils…",
  pl: "Monitory, serwery, obserwacje, urządzenia…",
  es: "Buscar monitores, servidores, vigilancias, dispositivos…",
  pt: "Procurar monitores, servidores, monitorizações, dispositivos…",
  "pt-BR": "Pesquisar monitores, servidores, verificações, dispositivos…",
};
for (const lang of (process.env.LANGS || "en,lt,de,nl,fr,pl,es,pt,pt-BR").split(",")) {
  for (const width of [1440, 1280, 768, 390]) {
    for (const [where, url] of [
      ["panel", `view=v2&scenario=owner`],
      ["card", `view=overview&search=1`],
    ]) {
      const page = await browser.newPage({ viewport: { width, height: 1000 } });
      await page.goto(`${base}?${url}&lang=${lang}&theme=light&push=0`);
      await page.waitForFunction(() => window.__wf?.ready === true);
      await page.waitForTimeout(400);
      const fields = await page.evaluate((long) => {
        const out = [];
        const ctx = document.createElement("canvas").getContext("2d");
        for (const card of document.querySelectorAll("watchfor-panel-card, watchfor-status-card")) {
          for (const input of card.shadowRoot?.querySelectorAll('input[type="search"]') ?? []) {
            if (!input.getBoundingClientRect().width) continue;
            const cs = getComputedStyle(input);
            const room = input.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
            ctx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
            out.push({ text: input.placeholder, need: Math.ceil(ctx.measureText(input.placeholder).width), room: Math.floor(room), long: Math.ceil(ctx.measureText(long).width) });
          }
        }
        return out;
      }, LONG[lang]);
      // Never cut; the long one whenever it fits, the short one only when it has to be.
      const bad = fields.filter((f) => !f.text || f.need > f.room || f.text !== (f.long <= f.room - 2 ? LONG[lang] : SHORT[lang]));
      const label = `placeholder/${where}/${lang}/${width}`;
      if (!fields.length || bad.length) {
        ph++;
        console.log(`FAIL  ${label}: ${JSON.stringify(fields)}`);
      } else console.log(`PASS  ${label} (${[...new Set(fields.map((f) => `"${f.text}" ${f.need}/${f.room} px`))].join(", ")})`);
      await page.close();
    }
  }
}
failed += ph;

await browser.close();
server.close();
console.log(failed ? `${failed} layout(s) overflow or cut off` : "no overflow anywhere, nothing cut off");
process.exitCode = failed ? 1 : 0;
