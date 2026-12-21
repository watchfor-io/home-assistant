/*
 * 0.7.3 (owner, variant A1): the hero says a status and a count, never names; the names are in Needs attention.
 *
 * - "1 problem", "3 problems": something broken (down, Home Assistant offline, a leak, a problem watch) or an open
 *   critical incident, acknowledged or not.
 * - "Degraded", no number: only warnings (a low battery, a certificate or domain soon, a check that can't run, a host
 *   over a limit, an incident that isn't critical).
 * - A status word while nothing is judged yet ("Checking after restart", "Not watched from outside"): never "All
 *   good", never "Degraded".
 * - "All good" otherwise.
 */

import { strings } from "./i18n";
import { heroWords } from "./hero-words";
import { capitalize } from "./format";

/** Not judged yet: WatchFor waits for a home slot, doesn't watch the home, Home Assistant starts, a first check. */
export type HeroUnknown = "waiting" | "not_watched" | "starting" | "checking";

export interface VerdictFacts {
  /** Needs attention's rows: how bad each one is, and whether an open critical incident is on it. */
  rows: readonly { severity: "problem" | "warning"; critical: boolean }[];
  /** The open incidents on no row: whether each is critical. */
  rowless: readonly { critical: boolean }[];
  /** Warnings with no row of their own: a host over a limit, a watch or the host that can't check, expiring soon. */
  warnings: number;
  /** Something not judged yet, the first that applies. */
  unknown: HeroUnknown | null;
}

export type HeroVerdict = { kind: "problems"; count: number } | { kind: "degraded" } | { kind: "unknown"; why: HeroUnknown } | { kind: "good" };

/** Problems first, then warnings, then what isn't judged yet, then all good. */
export function heroVerdict(f: VerdictFacts): HeroVerdict {
  const count = f.rows.filter((r) => r.severity === "problem" || r.critical).length + f.rowless.filter((r) => r.critical).length;
  if (count) return { kind: "problems", count };
  if (f.rows.length || f.rowless.length || f.warnings) return { kind: "degraded" };
  if (f.unknown) return { kind: "unknown", why: f.unknown };
  return { kind: "good" };
}

/** The hero's words for a verdict. `unknown` says a status not judged yet in the card's words (pending.ts etc.). */
export function verdictText(v: HeroVerdict, lang: string, unknown: (why: HeroUnknown) => string): string {
  switch (v.kind) {
    case "problems":
      return capitalize(strings(lang).problems(v.count));
    case "degraded":
      return heroWords(lang).degraded;
    case "unknown":
      return capitalize(unknown(v.why));
    default:
      return strings(lang).allGood;
  }
}
