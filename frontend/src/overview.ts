/* Shared derived data for the dashboard panels: computed once per data push and reused by every panel. */

import { notWatched } from "./access";
import { collectExpiries, collectUnreportedExpiries, isAliveWatch, monitorGroup, watchDetails, withSeverity, type Expiry, type UnreportedExpiry, type WatchDetails } from "./groups";
import { hostOf, withoutRepeatedCertificates, type CertItem } from "./hero-words";
import type { Strings } from "./i18n";
import { toMillis } from "./format";
import { collectItems, isCritical, itemIncident, needsAttention, newestUpdate, summarize, type Item, type Summary, type WatchItem } from "./model";
import { buildIndex, matchingItemKeys, parseQuery, type Query, type SearchDoc } from "./search";
import type { StatusPayload, WfEntry } from "./types";
import type { KpiFilter } from "./viewstate";
import { cantCheck, cantCheckItems, cantTone } from "./cant-check";
import { hostViewOf } from "./host";
import { stillChecking } from "./pending";
import { homeIncidentLead, type IncidentLead } from "./incident-lead";

/** One open WatchFor incident, tied to the dashboard item it is about (if that item is shown). */
export interface IncidentRow {
  key: string;
  id: string | number;
  entryId: string;
  /** What it is shown as: the card's words for a home check it knows by key (`lead`), else WatchFor's title. */
  title: string;
  /** 0.7.3: WatchFor's own title (its rule's name), for the "Open in WatchFor" link's tooltip. */
  wfTitle: string;
  /** 0.7.3: where `title` came from when it isn't WatchFor's: the check's label, or its reason (times still raw). */
  lead?: IncidentLead["from"] | null;
  acknowledged: boolean;
  startedAt: string | number | null;
  severity: string | null;
  url: string | null;
  reason: string | null;
  monitorName: string | null;
  /** 0.7: on the home's own monitor (its name, e.g. "Home"), and its rule's name: "Home · Water leak". */
  home?: string | null;
  rule?: string | null;
  /** QA 0.7.1 (P3-8): the key of the home's check it is about ("batteries_low"), as WatchFor sends it. */
  checkKey?: string | null;
  /** The watch (its rule's name, on the home's monitor) or monitor the incident belongs to (null when it isn't on the dashboard). */
  source: Item | null;
}

export interface Base {
  items: Item[];
  /** The organizations in scope (their extras feed the all-clear card). */
  entries: WfEntry[];
  details: Map<string, WatchDetails | null>;
  expiries: Expiry[];
  /** QA batch 8: certificate and domain monitors with no expiry yet (listed as "No report yet"). */
  unreported: UnreportedExpiry[];
  incidents: IncidentRow[];
  /** Expiries still being read by the integration (after a restart they fill in over a few polls). */
  expiryPending: number;
  summary: Summary;
  orgName: string | null;
  orgUrl: string | null;
  updatedAt: string | number | null;
  docs(): SearchDoc[];
}

const cache = new WeakMap<StatusPayload, Map<string, Base>>();

