/* Pure view-model logic: normalising, classifying, filtering, sorting, summarising. No DOM. */

import { formatPercent, toMillis } from "./format";
import { goneStrings } from "./gone-i18n";
import type { Strings } from "./i18n";
import type {
  OpenIncident,
  ShowKind,
  SortMode,
  StatusFilter,
  StatusPayload,
  WfEntry,
  WfHost,
  WfMonitor,
  WfWatch,
} from "./types";

export type Severity = "problem" | "warning" | "neutral" | "paused" | "ok";
export type Tone = "error" | "warning" | "success" | "neutral" | "paused";
export type NormStatus = "up" | "down" | "degraded" | "paused" | "pending" | "unknown";

export const SEVERITY_RANK: Record<Severity, number> = { problem: 0, warning: 1, neutral: 2, ok: 3, paused: 4 };
export const RESOURCE_WARN_PCT = 90;
export const SSL_WARN_DAYS = 14;
export const ATTENTION_PAGE = 50;
export const HEALTHY_PAGE = 50;
export const DEFAULT_MAX_ROWS = 12;

export function severityTone(s: Severity): Tone {
  switch (s) {
    case "problem":
      return "error";
    case "warning":
      return "warning";
    case "ok":
      return "success";
    case "paused":
      return "paused";
    default:
      return "neutral";
  }
}

export function normalizeMonitorStatus(raw: unknown): NormStatus {
  const s = typeof raw === "string" ? raw.toLowerCase().trim() : "";
  switch (s) {
    case "up":
    case "ok":
    case "online":
    case "operational":
    case "healthy":
      return "up";
    case "down":
    case "offline":
    case "critical":
    case "failing":
    case "error":
      return "down";
    case "degraded":
    case "warning":
    case "slow":
      return "degraded";
    case "paused":
    case "maintenance":
      return "paused";
    case "pending":
    case "new":
    case "waiting":
      return "pending";
    default:
      return "unknown";
  }
}

export function normalizeHostStatus(raw: unknown): NormStatus {
  const s = typeof raw === "string" ? raw.toLowerCase().trim() : "";
  // WatchFor host agents: online | stale (late reports) | offline | never (no report yet).
  if (s === "stale") return "degraded";
  if (s === "never") return "pending";
  if (s === "lost" || s === "unreachable") return "down";
  return normalizeMonitorStatus(s);
}

export function normalizeWatchState(raw: unknown): "ok" | "failing" | "unknown" {
  const s = typeof raw === "string" ? raw.toLowerCase().trim() : "";
  if (s === "ok" || s === "up" || s === "healthy") return "ok";
  if (s === "failing" || s === "fail" || s === "down" || s === "problem") return "failing";
  return "unknown";
}

interface ItemBase {
  key: string;
  id: string;
  entryId: string;
  name: string;
  severity: Severity;
  status: NormStatus;
  entityId: string | null;
  url: string | null;
}
export interface MonitorItem extends ItemBase {
  kind: "monitors";
  m: WfMonitor;
  sslWarn: boolean;
}
export interface HostItem extends ItemBase {
  kind: "hosts";
  h: WfHost;
  hottest: { what: "cpu" | "ram" | "disk"; pct: number } | null;
}
export interface WatchItem extends ItemBase {
  kind: "watches";
  w: WfWatch;
  watchState: "ok" | "failing" | "unknown";
  /** The WatchFor heartbeat monitor behind this watch (its incident is shown on the watch row). */
  linked: WfMonitor | null;
  /** OK again and reported so; WatchFor is closing the incident (0.3.1+ integrations). */
  recovering: boolean;
}

/** How long "recovering" may last; an incident still open after that needs a look after all. */
export const RECOVERING_FOR_MS = 5 * 60_000;

export function isRecovering(i: Item | null | undefined): boolean {
  return !!i && i.kind === "watches" && i.recovering;
}

