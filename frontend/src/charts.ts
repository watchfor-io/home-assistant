/* Tiny inline-SVG charts: response-time sparkline and 30-day uptime bar. Pure geometry is exported for tests. */

import { svg, type SVGTemplateResult } from "lit";
import { formatUptime, shortDate, toMillis } from "./format";
import type { Strings } from "./i18n";
import type { HistoryDay, HistoryIncident, HistoryPayload, HistoryPoint } from "./types";

export interface SparkGeometry {
  line: string;
  area: string;
  min: number;
  max: number;
  last: number | null;
}

/** Average consecutive points into at most `maxPoints` buckets (nulls stay gaps when a whole bucket is null). */
export function downsample(points: HistoryPoint[], maxPoints: number): (number | null)[] {
  const values = points.map((p) => (typeof p.avg_ms === "number" && Number.isFinite(p.avg_ms) ? p.avg_ms : null));
  if (values.length <= maxPoints) return values;
  const out: (number | null)[] = [];
  const size = values.length / maxPoints;
  for (let b = 0; b < maxPoints; b++) {
    const from = Math.floor(b * size);
    const to = Math.max(from + 1, Math.floor((b + 1) * size));
    let sum = 0;
    let n = 0;
    for (let i = from; i < to && i < values.length; i++) {
      const v = values[i];
      if (v !== null && v !== undefined) {
        sum += v;
        n++;
      }
    }
    out.push(n ? sum / n : null);
  }
  return out;
}

/** Build SVG path strings for a sparkline in a width×height box (1 px padding). */
export function sparkGeometry(values: (number | null)[], width: number, height: number): SparkGeometry | null {
  const nums = values.filter((v): v is number => v !== null);
  if (nums.length < 2) return null;
  let min = Math.min(...nums);
  let max = Math.max(...nums);
  if (max - min < 1) {
    max += 0.5;
    min -= 0.5;
  }
  const pad = 1.5;
  const h = height - pad * 2;
  const step = values.length > 1 ? width / (values.length - 1) : width;
  const y = (v: number) => pad + h - ((v - min) / (max - min)) * h;
  let line = "";
  let area = "";
  let segStartX: number | null = null;
  let prevX = 0;
  values.forEach((v, i) => {
    const x = +(i * step).toFixed(1);
    if (v === null) {
      if (segStartX !== null) area += `L${prevX},${height}L${segStartX},${height}Z`;
      segStartX = null;
      return;
    }
    const yy = +y(v).toFixed(1);
    if (segStartX === null) {
      line += `M${x},${yy}`;
      area += `M${x},${height}L${x},${yy}`;
      segStartX = x;
    } else {
      line += `L${x},${yy}`;
      area += `L${x},${yy}`;
    }
    prevX = x;
  });
  if (segStartX !== null) area += `L${prevX},${height}L${segStartX},${height}Z`;
  const lastVal = [...values].reverse().find((v) => v !== null) ?? null;
  return { line, area, min: Math.min(...nums), max: Math.max(...nums), last: lastVal };
}

export function sparkline(values: (number | null)[], width: number, height: number, label: string): SVGTemplateResult | null {
  const g = sparkGeometry(values, width, height);
  if (!g) return null;
  return svg`<svg class="spark" viewBox="0 0 ${width} ${height}" width=${width} height=${height} preserveAspectRatio="none" role="img" aria-label=${label}>
    <path class="spark-area" d=${g.area}></path>
    <path class="spark-line" d=${g.line} vector-effect="non-scaling-stroke"></path>
  </svg>`;
}

/* ------------------------------------------------------------------ */

