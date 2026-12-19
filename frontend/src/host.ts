/*
 * The machine Home Assistant runs on (integration 0.7): the numbers, the Host tile in the top row, its line in
 * Needs attention and the headline's words. Home Assistant judges the readings against its limits; the card
 * only shows that verdict (amber past a limit), never its own.
 *
 * The numbers come from the integration's sensors as they change (hass.states), else from the last reading in
 * the payload, so the tile moves every minute without a new status push.
 */

import { statusWords } from "./status-words";
import { css, html, type TemplateResult } from "lit";
import { formatPercent, nf } from "./format";
import { NBSP, nb } from "./nbsp";
import type { HostStrings } from "./host-i18n";
import { icon, ICONS } from "./icons";
import type { HomeAssistant, WfEntry, WfHaHost } from "./types";

export type HostKind = "host_cpu" | "host_memory" | "host_disk" | "host_database";
export const HOST_KINDS: readonly HostKind[] = ["host_cpu", "host_memory", "host_disk", "host_database"];
export type HostVerdict = "ok" | "over" | "problem";
export const HOST_ICON = "mdi:chip";
export const GIB = 1024 ** 3;

/** The sensors' units → bytes (the person may show them in another unit). */
const UNIT_BYTES: Record<string, number> = {
  B: 1,
  kB: 1e3,
  KB: 1e3,
  MB: 1e6,
  GB: 1e9,
  TB: 1e12,
  KiB: 1024,
  MiB: 1024 ** 2,
  GiB: GIB,
  TiB: 1024 ** 4,
};

export interface HostNumbers {
  cpu: number | null;
  mem: number | null;
  disk: number | null;
  diskFree: number | null;
  diskTotal: number | null;
  memUsed: number | null;
  memTotal: number | null;
  db: number | null;
  sampledAt: string | null;
}

export interface HostView {
  entryId: string;
  /** Key of its Needs attention line (never an item's). */
  key: string;
  host: WfHaHost;
  n: HostNumbers;
  /** ok | problem | unknown | paused. */
  status: string;
  /** Resources over their limit, held long enough (a problem), in order. */
  problems: HostKind[];
  enabled: boolean;
}

function stateNumber(hass: HomeAssistant | undefined, id: string | null | undefined): number | null {
  const s = id ? hass?.states[id] : undefined;
  if (!s) return null;
  const v = Number.parseFloat(s.state);
  return Number.isFinite(v) ? v : null;
}

function stateBytes(hass: HomeAssistant | undefined, id: string | null | undefined): number | null {
  const s = id ? hass?.states[id] : undefined;
  const v = stateNumber(hass, id);
  if (!s || v === null) return null;
  const unit = UNIT_BYTES[String(s.attributes.unit_of_measurement ?? "")];
  return unit ? v * unit : null;
}

/** The numbers now: each sensor's state, else the payload's reading. */
export function hostNumbers(h: WfHaHost, hass?: HomeAssistant): HostNumbers {
  const r = h.reading ?? null;
  const s = h.sensors ?? {};
  const mem = stateNumber(hass, s.host_memory) ?? r?.mem_pct ?? null;
  const memTotal = r?.mem_total_bytes ?? null;
  return {
    cpu: stateNumber(hass, s.host_cpu) ?? r?.cpu_pct ?? null,
    mem,
    disk: stateNumber(hass, s.host_disk) ?? r?.disk_pct ?? null,
    diskFree: stateBytes(hass, s.host_disk_free) ?? r?.disk_free_bytes ?? null,
    diskTotal: r?.disk_total_bytes ?? null,
    memUsed: mem !== null && memTotal ? (mem / 100) * memTotal : (r?.mem_used_bytes ?? null),
    memTotal,
    db: stateBytes(hass, s.host_database) ?? r?.db_bytes ?? null,
    sampledAt: r?.sampled_at ?? null,
  };
}

/** The host of the first entry that reads one (null: no source on this install, or an older integration). */
export function hostViewOf(entries: readonly WfEntry[], hass?: HomeAssistant): HostView | null {
  const e = entries.find((x) => !!x.host?.source);
  const h = e?.host;
  if (!e || !h) return null;
  const v = h.verdicts ?? {};
  return {
    entryId: e.entry_id,
    key: `${e.entry_id}:ha-host`,
    host: h,
    n: hostNumbers(h, hass),
    status: h.status ?? "unknown",
    problems: HOST_KINDS.filter((k) => v[k] === "problem"),
    enabled: h.enabled !== false,
  };
}

export function verdictOf(view: HostView, kind: HostKind): HostVerdict {
  const v = view.host.verdicts?.[kind];
  return v === "problem" || v === "over" ? v : "ok";
}

/** A crossed limit Home Assistant reports (and alerts on). */
export function hostNeedsAttention(view: HostView | null): view is HostView {
  return !!view && view.enabled && view.status === "problem" && view.problems.length > 0;
}