export function baseFor(
  payload: StatusPayload | undefined,
  scope: { entryId?: string | undefined; tags: string[] },
  t: Strings,
  numLocale: string | undefined,
  lang: string,
): Base | null {
  if (!payload) return null;
  const key = `${scope.entryId ?? ""}|${scope.tags.join(",")}|${t.lang}|${lang}|${numLocale ?? ""}`;
  let byScope = cache.get(payload);
  const hit = byScope?.get(key);
  if (hit) return hit;
  const items = collectItems(payload, {
    entryId: scope.entryId,
    show: ["monitors", "hosts", "watches"],
    tags: scope.tags,
    monitorTypes: [],
    statusFilter: "all",
    language: lang,
  });
  const now = Date.now();
  const details = new Map<string, WatchDetails | null>();
  // QA 0.7.1: its counts in WatchFor's severity ("1 needs attention" for a warning, "1 problem" only when critical).
  for (const i of items) if (i.kind === "watches") details.set(i.key, withSeverity(watchDetails(i.w, now), i.severity === "problem"));
  const entries = (payload.entries ?? []).filter((e) => !scope.entryId || e.entry_id === scope.entryId);
  const org = entries.length === 1 ? entries[0]?.organization : undefined;
  let docs: SearchDoc[] | null = null;
  const expiries = collectExpiries(payload, scope);
  const base: Base = {
    items,
    entries,
    details,
    expiries,
    unreported: collectUnreportedExpiries(payload, scope, expiries),
    incidents: collectIncidents(payload, items, scope.entryId, lang),
    expiryPending: entries.reduce((n, e) => n + (e.expiry_pending ?? 0), 0),
    summary: summarize(items, payload, { entryId: scope.entryId, tagsOrTypesFiltered: scope.tags.length > 0, checking: (i) => watchChecking(i, now) }, t, numLocale, lang),
    orgName: org?.name ?? null,
    orgUrl: entries[0]?.organization?.dashboard_url ?? null,
    updatedAt: newestUpdate(payload, scope.entryId),
    docs: () => (docs ??= buildIndex(items, details, (g) => t.group[g] ?? g)),
  };
  if (!byScope) {
    byScope = new Map();
    cache.set(payload, byScope);
  }
  byScope.set(key, base);
  return base;
}

/** "Expiring soon": within 30 days (inclusive), the same window WatchFor uses. */
export const EXPIRING_DAYS = 30;
export const isExpiringSoon = (days: number): boolean => days <= EXPIRING_DAYS;

/** Open incidents: the integration's list (every open incident), else the incidents items carry. */
/** Whether the check behind an item is still failing right now (decides the Resolve warning). */
export function stillFailing(i: Item): boolean {
  if (i.kind === "monitors") return i.status === "down" || i.status === "degraded";
  if (i.kind === "hosts") return i.status === "down";
  return i.watchState === "failing";
}

/** The open incidents of one item (a monitor can have several, one per alert rule). */
export interface ItemIncidents {
  count: number;
  ackedCount: number;
  /** True only when every one of them is acknowledged. */
  acked: boolean;
  title: string | null;
  /** 0.7.3 review: WatchFor's title and when it started, so the chip's tooltip dates its times as its row does. */
  wfTitle?: string | null;
  startedAt?: string | number | null;
  /** The incident an Acknowledge button acts on: the newest one nobody acknowledged. */
  ackTarget: string | number | null;
  /** The single open incident's id (Resolve on a row is offered only when there is exactly one). */
  target: string | number | null;
  /** An unacknowledged one is critical (red); otherwise warnings only (amber). */
  critical: boolean;
  /**
   * 0.7.3 (owner): the one its "Incident open" chip shows in Open incidents (the newest nobody acknowledged, else the
   * first), or null when it isn't listed there (an incident only on the item: its chip opens its details). 0.7.4: by
   * its row's key (its entry and its number, as `data-inc` says it): two entries on different WatchFor servers can
   * have the same incident number.
   */
  show: string | null;
}

/** Red or amber from an incident's severity: missing or "critical" is red, anything else amber (see model.ts). */
export { isCritical };

export function itemIncidents(base: Pick<Base, "incidents">, i: Item): ItemIncidents | null {
  const rows = base.incidents.filter((r) => r.source?.key === i.key);
  if (!rows.length) {
    const inc = itemIncident(i);
    if (!inc) return null;
    const acked = !!inc.acknowledged;
    return { count: 1, ackedCount: acked ? 1 : 0, acked, title: inc.title ?? null, wfTitle: inc.wf_title ?? null, startedAt: inc.started_at ?? null, ackTarget: acked ? null : inc.id, target: inc.id, critical: !acked && isCritical(inc.severity), show: null };
  }
  const open = rows.find((r) => !r.acknowledged) ?? null;
  const ackedCount = rows.filter((r) => r.acknowledged).length;
  return {
    count: rows.length,
    ackedCount,
    acked: !open,
    title: (open ?? rows[0]!).title,
    wfTitle: (open ?? rows[0]!).wfTitle,
    startedAt: (open ?? rows[0]!).startedAt,
    ackTarget: open?.id ?? null,
    target: rows.length === 1 ? rows[0]!.id : null,
    critical: rows.some((r) => !r.acknowledged && isCritical(r.severity)),
    show: (open ?? rows[0]!).key,
  };
}