function localDateKey(ms: number): string {
  const d = new Date(ms);
  const m = `${d.getMonth() + 1}`.padStart(2, "0");
  const day = `${d.getDate()}`.padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

/**
 * Per-day uptime for the last `count` local days (oldest first) from incident intervals.
 * Days before `since` (monitor creation, if known) are null ("no data").
 */
export function daysFromIncidents(
  incidents: HistoryIncident[],
  now: number,
  count = 30,
  since?: number | null,
): HistoryDay[] {
  const days: HistoryDay[] = [];
  const end = new Date(now);
  end.setHours(0, 0, 0, 0);
  for (let i = count - 1; i >= 0; i--) {
    const start = new Date(end);
    start.setDate(end.getDate() - i);
    const dayStart = start.getTime();
    const next = new Date(start);
    next.setDate(start.getDate() + 1);
    const dayEnd = Math.min(next.getTime(), now);
    const span = Math.max(1, dayEnd - dayStart);
    if (since && since >= dayEnd) {
      days.push({ date: localDateKey(dayStart), uptime_pct: null, downtime_ms: 0, incidents: 0 });
      continue;
    }
    // Merge overlapping incident intervals inside the day so overlaps count once.
    const ranges: [number, number][] = [];
    let touching = 0;
    for (const inc of incidents) {
      const s = toMillis(inc.started_at);
      if (s === null) continue;
      const e = toMillis(inc.resolved_at ?? null) ?? now;
      const a = Math.max(s, dayStart);
      const b = Math.min(e, dayEnd);
      if (b > a) {
        ranges.push([a, b]);
        touching++;
      }
    }
    ranges.sort((x, y) => x[0] - y[0]);
    let down = 0;
    let cur: [number, number] | null = null;
    for (const r of ranges) {
      if (!cur || r[0] > cur[1]) {
        if (cur) down += cur[1] - cur[0];
        cur = [r[0], r[1]];
      } else cur[1] = Math.max(cur[1], r[1]);
    }
    if (cur) down += cur[1] - cur[0];
    days.push({
      date: localDateKey(dayStart),
      uptime_pct: Math.max(0, 100 - (down / span) * 100),
      downtime_ms: down,
      incidents: touching,
    });
  }
  return days;
}

export type DayTone = "ok" | "minor" | "major" | "none";

export function dayTone(pct: number | null | undefined, status?: string | null): DayTone {
  if (pct === null || pct === undefined || !Number.isFinite(pct)) return "none";
  if (status === "degraded") return pct < 99 ? "major" : "minor";
  if (status === "down") return pct < 99 ? "major" : "minor";
  if (pct >= 99.99) return "ok";
  if (pct >= 99) return "minor";
  return "major";
}

/** Response-time series from either contract shape. */
export function historySeries(p: HistoryPayload | null | undefined): HistoryPoint[] | null {
  const s = p?.points ?? p?.response_time;
  return Array.isArray(s) && s.length ? s : null;
}

/** Daily bars from either contract shape (server bars, days, or raw incidents). */
export function historyDays(p: HistoryPayload | null | undefined, now: number): HistoryDay[] | null {
  if (!p) return null;
  if (Array.isArray(p.days) && p.days.length) return p.days.slice(-30);
  if (Array.isArray(p.bars) && p.bars.length) {
    return p.bars.slice(-30).map((b) => {
      const ms = toMillis(b.start);
      const pct = typeof b.uptime_pct === "number" ? b.uptime_pct : null;
      return {
        date: ms === null ? String(b.start) : localDateKey(ms + 12 * 3_600_000),
        uptime_pct: pct,
        downtime_ms: typeof b.downtime_s === "number" ? b.downtime_s * 1000 : null,
        incidents: b.status && b.status !== "up" ? 1 : 0,
        status: b.status ?? null,
      };
    });
  }
  if (Array.isArray(p.incidents)) return daysFromIncidents(p.incidents, now, 30);
  return null;
}

export function uptimeBar(
  days: HistoryDay[],
  t: Strings,
  numberLocale: string | undefined,
  language: string | undefined,
  label: string,
): SVGTemplateResult {
  const n = days.length || 30;
  const gap = 2;
  const w = 6;
  const width = n * w + (n - 1) * gap;
  return svg`<svg class="uptime-bar" viewBox="0 0 ${width} 24" preserveAspectRatio="none" role="img" aria-label=${label}>
    ${days.map((d, i) => {
      const tone = dayTone(d.uptime_pct, d.status);
      const pct = d.uptime_pct === null ? t.noData : (formatUptime(d.uptime_pct, numberLocale, language) ?? t.noData);
      const inc = d.incidents && !d.status ? ` · ${t.incidentsN(d.incidents)}` : "";
      const title = d.uptime_pct === null ? `${shortDate(d.date, language)}: ${t.noData}` : `${t.uptimeDay(shortDate(d.date, language), pct)}${inc}`;
      return svg`<rect class=${`day day-${tone}`} x=${i * (w + gap)} y="0" width=${w} height="24" rx="1.5"><title>${title}</title></rect>`;
    })}
  </svg>`;
}
