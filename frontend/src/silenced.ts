/*
 * Ignored & paused (integration 0.5.0): the rows the integration sends, grouped for the card, and the one calm reminder
 * when something has been silenced for a while.
 */

import type { WfEntry, WfSilencedRow } from "./types";

export const SILENCED_GROUPS = ["muted", "ignored", "waiting", "paused"] as const;
export type SilencedGroup = (typeof SILENCED_GROUPS)[number];
/** Rows shown per group before "Show all N". */
export const SILENCED_SHOWN = 5;

export interface SilencedRowView extends WfSilencedRow {
  entryId: string;
}

/** Non-empty groups in their order (muted, ignored, waiting, paused); stale rows first, then by name. */
export function silencedGroups(entries: WfEntry[]): { group: SilencedGroup; rows: SilencedRowView[] }[] {
  const all: SilencedRowView[] = entries.flatMap((e) =>
    (e.silenced?.rows ?? []).filter((r): r is WfSilencedRow => !!r && typeof r.name === "string").map((r) => ({ ...r, entryId: e.entry_id })),
  );
  return SILENCED_GROUPS.map((group) => ({
    group,
    rows: all
      .filter((r) => r.group === group)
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
