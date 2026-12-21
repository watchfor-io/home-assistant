/* Pure helpers for the v2 dashboard: monitor families, watch icons + details, expiries, "since" labels. */

import { dayIn, hourStyle, relativeTime, serverWallClock, shownZone, timeGlue, toMillis } from "./format";
import { cantCheckStrings } from "./cant-check-i18n";
import { NBSP } from "./nbsp";
import type { Strings } from "./i18n";
import { isSystemKind, systemStrings } from "./system-i18n";
import type { StatusPayload, WfMonitor, WfWatch, WfWatchItem } from "./types";

/* ------------------------------------------------------------------ */
/* Monitor families (dashboard grouping). */

export type GroupId = "web" | "certs" | "dnsmail" | "heartbeats" | "network" | "other";
export const GROUP_ORDER: readonly GroupId[] = ["web", "certs", "dnsmail", "heartbeats", "network", "other"];

const TYPE_GROUP: Record<string, GroupId> = {};
const add = (g: GroupId, types: string[]) => {
  for (const t of types) TYPE_GROUP[t] = g;
};
add("web", ["http", "https", "keyword", "api", "browser", "playwright", "mcp", "grpc", "websocket", "cdn", "sitemap", "favicon", "brotli", "cms", "integrity", "seo", "safe_browsing"]);
add("certs", ["ssl", "tls", "certificate", "rdap", "domain", "breach"]);
add("dnsmail", ["dns", "smtp", "imap", "pop3", "email_policy", "email_roundtrip", "blacklist", "mail"]);
add("heartbeats", ["heartbeat", "cron", "push"]);
add("network", ["icmp", "ping", "mtr", "tcp", "udp", "port", "ports", "ntp", "ftp", "sftp"]);

export function monitorGroup(type: string | null | undefined): GroupId {
  return TYPE_GROUP[String(type ?? "").toLowerCase()] ?? "other";
}

/* ------------------------------------------------------------------ */
/* Watch presentation. */

export type WatchIconKey =
  | "ha"
  | "backup"
  | "devices"
  | "system"
  | "water"
  | "smoke"
  | "door"
  | "window"
  | "fridge"
  | "garage"
  | "battery"
  | "temperature"
  | "appliance"
  | "motion"
  | "zigbee"
  | "light"
  | "lock"
  | "generic";

const PRESET_ICON: Record<string, WatchIconKey> = {
  alive: "ha",
  online: "ha",
  backups: "backup",
  device_health: "devices",
  system_health: "system",
};

// Ordered: the first match wins. English + Lithuanian stems.
const KEYWORDS: [RegExp, WatchIconKey][] = [
  [/home assistant online|ha online|namai prisijung/i, "ha"],
  [/backup|atsargin|kopij/i, "backup"],
  [/water|leak|flood|vanden|vanduo|nutek|užliej|uzliej/i, "water"],
  [/smoke|gas\b|\bco\b|carbon|fire|dūm|dum|duj|gaisr/i, "smoke"],
  [/garage|garaž|garaz/i, "garage"],
  [/window|lang/i, "window"],
  [/door|dur[yi]/i, "door"],
  [/freez|fridge|šaldy|saldy|šaldik|saldik/i, "fridge"],
  [/batter|bater/i, "battery"],
  [/temp|heat|šilum|silum|karšt|karst/i, "temperature"],
  [/zigbee|zha|z2m/i, "zigbee"],
  [/motion|judes/i, "motion"],
  [/appliance|washer|dishwasher|dryer|skalb|indaplov|džiovykl|prietais/i, "appliance"],
  [/light|šviest|sviest/i, "light"],
  [/lock|spyn/i, "lock"],
  [/device|įrengin|irengin/i, "devices"],
  [/system|sistem/i, "system"],
];

export function watchIconKey(w: Pick<WfWatch, "id" | "name" | "icon">): WatchIconKey {
  const preset = PRESET_ICON[String(w.id ?? "").toLowerCase()];
  if (preset) return preset;
  const hint = String(w.icon ?? "").toLowerCase();
  const name = `${hint} ${w.name ?? ""}`;
  for (const [re, key] of KEYWORDS) if (re.test(name)) return key;
  return "generic";
}

/** Is this the "Home Assistant online" dead-man switch? */
export function isAliveWatch(w: Pick<WfWatch, "id" | "name" | "icon">): boolean {
  return watchIconKey(w) === "ha";
}

/* ------------------------------------------------------------------ */
/* Watch details: structured `items` from the integration, or parsed from the human `reason`. */

