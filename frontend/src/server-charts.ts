/*
 * <watchfor-server-charts> (integration 0.7.1): a WatchFor server's last 24 hours (or 7 days) in its dialog: CPU,
 * memory, each disk (the fullest first), and load and network when its agent sends them. Each metric says what it is
 * now and its peak with the time, and every bucket has a tooltip (hover, tap, or the arrow keys). Read from WatchFor
 * when the dialog opens (`watchfor/host/metrics`), never in the poll. The cards are the Home Assistant host dialog's
 * (host-chart.ts), so both host views look the same.
 *
 * An error, a full budget or "Administrators only" says so calmly; the instant numbers (the slot) stay on an error.
 *
 * The window (as the WatchFor web app's host card, www #605): a server whose readings start inside the range is shown
 * from its first reading, "Since 13:15", filled from the left, until it has the whole "Last 24 hours" (or 7 days). No
 * time is shown before that first reading: a peak or a tooltip of the first bucket says the window's start. Every
 * bucket is drawn: a lone one (a gap on both sides, or the only one) as a dot, so a peak is never claimed for nothing.
 */

import { css, html, LitElement, nothing, type PropertyValues, type TemplateResult } from "lit";
import { capitalize, clockTime, formatPercent, hour12Of, nf, numberLocale, percentSuffix, toMillis } from "./format";
import { NBSP, nb } from "./nbsp";
import { sinceLabel } from "./groups";
import { languageOf } from "./ha";
import { DAY_MS, LINE_H, LINE_W, lineSvg, metricCard, metricCardStyles, NO_LINE, type LinePoint } from "./host-chart";
import { hostStrings, type HostStrings } from "./host-i18n";
import { strings } from "./i18n";
import { icon, ICONS } from "./icons";
import type { HostItem } from "./model";
import { serverStrings, type ServerStrings } from "./server-i18n";
import { askWaiting } from "./data";
import { statusWords } from "./status-words";
import { baseStyles } from "./styles";
import type { HomeAssistant } from "./types";

export type ServerRange = "24h" | "7d";
export const SERVER_RANGES: readonly ServerRange[] = ["24h", "7d"];
const RANGE_MS: Record<ServerRange, number> = { "24h": DAY_MS, "7d": 7 * DAY_MS };
/** WatchFor's buckets for the range (when the answer doesn't say). */
const RANGE_STEP_S: Record<ServerRange, number> = { "24h": 300, "7d": 1800 };

/** [unix seconds, average] or, from a WatchFor that sends it (www #604), [unix seconds, average, highest sample]. */
export type RawPoint = [number, number] | [number, number, number];

/** A bucket: when (ms), its average, and its highest sample (null: WatchFor didn't say). */
export interface ServerPoint extends LinePoint {
  v: number;
  hi: number | null;
}

/** `watchfor/host/metrics`'s answer. */
export interface ServerChartsPayload {
  host_id: string;
  range: string;
  step_s?: number | null;
  from?: string | null;
  to?: string | null;
  agent_version?: string | null;
  url?: string | null;
  error?: string | null;
  retry_after?: number | null;
  series?: {
    cpu?: RawPoint[] | null;
    iowait?: RawPoint[] | null;
    load?: RawPoint[] | null;
    mem?: RawPoint[] | null;
    swap?: RawPoint[] | null;
    net_rx?: RawPoint[] | null;
    net_tx?: RawPoint[] | null;
    disks?: { mount: string; points: RawPoint[] }[] | null;
  } | null;
}

export type ChartKind = "pct" | "load" | "rate";

export interface ChartModel {
  /** cpu | mem | disk:<mount> | load | net */
  key: string;
  kind: ChartKind;
  mount?: string;
  /** Buckets with a value, oldest first (ms). */
  points: ServerPoint[];
  /** The agent doesn't send it (an older version). */
  missing: boolean;
  last: ServerPoint | null;
  /** Its highest bucket and when (never before the window's start). */
  peak: { value: number; at: number } | null;
  /** The top of its scale (100 for a percentage). */
  max: number;
  /** CPU: I/O wait; memory: swap; network: received and sent, by bucket time. */
  iowait?: Map<number, ServerPoint>;
  swap?: number | null;
  rx?: Map<number, number>;
  tx?: Map<number, number>;
}

export interface ServerModel {
  /** The window drawn: the range, or from the first reading when it came inside the range. */
  from: number;
  span: number;
  /** The window starts at the first reading ("Since 13:15"); null: the whole range ("Last 24 hours"). */
  since: number | null;
  /** A gap longer than this breaks the line (two buckets missing). */
  gapMs: number;
  charts: ChartModel[];
  /** Nothing at all in the range: no data yet. */
  empty: boolean;
}

