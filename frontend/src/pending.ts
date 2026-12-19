/*
 * 0.6.5: never a bare "Unknown". A watch without a verdict says why (Home Assistant just started, the first check
 * hasn't run, it waits for a sensor, …) and, when known, until when. The integration sends the reason as a code
 * (`pending`) and an end (`pending_until`); an older integration sends neither and reads "Checking".
 */

import { clockTime } from "./format";
import type { GoneStrings } from "./gone-i18n";
import type { Strings } from "./i18n";
import type { HassLocale, WfWatch } from "./types";

/** The reasons the integration sends (watches.py PENDING_*). */
export const PENDING_CODES = [
  "starting",
  "first_check",
  "waiting_for_sensor",
  "not_seen_yet",
  "sensors_unavailable",
  "nothing_to_check",
  "sensors_gone",
  "schedule",
  "zigbee_waiting",
  // 0.7: "Home Assistant online" without a home: nothing reports it to WatchFor (card only, never a check's).
  "no_home",
  // 0.7 QA: the same while the home waits for a slot (WatchFor stays quiet).
  "waiting_for_slot",
] as const;

type PendingWatch = Pick<WfWatch, "pending" | "pending_until" | "waiting">;

/** The short word for a tile or a row: "Checking", "Waiting for first check", "Waiting for a sensor", … */
export function pendingShort(w: PendingWatch, g: GoneStrings, t: Strings): string {
  if (w.waiting) return g.stateWaiting;
  const code = w.pending ?? "";
  return g.pendShort[code] ?? t.watchState.unknown ?? g.pendShort.starting ?? "";
}

/** A watch's state in one word or two: OK, Failing, or why there is no verdict yet. */
export function watchStateWord(w: PendingWatch, state: string, t: Strings, g: GoneStrings, tone?: string): string {
  // QA: a failing watch shown amber (a warning: System health's restarts, the recorder) reads "Warning", never "Failing".
  if (state === "failing" && tone === "warning") return t.severityWarning;
  if (state === "ok" || state === "failing") return t.watchState[state] ?? state;
  return pendingShort(w, g, t);
}

/**
 * The full sentence for the dialog ("Home Assistant just started. System health is judged from 19:42, so a restart
 * can't raise a false alarm."), or null when the integration's own reason says it best.
 */
export function pendingSentence(w: PendingWatch & Pick<WfWatch, "reason">, name: string, g: GoneStrings, locale?: HassLocale, now = Date.now()): string | null {
  switch (w.pending) {
    case "starting":
    case "zigbee_waiting": {
      if (w.pending === "zigbee_waiting") return w.reason || null;
      const time = clockTime(w.pending_until ?? null, locale, now);
      return time ? g.pendStarting(name, time) : g.pendStartingNoTime(name);
    }
    case "first_check":
      return w.reason || g.pendFirstCheck;
    case "no_home":
      return g.pendNoHome;
    default:
      return w.reason || null;
  }
}

/** The tile's subline for a watch held by the start ("System health: checking after restart, from 19:42"). */
export function pendingTileNote(w: PendingWatch, name: string, g: GoneStrings, locale?: HassLocale, now = Date.now()): string | null {
  if (w.pending !== "starting") return null;
  const time = clockTime(w.pending_until ?? null, locale, now);
  return `${name}: ${time ? g.checkingFrom(time) : g.checkingSoon}`;
}