export type DetailKind =
  | "offline"
  | "battery"
  | "update"
  | "repair"
  | "integration"
  | "recorder"
  | "restarts"
  | "error_spike"
  | "addon_stopped"
  | "backup"
  | "coordinator"
  | "entity"
  | "stale"
  | "problem";

export interface DetailItem {
  kind: DetailKind;
  name: string;
  sinceMs: number | null;
  value: string | null;
  entityId: string | null;
  deviceId: string | null;
  /** 0.3.2+: the number behind value (batteries), the integration, the threshold, "tv"/"speaker"/"console". */
  num?: number | null;
  integration?: string | null;
  threshold?: number | null;
  hint?: string | null;
  /** A group's devices (e.g. every device of an integration that went offline together). */
  members?: DetailItem[];
  /** 0.4.3+: named in the watch, gone from Home Assistant. */
  missing?: boolean;
  /** 0.6.5+, a failing integration: its entry, title, why (unreachable, retrying, reauth, …), Home Assistant's words, devices. */
  entryId?: string | null;
  title?: string | null;
  entryState?: string | null;
  detail?: string | null;
  deviceIds?: string[];
  /**
   * 0.7: a System health row without a config entry (the recorder, unexpected restarts, a reboot required): its state
   * in words, one more line about what to do, and its own icon. Shown as it is: never a code.
   */
  state?: string | null;
  /**
   * QA 0.7.1 (rc): the integration's state code of a Backups, Zigbee coordinator or battery row ("not_set_up",
   * "too_old", "offline", "no_entity", "low"). Never shown as it is: its words are backupWords / coordinatorWords and,
   * for one row, row-words.ts. It sat in `state`, and the dialog printed "too_old" / "no_entity" on the row.
   */
  code?: string | null;
  note?: string | null;
  icon?: string | null;
  /** 0.7, a watch that can't check: its sensors that can't report (Ignore offers to stop counting them). */
  sensorIds?: string[];
  /** 0.7 QA: what the line says after each Ignore choice (naming the sensor, not the watch). */
  ignoredTexts?: { back: string; day: string; good: string };
  /** 0.7.2, an error spike or a stopped app: what its Ignore names (an integration's error log, the app's slug). */
  key?: string | null;
}

export interface WatchDetails {
  /** Problems per kind (true totals, even when only a few names are known). */
  counts: Partial<Record<DetailKind, number>>;
  items: DetailItem[];
  total: number;
  /** Names known for fewer problems than counted (the reason text lists at most a few). */
  partial: boolean;
  /**
   * QA 0.7.1: how WatchFor alerts on the watch now (its item's severity): false (a warning) says its plain counts as
   * "1 needs attention", never "1 problem": "problem" is for critical only, as the Home health tile's word. Unset
   * (no item to ask): as before.
   */
  critical?: boolean;
}

/** The watch's details with how WatchFor alerts on it now (see ``WatchDetails.critical``). */
export function withSeverity(d: WatchDetails | null, critical: boolean): WatchDetails | null {
  return d ? { ...d, critical } : d;
}

/** Counts that only say "problem" (a watch of your own, Backups, the Zigbee coordinator): the severity-aware words then. */
const PLAIN_KINDS: ReadonlySet<DetailKind> = new Set<DetailKind>(["backup", "coordinator", "entity", "stale", "problem"]);

/**
 * What the words from a state code may say beyond the code: `now` for a time ago ("last backup 3 d ago"), `time` (a
 * clock time in the user's format) for since when ("Zigbee2MQTT Bridge offline since 18:59"). Without `time` the
 * same words without it: the Home health tile's short form.
 */
export interface DetailWordsCtx {
  now?: number | undefined;
  lang?: string | undefined;
  time?: ((value: number) => string | null) | undefined;
}

function countWord(d: WatchDetails, k: DetailKind, t: Strings, c: DetailWordsCtx): string {
  const n = d.counts[k] ?? 0;
  // Backups and the Zigbee coordinator say what is wrong, from their items' state codes; an older integration (no
  // code) as before.
  const said = k === "backup" ? backupWords(d, t, c.now) : k === "coordinator" ? coordinatorWords(d, t, c) : null;
  if (said) return said;
  // 0.7.2's System health rows in their own words ("1 error spike", "1 app stopped").
  if (isSystemKind(k)) return systemStrings(t.lang).count(k, n);
  return d.critical === false && PLAIN_KINDS.has(k) ? t.needAttention(n) : t.detailCount(k, n);
}

/** The state codes of the Zigbee coordinator's items (zigbee.py coordinator_status), each with words of its own. */
export const COORDINATOR_CODES = ["offline", "unavailable", "mqtt_not_loaded", "no_entity", "not_loaded", "repair"] as const;

