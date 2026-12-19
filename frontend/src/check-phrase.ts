/*
 * QA 0.7.1 (P3-8): Device health reports three checks to WatchFor (Devices offline, Low batteries, Critical
 * batteries), and WatchFor opens an incident per check. Each incident's row names its own check's problems ("Coffee
 * plug: offline", "Hallway motion: 15 %"), as the held rows do, never the watch's combined count ("1 device offline · 1
 * low battery") on every row. A check with nothing wrong right now while its incident is still open says so ("OK again
 * — closing the incident"), never the other checks' problems.
 */

import { type BatteryStatus, batteryStrings } from "./batteries";
import { goneStrings } from "./gone-i18n";
import type { DetailItem, WatchDetails } from "./groups";
import type { Strings } from "./i18n";
import { type ItemPhrase, lowerFirst, phraseOn } from "./item-phrase";
import type { IncidentRow } from "./overview";
import type { WfBattery, WfWatch } from "./types";

export type DeviceCheck = "devices_offline" | "batteries_low" | "batteries_critical";

/** Device health's checks, in the order the integration sends their keys and names (check_keys, check_names). */
export const DEVICE_CHECKS: readonly DeviceCheck[] = ["devices_offline", "batteries_low", "batteries_critical"];

/** How many problems a row names before "+2 more". */
const NAMED = 3;

/** Home Assistant's own critical level when the card isn't told a battery's state (an older integration). */
const CRITICAL_PCT = 5;

const isCheck = (key: unknown): key is DeviceCheck => typeof key === "string" && (DEVICE_CHECKS as readonly string[]).includes(key);

/**
 * Which of Device health's checks an incident is about: by its check's key (WatchFor sends it), else by its rule's name
 * at the same place in the watch's check names (an older WatchFor). Null for any other watch or an unknown check.
 */
export function deviceCheckOf(w: Pick<WfWatch, "id" | "check_keys" | "check_names">, checkKey?: string | null, ruleName?: string | null): DeviceCheck | null {
  if (w.id !== "device_health") return null;
  if (checkKey) return isCheck(checkKey) ? checkKey : null;
  if (!ruleName) return null;
  const at = (w.check_names ?? []).indexOf(ruleName);
  if (at < 0) return null;
  const key = w.check_keys?.[at] ?? DEVICE_CHECKS[at];
  return isCheck(key) ? key : null;
}

/** A battery's state as the integration graded it (its battery list), else from its level as Home Assistant does. */
function batteryStatus(x: DetailItem, batteries: readonly WfBattery[] | null | undefined): BatteryStatus {
  const row = x.entityId ? batteries?.find((b) => b?.entity_id === x.entityId) : undefined;
  if (row?.status === "critical" || row?.status === "low") return row.status;
  return typeof x.num === "number" && x.num <= CRITICAL_PCT ? "critical" : "low";
}

/** The problems of one check: every device problem for Devices offline, the batteries in their grade for the others. */
export function deviceCheckItems(check: DeviceCheck, d: WatchDetails, batteries?: readonly WfBattery[] | null): DetailItem[] {
  if (check === "devices_offline") return d.items.filter((x) => x.kind !== "battery");
  const grade: BatteryStatus = check === "batteries_critical" ? "critical" : "low";
  return d.items.filter((x) => x.kind === "battery" && batteryStatus(x, batteries) === grade);
}

/** One problem in a few words, its name first: "Coffee plug: offline", "Hallway motion: 15 %", "Zigbee2MQTT: 3 devices offline". */
function problemWords(x: DetailItem, t: Strings, lang: string, batteries: readonly WfBattery[] | null | undefined): string {
  const bs = batteryStrings(lang);
  if (x.kind === "battery") return `${x.name}: ${x.value ?? lowerFirst(bs.status[batteryStatus(x, batteries)], lang)}`;
  if (x.members?.length) return `${x.name}: ${t.groupOffline(x.members.length)}`;
  if (x.kind === "offline") return `${x.name}: ${lowerFirst(bs.status.offline, lang)}`;
  return x.value ? `${x.name}: ${x.value}` : x.name;
}

/**
 * What one of Device health's checks says on its incident's row. Its problems by name (three at most, then "+2 more"),
 * or, with none right now, that it is OK again and WatchFor closes the incident. Null when the card can't tell (it knows
 * fewer names than problems and none of them is this check's): the incident's own text says it then.
 */
export function deviceCheckPhrase(check: DeviceCheck, d: WatchDetails | null | undefined, batteries: readonly WfBattery[] | null | undefined, t: Strings, lang: string): ItemPhrase | null {
  if (!d) return null;
  const items = deviceCheckItems(check, d, batteries);
  if (!items.length) {
    if (d.partial) return null;
    const closing = goneStrings(lang).okClosing;
    return { kind: "closing", long: closing, short: closing };
  }
  const named = items.slice(0, NAMED).map((x) => problemWords(x, t, lang, batteries));
  const rest = items.length - named.length;
  const long = [...named, ...(rest > 0 ? [t.andMore(rest)] : [])].join(" · ");
  // No times in it: the short one is the same words (the tile's trim drops only times).
  return { kind: "check", long, short: long, named: true };
}

/**
 * An open incident's row (Open incidents): when it is about one of Device health's checks and the watch would say its
 * combined count there, that check's own words; null otherwise (the row says the watch's phrase, as before).
 * `watchPhrase`: the watch's phrase (itemPhrase); `d`: its details (Base.details).
 */
export function incidentCheckWords(
  r: Pick<IncidentRow, "source" | "checkKey" | "rule" | "reason">,
  watchPhrase: ItemPhrase | null,
  d: WatchDetails | null | undefined,
  t: Strings,
  lang: string,
): string | null {
  const i = r.source;
  // Held after a restart, can't check, OK again…: the watch's own words fit every one of its incidents.
  if (i?.kind !== "watches" || watchPhrase?.kind !== "counts") return null;
  const check = deviceCheckOf(i.w, r.checkKey, r.rule);
  if (!check) return null;
  const p = deviceCheckPhrase(check, d, i.w.batteries, t, lang);
  // Fewer names known than problems, none of them this check's: the incident's own text ("" without one).
  return p ? phraseOn("incidentRow", p, lang) : (r.reason ?? "");
}