/** The open incident an item carries (monitor's own, or the linked monitor's for a watch). */
export function itemIncident(i: Item): OpenIncident | null {
  if (i.kind === "monitors") return i.m.open_incident ?? null;
  if (i.kind === "watches") return i.linked?.open_incident ?? null;
  return null;
}
export type Item = MonitorItem | HostItem | WatchItem;

function str(v: unknown): string {
  return typeof v === "string" ? v : v === null || v === undefined ? "" : String(v);
}
function num(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

export function monitorItem(entryId: string, m: WfMonitor): MonitorItem {
  const status = normalizeMonitorStatus(m.status);
  const ssl = num(m.ssl_days_left);
  const sslWarn = ssl !== null && ssl <= SSL_WARN_DAYS && status !== "paused";
  let severity: Severity;
  if (m.maintenance && status !== "up") severity = "paused";
  else if (status === "down") severity = "problem";
  else if (status === "degraded") severity = "warning";
  else if (status === "paused") severity = "paused";
  else if (status === "pending" || status === "unknown") severity = m.open_incident ? "warning" : "neutral";
  else severity = m.open_incident || sslWarn ? "warning" : "ok";
  return {
    kind: "monitors",
    key: `${entryId}:m:${str(m.id)}`,
    id: str(m.id),
    entryId,
    name: str(m.name) || str(m.target) || str(m.id),
    severity,
    status,
    entityId: m.entity_id || null,
    url: m.dashboard_url || null,
    m,
    sslWarn,
  };
}

export function hostItem(entryId: string, h: WfHost): HostItem {
  const status = normalizeHostStatus(h.status);
  let hottest: HostItem["hottest"] = null;
  for (const [what, v] of [
    ["cpu", num(h.cpu_pct)],
    ["ram", num(h.mem_pct)],
    ["disk", num(h.disk_pct)],
  ] as const) {
    if (v !== null && v >= RESOURCE_WARN_PCT && (!hottest || v > hottest.pct)) hottest = { what, pct: v };
  }
  let severity: Severity;
  if (status === "down") severity = "problem";
  else if (status === "degraded") severity = "warning";
  else if (status === "paused") severity = "paused";
  else if (status === "up") severity = hottest ? "warning" : "ok";
  else severity = "neutral";
  return {
    kind: "hosts",
    key: `${entryId}:h:${str(h.id)}`,
    id: str(h.id),
    entryId,
    name: str(h.name) || str(h.id),
    severity,
    status,
    entityId: h.entity_id || null,
    url: h.dashboard_url || null,
    h,
    hottest: status === "up" || status === "degraded" ? hottest : null,
  };
}

export function watchItem(entryId: string, w: WfWatch, monitors: Map<string, WfMonitor>, now = Date.now()): WatchItem {
  const watchState = normalizeWatchState(w.state);
  const linked = w.monitor_id ? monitors.get(w.monitor_id) : undefined;
  // A failing watch is red only when WatchFor treats it as critical (Home Assistant online, a watch
  // set to critical, or its monitor down / a critical incident); low batteries, a door left open or
  // backups are warnings → amber. Older integrations send no severity: red, as before.
  const critical =
    w.severity === undefined || w.severity === null || w.severity === "critical" || linked?.status === "down" ||
    (!!linked?.open_incident && !linked.open_incident.acknowledged && linked.open_incident.severity === "critical");
  let severity: Severity = watchState === "failing" ? (critical ? "problem" : "warning") : watchState === "ok" ? "ok" : "neutral";
  // Recovered and reported OK: WatchFor closes the incident on that report, give it a few minutes.
  const okAt = toMillis(w.ok_reported_at ?? null);
  const started = toMillis(linked?.open_incident?.started_at ?? null);
  const recovering =
    watchState === "ok" && !!linked?.open_incident && okAt !== null && now - okAt < RECOVERING_FOR_MS && (started === null || okAt >= started);
  // Recovered at home but the WatchFor incident is still open → needs attention (acknowledge/resolve).
  if (severity !== "problem" && linked?.open_incident && !recovering) severity = "warning";
  // 0.5.0: a sensor gone from Home Assistant always needs someone to decide (also with "notification only").
  if ((severity === "ok" || severity === "neutral") && (w.sensors_gone?.length ?? 0) > 0) severity = "warning";
  return {
    kind: "watches",
    key: `${entryId}:w:${str(w.id)}`,
    id: str(w.id),
    entryId,
    name: str(w.name) || str(w.id),
    severity,
    status: watchState === "failing" ? "down" : watchState === "ok" ? "up" : "unknown",
    // 0.6.5: the watch's own binary sensor (its more-info, its automations); the monitor's only for an older
    // integration that doesn't send it.
    entityId: w.entity_id || linked?.entity_id || null,
    url: linked?.dashboard_url || null,
    w,
    watchState,
    linked: linked ?? null,
    recovering,
  };
}

export interface FilterOptions {
  entryId?: string | undefined;
  show: ShowKind[];
  tags: string[];
  monitorTypes: string[];
  statusFilter: StatusFilter;
}

/** Items in scope (entry + kinds + tags + types), before the status filter. */
export function collectItems(payload: StatusPayload | undefined, opts: FilterOptions): Item[] {
  if (!payload || !Array.isArray(payload.entries)) return [];
  const tags = opts.tags.map((t) => t.toLowerCase().trim()).filter(Boolean);
  const types = opts.monitorTypes.map((t) => t.toLowerCase().trim()).filter(Boolean);
  const out: Item[] = [];
  for (const entry of payload.entries as WfEntry[]) {
    if (!entry || typeof entry !== "object") continue;
    if (opts.entryId && entry.entry_id !== opts.entryId) continue;
    const monitors = Array.isArray(entry.monitors) ? entry.monitors : [];
    const byId = new Map<string, WfMonitor>();
    for (const m of monitors) if (m && m.id) byId.set(m.id, m);
    // A watch and its heartbeat monitor are one thing: when watches are shown, the monitor folds into the watch row.
    const folded = new Set<string>();
    if (opts.show.includes("watches") && Array.isArray(entry.watches)) {
      for (const w of entry.watches) if (w?.monitor_id && byId.has(w.monitor_id)) folded.add(w.monitor_id);
    }
    if (opts.show.includes("monitors")) {
      for (const m of monitors) {
        if (!m || !m.id || folded.has(m.id)) continue;
        if (tags.length) {
          const mt = Array.isArray(m.tags) ? m.tags.map((x) => String(x).toLowerCase()) : [];
          if (!tags.some((t) => mt.includes(t))) continue;
        }
        if (types.length && !types.includes(str(m.type).toLowerCase())) continue;
        out.push(monitorItem(entry.entry_id, m));
      }
    }
    if (opts.show.includes("hosts") && Array.isArray(entry.hosts)) {
      for (const h of entry.hosts) if (h && h.id) out.push(hostItem(entry.entry_id, h));
    }
    if (opts.show.includes("watches") && Array.isArray(entry.watches)) {
      for (const w of entry.watches) if (w && w.id) out.push(watchItem(entry.entry_id, w, byId));
    }
  }
  return out;
}

export function applyStatusFilter(items: Item[], filter: StatusFilter): Item[] {
  if (filter === "problems") return items.filter((i) => i.severity === "problem" || i.severity === "warning");
  if (filter === "incidents") return items.filter((i) => !!itemIncident(i));
  return items;
}

let collator: Intl.Collator | undefined;
let collatorLang = "";
function getCollator(lang: string): Intl.Collator {
  if (!collator || collatorLang !== lang) {
    try {
      collator = new Intl.Collator(lang, { numeric: true, sensitivity: "base" });
    } catch {
      collator = new Intl.Collator("en", { numeric: true, sensitivity: "base" });
    }
    collatorLang = lang;
  }
  return collator;
}

export function sortItems(items: Item[], mode: SortMode, lang = "en"): Item[] {
  const c = getCollator(lang);
  const byName = (a: Item, b: Item) => c.compare(a.name, b.name) || (a.key < b.key ? -1 : a.key > b.key ? 1 : 0);
  const sorted = items.slice();
  if (mode === "name") sorted.sort(byName);
  else sorted.sort((a, b) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity] || byName(a, b));
  return sorted;
}

