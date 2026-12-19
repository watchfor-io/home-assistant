/*
 * <watchfor-host-dialog>: the machine Home Assistant runs on (integration 0.7). Per number a 24-hour line from
 * Home Assistant's own statistics of the integration's sensors (recorder, 5-minute means and peaks), what it is
 * now, the limit Home Assistant alerts at, "Change limits" (the Settings dialog's Host section) and Home
 * Assistant's Hardware page (Home Assistant OS only). A native <dialog>: Escape and a click outside close it.
 */

import { css, html, LitElement, nothing, svg, type TemplateResult } from "lit";
import { clockTime, numberLocale, relativeTime } from "./format";
import { languageOf, navigate } from "./ha";
import { barTone, gbText, holdText, HOST_ICON, hostViewOf, pctText, verdictOf, type HostKind, type HostView } from "./host";
import { hostStrings, type HostStrings } from "./host-i18n";
import { strings } from "./i18n";
import { icon, ICONS } from "./icons";
import { baseStyles } from "./styles";
import type { HomeAssistant, WfEntry } from "./types";

/** One 5-minute bucket of Home Assistant's statistics. */
export interface StatPoint {
  start: number;
  mean: number | null;
  max: number | null;
}

const DAY_MS = 86_400_000;
const LINE_W = 300;
const LINE_H = 44;

/** `recorder/statistics_during_period`'s rows → points (start in ms, ISO or epoch). */
export function statPoints(rows: unknown): StatPoint[] {
  if (!Array.isArray(rows)) return [];
  const out: StatPoint[] = [];
  for (const r of rows as Record<string, unknown>[]) {
    const raw = r?.start;
    const start = typeof raw === "number" ? (raw < 1e12 ? raw * 1000 : raw) : typeof raw === "string" ? Date.parse(raw) : Number.NaN;
    if (!Number.isFinite(start)) continue;
    const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : null);
    out.push({ start, mean: num(r.mean), max: num(r.max) });
  }
  return out.sort((a, b) => a.start - b.start);
}

/** The highest reading of the day and when (the bucket's start). */
export function peakOf(points: readonly StatPoint[]): { value: number; at: number } | null {
  let best: { value: number; at: number } | null = null;
  for (const p of points) {
    const v = p.max ?? p.mean;
    if (v !== null && (!best || v > best.value)) best = { value: v, at: p.start };
  }
  return best;
}

/** A 0–100 % line over the last 24 hours (gaps where nothing was read). */
export function linePath(points: readonly StatPoint[], now: number, w = LINE_W, h = LINE_H): string {
  const from = now - DAY_MS;
  let d = "";
  let prev = -Infinity;
  for (const p of points) {
    if (p.mean === null || p.start < from) continue;
    const x = (((p.start - from) / DAY_MS) * w).toFixed(1);
    const y = (h - 2 - (Math.max(0, Math.min(100, p.mean)) / 100) * (h - 4)).toFixed(1);
    // A gap longer than 20 minutes starts a new piece.
    d += `${p.start - prev > 20 * 60_000 ? "M" : "L"}${x},${y}`;
    prev = p.start;
  }
  return d;
}

export class WatchforHostDialog extends LitElement {
  static override properties = {
    _view: { state: true },
    _stats: { state: true },
  };
  declare _view: HostView | null;
  /** By sensor id; null: being read; {} when there are none. */
  declare _stats: Record<string, StatPoint[]> | null;
  hass: HomeAssistant | undefined;
  private _onLimits: (() => void) | null = null;
  private _now = Date.now();

  constructor() {
    super();
    this._view = null;
    this._stats = null;
  }

  get isOpen(): boolean {
    return !!this.renderRoot?.querySelector("dialog")?.open;
  }

  private get hs(): HostStrings {
    return hostStrings(languageOf(this.hass));
  }

  /** Opens for the host of `entries`; "Change limits" calls `onLimits` (admins). */
  show(hass: HomeAssistant, entries: readonly WfEntry[], onLimits: (() => void) | null): void {
    this.hass = hass;
    this._onLimits = onLimits;
    this._now = Date.now();
    this._view = hostViewOf(entries, hass);
    this._stats = null;
    void this._load();
    void this.updateComplete.then(() => {
      const d = this.renderRoot.querySelector("dialog");
      if (d && !d.open) d.showModal();
    });
  }

