/*
 * "Needs attention" when all is clear: what is coming up, what happened recently, and one tip for
 * something not used yet. Only data the integration already has (no extra requests); each list is
 * hidden when empty.
 */

import { type Expiry, watchIconKey } from "./groups";
import { toMillis } from "./format";
import type { Item } from "./model";
import type { HomeAssistant, WfEntry } from "./types";

declare const __VERSION__: string;
/** The release this card came with (build.mjs puts the manifest's version in); "vdev" only unbuilt. */
const RELEASE_TAG = `v${typeof __VERSION__ === "string" ? __VERSION__ : "dev"}`;

/** Certificates within 30 days and domains within 60 count as "coming up". */
export const CERT_SOON_DAYS = 30;
export const DOMAIN_SOON_DAYS = 60;
export const MAX_COMING = 3;
export const MAX_RECENT = 2;
/** An incident resolved longer ago than this is old news. */
export const RECENT_DAYS = 30;
const DAY = 86_400_000;

export interface ComingRow {
  key: string;
  kind: "certificate" | "domain" | "maintenance";
  name: string;
  /** When it happens (ms). */
  at: number;
  /** Certificates and domains: days left (negative once expired). */
  days: number | null;
  monitorId: string | null;
  entryId: string;
  url: string | null;
}

/** Up to three things ahead, soonest first: certificate and domain expiries, maintenance windows. */
export function comingUp(expiries: Expiry[], entries: WfEntry[], now: number): ComingRow[] {
  const rows: ComingRow[] = [];
  for (const e of expiries) {
    const limit = e.kind === "domain" ? DOMAIN_SOON_DAYS : CERT_SOON_DAYS;
    if (e.days > limit) continue;
    const at = toMillis(e.expiresAt) ?? now + e.days * DAY;
    rows.push({ key: `x|${e.key}`, kind: e.kind, name: e.name, at, days: e.days, monitorId: e.monitorId, entryId: e.entryId, url: e.url });
  }
  for (const entry of entries) {
    for (const w of entry.extras?.maintenance ?? []) {
      const at = toMillis(w?.starts_at ?? null);
      if (!w || at === null || at < now) continue;
      const ids = w.monitor_ids ?? [];
      rows.push({ key: `m|${entry.entry_id}|${w.id}`, kind: "maintenance", name: w.name, at, days: null, monitorId: ids.length === 1 ? ids[0]! : null, entryId: entry.entry_id, url: w.url ?? null });
    }
  }
  return rows.sort((a, b) => a.at - b.at || a.name.localeCompare(b.name)).slice(0, MAX_COMING);
}

export interface RecentRow {
  key: string;
  kind: "incident" | "backup";
  name: string;
  /** Resolved at / last backup at (ms). */
  at: number;
  /** Incidents: how long it lasted (ms), when known. */
  lastedMs: number | null;
  monitorId: string | null;
  entryId: string;
  url: string | null;
  /** Backups: the watch's item key (opens its detail). */
  itemKey: string | null;
}

/** Up to two recent facts: the last resolved incident, then when the last backup was (Backups watch OK). */
export function recently(entries: WfEntry[], items: Item[], now: number): RecentRow[] {
  const rows: RecentRow[] = [];
  let last: RecentRow | null = null;
  for (const entry of entries) {
    const r = entry.extras?.last_resolved;
    const at = toMillis(r?.resolved_at ?? null);
    if (!r || at === null || at > now + 60_000 || now - at > RECENT_DAYS * DAY) continue;
    if (last && last.at >= at) continue;
    const started = toMillis(r.started_at ?? null);
    last = {
      key: `i|${entry.entry_id}|${r.id}`,
      kind: "incident",
      name: r.monitor_name || r.title || "",
      at,
      lastedMs: started !== null && started <= at ? at - started : null,
      monitorId: r.monitor_id ?? null,
      entryId: entry.entry_id,
      url: r.url ?? null,
      itemKey: null,
    };
  }
  if (last && last.name) rows.push(last);
  const backups = items.find((i) => i.kind === "watches" && watchIconKey(i.w) === "backup" && i.watchState === "ok");
  if (backups && backups.kind === "watches") {
    const at = toMillis(backups.w.last_success_at ?? null);
    if (at !== null && at <= now + 60_000) {
      rows.push({ key: `b|${backups.key}`, kind: "backup", name: backups.name, at, lastedMs: null, monitorId: null, entryId: backups.entryId, url: null, itemKey: backups.key });
    }
  }
  return rows.slice(0, MAX_RECENT);
}