const NO_RESPONSE_TIME = new Set(["heartbeat", "cron", "push"]);
/** Heartbeat-style monitors have no response time (the API reports 0). */
export function hasResponseTime(m: WfMonitor): boolean {
  return !NO_RESPONSE_TIME.has(String(m.type ?? "").toLowerCase());
}

/** For these the "response time" is how long a whole scripted run took, not a page load. */
const RUN_TIME_TYPES = new Set(["browser", "playwright"]);

export function isRunTime(m: WfMonitor): boolean {
  return RUN_TIME_TYPES.has(String(m.type ?? "").toLowerCase());
}

export function needsAttention(i: Item): boolean {
  return i.severity === "problem" || i.severity === "warning";
}

export interface SectionUi {
  expanded: boolean;
  healthyShown: number;
  attentionShown: number;
}

export interface SectionView {
  kind: ShowKind;
  total: number;
  rows: Item[];
  /** Healthy items folded into the "+ N up" line. */
  /** ``neutral``: not checked yet; ``waiting``: the names of watches waiting for a sensor (0.6.4). */
  folded: { ok: number; paused: number; neutral: number; waiting: string[]; total: number };
  expanded: boolean;
  /** Items that exist but are not rendered yet (pagination). */
  remaining: number;
  remainingKind: "attention" | "healthy" | null;
}