/** WatchFor's points → line points (ms), finite values only, oldest first; the highest sample when sent. */
export function toLine(raw: readonly RawPoint[] | null | undefined): ServerPoint[] {
  if (!Array.isArray(raw)) return [];
  const out: ServerPoint[] = [];
  const finite = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);
  for (const p of raw) {
    if (!Array.isArray(p) || !finite(p[0]) || !finite(p[1])) continue;
    const hi = p.length > 2 && finite(p[2]) ? p[2] : null;
    out.push({ t: p[0] * 1000, v: p[1], hi });
  }
  return out.sort((a, b) => a.t - b.t);
}

/** The highest bucket and when (its start), by its highest sample where WatchFor sends it; the first of equals. */
export function peakOfLine(points: readonly ServerPoint[]): { value: number; at: number } | null {
  let best: { value: number; at: number } | null = null;
  for (const p of points) {
    const v = p.hi ?? p.v;
    if (!best || v > best.value) best = { value: v, at: p.t };
  }
  return best;
}

/** The bucket nearest to `t` (index), or -1 without any. */
export function nearestIndex(points: readonly LinePoint[], t: number): number {
  if (!points.length) return -1;
  let lo = 0;
  let hi = points.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (points[mid]!.t < t) lo = mid + 1;
    else hi = mid;
  }
  if (lo > 0 && Math.abs(points[lo - 1]!.t - t) <= Math.abs(points[lo]!.t - t)) return lo - 1;
  return lo;
}

/** A scale with room above the peak (never 0). */
function scaleTop(peak: number | undefined, floor: number): number {
  return Math.max(floor, (peak ?? 0) * 1.2);
}

function chart(key: string, kind: ChartKind, raw: readonly RawPoint[] | null | undefined, floor = 1): ChartModel {
  const points = toLine(raw);
  const peak = peakOfLine(points);
  return {
    key,
    kind,
    points,
    missing: raw === null || raw === undefined,
    last: points[points.length - 1] ?? null,
    peak,
    max: kind === "pct" ? 100 : scaleTop(peak?.value, floor),
  };
}

function byTime(points: readonly ServerPoint[]): Map<number, number> {
  return new Map(points.map((p) => [p.t, p.v]));
}

/**
 * The charts of one answer: CPU and memory always (said "not sent" when the agent doesn't), each disk (the fullest
 * now first) or one "not sent", load and network only when the agent sends them.
 *
 * Readings that start inside the range (more than a gap after its start: a new server) make the window start at the
 * first bucket with one, "Since 13:15", and end at the newest (now, once it went quiet). `finer`: when the same
 * server's finer buckets (its 24 hours, for the 7 days' hourly ones) place its first reading later within that first
 * bucket, the window starts there.
 */