/** A code's words, mid-sentence, without the time (describe.py zigbee_<code>, the status part, the integration as written). */
function coordinatorSaid(code: string | null | undefined, name: string, t: Strings): string | null {
  switch (code) {
    case "offline":
      return t.coordinatorOffline(name);
    case "unavailable":
      return t.coordinatorUnavailable(name);
    case "mqtt_not_loaded":
      return t.coordinatorMqttNotLoaded(name);
    case "no_entity":
      return t.coordinatorNoEntity(name);
    case "not_loaded":
      return t.coordinatorNotLoaded(name);
    case "repair":
      return t.coordinatorRepair(name);
    default:
      return null;
  }
}

/**
 * QA 0.7.1 batch 10 (stage): the Zigbee coordinator in words from its items' state codes (zigbee.py), each coordinator
 * by its name, with since when it is down where its row says (every code but repair: watches.py keeps the time it went
 * down): "Zigbee2MQTT Bridge offline since 18:59", "Zigbee2MQTT Bridge: no status from Zigbee2MQTT since 18:59",
 * "Zigbee2MQTT Bridge: MQTT integration not running since 18:59", "Zigbee2MQTT Bridge: Connection state sensor missing
 * or disabled since 18:59", "ZHA not running since 18:59", "ZHA reports a problem". It said "Zigbee coordinator — 1
 * needs attention". The time always comes last, so the Home health tile's words (without it) are the start of these.
 * Null when one has no code (an older integration) or one this card doesn't know: the count then, as before.
 */
export function coordinatorWords(d: WatchDetails, t: Strings, c: DetailWordsCtx = {}): string | null {
  const items = d.items.filter((x) => x.kind === "coordinator");
  if (!items.length || items.length !== (d.counts.coordinator ?? 0)) return null;
  const cs = cantCheckStrings(c.lang);
  const words: string[] = [];
  for (const x of items) {
    const said = coordinatorSaid(x.code, x.name, t);
    if (!said) return null;
    words.push(withSince(said, x, cs, c));
  }
  return words.join(" · ");
}

/** "… since 18:59", the time kept together on a line (as a held alarm's "offline since 03:57 PM"); as is without it. */
function withSince(said: string, x: Pick<DetailItem, "sinceMs">, cs: ReturnType<typeof cantCheckStrings>, c: DetailWordsCtx): string {
  const at = c.time && x.sinceMs !== null ? c.time(x.sinceMs) : null;
  return at ? `${said} ${cs.since(at).replace(/ /g, NBSP).replace(new RegExp(`,${NBSP}`, "g"), ", ")}` : said;
}

/**
 * QA 0.7.1 (rc): one Backups or Zigbee coordinator row's words, for its own row in the watch's dialog (the name is
 * beside them): "Last backup 6 d ago", "Automatic backups not set up", "Offline since 22:29", "Connection state sensor
 * missing or disabled since 22:29" (the coordinator's words less its name, which they start with). Mid-sentence, the
 * row capitalizes them. Null for any other row, or a code this card doesn't know (the row then says what it said).
 */
export function codeWords(x: DetailItem, t: Strings, c: DetailWordsCtx = {}): string | null {
  if (x.kind === "backup") return backupItemWords(x, t, c.now);
  if (x.kind !== "coordinator") return null;
  const said = coordinatorSaid(x.code, x.name, t);
  if (!said) return null;
  // Every coordinator's words start with its name ("Zigbee2MQTT Bridge offline", "Bridge : capteur …").
  const bare = said.startsWith(x.name) ? said.slice(x.name.length).replace(/^\s*:\s*|^\s+/, "") : said;
  return withSince(bare || said, x, cantCheckStrings(c.lang), c);
}

/**
 * The codes whose reason from the integration says more than the card's words: what to check or where to look
 * (describe.py zigbee_unavailable "— check that Zigbee2MQTT and the MQTT broker are running", zigbee_not_loaded "— is
 * the Zigbee radio plugged in?", zigbee_repair "(Settings › Repairs)"). The others' reasons only say the status again.
 */
const COORDINATOR_ADVICE = new Set<string>(["unavailable", "not_loaded", "repair"]);

/**
 * QA 0.7.1 batch 10: the card says the coordinator's status in its own words; the integration's advice (bc8abe5) is
 * then shown nowhere. Its reason, as the integration wrote it, for the dialog's one muted line under "What's wrong";
 * null when a coordinator's reason only says its status again (offline, the MQTT integration not running, the sensor
 * gone) or the watch has no coordinator row.
 */