/** "2.4 GB", "31 GB" (Home Assistant counts GiB and calls them GB, as its Storage page does). */
export function gbText(bytes: number | null | undefined, numLoc?: string): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes)) return "—";
  const v = bytes / GIB;
  // QA batch 8: never "0 GB" for something that is there: under a tenth says so.
  if (v > 0 && v < 0.05) return `<${NBSP}${nb(nf(numLoc, 1, 1).format(0.1), "GB")}`;
  return nb(nf(numLoc, 0, v < 100 ? 1 : 0).format(v), "GB");
}

/**
 * The memory line, "3.3 of 8 GB used": the amount used without its unit (the total carries it). QA batch 9: the unit
 * follows a no-break space, so it is dropped after any space (a plain " GB" no longer matched: "3.3 GB of 8 GB used").
 */
export function memUsedText(used: number | null | undefined, total: number | null | undefined, hs: Pick<HostStrings, "usedOf">, numLoc?: string): string {
  if (used === null || used === undefined || !Number.isFinite(used) || !total) return "";
  return hs.usedOf(gbText(used, numLoc).replace(/\s*GB$/, ""), gbText(total, numLoc));
}

/** QA batch 8: the database's size, "under 1 GB" in words below a gigabyte (its limit is set in whole GB). */
export function dbText(bytes: number | null | undefined, hs: Pick<HostStrings, "underOneGb">, numLoc?: string): string {
  if (typeof bytes === "number" && Number.isFinite(bytes) && bytes >= 0 && bytes < GIB) return hs.underOneGb;
  return gbText(bytes, numLoc);
}

export function pctText(v: number | null | undefined, numLoc?: string, lang?: string): string {
  // 0.7.1: no reading is said in words ("No report yet"), never a bare "—".
  return formatPercent(v ?? null, numLoc, lang) ?? statusWords(lang).noReport;
}

/** "15 min", "1 h", "1 h 30 min" ("" for at once): one value, never wrapped inside. */
export function holdText(seconds: number): string {
  if (seconds <= 0) return "";
  const m = Math.round(seconds / 60);
  if (m < 60) return nb(Math.max(m, 1), "min");
  return m % 60 ? `${nb(Math.floor(m / 60), "h")}${NBSP}${nb(m % 60, "min")}` : nb(m / 60, "h");
}

/**
 * What is wrong, in a few words: "Disk 92% full", "CPU at 95% · Disk 92% full". `short` (the tiles): the same words
 * without the free space (QA 0.7.1, one phrase: a trim, never other words).
 */
export function hostProblemText(view: HostView, hs: HostStrings, numLoc?: string, lang?: string, short = false): string {
  const n = view.n;
  const l = view.host.limits;
  // QA: each problem names the limit it crossed ("Disk 65% full — over your 60% limit (153 GB free)").
  const over = (limit: string | null) => (limit ? ` — ${hs.overYour(limit)}` : "");
  return view.problems
    .map((k) => {
      if (k === "host_disk") {
        const byPct = l && n.disk !== null && Math.round((n.disk ?? 0) * 10) / 10 >= l.disk_pct;
        const crossed = !l ? "" : byPct || !(l.disk_free_min_bytes > 0) ? over(pctText(l.disk_pct, numLoc, lang)) : ` — ${hs.underMin(gbText(l.disk_free_min_bytes, numLoc))}`;
        const free = !short && n.diskFree !== null ? ` (${hs.free(gbText(n.diskFree, numLoc))})` : "";
        return `${hs.headDisk(pctText(n.disk, numLoc, lang))}${crossed}${free}`;
      }
      if (k === "host_cpu") return `${hs.headCpu(pctText(n.cpu, numLoc, lang))}${over(l ? pctText(l.cpu_pct, numLoc, lang) : null)}`;
      if (k === "host_memory") return `${hs.headMem(pctText(n.mem, numLoc, lang))}${over(l ? pctText(l.mem_pct, numLoc, lang) : null)}`;
      return `${hs.headDb(dbText(n.db, hs, numLoc))}${over(l?.db_max_bytes ? gbText(l.db_max_bytes, numLoc) : null)}`;
    })
    .join(" · ");
}

/**
 * QA: the tiles' short form. QA 0.7.1 (one phrase): the hero's words trimmed, "Disk 92% full — over your 90% limit"
 * (it said "Disk 92% — over its limit", other words); the hero and Needs attention add the free space.
 */
export function hostProblemShort(view: HostView, hs: HostStrings, numLoc?: string, lang?: string): string {
  return hostProblemText(view, hs, numLoc, lang, true);
}

/** The headline's line under it: "Home Assistant host" (the free space is in the problem itself now). */
export function hostProblemSub(_view: HostView, hs: HostStrings): string {
  return hs.title;
}

/** Amber past a limit (the check's hint is a warning), else green; grey without a reading. */
export function barTone(view: HostView, kind: HostKind, value: number | null): string {
  if (value === null || !view.enabled) return "neutral";
  return verdictOf(view, kind) === "ok" ? "success" : "warning";
}

export function tileTone(view: HostView): string {
  if (!view.enabled || view.host.unavailable) return "neutral";
  if (view.status === "problem") return "warning";
  return view.status === "ok" ? "success" : "neutral";
}