export function serverModel(p: ServerChartsPayload, range: ServerRange, now: number, finer: number | null = null): ServerModel {
  const s = p.series ?? {};
  const to = toMillis(p.to ?? null) ?? now;
  const rangeFrom = toMillis(p.from ?? null) ?? to - RANGE_MS[range];
  const step = (typeof p.step_s === "number" && p.step_s > 0 ? p.step_s : RANGE_STEP_S[range]) * 1000;
  const cpu = chart("cpu", "pct", s.cpu);
  cpu.iowait = new Map(toLine(s.iowait).map((p) => [p.t, p]));
  const mem = chart("mem", "pct", s.mem);
  const swap = toLine(s.swap);
  if (s.swap) mem.swap = swap[swap.length - 1]?.v ?? null;
  const disks = (Array.isArray(s.disks) ? s.disks : [])
    .filter((d) => d && typeof d.mount === "string" && d.mount)
    .map((d) => ({ ...chart(`disk:${d.mount}`, "pct", d.points), mount: d.mount }))
    .sort((a, b) => (b.last?.v ?? -1) - (a.last?.v ?? -1) || (b.peak?.value ?? -1) - (a.peak?.value ?? -1) || a.mount.localeCompare(b.mount));
  // No disk at all: one "Disk" the agent doesn't send.
  const charts: ChartModel[] = [cpu, mem, ...(disks.length ? disks : [chart("disk", "pct", null)])];
  const load = chart("load", "load", s.load, 1);
  if (load.points.length) charts.push(load);
  const rx = toLine(s.net_rx);
  const tx = toLine(s.net_tx);
  if (rx.length || tx.length) {
    // In + out by bucket; the highest samples added up (unknown when a part doesn't say).
    const total = new Map<number, { v: number; hi: number | null }>();
    for (const q of [...rx, ...tx]) {
      const was = total.get(q.t);
      total.set(q.t, was ? { v: was.v + q.v, hi: was.hi === null || q.hi === null ? null : was.hi + q.hi } : { v: q.v, hi: q.hi });
    }
    const net = chart(
      "net",
      "rate",
      [...total.entries()].map(([t, x]): RawPoint => (x.hi === null ? [t / 1000, x.v] : [t / 1000, x.v, x.hi])),
      1024,
    );
    net.rx = byTime(rx);
    net.tx = byTime(tx);
    charts.push(net);
  }
  const gapMs = step * 3;
  const firsts = charts.flatMap((c) => (c.points.length ? [c.points[0]!.t] : []));
  const first = firsts.length ? Math.min(...firsts) : null;
  let since: number | null = null;
  if (first !== null && first - rangeFrom > gapMs) {
    // WatchFor's 7-day buckets are hourly: the 24 hours' 5-minute ones place the first reading within it.
    since = finer !== null && finer > first && finer - first < 2 * step ? finer : first;
    for (const c of charts) if (c.peak && c.peak.at < since) c.peak = { ...c.peak, at: since };
  }
  const from = since ?? rangeFrom;
  // While the readings go on, the newest bucket (the one filling now) is the right edge; a server gone quiet keeps the
  // time since its last one.
  const newest = Math.max(...charts.map((c) => c.last?.t ?? -Infinity));
  const end = since !== null && to - newest <= gapMs ? newest : to;
  const span = since !== null ? Math.max(end - since, step) : RANGE_MS[range];
  return { from, span, since, gapMs, charts, empty: charts.every((c) => !c.points.length) };
}

/** A bucket's time as shown (a tooltip, a peak): never before the window's first reading. */
export function shownTime(m: Pick<ServerModel, "since">, t: number): number {
  return m.since !== null && t < m.since ? m.since : t;
}

/** The charts' heading: "Since 13:15" ("Since yesterday 23:00", "Since Mon 13:00"), else "Last 24 hours" / "Last 7 days". */
export function windowLabel(m: Pick<ServerModel, "since"> | null, range: ServerRange, now: number, lang: string, hour12?: boolean): string {
  const since = m?.since ?? null;
  if (since !== null) {
    const words = sinceLabel(since, now, strings(lang), lang, hour12);
    if (words) return capitalize(words);
  }
  const s = serverStrings(lang);
  return range === "24h" ? s.last24h : s.last7d;
}

export interface Plot {
  /** The line's pieces (two buckets or more each); "" without any. */
  path: string;
  /** The buckets alone between gaps (or the only one), in % of the plot: drawn as dots. */
  dots: { x: number; y: number }[];
}

/**
 * A chart's line from `from` over `span` ms on a 0–`max` scale: a gap longer than `gapMs` starts a new piece, a piece
 * of one bucket is a dot (else nothing would show it), a bucket a little before `from` (its start, while the window
 * starts at the first reading) sits at the left edge.
 */
export function plotOf(points: readonly LinePoint[], from: number, span: number, max: number, gapMs: number): Plot {
  const top = max > 0 ? max : 1;
  const pieces: { x: number; y: number }[][] = [];
  let prev = -Infinity;
  for (const p of points) {
    if (p.v === null) continue;
    const t = Math.max(p.t, from);
    if (!pieces.length || t - prev > gapMs) pieces.push([]);
    const y = LINE_H - 2 - (Math.max(0, Math.min(top, p.v)) / top) * (LINE_H - 4);
    pieces[pieces.length - 1]!.push({ x: ((t - from) / span) * LINE_W, y });
    prev = t;
  }
  let path = "";
  const dots: Plot["dots"] = [];
  for (const piece of pieces) {
    if (piece.length === 1) dots.push({ x: (piece[0]!.x / LINE_W) * 100, y: (piece[0]!.y / LINE_H) * 100 });
    else path += piece.map((q, i) => `${i ? "L" : "M"}${q.x.toFixed(1)},${q.y.toFixed(1)}`).join("");
  }
  return { path, dots };
}

/** "512 B/s", "12.3 kB/s", "1.2 MB/s" (decimal units, as network speeds are). */
export function rateText(bps: number, numLoc?: string): string {
  const units = ["B/s", "kB/s", "MB/s", "GB/s"];
  let v = Math.max(0, bps);
  let u = 0;
  while (v >= 1000 && u < units.length - 1) {
    v /= 1000;
    u++;
  }
  return nb(nf(numLoc, 0, u > 0 && v < 100 ? 1 : 0).format(v), units[u]!);
}

