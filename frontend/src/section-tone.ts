/**
 * 0.7.1: what colour a section is, one rule everywhere: the panels' header icons and the hero's tiles (Home health,
 * Monitors, Servers, Open incidents) read it from the same model, so a header never disagrees with its tile.
 *
 * - red: anything critical or down;
 * - amber: anything that needs a look (a warning, a watch that can't check, watches not sent, a server over a limit);
 * - green: everything judged is OK;
 * - grey: nothing to judge (empty, all paused, not checked yet), Home health while it is still checking (a fresh
 *   install, held after a start: QA 0.7.1, as the hero's dot), and the host that can't read. 0.7.2 QA final: a watch
 *   that can't check is amber whether or not it is a Safety one (WatchFor opens its "sensors gone" incident at once).
 */
import { cantTone } from "./cant-check";
import type { Expiry } from "./groups";
import { expiryTone } from "./groups";
import type { Item, WatchItem } from "./model";
import type { HomeHealth, Kpis } from "./overview";
import { checkingCount, hostCantRead, isCritical } from "./overview";

export type SectionTone = "error" | "warning" | "success" | "neutral";

/** How many things of a section are in each state (anything not counted is "nothing to judge"). */
export interface SectionCounts {
  critical?: number;
  warning?: number;
  /** Not OK, but calm: grey unless something is worse. */
  calm?: number;
  ok?: number;
}

export function sectionTone(n: SectionCounts): SectionTone {
  if (n.critical) return "error";
  if (n.warning) return "warning";
  if (n.calm || !n.ok) return "neutral";
  return "success";
}

/**
 * Home health: its watches and the host check (as WatchFor counts them), the watches that can't check (amber, 0.7.2
 * QA final: Safety or not), watches over the home's limit (not sent: amber) and a watch OK at home that still needs a
 * look (its incident still open, a sensor gone: amber). QA 0.7.1: while it is still checking (a fresh install, the
 * start's hold, the host's first reading) grey, as the hero's dot: never green beside a grey "checking" hero.
 */
export function healthTone(h: HomeHealth, extra: { notSent?: number; look?: number } = {}): SectionTone {
  return sectionTone({
    critical: h.critical,
    warning: h.failing - h.critical + h.cantCheck.length + (extra.notSent ?? 0) + (extra.look ?? 0),
    // QA 0.7.1: the host that can't read can't check (a system check: grey, never green).
    calm: checkingCount(h) + (hostCantRead(h) ? 1 : 0),
    ok: h.ok,
  });
}

/** Watches OK at home (or not judged) that still need a look: their incident is still open, a sensor is gone. */
export function watchesToLook(items: readonly Item[]): number {
  return items.filter((i): i is WatchItem => i.kind === "watches" && i.watchState !== "failing" && i.severity === "warning").length;
}

/** Home Assistant (its tile, and Home health showing only it): online green, offline red, a home waiting for a slot amber. */
export function haTone(state: Kpis["ha"]["state"], waiting = false): SectionTone {
  if (waiting) return "warning";
  return state === "ok" ? "success" : state === "failing" ? "error" : "neutral";
}

/** Monitors: down red, degraded or needing attention amber, up green; paused and not checked yet don't count. */
export function monitorsTone(m: Kpis["monitors"]): SectionTone {
  return sectionTone({ critical: m.down, warning: m.warn, ok: m.up });
}

/** Servers: offline red, over a limit (or degraded) amber, online green; paused or unknown don't count. */
export function hostsTone(h: Kpis["hosts"]): SectionTone {
  return sectionTone({ critical: h.offline, warning: h.warn, ok: h.online - h.warn });
}

/** Certificates & domains: the soonest one decides (7 days or less red, 30 or less amber); none: grey. */
export function certsTone(list: readonly Pick<Expiry, "days">[]): SectionTone {
  if (!list.length) return "neutral";
  return expiryTone(Math.min(...list.map((e) => e.days)));
}

/**
 * Open incidents: red for a critical one nobody acknowledged, amber for other unacknowledged ones, blue ("work") once
 * someone is on all of them, green for none. Without the list (an older integration: counts only) unacknowledged is red.
 */
export function incidentsTone(list: readonly { acknowledged: boolean; severity: string | null }[], counts?: { open: number; acked: number }): SectionTone | "work" {
  if (list.length) {
    if (list.some((r) => !r.acknowledged && isCritical(r.severity))) return "error";
    if (list.some((r) => !r.acknowledged)) return "warning";
    return "work";
  }
  if (counts && counts.open - counts.acked > 0) return "error";
  if (counts && counts.acked > 0) return "work";
  return "success";
}

/** One open incident's row (and its pulse): blue once someone acknowledged it, else red when critical, amber otherwise. */
export function incidentRowTone(r: { acknowledged: boolean; severity: string | null | undefined }): "work" | "error" | "warning" {
  return r.acknowledged ? "work" : isCritical(r.severity) ? "error" : "warning";
}

/**
 * Needs attention: green when all is clear, red when anything critical, amber for warnings (a server over a limit, a
 * home waiting for a slot, Safety watches that can't check); only other watches that can't check: grey. QA 0.7.1:
 * while Home health is still checking (``HomeHealth.checking``) grey too, never a green "All clear".
 */
export function attentionTone(n: { problems: number; warnings: number; cant: readonly WatchItem[]; checking?: number; hostCant?: boolean }): SectionTone {
  const cant = n.cant.length ? cantTone(n.cant) : null;
  return sectionTone({
    critical: n.problems,
    warning: n.warnings + (cant === "warning" ? 1 : 0),
    // QA 0.7.1: the host that can't read can't check (a system check: grey).
    calm: (cant === "neutral" ? 1 : 0) + (n.checking ? 1 : 0) + (n.hostCant ? 1 : 0),
    ok: 1,
  });
}
