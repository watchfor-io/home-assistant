/*
 * Smart search over monitors, servers, watches and the HA devices behind them.
 * Query language (EN + LT words): free text (all words must match), status words ("down", "neveikia", "incident"),
 * comparisons ("ssl<14", "domain < 30", "rt>500", "uptime<99.9", "cpu>80"), "tag:x", "type:http", "is:paused".
 * Pure and fast: the index is built once per data push; matching is substring tests on lower-cased strings.
 */

import { monitorGroup, type DetailItem, type WatchDetails } from "./groups";
import { itemIncident, type Item, type Severity } from "./model";

export type StatusWord = "problem" | "warning" | "ok" | "paused" | "neutral" | "incident" | "acked" | "attention";

const STATUS_WORDS: Record<string, StatusWord> = {
  down: "problem",
  offline: "problem",
  failing: "problem",
  failed: "problem",
  error: "problem",
  neveikia: "problem",
  atsijungęs: "problem",
  problem: "attention",
  problems: "attention",
  problema: "attention",
  problemos: "attention",
  attention: "attention",
  dėmesio: "attention",
  degraded: "warning",
  slow: "warning",
  warning: "warning",
  sutrikęs: "warning",
  lėtas: "warning",
  up: "ok",
  online: "ok",
  ok: "ok",
  healthy: "ok",
  veikia: "ok",
  gerai: "ok",
  paused: "paused",
  maintenance: "paused",
  pristabdytas: "paused",
  priežiūra: "paused",
  pending: "neutral",
  unknown: "neutral",
  laukia: "neutral",
  incident: "incident",
  incidents: "incident",
  incidentas: "incident",
  incidentai: "incident",
  acknowledged: "acked",
  acked: "acked",
  patvirtintas: "acked",
  perimtas: "acked",
  perimti: "acked",
};

export type CmpField = "ssl" | "domain" | "rt" | "uptime" | "cpu" | "ram" | "disk";
const CMP_FIELDS: Record<string, CmpField> = {
  ssl: "ssl",
  cert: "ssl",
  certificate: "ssl",
  sertifikatas: "ssl",
  domain: "domain",
  domenas: "domain",
  rt: "rt",
  ms: "rt",
  response: "rt",
  uptime: "uptime",
  veikimas: "uptime",
  cpu: "cpu",
  ram: "ram",
  mem: "ram",
  disk: "disk",
  diskas: "disk",
};

export interface Comparison {
  field: CmpField;
  op: "<" | ">" | "<=" | ">=" | "=";
  value: number;
}

export interface Query {
  raw: string;
  words: string[];
  status: StatusWord[];
  cmp: Comparison[];
  tags: string[];
  types: string[];
  empty: boolean;
}

export function parseQuery(input: string): Query {
  const raw = input.trim();
  const norm = raw.toLowerCase().replace(/\s*(<=|>=|<|>|=)\s*/g, "$1");
  const q: Query = { raw, words: [], status: [], cmp: [], tags: [], types: [], empty: true };
  for (const tok of norm.split(/\s+/).filter(Boolean)) {
    const c = /^([a-zė]+)(<=|>=|<|>|=)(\d+(?:[.,]\d+)?)$/.exec(tok);
    if (c && CMP_FIELDS[c[1]!]) {
      q.cmp.push({ field: CMP_FIELDS[c[1]!]!, op: c[2] as Comparison["op"], value: Number(c[3]!.replace(",", ".")) });
      continue;
    }
    if (tok.startsWith("tag:") && tok.length > 4) {
      q.tags.push(tok.slice(4));
      continue;
    }
    if (tok.startsWith("type:") && tok.length > 5) {
      q.types.push(tok.slice(5));
      continue;
    }
    const word = tok.startsWith("is:") ? tok.slice(3) : tok;
    const st = STATUS_WORDS[word];
    if (st) {
      q.status.push(st);
      continue;
    }
    q.words.push(tok);
  }
  q.empty = !q.words.length && !q.status.length && !q.cmp.length && !q.tags.length && !q.types.length;
  return q;
}

export interface SearchDoc {
  key: string;
  item: Item;
  /** An HA device behind a watch (search result that opens more-info). */
  device?: DetailItem;
  name: string;
  nameLc: string;
  hay: string;
  severity: Severity;
  incident: boolean;
  acked: boolean;
  tags: string[];
  type: string;
  nums: Partial<Record<CmpField, number>>;
}

function num(v: unknown): number | undefined {
  return typeof v === "number" && Number.isFinite(v) ? v : undefined;
}

