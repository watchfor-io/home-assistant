/* Shared derived data for the dashboard panels: computed once per data push and reused by every panel. */

import { collectExpiries, isAliveWatch, watchDetails, type Expiry, type WatchDetails } from "./groups";
import type { Strings } from "./i18n";
import { collectItems, itemIncident, newestUpdate, summarize, type Item, type Summary } from "./model";
import { buildIndex, matchingItemKeys, parseQuery, type Query, type SearchDoc } from "./search";
import type { StatusPayload } from "./types";
import type { KpiFilter } from "./viewstate";

export interface Base {
  items: Item[];
  details: Map<string, WatchDetails | null>;
  expiries: Expiry[];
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
  const key = `${scope.entryId ?? ""}|${scope.tags.join(",")}|${t.lang}|${numLocale ?? ""}`;
  let byScope = cache.get(payload);
  const hit = byScope?.get(key);
  if (hit) return hit;
  const items = collectItems(payload, {
    entryId: scope.entryId,
    show: ["monitors", "hosts", "watches"],
    tags: scope.tags,
    monitorTypes: [],
    statusFilter: "all",
  });
  const now = Date.now();
  const details = new Map<string, WatchDetails | null>();
  for (const i of items) if (i.kind === "watches") details.set(i.key, watchDetails(i.w, now));
  const entries = (payload.entries ?? []).filter((e) => !scope.entryId || e.entry_id === scope.entryId);
  const org = entries.length === 1 ? entries[0]?.organization : undefined;
  let docs: SearchDoc[] | null = null;
  const base: Base = {
    items,
    details,
    expiries: collectExpiries(payload, scope),
    summary: summarize(items, payload, { entryId: scope.entryId, tagsOrTypesFiltered: scope.tags.length > 0 }, t, numLocale, lang),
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

export const EXPIRING_DAYS = 30;

export function kpiMatch(i: Item, f: KpiFilter, expiringMonitors: Set<string>): boolean {
  switch (f) {
    case "ha":
      return i.kind === "watches" && isAliveWatch(i.w);
    case "health":
      return i.kind === "watches";
    case "monitors":
      return i.kind === "monitors" && (i.severity === "problem" || i.severity === "warning");
    case "hosts":
      return i.kind === "hosts";
    case "incidents":
      return !!itemIncident(i);
    case "expiring":
      return i.kind === "monitors" && expiringMonitors.has(i.id);
  }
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
    const soon = new Set(base.expiries.filter((e) => e.days < EXPIRING_DAYS && e.monitorId).map((e) => e.monitorId!));
    const f = new Set(base.items.filter((i) => kpiMatch(i, filter, soon)).map((i) => i.key));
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
  /** The first failing watch, preferring one that isn't "Home Assistant online". */
  worst: Item | null;
}

/**
 * The single source for "Home health" counts: the KPI tile and the Home health panel both use it, so they can't
 * disagree. Every watch counts — "Home Assistant online" too: the panel shows it and the KPI filter selects it.
 */
export function homeHealth(items: readonly Item[]): HomeHealth {
  const h: HomeHealth = { ok: 0, failing: 0, total: 0, worst: null };
  for (const i of items) {
    if (i.kind !== "watches") continue;
    h.total++;
    if (i.watchState === "failing") {
      h.failing++;
      const worst = h.worst as Extract<Item, { kind: "watches" }> | null;
      if (!worst || (isAliveWatch(worst.w) && !isAliveWatch(i.w))) h.worst = i;
    } else if (i.watchState === "ok") h.ok++;
  }
  return h;
}

export interface Kpis {
  ha: { state: "ok" | "failing" | "unknown" | "none"; item: Item | null };
  health: HomeHealth;
  monitors: { up: number; down: number; warn: number; paused: number; total: number };
  hosts: { online: number; offline: number; total: number };
  incidents: { open: number; acked: number };
  expiring: Expiry | null;
}

export function computeKpis(base: Base): Kpis {
  const k: Kpis = {
    ha: { state: "none", item: null },
    health: homeHealth(base.items),
    monitors: { up: 0, down: 0, warn: 0, paused: 0, total: 0 },
    hosts: { online: 0, offline: 0, total: 0 },
    incidents: { open: base.summary.incidents, acked: base.summary.acked },
    expiring: base.expiries.find((e) => e.days < EXPIRING_DAYS) ?? null,
  };
  for (const i of base.items) {
    if (i.kind === "watches") {
      if (isAliveWatch(i.w)) {
        k.ha = { state: i.watchState === "ok" ? "ok" : i.watchState === "failing" ? "failing" : "unknown", item: i };
      }
    } else if (i.kind === "monitors") {
      k.monitors.total++;
      if (i.severity === "problem") k.monitors.down++;
      else if (i.severity === "warning") k.monitors.warn++;
      else if (i.severity === "paused") k.monitors.paused++;
      else if (i.severity === "ok") k.monitors.up++;
    } else {
      k.hosts.total++;
      if (i.status === "down") k.hosts.offline++;
      else if (i.status === "up" || i.status === "degraded") k.hosts.online++;
    }
  }
  return k;
}