/** "640 MB", "1.2 GB" (counted in 1024s and called MB/GB, as Home Assistant does). */
export function sizeText(bytes: number, numLoc?: string): string {
  const mb = Math.max(0, bytes) / 1024 ** 2;
  // QA batch 8: never "0 MB" for something that is there.
  if (mb > 0 && mb < 0.05) return `<${NBSP}${nb(nf(numLoc, 1, 1).format(0.1), "MB")}`;
  if (mb < 1024) return nb(nf(numLoc, 0, mb < 10 ? 1 : 0).format(mb), "MB");
  const gb = mb / 1024;
  return nb(nf(numLoc, 0, gb < 100 ? 1 : 0).format(gb), "GB");
}

/** A small share with its tenth ("0.8%", "4.2%"), whole from 10 ("12%"): I/O wait. */
export function finePct(v: number, numLoc?: string, lang?: string): string {
  const x = Math.max(0, Math.min(100, v));
  // QA batch 8: never "0%" for a share that is there but under a tenth.
  if (x > 0 && x < 0.05) return `<${NBSP}${nf(numLoc, 1, 1).format(0.1)}${percentSuffix(lang ?? numLoc)}`;
  return `${nf(numLoc, 0, x < 10 ? 1 : 0).format(x)}${percentSuffix(lang ?? numLoc)}`;
}

export function loadText(v: number, numLoc?: string): string {
  return nf(numLoc, 2, 2).format(Math.max(0, v));
}

/** Amber from 90 %, red from 95 % (as the Servers row's bars); grey when offline or unknown. */
export function pctTone(v: number | null | undefined, offline: boolean): string {
  if (offline || v === null || v === undefined) return "neutral";
  return v >= 95 ? "error" : v >= 90 ? "warning" : "success";
}

type Loaded = ServerChartsPayload | "loading" | "denied";

export class WatchforServerCharts extends LitElement {
  static override properties = {
    item: { attribute: false },
    session: { attribute: false },
    _range: { state: true },
    _data: { state: true },
    _tip: { state: true },
    _waits: { state: true },
  };
  declare item: HostItem | null;
  /** A new number each time the dialog opens: read again (WatchFor's answer is kept a minute). */
  declare session: number;
  declare _range: ServerRange;
  declare _data: Partial<Record<ServerRange, Loaded>>;
  /** The bucket a tooltip shows (by chart), or a time with nothing read. */
  declare _tip: { key: string; i: number; gapAt: number | null } | null;
  /** 0.7.3: a range waiting out a short "rate_limited": when it is read again by itself (ms epoch). */
  declare _waits: Partial<Record<ServerRange, number>>;
  hass: HomeAssistant | undefined;
  private _opened = "";
  /** The countdown's one-second tick while a range waits. */
  private _ticker: ReturnType<typeof setInterval> | null = null;
  /** Each answer's charts, worked out once (not on every tooltip move). */
  private _models = new WeakMap<ServerChartsPayload, { finer: number | null; model: ServerModel }>();

  constructor() {
    super();
    this.item = null;
    this.session = 0;
    this._range = "24h";
    this._data = {};
    this._tip = null;
    this._waits = {};
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._stopTicker();
    // Closed: a waiting read is no longer wanted (it checks _opened).
    this._opened = "";
  }

  private _stopTicker(): void {
    if (this._ticker !== null) clearInterval(this._ticker);
    this._ticker = null;
  }

  /** Ticks once a second while a range waits (the countdown), then stops. */
  private _tick = (): void => {
    const now = Date.now();
    const left = Object.values(this._waits).some((until) => typeof until === "number" && until > now);
    if (!left) this._stopTicker();
    this.requestUpdate();
  };

  private get _lang(): string {
    return languageOf(this.hass);
  }

  private get _s(): ServerStrings {
    return serverStrings(this._lang);
  }

  private get _hs(): HostStrings {
    return hostStrings(this._lang);
  }

  private get _numLoc(): string | undefined {
    return numberLocale(this.hass?.locale, this._lang);
  }

  /** The user's 12/24-hour choice (undefined: the language's). */
  private get _h12(): boolean | undefined {
    return hour12Of(this.hass?.locale);
  }

  /** The charts of an answer; for 7 days, the 24 hours' first reading (when read) places a new server's start. */
  private _model(range: ServerRange, d: ServerChartsPayload): ServerModel {
    const day = range === "7d" ? this._data["24h"] : undefined;
    const finer = day && typeof day === "object" && !day.error ? this._model("24h", day).since : null;
    const hit = this._models.get(d);
    if (hit && hit.finer === finer) return hit.model;
    const model = serverModel(d, range, Date.now(), finer);
    this._models.set(d, { finer, model });
    return model;
  }