  /** New numbers while it is open (the sensors change every minute). */
  refresh(hass: HomeAssistant | undefined, entries: readonly WfEntry[]): void {
    if (!this.isOpen || !hass) return;
    this.hass = hass;
    this._view = hostViewOf(entries, hass) ?? this._view;
  }

  close(): void {
    this.renderRoot.querySelector("dialog")?.close();
  }

  private async _load(): Promise<void> {
    const view = this._view;
    const hass = this.hass;
    if (!view || !hass) return;
    const s = view.host.sensors ?? {};
    const ids = [s.host_cpu, s.host_memory, s.host_disk].filter((x): x is string => !!x);
    if (!ids.length) {
      this._stats = {};
      return;
    }
    try {
      const res = await hass.callWS<Record<string, unknown>>({
        type: "recorder/statistics_during_period",
        start_time: new Date(this._now - DAY_MS).toISOString(),
        statistic_ids: ids,
        period: "5minute",
        types: ["mean", "max"],
      });
      this._stats = Object.fromEntries(ids.map((id) => [id, statPoints(res?.[id])]));
    } catch {
      // No recorder, or not allowed: the numbers without their lines.
      this._stats = {};
    }
  }

  private _backdrop = (ev: MouseEvent): void => {
    if (ev.target === ev.currentTarget) this.close();
  };

  private _closed = (): void => {
    this.dispatchEvent(new CustomEvent("watchfor-host-closed", { bubbles: true, composed: true }));
  };

  private _limits = (): void => {
    const go = this._onLimits;
    this.close();
    go?.();
  };

  private _hardware = (): void => {
    const page = this._view?.host.hardware_page;
    this.close();
    if (page) navigate(page);
  };

  /** "Alert at ≥ 90% for 15 min", "… or < 2 GB free"; "Alerts off" while switched off. */
  private _rule(view: HostView, kind: HostKind, numLoc: string | undefined, lang: string): string {
    const hs = this.hs;
    const l = view.host.limits;
    if (!view.enabled || !l) return hs.alertsOff;
    if (kind === "host_disk") {
      const pct = pctText(l.disk_pct, numLoc, lang);
      return l.disk_free_min_bytes > 0 ? hs.alertDisk(pct, gbText(l.disk_free_min_bytes, numLoc)) : hs.alertAt(pct);
    }
    const cpu = kind === "host_cpu";
    const pct = pctText(cpu ? l.cpu_pct : l.mem_pct, numLoc, lang);
    const hold = holdText(cpu ? l.cpu_for_s : l.mem_for_s);
    return hold ? hs.alertFor(pct, hold) : hs.alertAt(pct);
  }

  private _metric(view: HostView, kind: HostKind, title: string, value: number | null, facts: string | TemplateResult): TemplateResult {
    const hs = this.hs;
    const lang = languageOf(this.hass);
    const numLoc = numberLocale(this.hass?.locale, lang);
    const id = view.host.sensors?.[kind] ?? "";
    const points = this._stats?.[id] ?? [];
    const peak = peakOf(points);
    const verdict = verdictOf(view, kind);
    const tone = barTone(view, kind, value);
    const since = view.host.over_since?.[kind];
    const overFor = verdict === "over" && since ? holdText(Math.max(60, (this._now - Date.parse(since)) / 1000)) : "";
    const caption =
      this._stats === null
        ? "…"
        : peak
          ? `${hs.last24h} · ${hs.peak(pctText(peak.value, numLoc, lang), clockTime(peak.at, this.hass?.locale, this._now) ?? "")}`
          : hs.noHistory;
    const path = linePath(points, this._now);
    const label = `${title}, ${caption}`;
    return html`<section class="metric tone-${tone}" aria-labelledby="wf-h-${kind}">
      <div class="mtop">
        <h3 id="wf-h-${kind}">${title}</h3>
        ${verdict === "problem" && view.enabled
          ? html`<span class="chip tone-warning">${hs.overLimit}</span>`
          : overFor && view.enabled
            ? html`<span class="chip tone-warning">${hs.overFor(overFor)}</span>`
            : nothing}
        <span class="mv">${pctText(value, numLoc, lang)}</span>
      </div>
      <div class="cap">${caption}</div>
      ${path
        ? html`<svg class="line" viewBox="0 0 ${LINE_W} ${LINE_H}" preserveAspectRatio="none" role="img" aria-label=${label}>
            ${svg`<path d=${path} vector-effect="non-scaling-stroke"></path>`}
          </svg>`
        : html`<div class="noline" aria-hidden="true"></div>`}
      <div class="mfoot">
        ${facts ? html`<span>${facts}</span>` : html`<span></span>`}
        <span class="rule">${this._rule(view, kind, numLoc, lang)}</span>
      </div>
    </section>`;
  }

