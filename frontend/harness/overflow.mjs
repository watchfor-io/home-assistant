// Nothing sticks out of its tile: every tile, light/dark, 390/768/1440/2560, every card language (LANGS=en,de to narrow).
// 0.7 batch 2: and nothing is cut off (no ellipsis, no clamp) where a tile or a Home health line says something.
// QA batch 10: OVERFLOW_ONLY=tiles,cut,rows,words,search,editor,units runs only those blocks.
import { chromium } from "@playwright/test";
import { statusId } from "./real-shapes.js";
import { serve } from "./serve.mjs";

const server = await serve(0);
const base = `http://127.0.0.1:${server.address().port}/harness/index.html`;
const browser = await chromium.launch();
// 0.7.5: Needs attention's rows (incidents and problems in one list) are li.na-row.
const TILES = [".wtile", ".mtile", ".kpi", ".na-row", ".hrow", ".crow", ".hh-note"];
// QA P3-7: EXTRA_Q="&sidebar=0" adds to every dashboard's address in the first two parts (Home Assistant's sidebar
// hidden); WIDTHS / CUT_WIDTHS (e.g. 1440,1460,1600) replace their widths.
const EXTRA_Q = process.env.EXTRA_Q || "";
const widthsOf = (env, dflt) => (env ? env.split(",").map(Number) : dflt);
let failed = 0;
const ONLY = (process.env.OVERFLOW_ONLY || "").split(",").filter(Boolean);
const run = (block) => !ONLY.length || ONLY.includes(block);
// 0.7: "&overlimit=5" (watches over the home's check limit, a line in Home health) next to the variants.
// QA batch 8: "&qa8=1" (a new SSL monitor: "No report yet" in its tile and its Certificates & domains row).
// QA 0.7.1 (real HA): Backups in its own words, with Device health ("2 need attention" naming both) and alone with its
// incident (the tile's "Backups — last backup 3 d ago"). Batch 10: the Zigbee coordinator's longest words ("…: no status
// from Zigbee2MQTT since …") with its incident and one more on a monitor not shown ("1 other open incident").
// QA batch 10: "&qa10=1" (an SSL monitor down with no data: "1 down · …" in the Certificates header, "Down" on its row).
if (run("tiles")) for (const variant of ["", "unack", "twoinc", "abandoned", "&overlimit=5", "&qa8=1", "&backup=not_set_up", "&variant=allok&backup=too_old&backupinc=1", "&variant=allok&zigbee=unavailable&zigbeeinc=1&foreigninc=1", "&variant=allok&backup=failed&backupinc=1&zigbee=offline&zigbeeinc=1&foreigninc=2", "&variant=allok&zigbee=no_entity&zigbeeinc=1", "&qa10=1"].filter((v) => !process.env.VARIANTS || process.env.VARIANTS.split(",").includes(v))) {
  for (const lang of (process.env.LANGS || "en,lt,de,nl,fr,pl,es,pt,pt-BR").split(",")) {
    for (const theme of ["light", "dark"]) {
      for (const width of widthsOf(process.env.WIDTHS, [390, 768, 1440, 2560])) {
        const page = await browser.newPage({ viewport: { width, height: 1000 } });
        await page.goto(`${base}?view=v2&scenario=owner${variant.startsWith("&") ? variant : variant ? `&variant=${variant}` : ""}&lang=${lang}&theme=${theme}&push=0${EXTRA_Q}`);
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
// 0.7.5: a Needs attention row's words, pill and source line instead of .att-sum and the incident chip (no chips now).
const CUT = [".wtile .ws", ".wtile .wn", ".kpi .k-value", ".kpi .k-sub", ".kpi .hl", ".kpi .hv", ".na-thing", ".na-status", ".na-ctx .pill", ".na-src", ".na-held", ".hh-note .hh-title", ".hh-note .hh-sub", ".mtile .mt-name", ".mtile .mt-meta", ".hrow .h-name", ".hrow .h-sub", ".crow .c-name", ".crow .c-sub"];
let cut = 0;
if (run("cut")) for (const variant of ["&bignums=1", "&bignums=1&homesoff=1", "&bignums=1&homeblocked=1", "&bignums=1&homeremoved=1", "&bignums=1&overlimit=5", "&bignums=1&longnames=1&host=disk&variant=unack", "&variant=allok&sysrows=1&longnames=1&host=disk", "&bignums=1&sysrows=1&host=denied", "&qa8=1", "&backup=not_set_up", "&variant=allok&backup=too_old&backupinc=1", "&variant=allok&zigbee=unavailable&zigbeeinc=1&foreigninc=1", "&variant=allok&backup=failed&backupinc=1&zigbee=offline&zigbeeinc=1&foreigninc=2", "&variant=allok&zigbee=no_entity&zigbeeinc=1", "&qa10=1", "&variant=allok&sys072=long&host=disk"].filter((v) => !process.env.VARIANTS || process.env.VARIANTS.split(",").includes(v))) {
  for (const lang of (process.env.CUT_LANGS || "en,lt,de").split(",")) {
    for (const width of widthsOf(process.env.CUT_WIDTHS, [1440, 1280, 768, 390])) {
      const page = await browser.newPage({ viewport: { width, height: 1000 } });
      await page.goto(`${base}?view=v2&scenario=owner${variant}&lang=${lang}&theme=light&push=0${EXTRA_Q}`);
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
      if (found.out.length || !found.seen || (variant.includes("bignums") && !/^123\s/.test(dh))) {
        cut++;
        console.log(`FAIL  ${label}: ${JSON.stringify(dh)} ${found.out.slice(0, 3).join("; ")}`);
      } else console.log(`PASS  ${label} (${found.seen} lines, Device health: ${dh}; KPI lines: ${found.kpis.join(", ")})`);
      await page.close();
    }
  }
}
failed += cut;

// QA: a Needs attention row keeps its "since" and its › on the row (1280/768/390). 0.7.5 (the owner's final mockup):
// every row's buttons, › last, beside its words on a wide panel; on a narrower one (an incident's at 900 px, a
// problem's at 720 px) on one line under the words, from the row's icon, › last; on a phone (390) no ›: the row's
// words are the button that opens its details, its buttons (Acknowledge, Resolve, ⋯) under them; a lone ⋯ in the
// row's corner.
let rowsBad = 0;
if (run("rows")) for (const width of [1280, 768, 390]) {
  for (const lang of ["en", "de"]) {
    const page = await browser.newPage({ viewport: { width, height: 1000 } });
    await page.goto(`${base}?view=v2&scenario=owner&variant=unack&lang=${lang}&theme=light&push=0`);
    await page.waitForFunction(() => window.__wf?.ready === true);
    await page.waitForTimeout(400);
    const found = await page.evaluate((phone) => {
      const out = [];
      let rows = 0;
      let sinces = 0;
      for (const card of document.querySelectorAll("watchfor-panel-card")) {
        for (const row of card.shadowRoot?.querySelectorAll(".na-panel li.na-row") ?? []) {
          rows++;
          const name = row.querySelector(".na-title")?.textContent?.trim();
          const hitEl = row.querySelector(".na-hit");
          const hit = hitEl?.getBoundingClientRect();
          const since = row.querySelector(".na-src .since");
          if (since) {
            if (!since.getBoundingClientRect().width) out.push(`${name}: no since`);
            else sinces++;
          }
          const chevEl = row.querySelector(".na-acts .na-more");
          const chev = chevEl?.getClientRects().length ? chevEl.getBoundingClientRect() : null;
          if (phone) {
            if (chev) out.push(`${name}: a › on a phone`);
            if (hitEl?.tagName !== "BUTTON") out.push(`${name}: its words are no button`);
            // Acknowledge, Resolve (and ⋯ with them) under the words; a row whose only button is ⋯ (one device's
            // Ignore) keeps it in its top right corner, clear of its words.
            const shownActs = [...row.querySelectorAll(".na-acts > *")].filter((b) => b.getClientRects().length && b.getBoundingClientRect().width);
            const words = row.querySelector(".na-text")?.getBoundingClientRect();
            const lone = shownActs.length === 1 && shownActs[0].matches("watchfor-ignore.narrow[more]");
            for (const b of shownActs) {
              const r = b.getBoundingClientRect();
              if (!hit || r.top >= hit.bottom - 2) continue;
              if (lone && words && r.left >= words.right) continue;
              out.push(`${name}: ${b.className || b.tagName} beside its words on a phone`);
            }
          } else if (hit) {
            // Beside its words, or (a narrower panel: the buttons under the words, from the row's icon) last on the
            // buttons' one line, never alone on a line of its own.
            const acts = [...row.querySelectorAll(".na-acts > *")].filter((b) => b.getClientRects().length && b.getBoundingClientRect().width).map((b) => b.getBoundingClientRect());
            const mid = (r) => r.top + r.height / 2;
            const lead = row.querySelector(".status-icon")?.getBoundingClientRect();
            if (!chev) out.push(`${name}: no ›`);
            else if (chev.top > hit.bottom - 2 || chev.bottom < hit.top + 2) {
              if (!acts.every((r) => Math.abs(mid(r) - mid(chev)) < 8)) out.push(`${name}: › on its own line`);
              else if (lead && Math.abs(Math.min(...acts.map((r) => r.left)) - lead.left) > 1) out.push(`${name}: its buttons under its words start at ${Math.round(Math.min(...acts.map((r) => r.left)))}, its icon at ${Math.round(lead.left)}`);
              else if (Math.max(...acts.map((r) => r.right)) > chev.right + 0.5) out.push(`${name}: › not last on its buttons' line`);
            }
          }
        }
      }
      return { out, rows, sinces };
    }, width < 600);
    const label = `rows/${lang}/${width}`;
    if (found.out.length || !found.rows || !found.sinces) {
      rowsBad++;
      console.log(`FAIL  ${label}: ${found.out.join("; ") || `${found.rows} rows, ${found.sinces} with a since`}`);
    } else console.log(`PASS  ${label} (${found.rows} rows, ${found.sinces} with their since: ${width < 600 ? "no ›, the words a button, the buttons under them" : "› on the row, last"})`);
    await page.close();
  }
}
failed += rowsBad;

// QA: a chip or a button never breaks inside a word ("Acknowledge / d"): every word sits on one line box.
let wordsBad = 0;
if (run("words")) for (const width of [1280, 768, 390]) {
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
if (run("search")) for (const lang of (process.env.LANGS || "en,lt,de,nl,fr,pl,es,pt,pt-BR").split(",")) {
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

// 0.7.1: the watch editor, EN/LT/DE at 1440/1280/768/390: every condition's fields, a field wrong, "Saved · Undo",
// read-only, and the Watches list with Choose sensors + Change on a row. Nothing sticks out of the dialog, no text
// is clipped, and every option of every select fits its box (a native select cuts a long option off silently).
let editorBad = 0;
const editorFit = () => {
  const out = [];
  const settings = [...document.querySelectorAll("watchfor-panel-card")].flatMap((c) => [
    ...(c.shadowRoot?.querySelectorAll("watchfor-settings") ?? []),
    ...[...(c.shadowRoot?.querySelectorAll("watchfor-detail") ?? [])].flatMap((d) => [...(d.shadowRoot?.querySelectorAll("watchfor-settings") ?? [])]),
  ]);
  const dlg = settings.map((x) => x.shadowRoot?.querySelector("dialog[open]")).find(Boolean);
  if (!dlg) return { out: ["no dialog open"], seen: 0 };
  const box = dlg.getBoundingClientRect();
  const ctx = document.createElement("canvas").getContext("2d");
  const roots = [dlg.getRootNode(), ...[...dlg.querySelectorAll("watchfor-watch-editor")].map((e) => e.shadowRoot)];
  let seen = 0;
  for (const root of roots) {
    const scope = root === dlg.getRootNode() ? dlg : root;
    for (const el of scope.querySelectorAll("*")) {
      if (el.closest(".visually-hidden") || el.closest("[hidden]") || el.tagName === "OPTION" || el.tagName === "DATALIST") continue;
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      seen++;
      if (r.right > box.right + 1 || r.left < box.left - 1) out.push(`${el.id || el.className || el.tagName} sticks out ${Math.round(r.right - box.right)} px`);
      const cs = getComputedStyle(el);
      const clips = cs.overflowX !== "visible" || cs.overflowY !== "visible";
      const own = [...el.childNodes].some((n) => n.nodeType === 3 && n.data.trim());
      if (own && clips && !/^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName) && (el.scrollWidth > el.clientWidth + 1 || cs.textOverflow === "ellipsis")) out.push(`"${el.textContent.trim().slice(0, 40)}" is clipped`);
      if (el.tagName === "SELECT") {
        ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
        // Chrome's arrow takes ~21 px; a select at its own width fits its longest option, a capped one may not.
        const room = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - 21;
        const capped = el.offsetWidth >= el.parentElement.clientWidth - 1;
        for (const opt of el.options) {
          const need = ctx.measureText(opt.text).width;
          if (need > room + 2 || (capped && need > room + 0.5)) out.push(`${el.id}: "${opt.text}" ${Math.ceil(need)}/${Math.floor(room)} px`);
        }
      }
      if (el.tagName === "INPUT" && el.value && el.type === "text") {
        ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
        const room = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
        if (ctx.measureText(el.value).width > room + 1 && el.id !== "we-add") out.push(`${el.id}: "${el.value}" doesn't fit`);
      }
    }
  }
  return { out, seen };
};
const WATER = { en: statusId("water"), lt: statusId("water"), de: statusId("water") };
if (run("editor")) for (const lang of (process.env.EDITOR_LANGS || "en,lt,de").split(",")) {
  for (const width of [1440, 1280, 768, 390]) {
    for (const who of ["admin", "readonly", "list"]) {
      const page = await browser.newPage({ viewport: { width, height: 900 } });
      await page.goto(`${base}?view=v2&scenario=owner${who === "readonly" ? "&admin=0" : who === "list" ? "&variant=gone050" : ""}&lang=${lang}&theme=light&push=0`);
      await page.waitForFunction(() => window.__wf?.ready === true);
      await page.waitForTimeout(400);
      const hh = page.locator("watchfor-panel-card").nth(2);
      const results = [];
      const look = async (what) => {
        await page.waitForTimeout(120);
        const r = await page.evaluate(editorFit);
        results.push(...r.out.map((x) => `${what}: ${x}`));
        if (!r.seen) results.push(`${what}: nothing seen`);
      };
      if (who === "list") {
        await hh.locator(".pfoot .pf-links button").last().click();
        await page.waitForTimeout(400);
        await look("watches list");
      } else {
        await hh.locator(`.wtile[data-watch="${WATER[lang] ?? statusId("water")}"]`).first().click();
        await page.waitForTimeout(400);
        await hh.locator("watchfor-detail footer button[aria-haspopup=dialog]").click();
        await page.waitForTimeout(500);
        const ed = hh.locator("watchfor-settings dialog[open] watchfor-watch-editor");
        if (who === "readonly") await look("read-only");
        else {
          await look("as opened");
          for (const cond of ["happens_by", "stale", "above", "attribute_is", "unavailable"]) {
            await ed.locator("#we-condition").selectOption(cond);
            if (cond === "happens_by") {
              for (const trig of ["event", "automation", "state"]) {
                await ed.locator("#we-trigger").selectOption(trig);
                await look(`${cond}/${trig}`);
              }
            } else await look(cond);
          }
          // The state select: Home Assistant's words, "Other value…" with its text, a mix ("Wet / Open"), none shared.
          await ed.locator("#we-condition").selectOption("state_is");
          await ed.locator("#we-value").selectOption({ index: 1 });
          await look("a state picked");
          await ed.locator("#we-value").selectOption({ index: 2 });
          await ed.locator("#we-value-other").fill("moist");
          await look("other value");
          await ed.locator("#we-add").fill("front");
          await ed.locator("#we-list [role=option]").first().click();
          await page.waitForTimeout(400);
          await look("a mix of sensors");
          await ed.locator("#we-add").fill("washing machine status");
          await ed.locator("#we-list [role=option]").first().click();
          await page.waitForTimeout(400);
          await look("no state in common");
          await ed.locator("#we-add").fill("leak");
          await look("sensor search open");
          await ed.locator("#we-add").fill("");
          await ed.locator("#we-name").fill("");
          await ed.locator("#we-save").click();
          await look("a field wrong");
          await ed.locator("#we-name").fill("Basement water leak by the boiler");
          await ed.locator("#we-for_minutes").fill("5");
          await ed.locator("#we-save").click();
          await page.waitForTimeout(300);
          await look("saved with Undo");
          await ed.locator("#we-for_minutes").fill("6");
          await page.keyboard.press("Escape");
          await look("unsaved changes");
        }
      }
      const label = `editor/${who}/${lang}/${width}`;
      if (results.length) {
        editorBad++;
        console.log(`FAIL  ${label}: ${[...new Set(results)].slice(0, 5).join("; ")}`);
      } else console.log(`PASS  ${label}`);
      await page.close();
    }
  }
}
failed += editorBad;

// QA batch 10 (stage, 390 px): a reading in text the integration or WatchFor sends keeps its unit on the line. The
// Freezer watch's reason "Freezer thermometer: -5 °C" (a plain space, as sent) wrapped as "-5 / °C" in Home health's
// tile (.k-sub) and the watch's tile (.ws). Here (&qa10=1, EN/LT/DE, light/dark, 390 px; QA_WIDTHS to add more):
// the space is a no-break one when it is drawn, and "-5 °C" sits on one line box in .k-sub, .ws and the incident row.
let unitsBad = 0;
const READ_AT = [".kpi .k-sub", ".wtile .ws", ".na-row .na-text"];
if (run("units"))
  for (const lang of (process.env.UNITS_LANGS || "en,lt,de").split(",")) {
    for (const theme of ["light", "dark"]) {
      for (const width of (process.env.QA_WIDTHS || "390").split(",").map(Number)) {
        const page = await browser.newPage({ viewport: { width, height: 1000 } });
        await page.goto(`${base}?view=v2&scenario=owner&variant=allok&qa10=1&lang=${lang}&theme=${theme}&push=0`);
        await page.waitForFunction(() => window.__wf?.ready === true);
        await page.waitForTimeout(500);
        const res = await page.evaluate((sels) => {
          const seen = {};
          const bad = [];
          for (const card of document.querySelectorAll("watchfor-panel-card")) {
            for (const sel of sels) {
              for (const el of card.shadowRoot?.querySelectorAll(sel) ?? []) {
                if (!el.getBoundingClientRect().width) continue;
                const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
                for (let n = walk.nextNode(); n; n = walk.nextNode()) {
                  const at = n.data.search(/-5\s°C/u);
                  if (at < 0) continue;
                  seen[sel] = (seen[sel] ?? 0) + 1;
                  if (n.data[at + 2] !== "\u00a0") bad.push(`${sel}: a plain space in "${n.data.slice(Math.max(0, at - 12), at + 5)}"`);
                  const r = document.createRange();
                  r.setStart(n, at);
                  r.setEnd(n, at + 5);
                  const tops = new Set([...r.getClientRects()].filter((x) => x.width > 0).map((x) => Math.round(x.top)));
                  if (tops.size > 1) bad.push(`${sel}: "-5 °C" on ${tops.size} lines`);
                }
              }
            }
          }
          return { seen, bad };
        }, READ_AT);
        const label = `units ${lang}/${theme}/${width}`;
        // Never vacuous: the reading is in the watch's tile (0.7.3, owner A1: Home health's tile counts, never names it).
        const missing = [".wtile .ws"].filter((sel) => !res.seen[sel]);
        if (missing.length || res.bad.length) {
          unitsBad++;
          console.log(`FAIL  ${label}: ${[...res.bad, ...missing.map((m) => `${m}: "-5 °C" not found`)].slice(0, 5).join("; ")}`);
        } else console.log(`PASS  ${label} (${Object.entries(res.seen).map(([k, v]) => `${k} ×${v}`).join(", ")})`);
        await page.close();
      }
    }
  }
failed += unitsBad;

await browser.close();
server.close();
console.log(failed ? `${failed} layout(s) overflow or cut off` : "no overflow anywhere, nothing cut off");
process.exitCode = failed ? 1 : 0;
