/*
 * A watch that can't check (integration 0.7): every sensor it checks has been unavailable for a while (outside a
 * start or a planned outage; the integration lists them in `cant_check`). Nothing protects that spot then, so the
 * dashboard never says "All good": the headline says "3 watches can't check", Home health counts them apart
 * ("4 of 7 OK · 3 can't check") and Needs attention has one calm line for them, Safety watches first (amber; the
 * others grey). After 15 minutes the watch itself reports a problem and shows as any failing watch.
 */

import { css, html, nothing, type TemplateResult } from "lit";
import type { CantCheckStrings } from "./cant-check-i18n";
import { toMillis } from "./format";
import { icon, ICONS } from "./icons";
import type { DetailItem } from "./groups";
import { ghostsOf, type Ghost } from "./ignore";
import type { Item, WatchItem } from "./model";
import type { WfAlarmOffline, WfWatch } from "./types";

/** 0.7.1 QA: a held alarm's reading in the user's language (null: the integration's word). */
export type HeldWord = (row: WfAlarmOffline) => string | null;

/** A sensor that drops out for a moment is no news: a watch can't check once this has lasted. */
export const CANT_CHECK_AFTER_MS = 5 * 60_000;
export const CANT_CHECK_ICON = "mdi:access-point-network-off";

/** Since when every sensor of the watch can't report (the earliest), or null. */
export function cantCheckSince(w: WfWatch): number | null {
  let best: number | null = null;
  for (const s of w.cant_check ?? []) {
    const ms = toMillis(s.since ?? null);
    if (ms !== null && (best === null || ms < best)) best = ms;
  }
  return best;
}

/** It can't check now: its sensors have been unavailable long enough (never a watch failing or waiting). */
export function cantCheck(w: WfWatch, now: number): boolean {
  if (w.state === "failing" || w.waiting) return false;
  const since = cantCheckSince(w);
  return since !== null && now - since >= CANT_CHECK_AFTER_MS;
}

/** Some of a held alarm's sensors: how many, and since when (the earliest). */
export interface HeldPart {
  count: number;
  since: string | null;
}

/**
 * 0.7: a failing watch whose alarm stands while the sensor that raised it can't report: how many, and since when (the
 * earliest), or null. 0.7.1 QA: apart, those offline and those online without a number ("nan": no reading).
 */
export function alarmOffline(
  w: WfWatch,
  say?: HeldWord,
): { count: number; since: string | null; last: string | null; offline: HeldPart | null; noReading: HeldPart | null } | null {
  const rows = (w.alarm_offline ?? []).filter((r) => !!r && typeof r.entity_id === "string");
  if (!rows.length) return null;
  const part = (list: typeof rows): HeldPart | null => {
    if (!list.length) return null;
    const times = list.map((r) => (r.since ? Date.parse(r.since) : NaN)).filter((x) => Number.isFinite(x));
    return { count: list.length, since: times.length ? new Date(Math.min(...times)).toISOString() : null };
  };
  // 0.7.1 QA: worded in the user's language when the reading came with it; else the integration's word.
  const word = (r: WfAlarmOffline) => say?.(r) ?? (typeof r.last === "string" && r.last.trim() ? r.last.trim() : null);
  const last = rows.map(word).find((x) => x !== null) ?? null;
  const all = part(rows)!;
  return { ...all, last, offline: part(rows.filter((r) => r.no_reading !== true)), noReading: part(rows.filter((r) => r.no_reading === true)) };
}

/**
 * QA (safety): a failing watch whose alarm stands while its sensor can't report, in words: "Wet when last seen ·
 * offline since 07:07" (never just "1 offline": a detected leak must not read like an offline sensor). 0.7.1 QA: one
 * online without a number: "-2 °C when last seen · no reading since 07:07", never "offline". Null otherwise.
 */
export function heldLine(w: WfWatch, cs: CantCheckStrings, time: (iso: string) => string | null, say?: HeldWord): string | null {
  const h = w.state === "failing" ? alarmOffline(w, say) : null;
  if (!h) return null;
  const since = (p: HeldPart): string => {
    const at = p.since ? time(p.since) : null;
    return at ? ` ${keepTogether(cs.since(at))}` : "";
  };
  const parts = [
    h.offline ? `${cs.heldOffline(h.offline.count)}${since(h.offline)}` : null,
    h.noReading ? `${cs.heldNoReading(h.noReading.count)}${since(h.noReading)}` : null,
  ].filter((x): x is string => x !== null);
  return `${cs.heldLast(h.last)} · ${parts.join(" · ")}`;
}