/**
 * Split a sorted list into rendered rows and a folded remainder.
 * Problems/warnings always render first (paged by ATTENTION_PAGE).
 * Healthy items render inline when there are at most `maxRows` of them; otherwise they fold
 * into one line until the user expands it (then paged by HEALTHY_PAGE).
 */
export function buildSection(kind: ShowKind, sorted: Item[], maxRows: number, ui: SectionUi, mode: SortMode): SectionView {
  const attention: Item[] = [];
  const healthy: Item[] = [];
  for (const i of sorted) (needsAttention(i) ? attention : healthy).push(i);
  const foldHealthy = healthy.length > Math.max(0, maxRows);
  const folded = { ok: 0, paused: 0, neutral: 0, waiting: [] as string[], total: 0 };
  if (foldHealthy) {
    for (const i of healthy) {
      const why = notJudged(i);
      if (i.severity === "ok") folded.ok++;
      else if (i.severity === "paused" || why === "paused") folded.paused++;
      else if (why === "waiting") folded.waiting.push(i.name);
      else folded.neutral++;
    }
    folded.total = healthy.length;
  }
  let rows: Item[];
  let remaining: number;
  let remainingKind: SectionView["remainingKind"] = null;
  if (!foldHealthy && mode === "name") {
    // Small lists sorted by name keep strict alphabetical order.
    const limit = Math.max(ATTENTION_PAGE, ui.attentionShown);
    rows = sorted.slice(0, limit);
    remaining = Math.max(0, sorted.length - limit);
    remainingKind = remaining ? "attention" : null;
  } else {
    const attLimit = Math.max(ATTENTION_PAGE, ui.attentionShown);
    rows = attention.slice(0, attLimit);
    remaining = Math.max(0, attention.length - attLimit);
    if (remaining) remainingKind = "attention";
    else if (!foldHealthy) rows = rows.concat(healthy);
    else if (ui.expanded) {
      const limit = Math.max(HEALTHY_PAGE, ui.healthyShown);
      rows = rows.concat(healthy.slice(0, limit));
      remaining = Math.max(0, healthy.length - limit);
      remainingKind = remaining ? "healthy" : null;
    }
  }
  return {
    kind,
    total: sorted.length,
    rows,
    folded,
    expanded: ui.expanded,
    remaining,
    remainingKind,
  };
}

