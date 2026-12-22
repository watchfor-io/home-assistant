/* Pure view-model logic: normalising, classifying, filtering, sorting, summarising. No DOM. */

import { notWatched } from "./access";
import { formatPercent, toMillis } from "./format";
import { type GoneStrings, goneStrings } from "./gone-i18n";
import { isAliveWatch } from "./groups";
import { checkingWord } from "./pending";
import type { Strings } from "./i18n";
import type {
  ShownIncident,
  ShowKind,
  SortMode,
  StatusFilter,
  StatusPayload,
  WfEntry,
  WfHost,
  WfIncident,
  WfMonitor,
  WfWatch,
} from "./types";
import { homeIncidentLead } from "./incident-lead";
import { watchDisplayName } from "./watch-names";

export type Severity = "problem" | "warning" | "neutral" | "paused" | "ok";
export type Tone = "error" | "warning" | "success" | "neutral" | "paused";
export type NormStatus = "up" | "down" | "degraded" | "paused" | "pending" | "unknown";

export const SEVERITY_RANK: Record<Severity, number> = { problem: 0, warning: 1, neutral: 2, ok: 3, paused: 4 };
export const RESOURCE_WARN_PCT = 90;
export const SSL_WARN_DAYS = 14;
export const ATTENTION_PAGE = 50;
export const HEALTHY_PAGE = 50;
export const DEFAULT_MAX_ROWS = 12;

/**
 * Whether an incident (or a watch) is critical: red. The integration's history bars decide the same way: a missing
 * or empty severity is critical (older data has no severity: red, as before), and only "critical" is red; "warning",
 * "info" (a low battery) and anything else are calm: amber. Every red-or-amber choice from a severity asks this.
 */
export function isCritical(severity: string | null | undefined): boolean {
  return !severity || severity === "critical";
}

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
  /**
   * 0.7: its open incident on the home's monitor (matched by rule name: WatchFor names a check's rule after the
   * check). Items built by hand may leave it out.
   */
  incident?: ShownIncident | null;
  /** 0.7: the ids of its open incidents on the home's monitor. */
  incidentIds?: (string | number)[];
}

/** The names a watch's rules carry in WatchFor (its checks, and "<check>: sensors gone"). */
export function watchRuleNames(checkNames: readonly unknown[] | null | undefined): Set<string> {
  const names = (checkNames ?? []).filter((n): n is string => typeof n === "string" && !!n);
  return new Set(names.flatMap((n) => [n, `${n}: sensors gone`]));
}

/** A home's open incidents on its own monitor (none when the home has no monitor yet). */
export function homeIncidents(entry: WfEntry): WfIncident[] {
  const home = entry.home?.monitor_id;
  return home ? (entry.incidents ?? []).filter((x) => !!x && x.monitor_id === home) : [];
}

/** Of a watch's incidents, the one its row acts on: the newest nobody acknowledged, else the newest. */
/**
 * QA 0.7.1 (real HA): one severity per problem, WatchFor's, on every surface (the hero, Home health, its tile, Needs
 * attention): red only when WatchFor alerts on it as critical. Its open incident nobody is on yet says it (any critical
 * one: red); otherwise how WatchFor alerts on the watch (``severity``: the integration sends WatchFor's, by the check's
 * group: Safety and "Home Assistant online" critical, the rest a warning; never the "How urgent" stored in Home
 * Assistant, which made a Freezer red here and amber in WatchFor). An older integration sends none: red, as before.
 */
export function watchIsCritical(w: Pick<WfWatch, "severity">, incidents: readonly Pick<WfIncident, "acknowledged" | "severity">[]): boolean {
  const open = incidents.filter((x) => !x.acknowledged);
  if (open.length) return open.some((x) => isCritical(x.severity));
  return isCritical(w.severity);
}