/** The Host tile: CPU · RAM · Disk as mini bars with their %, amber past a limit; opens the dialog. */
export function renderHostTile(view: HostView, hs: HostStrings, numLoc: string | undefined, lang: string, open: () => void): TemplateResult {
  const n = view.n;
  const rows: [HostKind, string, number | null][] = [
    ["host_cpu", hs.cpu, n.cpu],
    ["host_memory", hs.ram, n.mem],
    ["host_disk", hs.disk, n.disk],
  ];
  const unreadable = !!view.host.unavailable || n.cpu === null;
  const why = view.host.unavailable === "permission" ? hs.whyPermission : view.host.unavailable ? hs.whyError : hs.whyFirst;
  const values = unreadable ? `${hs.cantRead}, ${why}` : rows.map(([, label, v]) => `${label} ${pctText(v, numLoc, lang)}`).join(", ");
  return html`<button class="kpi host-tile tone-${tileTone(view)}" aria-haspopup="dialog" aria-label=${hs.tileLabel(values)} @click=${open}>
    <span class="k-top"><span class="k-icon">${icon(HOST_ICON)}</span><span class="k-title">${hs.tile}</span></span>
    ${unreadable
      ? html`<span class="k-value">${view.host.unavailable ? hs.cantRead : statusWords(lang).noReport}</span><span class="k-sub">${why}</span>`
      : html`<span class="hbars" aria-hidden="true">
          ${rows.map(
            ([kind, label, v]) => html`<span class="hb tone-${barTone(view, kind, v)}">
              <span class="hl">${label}</span>
              <span class="ht"><span class="hf" style="width:${Math.max(0, Math.min(100, v ?? 0))}%"></span></span>
              <span class="hv">${pctText(v, numLoc, lang)}</span>
            </span>`,
          )}
        </span>`}
  </button>`;
}

/** Its line in Needs attention (the same look as a watch's line); opens the dialog. */
export function renderHostAttRow(view: HostView, hs: HostStrings, numLoc: string | undefined, lang: string, details: string, open: () => void): TemplateResult {
  // The free space is in the disk's problem itself (QA: "… over your 60% limit (153 GB free)").
  const text = hostProblemText(view, hs, numLoc, lang);
  return html`<li class="att-row tone-warning host-row">
    <div class="att-main">
      <button class="att-hit" aria-haspopup="dialog" @click=${open}>
        <span class="status-icon">${icon(HOST_ICON)}</span>
        <span class="att-text">
          <span class="att-name">${hs.title}</span>
          <span class="att-sum">${text}</span>
        </span>
      </button>
      <div class="att-actions">
        <button class="icon-btn" aria-haspopup="dialog" @click=${open} title=${details} aria-label=${`${details}: ${hs.title}`}>${icon(ICONS.chevronRight)}</button>
      </div>
    </div>
  </li>`;
}

/** Search: the host's line shows when every word is in its name or what is wrong. */
export function hostMatches(view: HostView, words: readonly string[], hs: HostStrings): boolean {
  if (!words.length) return true;
  const hay = `${hs.title} ${hs.tile} ${hs.cpu} ${hs.ram} ${hs.disk} ${hs.database}`.toLowerCase();
  return words.every((w) => hay.includes(w));
}

/**
 * The Host tile's bars, and the top row with six tiles: one row on a wide screen, 2 × 3 below ~1280 px, 3 × 2 on
 * a phone (never 5 + 1). Seven (with an expiring certificate): 4 + 3; in a narrow panel 3 + 3 + 1 and on a phone
 * 2 + 2 + 2 + 1, the last a whole row.
 */
export const hostStyles = css`
  .host-tile .hbars {
    display: grid;
    grid-template-columns: auto minmax(24px, 1fr) auto;
    align-items: center;
    gap: 5px 8px;
    font-size: var(--wf-fs-s);
  }
  .host-tile .hb {
    display: contents;
  }
  .host-tile .hl {
    color: var(--wf-text2);
    white-space: nowrap;
  }
  .host-tile .ht {
    height: 6px;
    border-radius: 3px;
    background: color-mix(in srgb, var(--wf-text) 10%, transparent);
    overflow: hidden;
  }
  .host-tile .hf {
    display: block;
    height: 100%;
    border-radius: 3px;
    background: var(--tone);
  }
  .host-tile .hb.tone-neutral .hf {
    background: var(--wf-neutral);
  }
  .host-tile .hv {
    font-variant-numeric: tabular-nums;
    text-align: end;
    white-space: nowrap;
  }
  .host-tile .hb.tone-warning .hv {
    color: color-mix(in srgb, var(--wf-warn) 55%, var(--wf-text));
    font-weight: var(--wf-fw-medium);
  }
  .kpis.n6 {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
  .kpis.n7 {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  @container (max-width: 1040px) {
    .kpis.n6 {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }
  /* 0.7.1: seven in a narrow panel: 3 + 3 and the last a whole row (four columns were too narrow for their words). */
  @container (max-width: 760px) {
    .kpis.n7 {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
    .kpis.n7 > :last-child {
      grid-column: 1 / -1;
    }
  }
  @container (max-width: 540px) {
    .kpis.n6,
    .kpis.n7 {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
`;
