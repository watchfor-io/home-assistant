/*
 * The host charts' shared parts (0.7.1): one metric as a card (its name, what it is now, a caption with its peak, a
 * line, a foot), the line's geometry and its look. The Home Assistant host dialog (Home Assistant's own statistics of
 * its sensors) and a WatchFor server's charts (its agent's series from WatchFor) draw with the same parts, so both
 * host views look the same.
 */

import { css, html, nothing, svg, type TemplateResult } from "lit";

/** One 5-minute bucket of Home Assistant's statistics. */
export interface StatPoint {
  start: number;
  mean: number | null;
  max: number | null;
}

/** One point of a line: when (ms) and the value (null: nothing was read). */
export interface LinePoint {
  t: number;
  v: number | null;
}

export const DAY_MS = 86_400_000;
export const LINE_W = 300;
export const LINE_H = 44;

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

/**
 * A line from `from` over `span` ms on a 0–`max` scale in a `w`×`h` box: a gap longer than `gapMs` (nothing read)
 * starts a new piece; points before `from` and without a value are left out.
 */
export function seriesPath(points: readonly LinePoint[], from: number, span: number, max: number, gapMs: number, w = LINE_W, h = LINE_H): string {
  let d = "";
  let prev = -Infinity;
  const top = max > 0 ? max : 1;
  for (const p of points) {
    if (p.v === null || p.t < from) continue;
    const x = (((p.t - from) / span) * w).toFixed(1);
    const y = (h - 2 - (Math.max(0, Math.min(top, p.v)) / top) * (h - 4)).toFixed(1);
    d += `${p.t - prev > gapMs ? "M" : "L"}${x},${y}`;
    prev = p.t;
  }
  return d;
}

/** A 0–100 % line over the last 24 hours (gaps where nothing was read). */
export function linePath(points: readonly StatPoint[], now: number, w = LINE_W, h = LINE_H): string {
  // A gap longer than 20 minutes starts a new piece.
  return seriesPath(
    points.map((p) => ({ t: p.start, v: p.mean })),
    now - DAY_MS,
    DAY_MS,
    100,
    20 * 60_000,
    w,
    h,
  );
}

/** The line, as a picture with its name for screen readers. */
export function lineSvg(path: string, label: string | null): TemplateResult {
  return label === null
    ? html`<svg class="line" viewBox="0 0 ${LINE_W} ${LINE_H}" preserveAspectRatio="none" aria-hidden="true">
        ${svg`<path d=${path} vector-effect="non-scaling-stroke"></path>`}
      </svg>`
    : html`<svg class="line" viewBox="0 0 ${LINE_W} ${LINE_H}" preserveAspectRatio="none" role="img" aria-label=${label}>
        ${svg`<path d=${path} vector-effect="non-scaling-stroke"></path>`}
      </svg>`;
}

/** No line (nothing read yet): a quiet dashed rule where it would be. */
export const NO_LINE = html`<div class="noline" aria-hidden="true"></div>`;

export interface MetricCardParts {
  /** Unique within the dialog: its heading's id. */
  id: string;
  title: string;
  /** success | warning | error | neutral: the line's and the number's colour. */
  tone: string;
  chip?: TemplateResult | typeof nothing;
  value: string;
  caption: string;
  /** The line (lineSvg, NO_LINE, or a line with its tooltips). */
  plot: TemplateResult;
  /** The foot's left side. */
  facts?: string | TemplateResult;
  /** The foot's right side (the limit Home Assistant alerts at); undefined: none. */
  rule?: string;
  /** Extra classes on the card. */
  cls?: string;
}

/** One metric as a card: name, chip, number; caption; line; foot. */
export function metricCard(p: MetricCardParts): TemplateResult {
  const foot = p.rule !== undefined || !!p.facts;
  return html`<section class="metric tone-${p.tone}${p.cls ? ` ${p.cls}` : ""}" aria-labelledby=${p.id}>
    <div class="mtop">
      <h3 id=${p.id}>${p.title}</h3>
      ${p.chip ?? nothing}
      <span class="mv">${p.value}</span>
    </div>
    <div class="cap">${p.caption}</div>
    ${p.plot}
    ${foot
      ? html`<div class="mfoot">
          ${p.facts ? html`<span>${p.facts}</span>` : html`<span></span>`}
          ${p.rule !== undefined ? html`<span class="rule">${p.rule}</span>` : nothing}
        </div>`
      : nothing}
  </section>`;
}

/** The metric cards' look (both host dialogs). */
export const metricCardStyles = css`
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
  .metric h3 {
    margin: 0;
    font-size: var(--wf-fs-l);
    font-weight: 500;
    color: inherit;
    overflow-wrap: anywhere;
  }
  .mv {
    margin-inline-start: auto;
    font-size: 22px;
    font-weight: 400;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .metric.tone-warning .mv,
  .metric.tone-error .mv {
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
  @media (max-width: 480px) {
    .metric {
      padding: 12px 14px 10px;
    }
  }
`;
