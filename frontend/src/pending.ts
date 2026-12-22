/*
 * 0.6.5: never a bare "Unknown". A watch without a verdict says why (Home Assistant just started, the first check
 * hasn't run, it waits for a sensor, …) and, when known, until when. The integration sends the reason as a code
 * (`pending`) and an end (`pending_until`); an older integration sends neither and reads "Checking".
 */

import { capitalize, clockTime } from "./format";
import type { GoneStrings } from "./gone-i18n";
import type { Strings } from "./i18n";
import { type BackUnit, restartStrings } from "./restart-i18n";
import type { HassLocale, WfWatch } from "./types";
import { notSeenYet } from "./watch-names";
import { zigbeeHeldState } from "./zigbee-held";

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
  // 0.7.1 QA: a sensor seen before is out of Home Assistant right now (deleted, being re-added), never "not seen yet".
  "not_in_ha",
  // 0.7.1 QA (card only, WatchFor is told OK): bad, but not alerting yet by design: grey, "Checking … — offline,
  // waiting 2 min", never "OK" (one rule with the start's hold).
  "grace",
  // 0.7.1 QA batch 10 (card only, WatchFor is told "zigbee_waiting"): all Device health judges is behind a Zigbee
  // bridge away past its grace: grey "Not checked", never "OK" nor "Checking" (within the grace: "zigbee_waiting").
  "zigbee_away",
  // 0.7.2 QA (card only, WatchFor is told OK): the Zigbee coordinator watch leaves out every coordinator there is.
  "none_selected",
  // 0.7.3 (card only, WatchFor is told "zigbee_waiting"): it covers only a ZHA that hasn't run since Home Assistant
  // started, past the start's hold: grey "Not running", never an endless "Checking". Not an outage (a leftover ZHA
  // entry reads the same), so settled: it never holds "All good" back.
  "zha_not_run",
] as const;

type PendingWatch = Pick<
  WfWatch,
  "pending" | "pending_until" | "waiting" | "back" | "total" | "back_unit" | "pending_sensors" | "grace_until" | "grace_name" | "grace_what" | "grace_kind" | "grace_count" | "zigbee_held" | "zigbee_total"
>;

/** Not judged and not about to be: these never end on their own, so they never read "checking". */
const SETTLED: ReadonlySet<string> = new Set(["schedule", "nothing_to_check", "sensors_gone", "waiting_for_sensor", "no_home", "waiting_for_slot", "none_selected", "zha_not_run"]);

/**
 * 0.7.1 QA batch 10: not checked while a Zigbee bridge is away (past its grace). Not settled: Home health, the hero and
 * Needs attention stay grey as while checking (a settled watch lets them turn green, "All good", the bug QA saw), but
 * their word is "Not checked" (``checkingWord``), never "Checking"; it ends when the bridge is back.
 */
const NOT_CHECKED: ReadonlySet<string> = new Set(["zigbee_away"]);

/** 0.7.1 QA batch 10: a watch not checked right now (its devices' Zigbee bridge is away). */
export function notChecked(w: Pick<WfWatch, "pending" | "waiting">): boolean {
  return !w.waiting && NOT_CHECKED.has(w.pending ?? "");
}

/**
 * 0.7.1 QA batch 10: the one word for what Home health is still checking (the hero's dot, Needs attention, the status
 * card): "Not checked" when every watch of it is (``notChecked``) and nothing else is checked (``other``: the host's
 * first reading), else "Checking".
 */
export function checkingWord(ws: readonly Pick<WfWatch, "pending" | "waiting">[], t: Strings, g: GoneStrings, other = false): string {
  const checking = t.watchState.unknown ?? g.pendShort.starting ?? "";
  return !other && ws.length > 0 && ws.every(notChecked) ? (g.pendShort.zigbee_away ?? checking) : checking;
}