function pickIncident(list: WfIncident[], w?: WfWatch, language?: string): ShownIncident | null {
  if (!list.length) return null;
  const newest = (a: WfIncident, b: WfIncident) => (toMillis(b.started_at ?? null) ?? 0) - (toMillis(a.started_at ?? null) ?? 0);
  const x = [...list].sort((a, b) => Number(!!a.acknowledged) - Number(!!b.acknowledged) || newest(a, b))[0]!;
  // 0.7.3: one of the watch's checks, known by key: the card's words, in its language (incident-lead.ts).
  const lead = w && language ? homeIncidentLead(w, x.check_key, x.reason, language, x.home_words, x) : null;
  return {
    id: x.id,
    title: lead?.text ?? x.title ?? null,
    started_at: x.started_at ?? null,
    acknowledged: !!x.acknowledged,
    severity: x.severity ?? null,
    url: x.url ?? null,
    ...(lead ? { wf_title: x.title ?? null, lead: lead.from } : {}),
  };
}

/**
 * The open incident an item carries: a monitor's own. A watch has none of its own (0.7: one mode): its incidents are
 * the home monitor's, listed in its Details by the names of its checks.
 */
export function itemIncident(i: Item): ShownIncident | null {
  if (i.kind === "monitors") return i.m.open_incident ?? null;
  if (i.kind === "watches") return i.incident ?? null;
  return null;
}
export type Item = MonitorItem | HostItem | WatchItem;

/**
 * 0.7.1 QA: a watch OK again while its WatchFor incident is still open (amber until WatchFor closes it) says what
 * happens next, never its OK reason ("Online: Zigbee2MQTT Bridge") beside the amber dot: "Back online — closing the
 * incident" for the Zigbee coordinator and Home Assistant online, "OK again — closing the incident" for the others.
 * Not one that can't check, waits for a sensor or lost one (those say so).
 */
export function closingWords(i: Item, g: Pick<GoneStrings, "backClosing" | "okClosing">): string | null {
  if (i.kind !== "watches" || i.watchState !== "ok" || !i.incident) return null;
  if ((i.w.cant_check?.length ?? 0) > 0 || i.w.waiting || (i.w.sensors_gone?.length ?? 0) > 0) return null;
  return i.w.id === "zigbee" || isAliveWatch(i.w) ? g.backClosing : g.okClosing;
}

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

/**
 * `language`: the user's; a built-in check or a suggested watch still under its default name is named in it (0.7.1 QA,
 * like the host tile), a name the person typed stays as typed.
 */
export function watchItem(entryId: string, w: WfWatch, home: readonly WfIncident[] = [], language?: string): WatchItem {
  const watchState = normalizeWatchState(w.state);
  // 0.7: its incidents are the home monitor's about one of its checks: by key (QA: in any language), else by the
  // rule's name (an older integration).
  const names = watchRuleNames(w.check_names);
  const keys = new Set((w.check_keys ?? []).filter((k): k is string => typeof k === "string" && !!k));
  const own = home.filter((x) => (x.check_key ? keys.has(x.check_key) : !!x.rule_name && names.has(x.rule_name)));
  const incident = pickIncident(own, w, language);
  // A failing watch is red only when WatchFor treats it as critical (its open incident's severity, else WatchFor's for
  // the watch: Home Assistant online, Safety); low batteries, a door left open or backups are warnings → amber.
  const critical = watchIsCritical(w, own);
  let severity: Severity = watchState === "failing" ? (critical ? "problem" : "warning") : watchState === "ok" ? "ok" : "neutral";
  // OK at home but its WatchFor incident still open → needs attention (acknowledge/resolve; the integration polls
  // WatchFor again shortly after a watch turns OK, so this is brief when WatchFor closes it).
  // QA: a watch that can't check (its sensors offline, WatchFor told "sensors gone") stays on its "can't check" line,
  // its incident in Open incidents: never a second row as if it were its alarm.
  const cantNow = (w.cant_check?.length ?? 0) > 0 && watchState !== "failing" && !w.waiting;
  if (severity !== "problem" && incident && !cantNow) severity = "warning";
  // 0.5.0: a sensor gone from Home Assistant always needs someone to decide (also with "notification only").
  if ((severity === "ok" || severity === "neutral") && (w.sensors_gone?.length ?? 0) > 0) severity = "warning";
  return {
    kind: "watches",
    key: `${entryId}:w:${str(w.id)}`,
    id: str(w.id),
    entryId,
    name: language ? watchDisplayName(w, language) : str(w.name) || str(w.id),
    severity,
    status: watchState === "failing" ? "down" : watchState === "ok" ? "up" : "unknown",
    // 0.6.5: the watch's own binary sensor (its more-info, its automations).
    entityId: w.entity_id || null,
    url: null,
    w,
    watchState,
    incident,
    incidentIds: own.map((x) => x.id),
  };
}

