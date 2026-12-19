/*
 * 0.7: what this Home Assistant's WatchFor connection may change, and the watches a home can't send.
 *
 * "write" changes anything an administrator can; "home_only" (scope homes:own) changes only this home in WatchFor, so
 * monitors, incidents and maintenance windows are read-only; "read" changes nothing. In a limited connection the card
 * hides those actions and says why, once, where they would be.
 */

import type { GoneStrings } from "./gone-i18n";
import type { WfAccess, WfEntry } from "./types";

export function accessOf(entry: Pick<WfEntry, "access"> | null | undefined): WfAccess {
  const a = entry?.access;
  return a === "home_only" || a === "read" ? a : "write";
}

/** The entry an item or incident belongs to (the only one when it doesn't say). */
function entryOf(entries: readonly WfEntry[], entryId: string | null | undefined): WfEntry | undefined {
  return entries.find((e) => e.entry_id === entryId) ?? (entries.length === 1 ? entries[0] : undefined);
}

/** May this entry's connection acknowledge, resolve, pause, check now or open maintenance windows in WatchFor? */
export function changesWatchfor(entries: readonly WfEntry[], entryId: string | null | undefined): boolean {
  return accessOf(entryOf(entries, entryId)) === "write";
}

/** Why those actions are missing (null: they aren't). */
export function accessNote(access: WfAccess, g: GoneStrings): string | null {
  if (access === "home_only") return g.accessHomeOnly;
  if (access === "read") return g.readOnly;
  return null;
}

/** The note for an entry by id (null with full access). */
export function accessNoteFor(entries: readonly WfEntry[], entryId: string | null | undefined, g: GoneStrings): string | null {
  return accessNote(accessOf(entryOf(entries, entryId)), g);
}

export interface OverLimit {
  entryId: string;
  names: string[];
  limit: number;
}

/** Watches beyond a home's check limit (not sent to WatchFor), per entry that has any. */
export function overLimit(entries: readonly WfEntry[]): OverLimit[] {
  const out: OverLimit[] = [];
  for (const e of entries) {
    const names = (e.home?.over_limit ?? []).filter((n): n is string => typeof n === "string" && n.trim() !== "");
    if (!names.length) continue;
    const limit = typeof e.home?.check_limit === "number" && e.home.check_limit > 0 ? e.home.check_limit : 64;
    out.push({ entryId: e.entry_id, names, limit });
  }
  return out;
}

/** "Garage door, Freezer, Pool pump and 2 more": the first few names, the rest counted. */
export function namesList(names: readonly string[], more: (n: number) => string, max = 3): string {
  const shown = names.slice(0, max).join(", ");
  return names.length > max ? `${shown} ${more(names.length - max)}` : shown;
}

/** Entries where WatchFor Homes isn't available (nothing is sent; watches are checked in Home Assistant only). */
export function homesUnavailable(entries: readonly WfEntry[]): boolean {
  return entries.some((e) => e.homes_unavailable === true);
}

/** QA 0.7: every entry without Homes is a new install (never told to stay on 0.6.x); an older backend: as before. */
export function homesUnavailableNew(entries: readonly WfEntry[]): boolean {
  const off = entries.filter((e) => e.homes_unavailable === true);
  return off.length > 0 && off.every((e) => e.upgraded === false);
}

/** Entries whose connection can't add the home (WatchFor said 403): Repairs offers Reconnect. */
export function homeBlocked(entries: readonly WfEntry[]): boolean {
  return entries.some((e) => e.home_blocked === true);
}

/** Entries whose home was removed in WatchFor: Repairs offers to add it again. */
export function homeRemoved(entries: readonly WfEntry[]): boolean {
  return entries.some((e) => e.home_removed === true);
}

/** A watch WatchFor doesn't hear about at all (no home registered): neither OK nor checking. */
export function notWatched(w: { pending?: string | null } | null | undefined): boolean {
  return w?.pending === "no_home" || w?.pending === "waiting_for_slot";
}