/**
 * QA 0.7.1 (one rule during the start hold): a watch Home health is still checking. While one is, the hero, the Home
 * health tile and header and Needs attention all say "checking" in grey, never green or "All clear". Every reason the
 * integration sends is "checking" (the start's hold, the first check, sensors not back yet, the Zigbee bridge's wait, a
 * check in its grace, an older integration's none) except the settled ones: a watch WatchFor judges (a schedule), one
 * with nothing left to check, its sensors gone, paused, or no home: "checking" would never end. A new reason the card
 * doesn't know yet counts as checking (it is about to be judged).
 */
export function stillChecking(w: Pick<WfWatch, "pending" | "waiting">): boolean {
  return !w.waiting && !SETTLED.has(w.pending ?? "");
}

/** 0.7.1 QA: whole minutes until a grace ends (at least 1: "waiting 1 min" until the verdict comes in). */
export function graceMinutes(w: PendingWatch, now = Date.now()): number {
  const until = Date.parse(w.grace_until ?? w.pending_until ?? "");
  return Number.isFinite(until) ? Math.max(1, Math.ceil((until - now) / 60_000)) : 1;
}

/**
 * 0.7.1 QA: a watch in its grace, in a line: "checking Zigbee2MQTT Bridge — offline, waiting 2 min" (it names what
 * it waits on); null when it isn't in one (or an older integration names nothing).
 */
export function graceLine(w: PendingWatch, lang: string, now = Date.now()): string | null {
  if (w.pending !== "grace" || !w.grace_name) return null;
  return restartStrings(lang).graceLine(w.grace_name, w.grace_what || null, graceMinutes(w, now));
}

/**
 * 0.7.1: a watch held after a restart, with a count of what it waits for ("9 of 12 devices back"); null without one (an
 * older integration, a watch that counts nothing, or nothing to wait for).
 */
export function backCount(w: PendingWatch): { back: number; total: number; unit: BackUnit } | null {
  if (w.pending !== "starting" || typeof w.back !== "number" || typeof w.total !== "number" || w.total <= 0) return null;
  return { back: Math.max(0, Math.min(w.back, w.total)), total: w.total, unit: w.back_unit === "sensors" ? "sensors" : "devices" };
}

/**
 * 0.7.1 QA: held after a restart with a count of nothing (no device was online before, a fresh install): nothing to
 * wait for, so no count ("Checking after restart", never "0 of 0") and no far-off time (it ends within a minute).
 */
export function nothingToWaitFor(w: PendingWatch): boolean {
  return w.pending === "starting" && typeof w.back === "number" && typeof w.total === "number" && w.total <= 0;
}

/** A held watch's tile after a restart: "Checking after restart · 9 of 12 devices back", else "Checks again at 19:42". */
export function startingLine(w: PendingWatch, g: GoneStrings, lang: string, locale?: HassLocale, now = Date.now()): string {
  const count = backCount(w);
  if (count) return restartStrings(lang).checkingBack(count.back, count.total, count.unit);
  if (nothingToWaitFor(w)) return g.checkingSoon;
  const time = clockTime(w.pending_until ?? null, locale, now);
  return time ? g.checkingFrom(time) : g.checkingSoon;
}

/**
 * 0.7.1 QA batch 9: a watch held after a restart, as a row says it (Needs attention, the hero's list, beside an open
 * incident's own text): the tile's words, built from the codes and numbers in the user's language ("checking after
 * restart · 0 of 5 devices back"), never the integration's sentence (English: "Checking: Home Assistant just
 * restarted. Devices back: …"). Mid-sentence form, as startingLine; capitalize it where a line starts. Null when the
 * start doesn't hold it.
 */
export function startingRowLine(w: PendingWatch, g: GoneStrings, lang: string, locale?: HassLocale, now = Date.now()): string | null {
  return w.pending === "starting" && !w.waiting ? startingLine(w, g, lang, locale, now) : null;
}

