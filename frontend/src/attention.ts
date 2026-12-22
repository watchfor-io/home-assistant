/*
 * 0.7.5 (owner, final mockup): Needs attention is one block with its open incidents in it (there is no Open incidents
 * card any more). One row is one incident or one problem with no incident:
 *
 *   - an open incident: WatchFor's, on a monitor, a server, the home's own monitor (one of its watches' checks), or on
 *     none of the dashboard's items. Device health's checks are rows of their own (its devices offline, its low or
 *     critical batteries), as WatchFor opens an incident per check;
 *   - a problem with no incident: an item that needs attention and has none (a monitor degraded, a server over a
 *     limit, a watch failing), and each of Device health's checks with problems and no incident ("2 batteries low").
 *
 * Its title names the thing and says what is wrong ("Garage plug offline", "2 devices offline"). With more than one
 * device its devices are lines under it; with exactly one, that device is the title and its Ignore sits on the row.
 * Order: incidents nobody acknowledged (critical first), then acknowledged ones, then problems (the hero's order). The
 * card's other lines (a watch that can't check, the host over a limit, the home waiting for a slot) are rows too, laid
 * out by the panel. RULES.md in the ops folder says the same for the WatchFor web home page.
 */

import { attentionStrings, type TitleParts } from "./attention-i18n";
import { DEVICE_CHECKS, type DeviceCheck, deviceCheckItems, deviceCheckOf } from "./check-phrase";
import { deviceCheckLabel } from "./incident-lead";
import { goneStrings } from "./gone-i18n";
import { type DetailItem, detailSummary, rowDevices, type WatchDetails } from "./groups";
import { withoutRepeatedNoun } from "./hero-words";
import type { Strings } from "./i18n";
import type { Ghost } from "./ignore";
import { type ItemPhrase, lowerFirst } from "./item-phrase";
import { isCritical, type Item, needsAttention, type WatchItem } from "./model";
import type { IncidentRow, PulseState } from "./overview";
import type { SectionTone } from "./section-tone";
import { isSystemKind } from "./system-i18n";

export interface AttentionTitle extends TitleParts {
  /** Between the thing and what is wrong: a space ("Garage plug offline") or a dash before a phrase ("Backups — …"). */
  sep: string;
  /** What is wrong is good news (OK again, the incident closing): green, never amber. */
  ok?: boolean;
  /** Not judged yet (held after a restart, a grace): grey. */
  muted?: boolean;
}

export interface AttentionRow {
  /** Unique on the page (an incident's entry and number, or the item's key with its check). */
  key: string;
  incident: IncidentRow | null;
  /** The dashboard item it is about (null: an incident on none of them). */
  item: Item | null;
  /** One of Device health's checks (its own row), else null. */
  check: DeviceCheck | null;
  /** The ghosts' group: a check's key on Device health's rows, "" for the whole item. */
  group: string;
  /** Every problem line it covers (a device, a battery, a failing integration…). */
  all: DetailItem[];
  /** The lines shown under it: none with one device (it is the title) or one line that only says the title again. */
  lines: DetailItem[];
  /** Exactly one device or battery: the title names it and its Ignore sits on the row. */
  single: DetailItem | null;
  title: AttentionTitle;
  /** Where it comes from, the start of the row's second line ("Device health", "Low batteries", "Availability Check"). */
  source: string;
  /** A row with no incident: since when, when it is known (its oldest line); "offline for 3 h" on Device health's. */
  sinceMs: number | null;
  /**
   * Its incident is digest-level (severity "info": low batteries by default): WatchFor tells it in the daily digest,
   * never on its own. 0.7.5 (owner: "batteries: no incident, in the digest"): shown as a problem with no incident
   * (no Acknowledge or Resolve), among the problems; its incident gives the link and since when.
   */
  digest: boolean;
  /** Red: a critical incident nobody acknowledged, or a critical problem. */
  critical: boolean;
  acked: boolean;
  /** Nothing wrong any more: kept only for a line's Undo. Never counted. */
  healed: boolean;
  ghosts: Ghost[];
}