/** "since 23:56" stays together when a line wraps; with a date it may break after the date's comma only. */
export const keepTogether = (text: string): string => text.replace(/ /g, "\u00a0").replace(/,\u00a0/g, ", ");

/** One order everywhere: Safety watches first, then the longest out (the oldest "since"), then by name. */
export function cantCompare(a: WatchItem, b: WatchItem): number {
  return (
    Number(!!b.w.safety) - Number(!!a.w.safety) ||
    (cantCheckSince(a.w) ?? Number.POSITIVE_INFINITY) - (cantCheckSince(b.w) ?? Number.POSITIVE_INFINITY) ||
    a.name.localeCompare(b.name)
  );
}

/** The watches that can't check, in that order. */
export function cantCheckItems(items: readonly Item[], now: number): WatchItem[] {
  return items.filter((i): i is WatchItem => i.kind === "watches" && cantCheck(i.w, now)).sort(cantCompare);
}

/** Ignore's target for a watch: its sensors that can't report, named (one line per watch: its Undo and ghost). */
export function cantIgnoreItem(i: WatchItem, cs?: CantCheckStrings): DetailItem {
  const sensors = (i.w.cant_check ?? []).map((x) => x.name).filter(Boolean).join(", ") || i.name;
  return {
    kind: "offline",
    name: sensors,
    sinceMs: cantCheckSince(i.w),
    value: null,
    entityId: null,
    deviceId: `cant:${i.w.id}`,
    sensorIds: (i.w.cant_check ?? []).map((x) => x.entity_id),
    // Every sensor it checks can't report: ignoring them leaves it nothing to check (it says so).
    ...(cs ? { ignoredTexts: { back: cs.ignoredUntilBack(sensors), day: cs.ignoredFor24h(sensors), good: cs.ignoredForGood(sensors, i.name) } } : {}),
  };
}

/** How many watches check these sensors (the most of any of them): ignoring them is for all of those. */
export function cantSharedBy(i: WatchItem): number {
  return Math.max(1, ...(i.w.cant_check ?? []).map((x) => (typeof x.watches === "number" && x.watches > 0 ? x.watches : 1)));
}

/** Ignore's menu: the sensor in its watch, or (other watches check it too) that ignoring is for all of them. */
export function cantIgnoreCaption(i: WatchItem, cs: CantCheckStrings): string {
  const shared = cantSharedBy(i);
  if (shared > 1) return cs.ignoreShared(i.w.cant_check?.length ?? 1, shared);
  const sensors = (i.w.cant_check ?? []).map((x) => x.name).filter(Boolean).join(", ");
  return sensors ? cs.sensorIn(sensors, i.name) : "";
}

/** A line just ignored from "can't check" (shown in that line only, never under the watch's own row). */
export const isCantGhost = (g: Ghost): boolean => g.line.startsWith("d:cant:");

/** The just-ignored lines (with Undo) of these watches, kept while they slide away. */
export function cantGhosts(items: readonly Item[]): Ghost[] {
  return items.flatMap((i) => (i.kind === "watches" ? ghostsOf(i.key).filter(isCantGhost) : []));
}

/** A watch's own just-ignored lines (its problem lines), without the can't-check ones. */
export const ownGhosts = (key: string): Ghost[] => ghostsOf(key).filter((g) => !isCantGhost(g));

/** "Water leak, Freezer too warm +1": the first `shown`, then how many more. */
export function cantNames(list: readonly WatchItem[], shown = 2): string {
  const names = list.slice(0, shown).map((i) => i.name).join(", ");
  return list.length > shown ? `${names} +${list.length - shown}` : names;
}

/**
 * Amber when a watch can't check. 0.7.2 QA final: any watch, as WatchFor opens its "sensors gone" incident at once
 * whatever the watch's own severity (0.7 kept only a Safety one amber: grey until that incident showed, then amber).
 */
export function cantTone(list: readonly WatchItem[]): "warning" | "neutral" {
  return list.length ? "warning" : "neutral";
}