/**
 * 0.7.1 QA batch 9: an open incident whose watch is held after a restart ("Low batteries", Device health waiting for
 * its devices). The incident keeps its own text (`why`: WatchFor's reason, "" without one; its title is untouched) and
 * the hold is a grey line of its own in the tile's words (`hold`). Null when the start doesn't hold the watch.
 */
export function startingIncidentLines(
  w: PendingWatch | null | undefined,
  reason: string | null | undefined,
  g: GoneStrings,
  lang: string,
  locale?: HassLocale,
  now = Date.now(),
): { why: string; hold: string } | null {
  const line = w ? startingRowLine(w, g, lang, locale, now) : null;
  return line ? { why: reason ?? "", hold: capitalize(line) } : null;
}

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
  // 0.7.2 QA: OK on what it checks, some of it held by a Zigbee coordinator away: "Not checked: 6 of 7 (…)".
  if (state === "ok") return zigbeeHeldState(w, t.lang) ?? t.watchState.ok ?? state;
  if (state === "failing") return t.watchState[state] ?? state;
  return pendingShort(w, g, t);
}

/**
 * The full sentence for the dialog ("Home Assistant just started. System health is judged from 19:42, so a restart
 * can't raise a false alarm."), or null when the integration's own reason says it best. 0.7.1: held after a restart
 * with a count, in `lang`: judged once what reported before is back, the time the latest.
 */
export function pendingSentence(w: PendingWatch & Pick<WfWatch, "reason">, name: string, g: GoneStrings, locale?: HassLocale, now = Date.now(), lang = "en"): string | null {
  switch (w.pending) {
    case "starting":
    case "zigbee_waiting": {
      if (w.pending === "zigbee_waiting") return w.reason || null;
      const time = clockTime(w.pending_until ?? null, locale, now);
      const count = backCount(w);
      if (count) return restartStrings(lang).pendBack(name, count.back, count.total, count.unit, time || null);
      if (nothingToWaitFor(w)) return restartStrings(lang).pendSoon(name, time || null);
      return time ? g.pendStarting(name, time) : g.pendStartingNoTime(name);
    }
    case "grace":
      // 0.7.4: apps that should start at boot, stopped (not alerting yet): in their own words.
      if (w.grace_name && (w.grace_kind === "app_not_started" || w.grace_kind === "app_stopped")) {
        const time = clockTime(w.grace_until ?? w.pending_until ?? null, locale, now) || null;
        return restartStrings(lang).pendApp(w.grace_name, w.grace_count ?? 1, w.grace_kind === "app_stopped", graceMinutes(w, now), time);
      }
      return w.grace_name
        ? restartStrings(lang).pendGrace(w.grace_name, w.grace_what || null, graceMinutes(w, now), clockTime(w.grace_until ?? w.pending_until ?? null, locale, now) || null)
        : w.reason || null;
    case "first_check":
      return w.reason || g.pendFirstCheck;
    case "no_home":
      return g.pendNoHome;
    default:
      // 0.7.1 QA: "Not in Home Assistant right now (1): …" in the user's language when the sensors came with it.
      return notSeenYet(w, lang) ?? (w.reason || null);
  }
}

/**
 * The tile's subline for a watch held by the start ("System health: checks again at 19:42"; 0.7.1, with a count:
 * "Device health: checking after restart · 9 of 12 devices back").
 */
export function pendingTileNote(w: PendingWatch, name: string, g: GoneStrings, locale?: HassLocale, now = Date.now(), lang = "en"): string | null {
  // 0.7.1 QA: a grace names what it waits on itself ("Checking Zigbee2MQTT Bridge — offline, waiting 2 min").
  const grace = graceLine(w, lang, now);
  if (grace) return grace.charAt(0).toLocaleUpperCase(lang) + grace.slice(1);
  if (w.pending !== "starting") return null;
  return `${name}: ${startingLine(w, g, lang, locale, now)}`;
}