export function coordinatorAdvice(w: Pick<WfWatch, "reason" | "items">): string | null {
  // card_items sends only the rows that are down (a coordinator row is never "quiet").
  const rows = (w.items ?? []).filter((x) => x.kind === "coordinator");
  if (!rows.some((x) => COORDINATOR_ADVICE.has(x.state ?? ""))) return null;
  return w.reason?.trim() || null;
}

/** The state codes Backups' item carries (watches.py, BackupWatch.evaluate). */
export const BACKUP_CODES = ["not_set_up", "never", "failed", "too_old"] as const;

/**
 * QA 0.7.1 (real HA): Backups in words, mid-sentence, from its item's state code (watches.py): "automatic backups not
 * set up", "no backup yet", "last backup failed", "last backup 3 d ago" (from its last success, as the card says a
 * time ago). It said only "1 needs attention" in the hero, on the Home health tile, in Needs attention and on its own
 * tile: the reason was lost. Null without a code (an older integration) or a code it doesn't know: the count then.
 */
export function backupWords(d: WatchDetails, t: Strings, now?: number): string | null {
  const items = d.items.filter((x) => x.kind === "backup");
  if (items.length !== 1 || (d.counts.backup ?? 0) !== 1) return null;
  return backupItemWords(items[0]!, t, now);
}

/** A Backups row's words from its code (watches.py BackupWatch.evaluate); null without one it knows. */
function backupItemWords(x: DetailItem, t: Strings, now?: number): string | null {
  switch (x.code) {
    case "not_set_up":
      return t.backupNotSetUp;
    case "never":
      return t.backupNever;
    case "failed":
      return t.backupFailed;
    case "too_old": {
      const ago = now === undefined ? null : relativeTime(x.sinceMs, now, t);
      return ago ? t.lastBackup(ago) : null;
    }
    default:
      return null;
  }
}

function kindOf(raw: string | null | undefined): DetailKind {
  const k = String(raw ?? "").toLowerCase();
  if (k === "offline" || k === "unavailable") return "offline";
  if (k === "battery" || k === "batteries") return "battery";
  if (k === "update" || k === "updates") return "update";
  if (k === "repair" || k === "repairs") return "repair";
  if (k === "integration" || k === "integrations") return "integration";
  // 0.7: System health's own rows, each with its own words (never "1 integration failing" / "1 problem").
  if (k === "recorder") return "recorder";
  if (k === "restarts") return "restarts";
  // 0.7.2: an integration logging far more errors than usual; an app that should run but is stopped.
  if (k === "error_spike") return "error_spike";
  if (k === "addon_stopped") return "addon_stopped";
  if (k === "backup") return "backup";
  // QA 0.7.1 batch 10: the Zigbee coordinator's own rows (a bridge offline), words from their state codes.
  if (k === "coordinator") return "coordinator";
  if (k === "stale") return "stale";
  // 0.7.3: a deadline missed (the card words it, deadline.ts): counted as a sensor's problem, as before.
  if (k === "entity" || k === "event_missing") return "entity";
  return "problem";
}

function kindFromLabel(label: string): DetailKind {
  if (/offline|unavailable|ryšio|rysio|neprisijung|atsijung/i.test(label)) return "offline";
  if (/batter|bater/i.test(label)) return "battery";
  if (/update|atnaujin/i.test(label)) return "update";
  if (/repair|taisym|remont/i.test(label)) return "repair";
  if (/integration|integracij/i.test(label)) return "integration";
  return "problem";
}

/** "20:49" (today) or "2026-12-11 20:49" (Home Assistant's time, 0.7.2 QA: in its zone) → epoch ms. */
export function parseLocalTime(text: string, now: number): number | null {
  const full = /(\d{4})-(\d{2})-(\d{2})[ T](\d{1,2}):(\d{2})/.exec(text);
  if (full) {
    const [, y, mo, d, h, mi] = full;
    return serverWallClock(Number(h), Number(mi), now, [Number(y), Number(mo), Number(d)]);
  }
  const hm = /(?:^|\D)(\d{1,2}):(\d{2})(?!\d)/.exec(text);
  if (hm) return serverWallClock(Number(hm[1]), Number(hm[2]), now);
  return null;
}