export interface AttentionInput {
  details: ReadonlyMap<string, WatchDetails | null>;
  /** The incidents to show, in their order (the search and a tile's filter applied; none when the block shows none). */
  incidents: readonly IncidentRow[];
  /** The items that may be a row (shown, not a watch that can't check, not a certificate another row names). */
  items: readonly Item[];
  /** Rows with no incident too (false: incidents only, as a card set to "Open incidents"). */
  problems: boolean;
  /** A watch's lines just ignored, with their Undo (cant-check.ts ownGhosts). */
  ghosts: (watchKey: string) => Ghost[];
  /** An item's words (item-phrase.ts), as the hero says them. */
  phrase: (i: Item) => ItemPhrase;
  /** The hero's order for items (a Safety watch first, then by severity, the longest out first). */
  order: (a: Item, b: Item) => number;
  /** Where an incident on none of the items comes from ("WatchFor › Payments API"). */
  sourceOf: (r: IncidentRow) => string;
  t: Strings;
  lang: string;
}

/** Device health's checks, worst first, for its rows with no incident. */
const CHECK_ORDER: readonly DeviceCheck[] = ["devices_offline", "batteries_critical", "batteries_low"];

/** A device or a battery: one line the title can name, with its own Ignore. */
export function isSimpleLine(x: DetailItem): boolean {
  return (x.kind === "offline" || x.kind === "battery") && !x.members?.length && !x.entryId && !x.sensorIds?.length && !isSystemKind(x.kind);
}

/** A line with buttons or words of its own (a failing integration, a group, an app or error log): never left out. */
function hasOwnUi(x: DetailItem): boolean {
  return !!x.entryId || !!x.members?.length || !!x.sensorIds?.length || (!!x.state && isSystemKind(x.kind));
}

/** The oldest "since" among the lines (null when none is known). */
function oldest(lines: readonly DetailItem[]): number | null {
  return lines.reduce<number | null>((m, x) => (x.sinceMs !== null && (m === null || x.sinceMs < m) ? x.sinceMs : m), null);
}

/**
 * A phrase from a sensor, a server or a monitor, lower-cased in the middle of a title, but never in German: its nouns
 * keep their capital ("home-nas — Datenträger 94 %"). Our own words ("wieder OK — …") go through lowerFirst.
 */
function midLower(text: string, lang: string): string {
  return lang.split("-")[0] === "de" ? text : lowerFirst(text, lang);
}

/** A phrase in the middle of a title: lower-cased unless it starts with a name or the integration's own words. */
function midPhrase(p: ItemPhrase, lang: string): string {
  return p.named ? p.long : midLower(p.long, lang);
}

/**
 * An incident's own words when no item of the dashboard says them (on none of its items, a second incident on a
 * watch): its title, then what happened when WatchFor says it and the title doesn't already (its reason, times in the
 * profile's format): "Garage bridge offline (since 11:21 AM)", as 0.7.4's row said it.
 */
function incidentTitle(r: IncidentRow, thing: string): AttentionTitle {
  const why = (r.reason ?? "").trim();
  const flat = (x: string) => x.replace(/\s+/gu, " ").trim().toLocaleLowerCase();
  if (!why || r.lead === "reason" || flat(why) === flat(thing)) return { thing, status: "", sep: "" };
  // "Garage bridge" + "Garage bridge offline (since …)": the name said once.
  if (flat(why).startsWith(`${flat(thing)} `)) return { thing, status: why.slice(thing.length).trimStart(), sep: " " };
  return { thing, status: why, sep: " — " };
}

/** The single words a monitor's or server's state is ("down", "offline"): a title says them after a space. */
function isWord(text: string, words: Record<string, string>): boolean {
  const low = text.toLocaleLowerCase();
  return Object.values(words).some((w) => w.toLocaleLowerCase() === low);
}