export type TipId = "flash_lights" | "announce" | "battery_watch" | "sensor_groups";
/** In the order they are offered. */
export const TIP_ORDER: TipId[] = ["flash_lights", "announce", "battery_watch", "sensor_groups"];

export interface TipContext {
  admin: boolean;
  dismissed: string[];
  usage: { automations?: boolean; flash?: boolean; announce?: boolean };
  lights: boolean;
  speakers: boolean;
  /** Home Assistant has battery sensors. */
  batteries: boolean;
  /** Device health (or a watch of its own) already watches batteries. */
  batteryWatched: boolean;
  /** Where to turn sensor groups on (WatchFor offers them, none is on yet). */
  sensorGroupsUrl: string | null;
}

/** What Home Assistant and the payload say about which tips would be news. */
export function tipContext(hass: HomeAssistant | undefined, entries: WfEntry[], items: Item[]): TipContext {
  const states = hass?.states ?? {};
  const ids = Object.keys(states);
  const usage = { automations: false, flash: false, announce: false };
  const dismissed = new Set<string>();
  let sensorGroupsUrl: string | null = null;
  for (const e of entries) {
    const u = e.extras?.usage;
    usage.automations ||= !!u?.automations;
    usage.flash ||= !!u?.flash;
    usage.announce ||= !!u?.announce;
    for (const d of e.extras?.tips_dismissed ?? []) dismissed.add(d);
    sensorGroupsUrl ??= e.extras?.sensor_groups_offer ?? null;
  }
  const watches = items.filter((i): i is Extract<Item, { kind: "watches" }> => i.kind === "watches");
  const batteryWatched = watches.some((i) => (i.w.id === "device_health" && (i.w.scope?.batteries ?? 0) > 0) || watchIconKey(i.w) === "battery");
  return {
    admin: !!hass?.user?.is_admin,
    dismissed: [...dismissed],
    usage,
    lights: ids.some((id) => id.startsWith("light.")),
    speakers: ids.some((id) => id.startsWith("media_player.") || id.startsWith("assist_satellite.")),
    batteries: ids.some((id) => id.startsWith("sensor.") && states[id]?.attributes?.device_class === "battery"),
    batteryWatched,
    sensorGroupsUrl,
  };
}

/** At most one tip: the first that is news to this home, not dismissed, and that the viewer can act on (admins only). */
export function pickTip(c: TipContext): TipId | null {
  if (!c.admin) return null;
  const eligible: Record<TipId, boolean> = {
    flash_lights: c.lights && !c.usage.flash,
    announce: c.speakers && !c.usage.announce,
    battery_watch: c.batteries && !c.batteryWatched,
    sensor_groups: !!c.sensorGroupsUrl,
  };
  return TIP_ORDER.find((id) => eligible[id] && !c.dismissed.includes(id)) ?? null;
}

/**
 * One of our blueprints already imported (0.6.5): its path in Home Assistant, found by the file name and where it
 * came from (`blueprint/list`), so the tip opens a new automation from it instead of importing it again.
 */
export function importedBlueprint(list: unknown, file: "flash_lights" | "announce_incidents"): string | null {
  if (!list || typeof list !== "object") return null;
  for (const [path, v] of Object.entries(list as Record<string, unknown>)) {
    if (!path.endsWith(`/${file}.yaml`) && path !== `${file}.yaml`) continue;
    const meta = v && typeof v === "object" && "metadata" in v ? (v as { metadata?: { source_url?: unknown } }).metadata : undefined;
    const source = typeof meta?.source_url === "string" ? meta.source_url : "";
    if (path.startsWith("watchfor") || source.includes("watchfor-io/home-assistant")) return path;
  }
  return null;
}

/**
 * Home Assistant's own "import blueprint" page for one of our blueprints: the file of this very release (its tag,
 * 0.6.7), never whatever `main` holds at the moment of the click.
 */
export function blueprintImportPath(file: "flash_lights" | "announce_incidents"): string {
  const url = `https://raw.githubusercontent.com/watchfor-io/home-assistant/${RELEASE_TAG}/blueprints/automation/watchfor/${file}.yaml`;
  return `/_my_redirect/blueprint_import?blueprint_url=${encodeURIComponent(url)}`;
}