export interface FilterOptions {
  entryId?: string | undefined;
  show: ShowKind[];
  tags: string[];
  monitorTypes: string[];
  statusFilter: StatusFilter;
  /** The user's language: built-in checks' and suggested watches' default names in it (0.7.1 QA). */
  language?: string | undefined;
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
    // 0.7: the home's own monitor is Home Assistant online and its checks: Home health, never a monitor tile
    // (WatchFor's Monitors list leaves homes out too).
    const homeMonitor = entry.home?.monitor_id || null;
    if (opts.show.includes("monitors")) {
      for (const m of monitors) {
        if (!m || !m.id || m.id === homeMonitor) continue;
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
      const home = homeIncidents(entry);
      for (const w of entry.watches) if (w && w.id) out.push(watchItem(entry.entry_id, w, home, opts.language));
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
  /** ``neutral``: not checked yet; ``waiting``: the names of watches waiting for a sensor (0.6.4); ``unwatched``: 0.7, not watched from outside (no home). */
  folded: { ok: number; paused: number; neutral: number; waiting: string[]; unwatched: string[]; total: number };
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
  const folded = { ok: 0, paused: 0, neutral: 0, waiting: [] as string[], unwatched: [] as string[], total: 0 };
  if (foldHealthy) {
    for (const i of healthy) {
      const why = notJudged(i);
      if (i.severity === "ok") folded.ok++;
      else if (i.severity === "paused") folded.paused++;
      else if (why === "waiting") folded.waiting.push(i.name);
      else if (why === "unwatched") folded.unwatched.push(i.name);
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
  /** QA 0.7.1: how many watches are still checking (the start's hold): the headline says "Checking" in grey then. */
  checking: number;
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
 * Why an item is neither OK nor failing: a watch waiting for a sensor says so; anything else is waiting for its first
 * check. 0.6.4: "2 waiting for first check" counted a watch waiting for a sensor too. 0.7: "Home Assistant online"
 * without a home isn't checking anything: it is not watched from outside ("unwatched"), never counted as pending.
 */
export function notJudged(i: Item): "waiting" | "pending" | "unwatched" | null {
  if (i.severity !== "neutral") return null;
  if (i.kind === "watches" && i.w.waiting) return "waiting";
  if (i.kind === "watches" && notWatched(i.w)) return "unwatched";
  return "pending";
}

/** "not watched from outside: Home Assistant online" (0.7, no home). */
export function unwatchedLabel(language: string | undefined, names: readonly string[]): string {
  const s = goneStrings(language).pendShort.no_home ?? "";
  return `${s.charAt(0).toLocaleLowerCase(language)}${s.slice(1)}: ${names.length <= 2 ? names.join(", ") : names.length}`;
}

/** "waiting for a sensor: Smoke alarm": the names, or how many beyond two (no plural forms needed). */
export function waitingLabel(language: string | undefined, names: readonly string[]): string {
  const s = goneStrings(language).stateWaiting;
  return `${s.charAt(0).toLocaleLowerCase(language)}${s.slice(1)}: ${names.length <= 2 ? names.join(", ") : names.length}`;
}

/**
 * A server's reason in a few words, one wording for its Needs attention row and the hero's lists (QA 0.7.1: the hero
 * said "qa-ha071-host — Online" for a server listed for its CPU): the reading past its limit ("CPU 97%"), else its
 * status ("Offline").
 */
export function hostReason(i: HostItem, t: Strings, numberLocale?: string, language?: string): string {
  if (i.hottest) {
    const what = i.hottest.what === "cpu" ? t.cpu : i.hottest.what === "ram" ? t.ram : t.disk;
    return `${what} ${formatPercent(i.hottest.pct, numberLocale, language)}`;
  }
  return t.hostStatus[i.status] ?? i.status;
}

export function issueText(i: Item, t: Strings, numberLocale?: string, language?: string, held?: (i: WatchItem) => string | null): string {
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
  if (i.watchState === "failing") {
    // QA (safety): "Water leak: wet when last seen · offline since 07:07", never "Water leak failing".
    const words = held?.(i);
    if (words) return `${i.name}${t.colon}${words}`;
    // 0.7.4: failing as a warning (a low battery) in the row's word ("Device health: warning"), never "failing".
    return i.severity === "warning" ? t.issueWarning(i.name) : t.issueFailing(i.name);
  }
  return itemIncident(i) ? t.issueIncident(i.name) : i.name;
}

export function summarize(
  items: Item[],
  payload: StatusPayload | undefined,
  opts: {
    entryId?: string | undefined;
    tagsOrTypesFiltered: boolean;
    held?: (i: WatchItem) => string | null;
    /** A watch Home health is still checking (overview.ts watchChecking: one rule on every surface). */
    checking?: (i: WatchItem) => boolean;
  },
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
  const unwatched: string[] = [];
  let checking = 0;
  const checked: WfWatch[] = [];
  for (const i of items) {
    if (i.kind === "watches" && opts.checking?.(i)) {
      checking++;
      checked.push(i.w);
    }
    const why = notJudged(i);
    // Waiting for a sensor and not checked yet are named below.
    counts[i.severity]++;
    if (why === "waiting") waiting.push(i.name);
    else if (why === "pending") pending.push(i.name);
    else if (why === "unwatched") unwatched.push(i.name);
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
  const issues = sortedAttention.slice(0, 3).map((i) => issueText(i, t, numberLocale, language, opts.held));
  const moreIssues = Math.max(0, sortedAttention.length - 3);
  const oneLead = counts.problem === 0 && counts.warning === 1 && sortedAttention.length === 1 && issues.length === 1;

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
    // QA: one thing: the thing itself ("Shop: SSL expires in 9 days"), never "1 needs attention".
    headline = oneLead ? issues[0]! : t.needAttention(counts.warning);
  } else {
    const onlyMonitors = kinds.hosts === 0 && kinds.watches === 0;
    if (total === 0) {
      tone = "neutral";
      headline = "";
    } else if (checking) {
      // QA 0.7.1 (one rule during the start hold): a watch still checking (Home Assistant starting, its sensors not
      // back yet, its first check): grey "Checking", never a green "All good", as the panel's hero and Home health.
      // QA batch 10: "Not checked" when all of it waits on a Zigbee bridge away past its grace.
      tone = "neutral";
      headline = checkingWord(checked, t, goneStrings(language)) || t.allGood;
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
    if (unwatched.length) parts.push(unwatchedLabel(language, unwatched));
  }
  if (incidents > 0) headline += `${headline ? " · " : ""}${t.incidentsOpen(incidents, acked)}`;
  return {
    tone,
    headline,
    detail: parts.join(" · "),
    // Named in the headline already: not again under it.
    issues: oneLead ? [] : issues,
    moreIssues,
    incidents,
    acked,
    counts,
    checking,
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