/** A Device health check's lines summed up as its count words ("1 device offline · 1 integration failing"). */
function subsetSummary(lines: readonly DetailItem[], t: Strings, lang: string, critical: boolean | undefined): string {
  const counts: WatchDetails["counts"] = {};
  for (const x of lines) counts[x.kind] = (counts[x.kind] ?? 0) + (x.kind === "offline" ? rowDevices(x) : 1);
  return detailSummary({ counts, items: [...lines], total: lines.length, partial: false, ...(critical === undefined ? {} : { critical }) }, t, { lang });
}

/** The lines shown under a row: all of two or more; one only when it has buttons or words of its own. */
function shownLines(all: readonly DetailItem[], single: DetailItem | null): DetailItem[] {
  if (single) return [];
  if (all.length >= 2) return [...all];
  return all.filter(hasOwnUi);
}

/** One of Device health's checks: its title, its source, and its single device. */
function deviceCheckRow(i: WatchItem, check: DeviceCheck, all: DetailItem[], d: WatchDetails | null, c: AttentionInput): Pick<AttentionRow, "title" | "source" | "single" | "sinceMs"> {
  const as = attentionStrings(c.lang);
  const label = deviceCheckLabel(check, c.lang);
  const battery = check !== "devices_offline";
  const critical = check === "batteries_critical";
  const since = battery ? null : oldest(all);
  if (!all.length) {
    // Nothing wrong right now while its incident is still open: WatchFor closes it (names unknown: no words of ours).
    // Held after a restart (nothing judged yet): the check's own words, never "OK again" (the batteries aren't known
    // to be fine).
    if (d?.partial || i.watchState === "unknown") return { title: { thing: label, status: "", sep: "" }, source: i.name, single: null, sinceMs: null };
    return { title: { thing: label, status: lowerFirst(goneStrings(c.lang).okClosing, c.lang), sep: " — ", ok: true }, source: i.name, single: null, sinceMs: null };
  }
  const single = all.length === 1 && isSimpleLine(all[0]!) ? all[0]! : null;
  if (single) {
    const status = single.kind === "battery" ? `${as.batteryOne(critical)}${single.value ? ` · ${single.value}` : ""}` : as.deviceOffline;
    return { title: { thing: single.name, status, sep: " " }, source: battery ? label : i.name, single, sinceMs: since };
  }
  if (battery) return { title: { ...as.batteries(all.length, critical), sep: " " }, source: label, single: null, sinceMs: null };
  if (all.every(isSimpleLine)) {
    return { title: { ...as.devicesOffline(all.reduce((n, x) => n + rowDevices(x), 0)), sep: " " }, source: i.name, single: null, sinceMs: since };
  }
  // Devices and failing integrations together: the watch's name, its counts, and the check as the source.
  const said = subsetSummary(all, c.t, c.lang, d?.critical);
  return { title: { thing: i.name, status: midLower(said, c.lang), sep: " — " }, source: label, single: null, sinceMs: since };
}

/** Any item's own row: "Backups — last backup failed", "Mail server down", "Website — SSL 9 d". */
function itemTitle(i: Item, c: AttentionInput): AttentionTitle {
  const p = c.phrase(i);
  const what = midPhrase(p, c.lang);
  if (!what) return { thing: i.name, status: "", sep: "" };
  // Our own words (OK again, held, a grace): lower-cased in every language ("wieder OK — …").
  const ours = p.named ? p.long : lowerFirst(p.long, c.lang);
  if (p.kind === "closing") return { thing: i.name, status: ours, sep: " — ", ok: true };
  if (p.kind === "starting" || p.kind === "grace") return { thing: i.name, status: ours, sep: " — ", muted: true };
  // A watch that can't check: its time is the row's own ("since 14:02"), as its tile says it.
  if (p.kind === "cant") return { thing: i.name, status: midLower(p.short, c.lang), sep: " — " };
  if (i.kind === "monitors") return { thing: i.name, status: what, sep: isWord(what, c.t.status) ? " " : " — " };
  if (i.kind === "hosts") return { thing: i.name, status: what, sep: isWord(what, c.t.hostStatus) ? " " : " — " };
  return { thing: withoutRepeatedNoun(i.name, what), status: what, sep: " — " };
}

