/*
 * Ignored & paused (integration 0.5.0): the rows the integration sends, grouped for the card, and the one calm reminder
 * when something has been silenced for a while.
 */

import type { WfEntry, WfSilencedRow } from "./types";

// "muted_for" (0.7 QA): a mute with an end time (24 h), apart from "until back online".
export const SILENCED_GROUPS = ["muted", "muted_for", "ignored", "waiting"] as const;
export type SilencedGroup = (typeof SILENCED_GROUPS)[number];
/** Rows shown per group before "Show all N". */
export const SILENCED_SHOWN = 5;

export interface SilencedRowView extends WfSilencedRow {
  entryId: string;
}

/** Non-empty groups in their order (muted, ignored, waiting); stale rows first, then by name. */
export function silencedGroups(entries: WfEntry[]): { group: SilencedGroup; rows: SilencedRowView[] }[] {
  const all: SilencedRowView[] = entries.flatMap((e) =>
    (e.silenced?.rows ?? []).filter((r): r is WfSilencedRow => !!r && typeof r.name === "string").map((r) => ({ ...r, entryId: e.entry_id })),
  );
  // A mute that ends at a time (not "until back online") is listed on its own.
  const timed = (r: SilencedRowView) => r.group === "muted" && typeof r.until === "string" && !r.until.startsWith("until_") && Number.isFinite(Date.parse(r.until));
  const groupOf = (r: SilencedRowView): string => (timed(r) ? "muted_for" : r.group);
  return SILENCED_GROUPS.map((group) => ({
    group,
    rows: all
      .filter((r) => groupOf(r) === group)
      .sort((a, b) => Number(!!b.stale) - Number(!!a.stale) || a.name.localeCompare(b.name)),
  })).filter((g) => g.rows.length > 0);
}

/** The reminder to show (the first entry with one), unless closed on this page. */
export function silencedReminder(entries: WfEntry[], closed: string[]): { entryId: string; count: number; signature: string } | null {
  for (const e of entries) {
    const r = e.silenced?.reminder;
    if (r && r.count > 0 && !closed.includes(r.signature)) return { entryId: e.entry_id, count: r.count, signature: r.signature };
  }
  return null;
}

/** Whole days between an ISO time and now (0 when unknown). */
export function daysSince(iso: string | null | undefined, now: number): number {
  const ms = iso ? Date.parse(iso) : NaN;
  return Number.isFinite(ms) ? Math.max(0, Math.floor((now - ms) / 86_400_000)) : 0;
}

/* ----- 0.6.4: no card of its own; a line in Home health's footer and a "Review" dialog ----- */

/** The dialog's sections, in the order a person acts on them. */
export const SILENCED_SECTIONS = ["waiting", "ignored", "muted", "muted_for"] as const;

/** How many things are ignored or paused (every entry); the footer line hides at 0. */
export function silencedCount(entries: WfEntry[]): number {
  return silencedGroups(entries).reduce((n, g) => n + g.rows.length, 0);
}

/** The dialog's non-empty sections: waiting for a sensor, ignored for good, then muted. */
export function silencedSections(entries: WfEntry[]): { group: SilencedGroup; rows: SilencedRowView[] }[] {
  const groups = silencedGroups(entries);
  return SILENCED_SECTIONS.flatMap((group) => groups.filter((g) => g.group === group));
}

/** The button a row gets (null: none), by its action. */
export type SilencedButton = "chooseSensors" | "countAgain" | "stopIgnoring";
export function silencedButton(action: string): SilencedButton | null {
  switch (action) {
    case "pick":
      return "chooseSensors";
    case "include_device":
    case "include_entity":
    case "count_media_device":
    case "include_config_entry":
    case "unignore_sensor":
    // 0.7.2: an integration's error log, an app.
    case "unignore_error_log":
    case "unignore_addon":
      return "countAgain";
    case "unsnooze_device":
    case "unsnooze_battery":
    case "unsnooze_config_entry":
    case "unsnooze_sensor":
    case "unsnooze_error_log":
    case "unsnooze_addon":
      return "stopIgnoring";
    default:
      return null;
  }
}

/** A name that is only an id (a Zigbee address, a MAC, a UUID): nobody knows a device by it. */
const RAW_ID = [/^0x[0-9a-f]{6,}$/i, /^[0-9a-f]{12,}$/i, /^(?:[0-9a-f]{2}[:-]){5,7}[0-9a-f]{2}$/i, /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i];

/**
 * "Unnamed device (0xa4c1…)" for a name that is only an id, with the full id for the title (tooltip);
 * any other name as it is.
 */
export function deviceLabel(name: string, unnamed: (short: string) => string): { label: string; title: string | null } {
  const n = name.trim();
  if (!RAW_ID.some((re) => re.test(n))) return { label: name, title: null };
  return { label: unnamed(`${n.slice(0, 6)}…`), title: n };
}