/**
 * 0.7.3 (owner, variant A1): an open critical incident on it, acknowledged or not: a problem the hero counts (the
 * dot says whether someone is on it).
 */
export function hasCriticalIncident(base: Pick<Base, "incidents">, i: Item): boolean {
  const rows = base.incidents.filter((r) => r.source?.key === i.key);
  if (rows.length) return rows.some((r) => isCritical(r.severity));
  const inc = itemIncident(i);
  return !!inc && isCritical(inc.severity);
}

export function collectIncidents(payload: StatusPayload, items: Item[], entryId?: string, lang = "en"): IncidentRow[] {
  const byMonitor = new Map<string, Item>();
  // 0.7: a watch's incidents are on the home's monitor, found by rule name.
  const byIncident = new Map<string, Item>();
  for (const i of items) {
    if (i.kind === "monitors") byMonitor.set(`${i.entryId}|${i.id}`, i);
    if (i.kind === "watches") for (const id of i.incidentIds ?? []) byIncident.set(`${i.entryId}|${id}`, i);
  }
  const rows: IncidentRow[] = [];
  const seen = new Set<string>();
  for (const e of payload.entries ?? []) {
    if (entryId && e.entry_id !== entryId) continue;
    for (const x of e.incidents ?? []) {
      if (!x || x.id === undefined || x.id === null) continue;
      const key = `${e.entry_id}|${x.id}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const onHome = !!x.monitor_id && x.monitor_id === e.home?.monitor_id;
      const source = byIncident.get(key) ?? (x.monitor_id && !onHome ? (byMonitor.get(`${e.entry_id}|${x.monitor_id}`) ?? null) : null);
      const wfTitle = x.title || x.monitor_name || String(x.id);
      // 0.7.3: one of its watch's checks, known by key: the card's words, in its language (incident-lead.ts).
      const lead = onHome && source?.kind === "watches" ? homeIncidentLead(source.w, x.check_key, x.reason, lang, x.home_words, x) : null;
      rows.push({
        key,
        id: x.id,
        entryId: e.entry_id,
        title: lead?.text ?? wfTitle,
        wfTitle,
        lead: lead?.from ?? null,
        acknowledged: !!x.acknowledged,
        startedAt: x.started_at ?? null,
        severity: x.severity ?? null,
        url: x.url ?? null,
        // 0.7.3 QA: a deadline's incident: what it missed in the card's words (incident-lead.ts), never Home Assistant's.
        reason: x.missed_time && lead?.from === "reason" ? lead.text : (x.reason ?? null),
        monitorName: x.monitor_name ?? null,
        ...(onHome ? { home: x.monitor_name ?? null, rule: x.rule_name ?? null, checkKey: x.check_key ?? null } : {}),
        source,
      });
    }
  }
  // Older integrations: only the incidents on monitors in the payload.
  for (const i of items) {
    const inc = itemIncident(i);
    if (!inc) continue;
    const key = `${i.entryId}|${inc.id}`;
    if (seen.has(key)) continue;
    seen.add(key);
    rows.push({
      key,
      id: inc.id,
      entryId: i.entryId,
      title: inc.title || i.name,
      wfTitle: inc.wf_title || inc.title || i.name,
      acknowledged: !!inc.acknowledged,
      startedAt: inc.started_at ?? null,
      severity: inc.severity ?? null,
      url: inc.url ?? i.url,
      reason: null,
      monitorName: i.name,
      source: i,
    });
  }
  const started = (r: IncidentRow) => toMillis(r.startedAt) ?? 0;
  return rows.sort((a, b) => Number(a.acknowledged) - Number(b.acknowledged) || started(b) - started(a));
}

/** Which item a KPI tile selects: the whole domain behind the tile, problems or not. */
export function kpiMatch(i: Item, f: KpiFilter, incidentKeys: Set<string>): boolean {
  switch (f) {
    case "ha":
      return i.kind === "watches" && isAliveWatch(i.w);
    case "health":
      return i.kind === "watches";
    case "monitors":
      return i.kind === "monitors";
    case "hosts":
      return i.kind === "hosts";
    case "incidents":
      return incidentKeys.has(i.key);
    case "expiring":
      return false;
  }
}

export type PanelId = "attention" | "incidents" | "watches" | "monitors" | "hosts" | "certificates";

/** The panels a KPI filter keeps on screen; every other panel is hidden (not shown empty). */
export const FILTER_PANELS: Record<KpiFilter, readonly PanelId[]> = {
  ha: ["watches"],
  health: ["attention", "watches"],
  monitors: ["attention", "monitors"],
  hosts: ["attention", "hosts"],
  // 0.7.5: Needs attention lists the open incidents (only them under this tile).
  incidents: ["incidents", "attention"],
  expiring: ["certificates"],
};

/** Whether a panel belongs on screen under the current KPI filter. */
export function panelInFilter(panel: PanelId, filter: KpiFilter | null): boolean {
  return !filter || FILTER_PANELS[filter].includes(panel);
}

export type PulseState = "problem" | "warning" | "acked" | "ok" | "none";

/**
 * The headline's live status, with WatchFor's dashboard rules: red = something is wrong and nobody
 * acknowledged it; amber = a warning (pinging), or a certificate/domain expiring within 30 days (calm);
 * blue = every open incident is acknowledged and nothing else needs a person; green = all clear;
 * grey = nothing to show or no connection.
 * `ping` (two rings) while something is firing, a slow beat when calm.
 */
export function pulseState(base: Base, available = true): { state: PulseState; ping: boolean } {
  if (!available || !base.items.length) return { state: "none", ping: false };
  let problem = false;
  let warning = false;
  for (const i of base.items) {
    if (i.severity !== "problem" && i.severity !== "warning") continue;
    const inc = itemIncidents(base, i);
    if (inc?.acked) continue;
    // A certificate getting close is a calm amber (below), not something firing.
    if (i.kind === "monitors" && i.severity === "warning" && i.status === "up" && !inc && i.sslWarn) continue;
    if (i.severity === "problem") problem = true;
    else warning = true;
  }
  for (const r of base.incidents) {
    if (r.acknowledged) continue;
    if (isCritical(r.severity)) problem = true;
    else warning = true;
  }
  if (problem) return { state: "problem", ping: true };
  if (warning) return { state: "warning", ping: true };
  if (base.expiries.some((e) => isExpiringSoon(e.days))) return { state: "warning", ping: false };
  if (base.incidents.length) return { state: "acked", ping: false };
  const running = base.items.some((i) => i.severity !== "paused");
  return running ? { state: "ok", ping: false } : { state: "none", ping: false };
}

/** 0.7.1: what is coming up (a certificate or domain expiring within 30 days): the hero's calm amber, in words. */
export function soonExpiries(base: Pick<Base, "expiries">): Expiry[] {
  return base.expiries.filter((e) => isExpiringSoon(e.days));
}

export interface HeroFacts {
  /** The connection works (else a grey dot). */
  available: boolean;
  /** A crossed host limit. */
  host: boolean;
  /** The watches that can't check. */
  cant: readonly WatchItem[];
  /** WatchFor watches this home (not "no home", not waiting for a slot). */
  watched: boolean;
  /**
   * QA 0.7.1 (a fresh install, a restart): how many watches Home health is still checking (``HomeHealth.checking``:
   * Home Assistant starting, their sensors not back yet, their first check). Never "All good" then, never green: the
   * hero says what the tile says.
   */
  pending?: number;
  /** QA 0.7.1: the host check can't read (``hostCantRead``): it can't check, as a watch outside Safety (grey). */
  hostCant?: boolean;
}

/**
 * The hero's dot: the dashboard's pulse, then amber for a crossed host limit, a watch that can't check, or a
 * home WatchFor isn't watching (never a green "All good" then).
 */
export function heroDot(base: Base, f: HeroFacts): { state: PulseState; ping: boolean } {
  const pulse = pulseState(base, f.available);
  const host = f.host && (pulse.state === "ok" || pulse.state === "none" || pulse.state === "acked") ? { state: "warning" as const, ping: true } : pulse;
  const cant =
    (f.cant.length || f.hostCant) && (host.state === "ok" || host.state === "none")
      ? { state: cantTone(f.cant) === "warning" ? ("warning" as const) : ("none" as const), ping: false }
      : host;
  const watched = !f.watched && (cant.state === "ok" || cant.state === "none") ? { state: "warning" as const, ping: false } : cant;
  return f.pending && watched.state === "ok" ? { state: "none", ping: false } : watched;
}

/**
 * 0.7.1: the hero says "All good" only when nothing needs attention, can't check, crossed a limit, is open or coming
 * up, and WatchFor watches the home. Then its dot is never amber or red (the dot and the words never disagree).
 */
export function heroAllGood(base: Base, f: Omit<HeroFacts, "available">): boolean {
  return (
    f.watched &&
    !f.host &&
    !f.cant.length &&
    !f.hostCant &&
    !f.pending &&
    !base.items.some(needsAttention) &&
    !base.incidents.length &&
    !soonExpiries(base).length
  );
}

export interface Visible {
  q: Query;
  /** null = everything visible. */
  keys: Set<string> | null;
  active: boolean;
}

const visCache = new WeakMap<Base, Map<string, Visible>>();

export function visibleFor(base: Base, query: string, filter: KpiFilter | null): Visible {
  const k = `${filter ?? ""}|${query}`;
  let m = visCache.get(base);
  const hit = m?.get(k);
  if (hit) return hit;
  const q = parseQuery(query);
  let keys = matchingItemKeys(q.empty ? [] : base.docs(), q);
  if (filter) {
    const withIncident = new Set(base.incidents.filter((r) => r.source).map((r) => r.source!.key));
    const f = new Set(base.items.filter((i) => kpiMatch(i, filter, withIncident)).map((i) => i.key));
    keys = keys ? new Set([...keys].filter((x) => f.has(x))) : f;
  }
  const v: Visible = { q, keys, active: !!keys };
  if (!m) {
    m = new Map();
    visCache.set(base, m);
  }
  if (m.size > 20) m.clear();
  m.set(k, v);
  return v;
}

export interface HomeHealth {
  ok: number;
  failing: number;
  total: number;
  /** 0.7: watches that can't check (their sensors unavailable for a while), Safety ones first; how many are Safety. */
  cantCheck: string[];
  cantSafety: number;
  /**
   * 0.7: the host check as WatchFor counts it (ok, problem, paused, unknown: can't read), or null when it isn't one of
   * the home's checks. QA 0.7.1: "checking" before its first reading (not judged yet: grey, never green); "unknown"
   * counts as can't check (``hostCantRead``: grey, never green).
   */
  host: string | null;
  /** The first failing watch, preferring one that isn't "Home Assistant online". */
  worst: Item | null;
  /** Failing watches WatchFor treats as critical (red); the rest are warnings (amber). */
  critical: number;
  /** Neither OK nor failing, by why (their names, so the counts say which): not checked yet, waiting for a sensor. */
  pending: string[];
  waiting: string[];
  /**
   * QA 0.7.1: of ``pending``, the watches Home health is still checking (the start's hold, the first check, sensors not
   * back yet). With the host's first reading (``host === "checking"``) the one signal the hero, the Home health tile
   * and header and Needs attention read: see ``checkingCount``.
   */
  checking: string[];
}

/**
 * QA 0.7.1 (one rule during the start hold): how many of Home health's checks aren't judged yet and soon will be (its
 * watches still checking, the host before its first reading). While any is, the hero, the Home health tile and header
 * and Needs attention are grey and say "checking", never green or "All clear"; worse (red, amber) still wins.
 */
export function checkingCount(h: HomeHealth): number {
  return h.checking.length + (h.host === "checking" ? 1 : 0);
}

/**
 * The single source for "Home health" counts: the KPI tile and the Home health panel both use it, so they can't
 * disagree. Every watch counts — "Home Assistant online" too: the panel shows it and the KPI filter selects it.
 */
export function homeHealth(items: readonly Item[], opts: { now?: number; host?: { status: string; first?: boolean } | null } = {}): HomeHealth {
  const h: HomeHealth = { ok: 0, failing: 0, critical: 0, total: 0, worst: null, pending: [], waiting: [], checking: [], cantCheck: [], cantSafety: 0, host: null };
  const now = opts.now ?? Date.now();
  for (const i of cantCheckItems(items, now)) {
    h.cantCheck.push(i.name);
    if (i.w.safety) h.cantSafety++;
  }
  for (const i of items) {
    if (i.kind !== "watches") continue;
    // 0.7: "Home Assistant online" without a home checks nothing: neither OK nor waiting (its tile says so).
    if (notWatched(i.w)) continue;
    h.total++;
    // Can't check: never OK (what WatchFor was told last may still say so), never "waiting for first check".
    if (cantCheck(i.w, now)) continue;
    if (i.watchState === "failing") {
      h.failing++;
      if (i.severity === "problem") h.critical++;
      const worst = h.worst as Extract<Item, { kind: "watches" }> | null;
      if (!worst || (isAliveWatch(worst.w) && !isAliveWatch(i.w))) h.worst = i;
    } else if (i.watchState === "ok") h.ok++;
    else if (i.w.waiting) h.waiting.push(i.name);
    else {
      h.pending.push(i.name);
      if (watchChecking(i, now)) h.checking.push(i.name);
    }
  }
  // 0.7: the host is one of the home's checks when WatchFor gets it as one (as WatchFor counts it).
  if (opts.host) {
    h.total++;
    const s = opts.host.status;
    h.host = s === "ok" || s === "problem" || s === "paused" ? s : opts.host.first ? "checking" : "unknown";
    if (h.host === "ok") h.ok++;
    else if (h.host === "problem") h.failing++;
  }
  return h;
}

/**
 * QA 0.7.1: the host check can't read (an error, access refused): it can't check. Never green, never "All good": grey
 * like a watch that can't check outside Safety (the host is a system check), and it says "can't read".
 */
export function hostCantRead(h: Pick<HomeHealth, "host">): boolean {
  return h.host === "unknown";
}

/**
 * QA 0.7.1 (one rule during the start hold, on every surface: the hero, Home health, Needs attention, the status card):
 * a watch Home health is still checking: not judged yet and soon will be (``stillChecking``: Home Assistant starting,
 * its first check, its sensors not back yet, a grace), never one that can't check, isn't watched from outside or waits
 * for a sensor.
 */
export function watchChecking(i: Item, now: number): i is WatchItem {
  return i.kind === "watches" && i.watchState !== "failing" && i.watchState !== "ok" && !notWatched(i.w) && !cantCheck(i.w, now) && stillChecking(i.w);
}

/** The host check, when Home health counts it (the integration reports it to WatchFor as one of the home's checks). */
export function hostCheckOf(entries: readonly WfEntry[]): { status: string; first: boolean } | null {
  const v = hostViewOf(entries);
  if (!v || v.host.check !== true) return null;
  // QA 0.7.1: no reading yet and nothing stops one (just set up, Home Assistant just started): its first reading.
  const first = v.enabled && v.status !== "ok" && v.status !== "problem" && !v.host.unavailable && !v.host.reading;
  return { status: v.status, first };
}

export interface Kpis {
  ha: { state: "ok" | "failing" | "unknown" | "none"; item: Item | null };
  health: HomeHealth;
  /** ``pending``: the names of monitors not checked yet (neither up nor down). */
  monitors: { up: number; down: number; warn: number; paused: number; total: number; pending: string[] };
  /** ``warn``: online but over a limit or degraded (0.7.1: the Servers tile and header turn amber). */
  hosts: { online: number; offline: number; warn: number; total: number };
  incidents: { open: number; acked: number };
  expiring: Expiry | null;
}

/**
 * A monitor's certificate as part of what needs attention (null: not that). A dedicated certificate monitor with its
 * own incident, or down, is never folded into another: it keeps its own row and its own count.
 */
export function certOf(base: Pick<Base, "incidents">, i: Item): CertItem | null {
  if (i.kind !== "monitors" || !i.sslWarn || typeof i.m.ssl_days_left !== "number") return null;
  const dedicated = monitorGroup(i.m.type) === "certs";
  if (dedicated && (i.severity !== "warning" || !!itemIncidents(base, i))) return null;
  return { key: i.key, dedicated, host: hostOf(i.m.target) || null, days: i.m.ssl_days_left };
}

/**
 * QA: one certificate counts once everywhere (hero, Needs attention and its badge, the Monitors tile): the keys of the
 * certificate monitors whose certificate another monitor already names ("Shop — certificate expires in 9 days").
 */
export function repeatedKeys(base: Pick<Base, "items" | "incidents">): Set<string> {
  const attention = base.items.filter((i) => i.severity === "problem" || i.severity === "warning");
  const kept = new Set(withoutRepeatedCertificates(attention, (i) => certOf(base, i)));
  return new Set(attention.filter((i) => !kept.has(i)).map((i) => i.key));
}

/**
 * 0.7.1: the certificate monitors folded into this item's row (its certificate is theirs), so the row can show them
 * ("Its certificate monitor: … — 9 days left") with their own dialog one click away.
 */
export function foldedInto(base: Pick<Base, "items" | "incidents">, item: Item): Item[] {
  const own = certOf(base, item);
  if (!own || own.dedicated) return [];
  const repeated = repeatedKeys(base);
  return base.items.filter((i) => {
    if (!repeated.has(i.key)) return false;
    const c = certOf(base, i);
    return !!c && c.host === own.host && c.days === own.days;
  });
}

export function computeKpis(base: Base): Kpis {
  const k: Kpis = {
    ha: { state: "none", item: null },
    health: homeHealth(base.items, { now: Date.now(), host: hostCheckOf(base.entries) }),
    monitors: { up: 0, down: 0, warn: 0, paused: 0, total: 0, pending: [] },
    hosts: { online: 0, offline: 0, warn: 0, total: 0 },
    incidents: { open: base.summary.incidents, acked: base.summary.acked },
    expiring: base.expiries.find((e) => isExpiringSoon(e.days)) ?? null,
  };
  const repeated = repeatedKeys(base);
  for (const i of base.items) {
    if (i.kind === "watches") {
      if (isAliveWatch(i.w)) {
        k.ha = { state: i.watchState === "ok" ? "ok" : i.watchState === "failing" ? "failing" : "unknown", item: i };
      }
    } else if (i.kind === "monitors") {
      k.monitors.total++;
      if (i.severity === "problem") k.monitors.down++;
      // Its certificate is the site's: counted once, with the site (as the hero and Needs attention say it).
      else if (i.severity === "warning") k.monitors.warn += repeated.has(i.key) ? 0 : 1;
      else if (i.severity === "paused") k.monitors.paused++;
      else if (i.severity === "ok") k.monitors.up++;
      else k.monitors.pending.push(i.name);
    } else {
      k.hosts.total++;
      if (i.status === "down") k.hosts.offline++;
      else if (i.status === "up" || i.status === "degraded") {
        k.hosts.online++;
        if (i.severity === "warning") k.hosts.warn++;
      }
    }
  }
  return k;
}