/** WatchFor's rule behind a monitor's incident ("Availability Check"), from its title "<monitor>: <rule>". */
export function ruleOf(r: Pick<IncidentRow, "wfTitle" | "monitorName" | "rule">): string | null {
  if (r.rule) return r.rule;
  const name = r.monitorName ?? "";
  return name && r.wfTitle.startsWith(`${name}: `) ? r.wfTitle.slice(name.length + 2).trim() || null : null;
}

/** Where an item's row comes from: Home health, Monitors (its rule, when an incident says it), Servers. */
function itemSource(i: Item, r: IncidentRow | null, title: AttentionTitle, c: AttentionInput): string {
  if (i.kind === "watches") return c.t.homeHealth;
  if (i.kind === "hosts") return c.t.kpiServers;
  const rule = r ? ruleOf(r) : null;
  // "Mail server down" over "Down · open for 3 h" says it twice: the rule only when it adds something.
  return rule && rule.toLocaleLowerCase() !== title.status.toLocaleLowerCase() ? rule : c.t.kpiMonitors;
}

/**
 * 0.7.5 (owner: "batteries: no incident, in the digest"): an incident WatchFor tells only in its daily digest (severity
 * "info": low batteries by default, any check set to "Digest"). Never counted or listed as an incident; its row is a
 * problem's.
 */
export function isDigestIncident(r: { severity?: string | null }): boolean {
  return r.severity === "info";
}

/**
 * Every row of the block, in its order. The panel adds its own lines (can't check, the host, a slot) and draws them.
 */