const ITEM_UNAVAILABLE = /^(.+?)\s+(?:unavailable|–\s*nėra ryšio|- nėra ryšio|nėra ryšio)\s*\((?:since|nuo)\s+(.+)\)$/i;
const ITEM_BATTERY = /^(.+?)\s+(\d+(?:[.,]\d+)?)\s*%$/;
const ITEM_BATTERY_LOW = /^(.+?)\s+(?:battery low|–\s*senka baterija)$/i;
const MORE = /\s+(?:and|ir dar)\s+(\d+)(?:\s+more)?\s*$/i;

/** Parse the integration's human reason ("Offline devices (23): A unavailable (since 20:49), … and 18 more. Low batteries (3): …"). */
export function parseReason(reason: string, now: number): WatchDetails | null {
  const parts = reason.split(/\.\s+(?=\p{Lu})/u);
  const counts: Partial<Record<DetailKind, number>> = {};
  const items: DetailItem[] = [];
  let total = 0;
  for (const part of parts) {
    const m = /^(.+?)\s*\((\d+)\):\s*(.+?)\.?$/s.exec(part.trim());
    if (!m) continue;
    const kind = kindFromLabel(m[1]!);
    const count = Number(m[2]);
    counts[kind] = (counts[kind] ?? 0) + count;
    total += count;
    const list = m[3]!.replace(MORE, "");
    for (const raw of list.split(/,\s+/)) {
      const text = raw.trim();
      if (!text) continue;
      let name = text;
      let sinceMs: number | null = null;
      let value: string | null = null;
      const u = ITEM_UNAVAILABLE.exec(text);
      const b = ITEM_BATTERY.exec(text);
      const bl = ITEM_BATTERY_LOW.exec(text);
      if (u) {
        name = u[1]!;
        sinceMs = parseLocalTime(u[2]!, now);
      } else if (b && kind === "battery") {
        name = b[1]!;
        value = `${b[2]}${NBSP}%`;
      } else if (bl) {
        name = bl[1]!;
      }
      items.push({ kind, name, sinceMs, value, entityId: null, deviceId: null });
    }
  }
  if (!total) return null;
  return { counts, items, total, partial: items.length < total };
}

/** Lines listed but not counted (0.3.3+): offline TVs, speakers and consoles left out by the switch. */
export function quietItems(w: WfWatch): DetailItem[] {
  return (Array.isArray(w.items) ? w.items : [])
    .filter((x): x is WfWatchItem => !!x && typeof x.name === "string" && !!x.quiet)
    .map((x) => ({
      // A TV or speaker left out, or (0.7) an info line such as "Reboot required to apply settings".
      kind: x.kind === "repair" ? ("repair" as const) : ("offline" as const),
      name: x.name,
      sinceMs: toMillis(x.since ?? null),
      value: null,
      entityId: x.entity_id ?? null,
      deviceId: x.device_id ?? null,
      integration: x.integration ?? null,
      hint: x.hint ?? null,
      state: x.kind === "repair" ? (x.state ?? null) : null,
      icon: x.icon ?? null,
    }));
}

/** 0.7.4: a failing integration's states that mean its server is away (Matter Server, Z-Wave JS), or back. */
const SERVER_DOWN = new Set(["matter_down", "matter_back", "zwave_down", "zwave_back"]);

/**
 * 0.7.4: how many devices an offline row stands for. A group's or a hub's that can't reach its server: the count
 * its row says (Matter counts a node with its endpoints once: "4 devices", never its 6 entries; a group of more
 * than the card's 100 rows keeps its count). Anything else: one.
 */
export function rowDevices(x: Pick<DetailItem, "kind" | "members" | "num" | "entryId">): number {
  const counted = typeof x.num === "number" && x.num > 0 ? x.num : null;
  if (x.members?.length) return counted ?? x.members.length;
  if (x.kind === "offline" && x.entryId && counted) return counted;
  return 1;
}