/** Build the search index for the items on screen (call once per data push). */
export function buildIndex(items: Item[], details: Map<string, WatchDetails | null>, groupNames: (g: string) => string): SearchDoc[] {
  const docs: SearchDoc[] = [];
  for (const i of items) {
    const inc = itemIncident(i);
    const base = {
      item: i,
      severity: i.severity,
      incident: !!inc,
      acked: !!inc?.acknowledged,
    };
    if (i.kind === "monitors") {
      const m = i.m;
      const type = String(m.type ?? "").toLowerCase();
      const tags = (m.tags ?? []).map((x) => String(x).toLowerCase());
      docs.push({
        ...base,
        key: i.key,
        name: i.name,
        nameLc: i.name.toLowerCase(),
        hay: [i.name, m.target, type, groupNames(monitorGroup(type)), ...tags, inc?.title].filter(Boolean).join(" ").toLowerCase(),
        tags,
        type,
        nums: { ssl: num(m.ssl_days_left), domain: num(m.domain_days_left), rt: num(m.response_time_ms), uptime: num(m.uptime_pct_30d) },
      });
    } else if (i.kind === "hosts") {
      docs.push({
        ...base,
        key: i.key,
        name: i.name,
        nameLc: i.name.toLowerCase(),
        hay: `${i.name} server host serveris ${i.h.status ?? ""}`.toLowerCase(),
        tags: [],
        type: "host",
        nums: { cpu: num(i.h.cpu_pct), ram: num(i.h.mem_pct), disk: num(i.h.disk_pct) },
      });
    } else {
      const d = details.get(i.key) ?? null;
      const deviceNames = d ? d.items.map((x) => x.name).join(" ") : "";
      docs.push({
        ...base,
        key: i.key,
        name: i.name,
        nameLc: i.name.toLowerCase(),
        hay: [i.name, "watch patikra home assistant", i.w.reason, deviceNames, inc?.title].filter(Boolean).join(" ").toLowerCase(),
        tags: [],
        type: "watch",
        nums: {},
      });
      // Each HA device behind a failing watch is findable on its own ("MotionSensorPIR1").
      for (const dev of d?.items ?? []) {
        docs.push({
          ...base,
          key: `${i.key}|${dev.name}`,
          item: i,
          device: dev,
          name: dev.name,
          nameLc: dev.name.toLowerCase(),
          hay: `${dev.name} ${dev.kind} device prietaisas`.toLowerCase(),
          tags: [],
          type: "device",
          nums: {},
        });
      }
    }
  }
  return docs;
}

function cmp(v: number | undefined, c: Comparison): boolean {
  if (v === undefined) return false;
  switch (c.op) {
    case "<":
      return v < c.value;
    case ">":
      return v > c.value;
    case "<=":
      return v <= c.value;
    case ">=":
      return v >= c.value;
    default:
      return v === c.value;
  }
}

function statusOk(d: SearchDoc, s: StatusWord): boolean {
  switch (s) {
    case "attention":
      return d.severity === "problem" || d.severity === "warning" || d.incident;
    case "incident":
      return d.incident;
    case "acked":
      return d.acked;
    default:
      return d.severity === s;
  }
}

export function matches(d: SearchDoc, q: Query): boolean {
  if (q.empty) return true;
  for (const w of q.words) if (!d.hay.includes(w)) return false;
  // Several status words are alternatives ("down degraded"), every other filter must hold.
  if (q.status.length && !q.status.some((s) => statusOk(d, s))) return false;
  for (const c of q.cmp) if (!cmp(d.nums[c.field], c)) return false;
  for (const t of q.tags) if (!d.tags.some((x) => x.includes(t))) return false;
  for (const t of q.types) if (!d.type.startsWith(t)) return false;
  return true;
}

export function score(d: SearchDoc, q: Query): number {
  let s = 0;
  for (const w of q.words) {
    if (d.nameLc.startsWith(w)) s += 30;
    else if (d.nameLc.includes(` ${w}`)) s += 20;
    else if (d.nameLc.includes(w)) s += 12;
    else s += 2;
  }
  if (d.severity === "problem") s += 6;
  else if (d.severity === "warning") s += 4;
  if (d.device) s -= 1;
  return s;
}

export interface SearchResult {
  doc: SearchDoc;
  score: number;
}

/** Ranked matches (for the suggestion list). */
export function search(docs: SearchDoc[], q: Query, limit = 8): SearchResult[] {
  if (q.empty) return [];
  const out: SearchResult[] = [];
  for (const d of docs) if (matches(d, q)) out.push({ doc: d, score: score(d, q) });
  out.sort((a, b) => b.score - a.score || a.doc.name.localeCompare(b.doc.name));
  return out.slice(0, limit);
}

/** Keys of the items (not devices) that match — what the dashboard shows while a query is active. */
export function matchingItemKeys(docs: SearchDoc[], q: Query): Set<string> | null {
  if (q.empty) return null;
  const keys = new Set<string>();
  for (const d of docs) if (matches(d, q)) keys.add(d.item.key);
  return keys;
}

/** [start, end) ranges of the query words inside `text`, merged, for <mark>. */
export function highlightRanges(text: string, q: Query): [number, number][] {
  if (!q.words.length) return [];
  const lc = text.toLowerCase();
  const ranges: [number, number][] = [];
  for (const w of q.words) {
    let from = 0;
    for (;;) {
      const at = lc.indexOf(w, from);
      if (at < 0) break;
      ranges.push([at, at + w.length]);
      from = at + w.length;
    }
  }
  ranges.sort((a, b) => a[0] - b[0]);
  const merged: [number, number][] = [];
  for (const r of ranges) {
    const last = merged[merged.length - 1];
    if (last && r[0] <= last[1]) last[1] = Math.max(last[1], r[1]);
    else merged.push([r[0], r[1]]);
  }
  return merged;
}