export interface CantRowContext {
  list: readonly WatchItem[];
  cs: CantCheckStrings;
  /** "Choose sensors" (the watch's picker), for administrators. */
  chooseLabel: string;
  details: string;
  admin: boolean;
  /** The list of several is open. */
  open: boolean;
  toggle(): void;
  /** "19:02" (the person's time format), or null. */
  time(ms: number | null): string | null;
  choose(i: WatchItem): void;
  show(i: WatchItem): void;
  name(text: string): TemplateResult | string;
  /** Its Ignore menu (until it's back · 24 hours · for good), for administrators. */
  ignore(i: WatchItem, index: number): TemplateResult | typeof nothing;
  /** Lines just ignored, with Undo. */
  ghosts: readonly Ghost[];
  ghost(g: Ghost): TemplateResult;
}

/**
 * Needs attention's one line: "Water leak, Freezer too warm +1 can't check" · "their sensors are unavailable". One
 * watch: Choose sensors beside it; several: they open below, each with its own.
 */
export function renderCantCheckRow(c: CantRowContext): TemplateResult {
  const { list, cs } = c;
  // Only lines just ignored are left: their Undo, nothing else.
  if (!list.length) return html`<li class="att-row cant-row"><ul class="dev-list cant-list">${c.ghosts.map((g) => html`<li class="ghost ${g.leaving ? "leaving" : ""}">${c.ghost(g)}</li>`)}</ul></li>`;
  const ghostOf = (i: WatchItem) => c.ghosts.find((g) => g.watchKey === i.key);
  const single = list.length === 1 && !c.ghosts.length ? list[0]! : null;
  const since = c.time(Math.min(...list.map((i) => cantCheckSince(i.w) ?? Number.POSITIVE_INFINITY)));
  const sum = single ? [cs.whyOne(single.w.cant_check?.length ?? 1), since ? cs.since(since) : null].filter(Boolean).join(" · ") : cs.why;
  const choose = (i: WatchItem, cls: string) =>
    c.admin
      ? html`<button class=${cls} aria-haspopup="dialog" aria-label=${`${c.chooseLabel}: ${i.name}`} @click=${() => c.choose(i)}>${c.chooseLabel}</button>`
      : nothing;
  return html`<li class="att-row tone-${cantTone(list)} cant-row">
    <div class="att-main">
      <button class="att-hit" aria-haspopup=${single ? "dialog" : nothing} aria-expanded=${single ? nothing : c.open ? "true" : "false"}
        @click=${() => (single ? c.show(single) : c.toggle())}>
        <span class="status-icon">${icon(CANT_CHECK_ICON)}</span>
        <span class="att-text">
          <span class="att-name">${c.name(cs.line(cantNames(list)))}</span>
          <span class="att-sum">${sum}</span>
        </span>
        ${single ? nothing : icon(c.open ? ICONS.chevronUp : ICONS.chevronDown, "icon chev")}
      </button>
      ${single
        ? html`<div class="att-actions">
            ${choose(single, "btn outline sm")}
            ${c.ignore(single, 0)}
            <button class="icon-btn" aria-haspopup="dialog" @click=${() => c.show(single)} title=${c.details} aria-label=${`${c.details}: ${single.name}`}>${icon(ICONS.chevronRight)}</button>
          </div>`
        : nothing}
    </div>
    ${!single && (c.open || c.ghosts.length)
      ? html`<ul class="dev-list cant-list">${list
          .filter((i) => !ghostOf(i))
          .map((i, n) => {
            const when = c.time(cantCheckSince(i.w));
            return html`<li>
              ${icon(CANT_CHECK_ICON)}
              <button class="link" aria-haspopup="dialog" @click=${() => c.show(i)}>${c.name(i.name)}</button>
              <span class="ds">${when ? cs.since(when) : ""}</span>
              <span class="acts">${choose(i, "btn text sm")}${c.ignore(i, n)}</span>
            </li>`;
          })}${c.ghosts.map((g) => html`<li class="ghost ${g.leaving ? "leaving" : ""}">${c.ghost(g)}</li>`)}</ul>`
      : nothing}
  </li>`;
}

/** The line's name may take two lines: "… can't check" is the news and must never be cut off. */
export const cantCheckStyles = css`
  .cant-list li .acts {
    display: inline-flex;
    align-items: center;
    gap: 2px;
  }
  .cant-row .att-name {
    white-space: normal;
    overflow-wrap: anywhere;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }
`;