export function watchDetails(w: WfWatch, now: number): WatchDetails | null {
  // Quiet (not counted) lines are no problem: see quietItems().
  if (Array.isArray(w.items) && w.items.some((x) => !!x && !x.quiet && x.kind !== "removed")) {
    const counts: Partial<Record<DetailKind, number>> = {};
    const all = w.items
      // 0.5.0: removed sensors have their own block (watchfor-gone) with the fixes.
      .filter((x): x is WfWatchItem => !!x && typeof x.name === "string" && !x.quiet && x.kind !== "removed")
      .map((x) => {
        // An integration 0.7 batch 2 sent for the recorder (no config entry) is the recorder's own row.
        const kind = !x.entry_id && x.kind === "integration" && x.integration === "recorder" ? "recorder" : kindOf(x.kind);
        // QA batch 10: the reading keeps its unit ("-5 °C" never wraps); display only.
        const value = x.value === null || x.value === undefined || x.value === "" ? null : `${x.value}${x.unit ? `${NBSP}${x.unit}` : ""}`;
        const item: DetailItem = {
          kind,
          name: x.name,
          sinceMs: toMillis(x.since ?? null),
          value,
          entityId: x.entity_id ?? null,
          deviceId: x.device_id ?? null,
          num: typeof x.value === "number" ? x.value : null,
          integration: x.integration ?? null,
          threshold: typeof x.threshold === "number" ? x.threshold : null,
          hint: x.hint ?? null,
        };
        if (x.state === "missing") item.missing = true;
        // 0.7: System health's own rows (no config entry): the recorder not recording, unexpected restarts.
        if (!x.entry_id && x.state && (kind === "integration" || kind === "recorder" || kind === "restarts" || isSystemKind(kind))) {
          item.state = x.state;
          item.note = x.detail ?? null;
        }
        // QA 0.7.1: Backups', the Zigbee coordinator's and a battery's state codes, read for their words (backupWords,
        // coordinatorWords, row-words.ts), never in `state` (shown as it is).
        if ((kind === "backup" || kind === "coordinator" || kind === "battery") && x.state) item.code = x.state;
        if (x.key && isSystemKind(kind)) item.key = x.key;
        if (x.icon) item.icon = x.icon;
        if (x.entry_id) {
          // 0.6.5: an integration that can't reach its device is a device offline ("1 device offline"), not an
          // integration failing; the row still says what fails and offers its fixes.
          // 0.7.4: Matter or Z-Wave JS that can't reach its server: its devices offline (as many as its row says).
          if (x.entry_state === "unreachable" || SERVER_DOWN.has(x.entry_state ?? "")) item.kind = "offline";
          item.entryId = x.entry_id;
          item.title = x.title ?? null;
          item.entryState = x.entry_state ?? null;
          item.detail = x.detail ?? null;
          item.deviceIds = Array.isArray(x.device_ids) ? x.device_ids.filter((d): d is string => typeof d === "string") : [];
        }
        return { item, group: x.group ?? null };
      });
    // Grouped devices sit under their summary row (one row for an integration that went offline).
    const items: DetailItem[] = [];
    for (const { item, group } of all) {
      if (group) continue;
      const members = all.filter((m) => m.group === item.name && item.kind === "integration").map((m) => m.item);
      if (members.length) {
        item.kind = "offline";
        item.members = members;
        counts.offline = (counts.offline ?? 0) + rowDevices(item);
      } else if (item.kind === "offline") {
        counts.offline = (counts.offline ?? 0) + rowDevices(item);
      } else if (item.kind === "restarts") {
        // How many restarts (the row's value), not how many rows: "2 unexpected restarts in the last 24 hours".
        counts.restarts = (counts.restarts ?? 0) + (typeof item.num === "number" && item.num > 0 ? item.num : 1);
      } else counts[item.kind] = (counts[item.kind] ?? 0) + 1;
      items.push(item);
    }
    const shown = items.reduce((n, x) => n + rowDevices(x), 0);
    const total = typeof w.problems === "number" && w.problems > shown ? w.problems : items.length;
    return { counts, items, total, partial: total > items.length };
  }
  if (w.reason && String(w.state).toLowerCase() === "failing") return parseReason(w.reason, now);
  return null;
}

/**
 * QA 0.7.1: what a failing watch of your own says, as the integration words it ("Hall door Contact: open"): its
 * sensors by name with their reading. Its count ("1 problem") says nothing a headline doesn't already: "1 problem: Door
 * or window left open — 1 problem". Null for a preset (it counts: "4 low batteries"), a watch not failing, or no words.
 */
export function ownWatchReason(w: Pick<WfWatch, "kind" | "state" | "reason">): string | null {
  if (w.kind !== "custom" || String(w.state).toLowerCase() !== "failing") return null;
  return w.reason?.trim() || null;
}

/**
 * "23 devices offline · 3 low batteries". `c` for the words from a state code that say a time ago ("last backup 3 d
 * ago") or since when ("Zigbee2MQTT Bridge offline since 18:59"; without `c.time`, "Zigbee2MQTT Bridge offline").
 */
export function detailSummary(d: WatchDetails, t: Strings, c: DetailWordsCtx = {}): string {
  return DETAIL_ORDER.filter((k) => d.counts[k])
    .map((k) => countWord(d, k, t, c))
    .join(" · ");
}

const DETAIL_ORDER: DetailKind[] = ["offline", "battery", "update", "repair", "integration", "recorder", "restarts", "error_spike", "addon_stopped", "coordinator", "backup", "stale", "entity", "problem"];