export function attentionRows(c: AttentionInput): AttentionRow[] {
  const rows: AttentionRow[] = [];
  /** Device health's checks (and whole items) an incident row already covers. */
  const covered = new Set<string>();
  const dh = (i: Item | null): i is WatchItem => !!i && i.kind === "watches" && i.w.id === "device_health";

  for (const r of c.incidents) {
    const i = r.source;
    const digest = isDigestIncident(r);
    const acked = !digest && r.acknowledged;
    const critical = !acked && !digest && isCritical(r.severity);
    const base = { key: `inc:${r.key}`, incident: r, item: i, digest, critical, acked, healed: false };
    const d = i?.kind === "watches" ? (c.details.get(i.key) ?? null) : null;
    const check = dh(i) ? deviceCheckOf(i.w, r.checkKey, r.rule) : null;
    if (dh(i) && check && !covered.has(`${i.key}|${check}`)) {
      covered.add(`${i.key}|${check}`);
      const all = d ? deviceCheckItems(check, d, i.w.batteries) : [];
      const ghosts = c.ghosts(i.key).filter((g) => (g.group ?? "") === check);
      // A digest-level one with nothing left (its battery just ignored, or replaced): as a problem's row that healed —
      // its name only, not counted, never "closing the incident" (it was never one here).
      const healed = digest && !all.length && !d?.partial;
      const made = healed ? { title: { thing: deviceCheckLabel(check, c.lang), status: "", sep: "" }, source: i.name, single: null, sinceMs: null } : deviceCheckRow(i, check, all, d, c);
      // OK again, its incident still closing: amber, never red (as 0.7.4).
      rows.push({ ...base, ...made, critical: base.critical && !made.title.ok, healed, check, group: check, all, lines: shownLines(all, made.single), sinceMs: null, ghosts });
      continue;
    }
    if (i?.kind === "watches" && !covered.has(i.key)) {
      // The watch's first incident carries its lines; a second one on it (its "sensors gone") says only itself.
      covered.add(i.key);
      if (dh(i)) for (const k of DEVICE_CHECKS) covered.add(`${i.key}|${k}`);
      const all = d?.items ?? [];
      const title = itemTitle(i, c);
      rows.push({ ...base, critical: base.critical && !title.ok, check: null, group: "", all, lines: shownLines(all, null), single: null, title, source: itemSource(i, r, title, c), sinceMs: null, ghosts: c.ghosts(i.key) });
      continue;
    }
    if (i) {
      // Two or more incidents on one monitor or server: each says its rule, so they never share one name ("Shop API
      // down" twice, every button's label the same).
      covered.add(i.key);
      const rule = i.kind !== "watches" && c.incidents.filter((x) => x.source?.key === i.key).length > 1 ? (ruleOf(r) ?? r.wfTitle) : null;
      const title = i.kind === "watches" ? incidentTitle(r, r.title) : rule ? { thing: i.name, status: rule, sep: " — " } : itemTitle(i, c);
      rows.push({ ...base, check: null, group: "", all: [], lines: [], single: null, title, source: itemSource(i, r, title, c), sinceMs: null, ghosts: [] });
      continue;
    }
    // On none of the dashboard's items (a monitor this card doesn't show, the home itself): WatchFor's own words.
    // On this home's monitor but no watch shows it (a check turned off while its incident is open, a watch this card
    // doesn't know): the card's words for it, else its rule's name, from Home health; never the home's name ("Home:
    // Backups", "Home · Backups").
    const onHome = r.home !== undefined;
    const thing = onHome && !r.lead && r.rule ? r.rule : r.title;
    rows.push({ ...base, check: null, group: "", all: [], lines: [], single: null, title: incidentTitle(r, thing), source: onHome ? c.t.homeHealth : c.sourceOf(r), sinceMs: null, ghosts: [] });
  }

  // Nobody on it (critical first), then acknowledged ones (critical first too).
  const worst = (r: AttentionRow) => Number(!isCritical(r.incident?.severity ?? null));
  const order = (a: AttentionRow, b: AttentionRow) => Number(!a.critical) - Number(!b.critical) || Number(a.acked) - Number(b.acked) || worst(a) - worst(b);
  const incidents = rows.filter((r) => !r.digest).sort(order);
  // Digest-level incidents among the problems (the last of them).
  const digests = rows.filter((r) => r.digest);
  // Incidents only (the Open incidents filter, `part: incidents`): no digest-level ones, as the hero's count.
  if (!c.problems) return incidents;

  const problems: AttentionRow[] = [];
  for (const i of [...c.items].sort(c.order)) {
    const ghosts = c.ghosts(i.key);
    const needs = needsAttention(i);
    if (!needs && !ghosts.length) continue;
    const critical = i.severity === "problem";
    const d = i.kind === "watches" ? (c.details.get(i.key) ?? null) : null;
    if (dh(i) && !covered.has(i.key)) {
      // Device health: a row per check with problems and no incident of its own; a line just ignored keeps its row.
      let made = 0;
      for (const check of CHECK_ORDER) {
        if (covered.has(`${i.key}|${check}`)) continue;
        const all = d ? deviceCheckItems(check, d, i.w.batteries) : [];
        const mine = ghosts.filter((g) => (g.group ?? "") === check);
        if (!all.length && !mine.length) continue;
        made++;
        const parts = all.length ? deviceCheckRow(i, check, all, d, c) : { title: { thing: deviceCheckLabel(check, c.lang), status: "", sep: "" }, source: i.name, single: null, sinceMs: null };
        problems.push({
          key: `item:${i.key}|${check}`,
          incident: null,
          item: i,
          check,
          group: check,
          all,
          lines: shownLines(all, parts.single),
          ...parts,
          digest: false,
          critical: critical && check === "devices_offline" && all.length > 0,
          acked: false,
          healed: !all.length,
          ghosts: mine,
        });
      }
      // A line ignored from elsewhere (its dialog) has no check: it goes with the watch's first row.
      const loose = ghosts.filter((g) => !g.group);
      const first = problems.find((p) => p.item === i) ?? rows.find((p) => p.item === i);
      if (loose.length && first) first.ghosts = [...first.ghosts, ...loose];
      // Its incidents' rows and its checks' rows say it all; with neither (no lines known), the watch's own row below.
      if (made || first) continue;
    }
    if (covered.has(i.key)) continue;
    const all = d?.items ?? [];
    const title = itemTitle(i, c);
    const own = dh(i) ? ghosts.filter((g) => !g.group) : ghosts;
    problems.push({
      key: `item:${i.key}`,
      incident: null,
      item: i,
      check: null,
      group: "",
      all,
      lines: shownLines(all, null),
      single: null,
      title,
      source: itemSource(i, null, title, c),
      sinceMs: i.kind === "watches" ? oldest(all) : null,
      digest: false,
      critical,
      acked: false,
      healed: !needs,
      ghosts: own,
    });
  }
  // Digest-level ones last: WatchFor tells them once a day.
  const critical = problems.filter((r) => r.critical);
  return [...incidents, ...critical, ...problems.filter((r) => !r.critical), ...digests];
}