  protected override willUpdate(changed: PropertyValues<this>): void {
    if (!changed.has("session") && !changed.has("item")) return;
    const key = `${this.session}|${this.item?.entryId ?? ""}|${this.item?.id ?? ""}`;
    if (!this.item || key === this._opened) return;
    // Opened (again): 24 hours first, nothing else until asked.
    this._opened = key;
    this._range = "24h";
    this._data = {};
    this._tip = null;
    this._waits = {};
    this._stopTicker();
    void this._load("24h");
  }

  private async _load(range: ServerRange): Promise<void> {
    const item = this.item;
    const hass = this.hass;
    if (!item || !hass) return;
    const opened = this._opened;
    this._data = { ...this._data, [range]: "loading" };
    const ask = async (): Promise<ServerChartsPayload | null> => {
      try {
        return await hass.callWS<ServerChartsPayload>({ type: "watchfor/host/metrics", host_id: item.id, range, ...(item.entryId ? { entry_id: item.entryId } : {}) });
      } catch (err) {
        const code = err && typeof err === "object" && "code" in err ? String((err as { code: unknown }).code) : "";
        return code === "unauthorized" ? null : { host_id: item.id, range, error: code || "unavailable" };
      }
    };
    // 0.7.3: the integration keeps part of the minute's reads for what a person opens; if this still has to wait,
    // it stays loading with "… follow in 42 s", counting down, and is read again by itself (data.ts, askWaiting).
    const answer = await askWaiting(ask, {
      alive: () => opened === this._opened,
      onWait: (until) => {
        this._waits = { ...this._waits, [range]: until };
        if (this._ticker === null) this._ticker = setInterval(this._tick, 1000);
      },
    });
    if (opened !== this._opened) return;
    const { [range]: _done, ...waits } = this._waits;
    this._waits = waits;
    this._data = { ...this._data, [range]: answer ?? "denied" };
  }

  private _pick(range: ServerRange): void {
    if (range === this._range) return;
    this._range = range;
    this._tip = null;
    const have = this._data[range];
    // An error is read again; an answer stays while the dialog is open.
    if (!have || (typeof have === "object" && have.error)) void this._load(range);
  }

  private _retry = (): void => {
    void this._load(this._range);
  };

  /* ---------------------------------------------------------------- tooltips */