/**
 * "23 offline · 3 low batteries": the same, short enough for a tile's line (0.7: "23 devices offline · 3 l…" was cut
 * off on the Device health tile). ``offlineShort`` says "23 offline" in the card's language.
 */
export function detailSummaryShort(d: WatchDetails, t: Strings, offlineShort: (n: number) => string): string {
  return DETAIL_ORDER.filter((k) => d.counts[k])
    .map((k) => (k === "offline" ? offlineShort(d.counts[k] ?? 0) : countWord(d, k, t, {})))
    .join(" · ");
}

/* ------------------------------------------------------------------ */
/* "since yesterday 20:49" */

const timeFmtCache = new Map<string, Intl.DateTimeFormat>();
function fmt(lang: string, opts: Intl.DateTimeFormatOptions, key: string): Intl.DateTimeFormat {
  const k = `${lang}|${key}|${opts.timeZone ?? ""}`;
  let f = timeFmtCache.get(k);
  if (!f) {
    try {
      f = new Intl.DateTimeFormat(lang, opts);
    } catch {
      f = new Intl.DateTimeFormat("en", opts);
    }
    timeFmtCache.set(k, f);
  }
  return f;
}

/**
 * "since 20:49", "since Dec 11, 20:49": in the profile's time zone (0.7.2 QA), its days too. 0.7.2 QA final: one day
 * style on the card: another day is its date and time, as every other time says it (clockTime, "opened …", an
 * incident's own "(since …)"), never "yesterday" beside "Dec 19" on one screen; round 6: also weeks back.
 */
export function sinceLabel(ms: number | null, now: number, t: Strings, lang = "en", hour12?: boolean): string | null {
  if (ms === null || !Number.isFinite(ms)) return null;
  const d = new Date(ms);
  const zone = shownZone();
  const days = Math.round((Date.parse(dayIn(now, zone)) - Date.parse(dayIn(ms, zone))) / 86_400_000);
  const h12 = hour12 === undefined ? {} : { hour12 };
  const tz = zone ? { timeZone: zone } : {};
  const hour = hourStyle(lang, hour12);
  const time = timeGlue(fmt(lang, { hour, minute: "2-digit", ...h12, ...tz }, `t${hour12}`).format(d));
  if (days <= 0) return t.sinceToday(time);
  return t.sinceDate(timeGlue(fmt(lang, { month: "short", day: "numeric", hour, minute: "2-digit", ...h12, ...tz }, `mdt${hour12}`).format(d)));
}

/* ------------------------------------------------------------------ */
/* Certificates & domains. */

export interface Expiry {
  key: string;
  monitorId: string | null;
  entryId: string;
  name: string;
  kind: "certificate" | "domain";
  days: number;
  expiresAt: string | null;
  target: string | null;
  url: string | null;
  entityId: string | null;
  /** From an SSL / RDAP monitor (preferred over an HTTP monitor's certificate). */
  dedicated: boolean;
}