/** The rows that count (an Undo kept on screen doesn't: nothing there needs attention any more). */
export function countedRows(rows: readonly AttentionRow[]): AttentionRow[] {
  return rows.filter((r) => !r.healed);
}

/**
 * Critical and nobody on it: a critical row, or a critical incident nobody acknowledged even while its row is calm (the
 * watch OK again, closing the incident): the hero's dot, Home health and Open incidents count it a problem too.
 */
export function unackedCritical(r: AttentionRow): boolean {
  return r.critical || (!!r.incident && !r.acked && !r.digest && isCritical(r.incident.severity));
}

/** The Needs attention badge's colour: the block's count, and the hero's count and dot. */
export type BadgeTone = SectionTone | "acked";

/**
 * 0.7.5 (owner): red while anything critical is unacknowledged; calm blue ("acked", WatchFor's primary) once every
 * row is an acknowledged incident; else the block's own tone (amber; grey with only watches that can't check). A row
 * nobody can acknowledge (a problem with no incident, low batteries, a watch that can't check, the host over a limit,
 * a home waiting for a slot: `others`) keeps it amber.
 */
export function attentionBadgeTone(counted: readonly AttentionRow[], others: number, tone: SectionTone): BadgeTone {
  if (tone === "error" || counted.some(unackedCritical)) return "error";
  if (counted.length && !others && counted.every((r) => !!r.incident && r.acked)) return "acked";
  return tone;
}

/**
 * 0.7.5 (owner): the hero's dot with a count is the badge's colour. Kept as it is when it already says that colour (its
 * ping or calm beat); else red pings, amber and blue stay calm. Grey (only watches that can't check): the dot as it is.
 */
export function badgeDot(tone: BadgeTone, dot: { state: PulseState; ping: boolean }): { state: PulseState; ping: boolean } {
  const state: PulseState | null = tone === "error" ? "problem" : tone === "warning" ? "warning" : tone === "acked" ? "acked" : null;
  if (!state || state === dot.state) return dot;
  return { state, ping: state === "problem" };
}

/**
 * The header's summary at the right: "1 incident", "1 incident · 1 more", "1 incident · acknowledged", "2 incidents · 1
 * acknowledged · 3 more". Nothing without an incident (the count says it).
 */
export function attentionSummary(rows: readonly AttentionRow[], extra: number, lang: string): string {
  const as = attentionStrings(lang);
  const counted = countedRows(rows);
  const incidents = counted.filter((r) => r.incident && !r.digest);
  if (!incidents.length) return "";
  const acked = incidents.filter((r) => r.acked).length;
  const more = counted.length - incidents.length + extra;
  return [
    as.incidents(incidents.length),
    acked === incidents.length ? as.allAcked(incidents.length) : acked ? as.someAcked(acked) : null,
    more > 0 ? as.more(more) : null,
  ]
    .filter(Boolean)
    .join(" · ");
}