export interface Summary {
  tone: Tone;
  headline: string;
  detail: string;
  issues: string[];
  moreIssues: number;
  incidents: number;
  acked: number;
  counts: { problem: number; warning: number; ok: number; paused: number; neutral: number };
}

/**
 * "2 waiting for first check (Shop API, Backups)": which ones, when there are one or two (0.6.4: the headline
 * said "2 waiting for first check" and nobody could tell which).
 */
export function pendingLabel(t: Strings, names: readonly string[]): string {
  const n = names.length;
  return n && n <= 2 ? `${t.pending(n)} (${names.join(", ")})` : t.pending(n);
}

/**
 * Why an item is neither OK nor failing: a watch waiting for a sensor or paused in WatchFor says so; anything else
 * is waiting for its first check. 0.6.4: "2 waiting for first check" counted a watch waiting for a sensor too.
 */
export function notJudged(i: Item): "waiting" | "paused" | "pending" | null {
  if (i.severity !== "neutral") return null;
  if (i.kind === "watches" && i.w.waiting) return "waiting";
  if (i.kind === "watches" && i.w.paused_in_watchfor) return "paused";
  return "pending";
}

/** "waiting for a sensor: Smoke alarm": the names, or how many beyond two (no plural forms needed). */
export function waitingLabel(language: string | undefined, names: readonly string[]): string {
  const s = goneStrings(language).stateWaiting;
  return `${s.charAt(0).toLocaleLowerCase(language)}${s.slice(1)}: ${names.length <= 2 ? names.join(", ") : names.length}`;
}

export function issueText(i: Item, t: Strings, numberLocale?: string, language?: string): string {
  if (i.kind === "monitors") {
    if (i.status === "down") return t.issueDown(i.name);
    if (i.status === "degraded") return t.issueDegraded(i.name);
    if (i.sslWarn && typeof i.m.ssl_days_left === "number") return t.issueSsl(i.name, i.m.ssl_days_left);
    if (i.m.open_incident) return t.issueIncident(i.name);
    return i.name;
  }
  if (i.kind === "hosts") {
    if (i.status === "down") return t.issueOffline(i.name);
    if (i.hottest) {
      const what = i.hottest.what === "cpu" ? t.cpu : i.hottest.what === "ram" ? t.ram : t.disk;
      return t.issueResource(i.name, what, formatPercent(i.hottest.pct, numberLocale, language) ?? "");
    }
    if (i.status === "degraded") return t.issueDegraded(i.name);
    return i.name;
  }
  if (i.watchState === "failing") return t.issueFailing(i.name);
  return i.linked?.open_incident ? t.issueIncident(i.name) : i.name;
}