/** The host a certificate or domain belongs to ("shop.example.com" from "https://shop.example.com/x" or "…:443"). */
function expiryHost(x: Pick<Expiry, "target" | "name">): string {
  return String(x.target ?? x.name).replace(/^[a-z]+:\/\//i, "").replace(/[:/].*$/, "").toLowerCase();
}

export function collectExpiries(payload: StatusPayload | undefined, opts: { entryId?: string | undefined; tags?: string[] }): Expiry[] {
  const out = new Map<string, Expiry>();
  const tags = (opts.tags ?? []).map((x) => x.toLowerCase());
  for (const e of payload?.entries ?? []) {
    if (opts.entryId && e.entry_id !== opts.entryId) continue;
    const byId = new Map<string, WfMonitor>();
    for (const m of e.monitors ?? []) {
      if (!m?.id) continue;
      byId.set(m.id, m);
      if (tags.length && !(m.tags ?? []).some((x) => tags.includes(String(x).toLowerCase()))) continue;
      const dedicated = ["ssl", "tls", "certificate", "rdap", "domain"].includes(String(m.type ?? "").toLowerCase());
      const base = { monitorId: m.id, entryId: e.entry_id, name: m.name, target: m.target ?? null, url: m.dashboard_url ?? null, entityId: m.entity_id ?? null, dedicated };
      if (typeof m.ssl_days_left === "number") {
        out.set(`${m.id}|certificate`, { ...base, key: `${m.id}|certificate`, kind: "certificate", days: m.ssl_days_left, expiresAt: m.ssl_expires_at ?? null });
      }
      if (typeof m.domain_days_left === "number") {
        out.set(`${m.id}|domain`, { ...base, key: `${m.id}|domain`, kind: "domain", days: m.domain_days_left, expiresAt: m.domain_expires_at ?? null });
      }
    }
    for (const x of e.expiring ?? []) {
      if (!x) continue;
      const kind = x.kind === "domain" ? "domain" : "certificate";
      const key = `${x.monitor_id ?? x.name}|${kind}`;
      if (out.has(key)) continue;
      const m = x.monitor_id ? byId.get(x.monitor_id) : undefined;
      if (tags.length && m && !(m.tags ?? []).some((y) => tags.includes(String(y).toLowerCase()))) continue;
      const at = toMillis(x.expires_at ?? null);
      const days = typeof x.days_left === "number" ? x.days_left : at === null ? null : Math.floor((at - Date.now()) / 86_400_000);
      if (days === null) continue;
      out.set(key, {
        key,
        monitorId: x.monitor_id ?? null,
        entryId: e.entry_id,
        name: x.name || m?.name || x.target || "?",
        kind,
        days,
        expiresAt: x.expires_at ?? null,
        target: x.target ?? m?.target ?? null,
        url: m?.dashboard_url ?? null,
        entityId: m?.entity_id ?? null,
        dedicated: true,
      });
    }
  }
  // An HTTP monitor and an SSL monitor of the same host report the same certificate: keep one (the SSL/RDAP one).
  const best = new Map<string, Expiry>();
  for (const x of out.values()) {
    const k = `${x.kind}|${expiryHost(x)}`;
    const cur = best.get(k);
    if (!cur || (x.dedicated && !cur.dedicated)) best.set(k, x);
  }
  return [...best.values()].sort((a, b) => a.days - b.days || a.name.localeCompare(b.name));
}

/** QA batch 8: a certificate or domain monitor that has not reported an expiry yet (listed as "No report yet"). */
export type UnreportedExpiry = Omit<Expiry, "days" | "expiresAt">;

const CERT_TYPES = new Set(["ssl", "tls", "certificate"]);
const DOMAIN_TYPES = new Set(["rdap", "domain"]);

/** A certificate (SSL) or domain (RDAP) monitor: its expiry is what it reports. */
export function expiryMonitor(type: string | null | undefined): boolean {
  const x = String(type ?? "").toLowerCase();
  return CERT_TYPES.has(x) || DOMAIN_TYPES.has(x);
}

/**
 * QA batch 8: the SSL / RDAP monitors with no expiry yet (just added, or WatchFor has not read it), by name. The
 * Certificates & domains card lists them with "No report yet" instead of saying there are none.
 */
export function collectUnreportedExpiries(
  payload: StatusPayload | undefined,
  opts: { entryId?: string | undefined; tags?: string[] },
  known: readonly Expiry[] = collectExpiries(payload, opts),
): UnreportedExpiry[] {
  const tags = (opts.tags ?? []).map((x) => x.toLowerCase());
  // Another monitor of the same host already reports it (an HTTP monitor's certificate): that row says it.
  const reported = new Set(known.map((x) => `${x.kind}|${expiryHost(x)}`));
  const out: UnreportedExpiry[] = [];
  for (const e of payload?.entries ?? []) {
    if (opts.entryId && e.entry_id !== opts.entryId) continue;
    for (const m of e.monitors ?? []) {
      if (!m?.id) continue;
      const type = String(m.type ?? "").toLowerCase();
      const kind = CERT_TYPES.has(type) ? "certificate" : DOMAIN_TYPES.has(type) ? "domain" : null;
      if (!kind || typeof (kind === "domain" ? m.domain_days_left : m.ssl_days_left) === "number") continue;
      if (tags.length && !(m.tags ?? []).some((x) => tags.includes(String(x).toLowerCase()))) continue;
      if (reported.has(`${kind}|${expiryHost({ target: m.target ?? null, name: m.name })}`)) continue;
      out.push({
        key: `${m.id}|${kind}`,
        monitorId: m.id,
        entryId: e.entry_id,
        name: m.name,
        kind,
        target: m.target ?? null,
        url: m.dashboard_url ?? null,
        entityId: m.entity_id ?? null,
        dedicated: true,
      });
    }
  }
  return out.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
}

export type ExpiryTone = "error" | "warning" | "success";
/** ≤ 7 days red, ≤ 30 days amber, otherwise green. */
export function expiryTone(days: number): ExpiryTone {
  if (days <= 7) return "error";
  if (days <= 30) return "warning";
  return "success";
}