  protected override render(): TemplateResult {
    return html`<dialog aria-labelledby="wf-h-title" @close=${this._closed} @click=${this._backdrop}>
      ${this._view ? this._content(this._view) : nothing}
    </dialog>`;
  }

  private _content(view: HostView): TemplateResult {
    const hs = this.hs;
    const t = strings(languageOf(this.hass));
    const lang = languageOf(this.hass);
    const numLoc = numberLocale(this.hass?.locale, lang);
    const n = view.n;
    const ago = relativeTime(n.sampledAt, Date.now(), t);
    const sub = [view.host.installation, ago ? hs.updated(ago) : null].filter(Boolean).join(" · ");
    const admin = !!this.hass?.user?.is_admin;
    const why = view.host.unavailable === "permission" ? hs.whyPermission : hs.whyError;
    const used = n.memUsed !== null && n.memTotal ? hs.usedOf(gbText(n.memUsed, numLoc).replace(/ GB$/, ""), gbText(n.memTotal, numLoc)) : "";
    const free = n.diskFree !== null && n.diskTotal ? hs.freeOf(gbText(n.diskFree, numLoc), gbText(n.diskTotal, numLoc)) : null;
    const db =
      n.db !== null
        ? view.enabled && view.host.limits?.db_max_bytes
          ? hs.dbLimited(gbText(n.db, numLoc), gbText(view.host.limits.db_max_bytes, numLoc))
          : hs.dbSize(gbText(n.db, numLoc))
        : null;
    // QA: the database over its limit is marked like the disk (amber, "Over its limit").
    const dbOver = view.enabled && verdictOf(view, "host_database") === "problem";
    const disk =
      free || db
        ? html`${free ?? nothing}${free && db ? " · " : nothing}${db
            ? html`<span class="db ${dbOver ? "over" : ""}">${db}${dbOver ? html` <span class="chip tone-warning">${hs.overLimit}</span>` : nothing}</span>`
            : nothing}`
        : "";
    return html`<div class="wrap">
      <header>
        <span class="status-icon tone-${view.status === "problem" && view.enabled ? "warning" : "neutral"}">${icon(HOST_ICON)}</span>
        <div class="grow">
          <h2 id="wf-h-title">${hs.title}</h2>
          ${sub ? html`<div class="sub">${sub}</div>` : nothing}
        </div>
        <button class="icon-btn" @click=${() => this.close()} aria-label=${t.close} title=${t.close}>${icon(ICONS.close)}</button>
      </header>
      <div class="body" tabindex="0" role="region" aria-labelledby="wf-h-title">
        ${view.host.unavailable ? html`<p class="note" role="status">${hs.cantRead}: ${why}</p>` : nothing}
        ${this._metric(view, "host_cpu", hs.cpu, n.cpu, "")}
        ${this._metric(view, "host_memory", hs.memory, n.mem, used)}
        ${this._metric(view, "host_disk", hs.disk, n.disk, disk)}
      </div>
      ${admin || view.host.hardware_page
        ? html`<footer>
            ${admin && this._onLimits ? html`<button class="btn outline" @click=${this._limits}>${hs.changeLimits}</button>` : nothing}
            ${view.host.hardware_page ? html`<button class="btn outline" @click=${this._hardware}>${icon(ICONS.ha)}${hs.openInHa}</button>` : nothing}
          </footer>`
        : nothing}
    </div>`;
  }