export function summarize(
  items: Item[],
  payload: StatusPayload | undefined,
  opts: { entryId?: string | undefined; tagsOrTypesFiltered: boolean },
  t: Strings,
  numberLocale?: string,
  language?: string,
): Summary {
  const counts = { problem: 0, warning: 0, ok: 0, paused: 0, neutral: 0 };
  const kinds = { monitors: 0, hosts: 0, watches: 0 };
  const okKinds = { monitors: 0, hosts: 0, watches: 0 };
  let incidents = 0;
  let acked = 0;
  const pending: string[] = [];
  const waiting: string[] = [];
  for (const i of items) {
    const why = notJudged(i);
    // Paused in WatchFor reads as paused; waiting for a sensor and not checked yet are named below.
    counts[why === "paused" ? "paused" : i.severity]++;
    if (why === "waiting") waiting.push(i.name);
    else if (why === "pending") pending.push(i.name);
    kinds[i.kind]++;
    if (i.severity === "ok") okKinds[i.kind]++;
    const inc = itemIncident(i);
    if (inc) {
      incidents++;
      if (inc.acknowledged) acked++;
    }
  }
  // The org-level counter can include incidents on monitors that are filtered out; trust it only unfiltered.
  if (!opts.tagsOrTypesFiltered && kinds.monitors > 0 && payload?.entries) {
    let orgOpen = 0;
    for (const e of payload.entries) {
      if (opts.entryId && e.entry_id !== opts.entryId) continue;
      if (typeof e.open_incidents === "number") orgOpen += e.open_incidents;
    }
    if (orgOpen > incidents) incidents = orgOpen;
  }

  const attention = items.filter(needsAttention);
  const sortedAttention = attention
    .slice()
    .sort((a, b) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity] || a.name.localeCompare(b.name));
  const issues = sortedAttention.slice(0, 3).map((i) => issueText(i, t, numberLocale, language));
  const moreIssues = Math.max(0, sortedAttention.length - 3);

  let tone: Tone;
  let headline: string;
  const parts: string[] = [];
  const total = items.length;
  if (counts.problem > 0) {
    tone = "error";
    // Warnings stay out of the headline (they are listed in the issue line) so it reads at a glance.
    headline = t.problems(counts.problem);
  } else if (counts.warning > 0) {
    tone = "warning";
    headline = t.needAttention(counts.warning);
  } else {
    const onlyMonitors = kinds.hosts === 0 && kinds.watches === 0;
    if (total === 0) {
      tone = "neutral";
      headline = "";
    } else if (counts.ok === 0) {
      tone = counts.paused === total ? "paused" : "neutral";
      headline = onlyMonitors ? t.monitorsN(kinds.monitors) : t.allGood;
    } else {
      tone = "success";
      headline = onlyMonitors ? t.allMonitorsUp(okKinds.monitors) : t.allGood;
    }
    const mixed = !onlyMonitors;
    if (mixed) {
      if (okKinds.monitors) parts.push(t.monitorsUp(okKinds.monitors));
      if (okKinds.hosts) parts.push(t.hostsOnline(okKinds.hosts));
      if (okKinds.watches) parts.push(t.watchesOk(okKinds.watches));
    }
    if (counts.paused) parts.push(t.paused(counts.paused));
    if (pending.length) parts.push(pendingLabel(t, pending));
    if (waiting.length) parts.push(waitingLabel(language, waiting));
  }
  if (incidents > 0) headline += `${headline ? " · " : ""}${t.incidentsOpen(incidents, acked)}`;
  return {
    tone,
    headline,
    detail: parts.join(" · "),
    issues,
    moreIssues,
    incidents,
    acked,
    counts,
  };
}

/** All tags present on monitors (for the editor's tag picker). */
export function knownTags(payload: StatusPayload | undefined): string[] {
  const set = new Set<string>();
  for (const e of payload?.entries ?? []) for (const m of e.monitors ?? []) for (const tg of m.tags ?? []) set.add(String(tg));
  return [...set].sort((a, b) => a.localeCompare(b));
}

/** Newest `updated_at` across the entries in scope (ms), for "Updated 1 min ago". */
export function newestUpdate(payload: StatusPayload | undefined, entryId?: string): string | number | null {
  let best: string | number | null = null;
  let bestMs = -Infinity;
  for (const e of payload?.entries ?? []) {
    if (entryId && e.entry_id !== entryId) continue;
    const v = e.updated_at;
    if (v === null || v === undefined) continue;
    const ms = typeof v === "number" ? (v < 1e12 ? v * 1000 : v) : Date.parse(v);
    if (!Number.isNaN(ms) && ms > bestMs) {
      bestMs = ms;
      best = v;
    }
  }
  return best;
}

/** Find a monitor by id (or by entity id) across entries. */
export function findMonitor(
  payload: StatusPayload | undefined,
  ref: { monitorId?: string | undefined; entityId?: string | undefined; entryId?: string | undefined },
): { entry: WfEntry; monitor: WfMonitor } | null {
  for (const e of payload?.entries ?? []) {
    if (ref.entryId && e.entry_id !== ref.entryId) continue;
    for (const m of e.monitors ?? []) {
      if (!m) continue;
      if (ref.monitorId && m.id === ref.monitorId) return { entry: e, monitor: m };
      if (!ref.monitorId && ref.entityId && m.entity_id === ref.entityId) return { entry: e, monitor: m };
    }
  }
  return null;
}