  private _pointAt(ev: PointerEvent, c: ChartModel, m: ServerModel): void {
    const el = ev.currentTarget as HTMLElement;
    const r = el.getBoundingClientRect();
    if (!r.width || !c.points.length) return;
    const t = m.from + Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width)) * m.span;
    const i = nearestIndex(c.points, t);
    const gap = Math.abs(c.points[i]!.t - t) > m.gapMs / 2;
    this._tip = { key: c.key, i, gapAt: gap ? t : null };
  }

  private _leave(ev: PointerEvent, c: ChartModel): void {
    // A tap keeps its tooltip (a finger leaves at once); the mouse's goes with it.
    if (ev.pointerType === "mouse" && this._tip?.key === c.key) this._tip = null;
  }

  private _key(ev: KeyboardEvent, c: ChartModel): void {
    const n = c.points.length;
    const at = this._tip?.key === c.key ? this._tip.i : n - 1;
    const step: Record<string, number> = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -12, PageUp: 12 };
    let i: number;
    if (ev.key === "Home") i = 0;
    else if (ev.key === "End") i = n - 1;
    else if (ev.key in step) i = at + step[ev.key]!;
    else return;
    ev.preventDefault();
    this._tip = { key: c.key, i: Math.max(0, Math.min(n - 1, i)), gapAt: null };
  }

  /** Away from the lines (a tap elsewhere): tooltips go. */
  private _away = (ev: PointerEvent): void => {
    if (!ev.composedPath().some((x) => x instanceof HTMLElement && x.classList.contains("plot"))) this._tip = null;
  };

  /* ---------------------------------------------------------------- texts */

  private _value(c: ChartModel, v: number): string {
    const numLoc = this._numLoc;
    if (c.kind === "pct") return formatPercent(v, numLoc, this._lang) ?? statusWords(this._lang).noReport;
    return c.kind === "load" ? loadText(v, numLoc) : rateText(v, numLoc);
  }

  private _time(ms: number): string {
    return clockTime(ms, this.hass?.locale) ?? "";
  }

  /**
   * "14:05 · average 31% · highest 99% · I/O wait 9%" (with WatchFor's highest sample), "14:05 · 78% · I/O wait 9%"
   * (without), "14:05 · in 1.2 MB/s · out 80 kB/s · highest 13 MB/s", "14:05 · no data".
   */
  private _tipText(c: ChartModel, m: ServerModel, p: ServerPoint, gapAt: number | null): string {
    const s = this._s;
    if (gapAt !== null) return `${this._time(shownTime(m, gapAt))} · ${s.tipNoData}`;
    const value = this._value(c, p.v);
    const parts = [this._time(shownTime(m, p.t)), p.hi === null ? value : s.tipAvg(value)];
    if (c.rx || c.tx) parts.splice(1, 1, s.inOut(rateText(c.rx?.get(p.t) ?? 0, this._numLoc), rateText(c.tx?.get(p.t) ?? 0, this._numLoc)));
    if (p.hi !== null) parts.push(s.tipHighest(this._value(c, p.hi)));
    const io = c.iowait?.get(p.t);
    if (io !== undefined) parts.push(s.tipIowait(finePct(io.v, this._numLoc, this._lang)));
    return parts.join(" · ");
  }

  private _title(c: ChartModel): string {
    const hs = this._hs;
    const s = this._s;
    if (c.key === "cpu") return hs.cpu;
    if (c.key === "mem") return hs.memory;
    if (c.key === "load") return s.load;
    if (c.key === "net") return s.network;
    return c.mount ? `${hs.disk} ${c.mount}` : hs.disk;
  }

  /** CPU: its I/O wait's peak; memory: swap; load: what it is; network: in and out now. */
  private _facts(c: ChartModel, m: ServerModel): string {
    const s = this._s;
    const numLoc = this._numLoc;
    if (c.key === "cpu" && c.iowait?.size) {
      const peak = peakOfLine([...c.iowait.values()]);
      return peak ? s.iowait(finePct(peak.value, numLoc, this._lang), this._time(shownTime(m, peak.at))) : "";
    }
    if (c.key === "mem" && c.swap !== undefined) return c.swap ? s.swap(sizeText(c.swap, numLoc)) : s.noSwap;
    if (c.key === "load") return s.loadHint;
    if (c.key === "net" && c.last) return s.inOut(rateText(c.rx?.get(c.last.t) ?? 0, numLoc), rateText(c.tx?.get(c.last.t) ?? 0, numLoc));
    return "";
  }

  /* ---------------------------------------------------------------- render */

  private _plot(c: ChartModel, m: ServerModel, title: string, windowText: string, offline: boolean): TemplateResult {
    const g = plotOf(c.points, m.from, m.span, c.max, m.gapMs);
    if (!g.path && !g.dots.length) return NO_LINE;
    const n = c.points.length;
    const tip = this._tip?.key === c.key ? this._tip : null;
    const i = Math.max(0, Math.min(n - 1, tip?.i ?? n - 1));
    const p = c.points[i]!;
    const gapAt = tip?.gapAt ?? null;
    const text = this._tipText(c, m, p, gapAt);
    const at = gapAt ?? p.t;
    const x = Math.max(0, Math.min(100, ((at - m.from) / m.span) * 100));
    const y = ((LINE_H - 2 - (Math.max(0, Math.min(c.max, p.v ?? 0)) / c.max) * (LINE_H - 4)) / LINE_H) * 100;
    return html`<div
      class="plot"
      tabindex="0"
      role="slider"
      aria-label=${`${title}, ${windowText}`}
      aria-valuemin="0"
      aria-valuemax=${n - 1}
      aria-valuenow=${i}
      aria-valuetext=${text}
      @pointermove=${(ev: PointerEvent) => this._pointAt(ev, c, m)}
      @pointerdown=${(ev: PointerEvent) => this._pointAt(ev, c, m)}
      @pointerleave=${(ev: PointerEvent) => this._leave(ev, c)}
      @keydown=${(ev: KeyboardEvent) => this._key(ev, c)}
      @focus=${() => {
        if (this._tip?.key !== c.key) this._tip = { key: c.key, i: n - 1, gapAt: null };
      }}
      @blur=${() => {
        if (this._tip?.key === c.key) this._tip = null;
      }}
    >
      ${lineSvg(g.path, null)}
      ${g.dots.map((q) => html`<span class="pt" style="left:${q.x}%;top:${q.y}%" aria-hidden="true"></span>`)}
      ${tip
        ? html`<span class="guide" style="left:${x}%"></span>
            ${gapAt === null ? html`<span class="dot ${offline ? "off" : ""}" style="left:${x}%;top:${y}%"></span>` : nothing}
            <span class="tip" style="left:${x}%;transform:translateX(-${x}%)" aria-hidden="true">${text}</span>`
        : nothing}
    </div>`;
  }

  private _card(c: ChartModel, m: ServerModel, windowText: string, idx: number, now: number | null, offline: boolean, version: string | null): TemplateResult {
    const s = this._s;
    const hs = this._hs;
    const title = this._title(c);
    // The number now: the poll's (online), else the last bucket's.
    const v = now ?? c.last?.v ?? null;
    // 0.7.1: no reading in words, never a bare "—" (a metric this agent never sends says so).
    const value = v === null ? (c.missing ? statusWords(this._lang).notSent : statusWords(this._lang).noReport) : this._value(c, v);
    const tone = c.kind === "pct" ? pctTone(v, offline || c.missing) : offline || c.missing ? "neutral" : "success";
    const short = this._range === "24h" ? s.r24h : s.r7d;
    // "24 h · peak 99% at 13:40"; since the first reading the heading says the window: "Peak 8% at 13:15".
    const peak = c.peak ? hs.peak(this._value(c, c.peak.value), this._time(c.peak.at)) : "";
    const caption = c.missing ? s.notSent(version) : peak ? (m.since !== null ? capitalize(peak) : `${short} · ${peak}`) : s.noData;
    const full = c.key.startsWith("disk") && v !== null && v >= 90 && !offline;
    return metricCard({
      id: `wf-srv-${idx}`,
      title,
      tone,
      chip: full ? html`<span class="chip tone-${tone}">${s.almostFull}</span>` : nothing,
      value,
      caption,
      plot: this._plot(c, m, title, windowText, offline),
      facts: this._facts(c, m),
      cls: "srv-m",
    });
  }

  /** While reading: CPU, memory and disk with the poll's numbers. */
  /** 0.7.3: why it is still loading, counting down (not a live region: the status above says "Loading"). */
  private _waitNote(): TemplateResult | typeof nothing {
    const until = this._waits[this._range];
    if (typeof until !== "number") return nothing;
    const left = Math.max(1, Math.ceil((until - Date.now()) / 1000));
    return html`<p class="note wait">${icon("mdi:timer-sand", "icon sm")}<span>${this._s.rateLimited(left)}</span></p>`;
  }

  private _skeleton(offline: boolean): TemplateResult {
    const h = this.item?.h;
    const hs = this._hs;
    const rows: [string, number | null | undefined][] = [
      [hs.cpu, h?.cpu_pct],
      [hs.memory, h?.mem_pct],
      [hs.disk, h?.disk_pct],
    ];
    return html`${rows.map(([title, v], idx) =>
      metricCard({
        id: `wf-srv-${idx}`,
        title,
        tone: pctTone(v, offline),
        value: typeof v === "number" ? (formatPercent(v, this._numLoc, this._lang) ?? statusWords(this._lang).noReport) : statusWords(this._lang).noReport,
        caption: "…",
        plot: NO_LINE,
        cls: "srv-m",
      }),
    )}`;
  }

  protected override render(): TemplateResult | typeof nothing {
    const item = this.item;
    if (!item) return nothing;
    const s = this._s;
    const d = this._data[this._range];
    if (d === "denied") return html`<div class="srv"><p class="note" role="status">${icon(ICONS.lock, "icon sm")}<span>${s.adminsOnly}</span></p></div>`;
    const offline = item.status === "down";
    const seen = toMillis(item.h.last_seen_at ?? null);
    const loading = !d || d === "loading";
    const failed = !loading && !!d.error;
    const model = !loading && !failed ? this._model(this._range, d) : null;
    const windowText = windowLabel(model, this._range, Date.now(), this._lang, this._h12);
    const lastAt = seen ?? (model ? Math.max(0, ...model.charts.map((c) => c.last?.t ?? 0)) || null : null);
    const offlineNote = offline ? (lastAt ? s.offlineSince(this._time(lastAt)) : s.offline) : null;
    const h = item.h;
    const nowOf = (c: ChartModel): number | null => {
      if (offline) return null;
      const v = c.key === "cpu" ? h.cpu_pct : c.key === "mem" ? h.mem_pct : null;
      return typeof v === "number" && Number.isFinite(v) ? v : null;
    };
    return html`<div class="srv" aria-busy=${loading ? "true" : "false"} @pointerdown=${this._away}>
      <div class="srv-head">
        <h3 id="wf-srv-range">${windowText}</h3>
        <div class="range" role="group" aria-label=${s.rangeLabel}>
          ${SERVER_RANGES.map(
            (r) => html`<button aria-pressed=${r === this._range ? "true" : "false"} @click=${() => this._pick(r)}>${r === "24h" ? s.r24h : s.r7d}</button>`,
          )}
        </div>
      </div>
      ${offlineNote ? html`<p class="note">${icon("mdi:server-off", "icon sm")}<span>${offlineNote}</span></p>` : nothing}
      ${loading
        ? html`<span class="visually-hidden" role="status">${s.loading}</span>${this._waitNote()}${this._skeleton(offline)}`
        : failed
          ? html`<div class="note err" role="status">
                <span>${s.loadError}</span>
                <button class="btn outline" @click=${this._retry}>${icon(ICONS.refresh)}${s.retry}</button>
              </div>
              <slot></slot>`
          : model?.empty
            ? html`<p class="note" role="status">${s.noDataYet}</p>`
            : model!.charts.map((c, idx) => this._card(c, model!, windowText, idx, nowOf(c), offline, d.agent_version ?? null))}
    </div>`;
  }

  static override styles = [
    baseStyles,
    metricCardStyles,
    css`
      :host {
        display: block;
      }
      .srv {
        display: grid;
        gap: 12px;
      }
      .srv-head {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 8px 12px;
      }
      .srv-head h3 {
        margin: 0;
        font-size: var(--wf-fs-s);
        font-weight: 500;
        color: var(--wf-text2);
      }
      .range {
        display: inline-flex;
        gap: 2px;
        padding: 2px;
        border-radius: 999px;
        background: color-mix(in srgb, var(--wf-text) 7%, transparent);
      }
      .range button {
        min-height: 28px;
        padding: 4px 12px;
        border: 0;
        border-radius: 999px;
        background: transparent;
        color: var(--wf-text2);
        font: inherit;
        font-size: var(--wf-fs-s);
        font-weight: var(--wf-fw-medium);
        cursor: pointer;
      }
      .range button:hover {
        color: var(--wf-text);
      }
      .range button[aria-pressed="true"] {
        background: var(--ha-dialog-surface-background, var(--card-background-color, #fff));
        color: var(--wf-text);
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.18);
      }
      .note {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px 10px;
        margin: 0;
        padding: 8px 12px;
        border-radius: 10px;
        background: color-mix(in srgb, var(--wf-text) 6%, transparent);
        font-size: var(--wf-fs-s);
        overflow-wrap: anywhere;
      }
      .note > span {
        flex: 1 1 200px;
        min-width: 0;
      }
      .note .icon.sm {
        width: 16px;
        height: 16px;
        color: var(--wf-text2);
      }
      .srv-m .mtop {
        flex-wrap: wrap;
      }
      .srv-m h3 {
        min-width: 0;
      }
      .srv-m .mfoot > span {
        min-width: 0;
        overflow-wrap: anywhere;
      }
      .plot {
        position: relative;
        border-radius: 4px;
        cursor: crosshair;
        touch-action: pan-y;
      }
      .plot:focus-visible {
        outline-offset: 3px;
      }
      .guide {
        position: absolute;
        top: -2px;
        bottom: -2px;
        width: 1px;
        background: color-mix(in srgb, var(--wf-text) 35%, transparent);
        pointer-events: none;
      }
      .dot {
        position: absolute;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--tone, var(--wf-ok));
        box-shadow: 0 0 0 2px var(--ha-dialog-surface-background, var(--card-background-color, #fff));
        transform: translate(-50%, -50%);
        pointer-events: none;
      }
      .dot.off {
        background: var(--wf-neutral);
      }
      /* A bucket alone (a gap on both sides, or the only one): the line's colour, a little wider than the line. */
      .pt {
        position: absolute;
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: var(--tone, var(--wf-ok));
        transform: translate(-50%, -50%);
        pointer-events: none;
      }
      .metric.tone-neutral .pt {
        background: var(--wf-neutral);
      }
      .tip {
        position: absolute;
        bottom: calc(100% + 6px);
        z-index: 1;
        width: max-content;
        max-width: 100%;
        box-sizing: border-box;
        padding: 4px 8px;
        border-radius: 8px;
        background: var(--wf-text);
        color: var(--ha-dialog-surface-background, var(--card-background-color, #fff));
        font-size: var(--wf-fs-xs);
        line-height: 1.35;
        font-variant-numeric: tabular-nums;
        overflow-wrap: anywhere;
        pointer-events: none;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.2);
      }
    `,
  ];
}