  static override styles = [
    baseStyles,
    css`
      dialog {
        width: min(600px, calc(100vw - 24px));
        max-height: min(88vh, 900px);
        padding: 0;
        border: 0;
        border-radius: var(--ha-dialog-border-radius, 24px);
        background: var(--ha-dialog-surface-background, var(--card-background-color, #fff));
        color: var(--wf-text);
        box-shadow: 0 24px 64px rgba(0, 0, 0, 0.35);
        overflow: hidden;
      }
      dialog::backdrop {
        background: rgba(0, 0, 0, 0.45);
      }
      .wrap {
        display: flex;
        flex-direction: column;
        max-height: inherit;
      }
      header {
        display: flex;
        align-items: center;
        gap: 14px;
        padding: 20px 16px 12px 24px;
      }
      header .status-icon {
        width: 44px;
        height: 44px;
      }
      header .status-icon .icon {
        width: 24px;
        height: 24px;
      }
      h2 {
        margin: 0;
        font-size: 20px;
        font-weight: 500;
        line-height: 1.25;
        overflow-wrap: anywhere;
      }
      .sub {
        margin-top: 2px;
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
      }
      .grow {
        flex: 1;
        min-width: 0;
      }
      .body {
        overflow: auto;
        padding: 4px 24px 12px;
        display: grid;
        gap: 12px;
      }
      .body:focus-visible {
        outline: 2px solid var(--wf-primary);
        outline-offset: -2px;
      }
      .note {
        margin: 0;
        padding: 8px 12px;
        border-radius: 10px;
        background: color-mix(in srgb, var(--wf-text) 6%, transparent);
        font-size: var(--wf-fs-s);
      }
      .metric {
        display: grid;
        gap: 6px;
        padding: 14px 18px 12px;
        border: 1px solid var(--wf-divider);
        border-radius: 14px;
      }
      .mtop {
        display: flex;
        align-items: center;
        gap: 8px;
        min-width: 0;
      }
      h3 {
        margin: 0;
        font-size: var(--wf-fs-l);
        font-weight: 500;
        overflow-wrap: anywhere;
      }
      .mv {
        margin-inline-start: auto;
        font-size: 22px;
        font-weight: 400;
        font-variant-numeric: tabular-nums;
        white-space: nowrap;
      }
      .metric.tone-warning .mv {
        color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
      }
      .cap {
        font-size: var(--wf-fs-xs);
        color: var(--wf-text2);
      }
      svg.line {
        display: block;
        width: 100%;
        height: 44px;
        overflow: visible;
      }
      svg.line path {
        fill: none;
        stroke: var(--tone, var(--wf-ok));
        stroke-width: 2;
        stroke-linejoin: round;
        stroke-linecap: round;
      }
      .metric.tone-neutral svg.line path {
        stroke: var(--wf-neutral);
      }
      .db.over {
        color: color-mix(in srgb, var(--wf-warning) 80%, var(--wf-text));
      }
      .noline {
        height: 22px;
        border-bottom: 2px dashed var(--wf-divider);
      }
      .mfoot {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        gap: 4px 16px;
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
      }
      .rule {
        margin-inline-start: auto;
        text-align: end;
      }
      footer {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        padding: 12px 24px 20px;
        border-top: 1px solid var(--wf-divider);
      }
      @media (max-width: 480px) {
        dialog {
          width: 100vw;
          max-width: 100vw;
          max-height: 92vh;
          margin: auto 0 0;
          border-radius: 20px 20px 0 0;
        }
        header {
          padding: 16px 8px 8px 16px;
        }
        .body {
          padding: 4px 16px 8px;
        }
        footer {
          padding: 12px 16px 16px;
        }
        .metric {
          padding: 12px 14px 10px;
        }
      }
    `,
  ];
}

/** Finds or makes the host dialog inside `root` and opens it. */
export function openHostDialog(root: DocumentFragment | HTMLElement, hass: HomeAssistant, entries: readonly WfEntry[], onLimits: (() => void) | null): WatchforHostDialog {
  let el = root.querySelector("watchfor-host-dialog") as WatchforHostDialog | null;
  if (!el) {
    el = document.createElement("watchfor-host-dialog") as WatchforHostDialog;
    root.appendChild(el);
  }
  el.show(hass, entries, onLimits);
  return el;
}
