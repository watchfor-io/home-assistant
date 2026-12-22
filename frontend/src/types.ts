/** Websocket contract served by the WatchFor integration (see FRONTEND-NOTES.md). */

export type MonitorStatus = "up" | "down" | "degraded" | "paused" | "pending" | "unknown";
export type WatchState = "ok" | "failing" | "unknown";

export interface OpenIncident {
  id: string | number;
  title?: string | null;
  started_at?: string | number | null;
  acknowledged?: boolean | null;
  severity?: string | null;
  /** The incident in WatchFor (0.2.1+). */
  url?: string | null;
}

/**
 * 0.7.3, the card's own (never sent): a watch's incident on one of its checks known by key is shown as the card's words
 * (`title`, see incident-lead.ts); WatchFor's title is kept in `wf_title`, and `lead` says where `title` came from.
 */
export interface ShownIncident extends OpenIncident {
  wf_title?: string | null;
  lead?: "label" | "reason" | null;
}

/** One open incident of the organization (`entries[].incidents`, integration 0.2.1+). */
export interface WfIncident {
  id: string | number;
  title?: string | null;
  monitor_id?: string | null;
  monitor_name?: string | null;
  /** 0.7+: the alert rule's name; in home mode it is the check's (a watch's incidents on the home's monitor). */
  rule_name?: string | null;
  /** 0.7+ (QA): the home check it is about, by key (matched in any language). */
  check_key?: string | null;
  /**
   * 0.7.3 review: `reason` is the home's own words for its check (the card may lead with them); false for WatchFor's
   * fixed English ("Sensors gone from Home Assistant", its fallback, a private home's counts).
   */
  home_words?: boolean | null;
  /** 0.7.3 QA: the language its title and reason are in (Home Assistant's); the card names it in the user's when it differs. */
  lang?: string | null;
  /** 0.7.3 QA: a "must happen by" watch's incident: the deadline it missed ("06:00"), worded by the card. */
  missed_time?: string | null;
  severity?: string | null;
  acknowledged?: boolean | null;
  started_at?: string | null;
  reason?: string | null;
  url?: string | null;
}

export interface WfMonitor {
  id: string;
  name: string;
  type?: string | null;
  target?: string | null;
  status: MonitorStatus | string;
  response_time_ms?: number | null;
  uptime_pct_30d?: number | null;
  last_check_at?: string | number | null;
  ssl_days_left?: number | null;
  /** Requested from the integration (FRONTEND-NOTES §9): RDAP monitors' domain expiry. Optional. */
  domain_days_left?: number | null;
  ssl_expires_at?: string | null;
  domain_expires_at?: string | null;
  open_incident?: OpenIncident | null;
  entity_id?: string | null;
  /** Home Assistant device of the monitor (0.3.0+): the Automate… menu needs it. */
  device_id?: string | null;
  /** The device triggers Home Assistant offers for it (0.3.0+): Automate… shows only these. */
  triggers?: string[] | null;
  tags?: string[] | null;
  dashboard_url?: string | null;
  /** In a WatchFor maintenance window (alerts held). */
  maintenance?: boolean | null;
  /** 0.4.5+: the last check failed but WatchFor opened no incident (not confirmed); the status stays up. */
  last_check_failed?: boolean | null;
  in_home_assistant?: boolean | null;
}

export interface WfHost {
  id: string;
  name: string;
  status?: string | null;
  cpu_pct?: number | null;
  mem_pct?: number | null;
  disk_pct?: number | null;
  last_seen_at?: string | number | null;
  entity_id?: string | null;
  device_id?: string | null;
  /** The device triggers Home Assistant offers for it (0.3.0+): Automate… shows only these. */
  triggers?: string[] | null;
  dashboard_url?: string | null;
}

/** One concrete problem behind a watch (requested, FRONTEND-NOTES §9; the card falls back to parsing `reason`). */
export interface WfWatchItem {
  kind?: "offline" | "battery" | "entity" | "stale" | "update" | "repair" | "integration" | "backup" | "restarts" | "error_spike" | "addon_stopped" | string | null;
  name: string;
  since?: string | number | null;
  value?: number | string | null;
  /** "missing" (0.4.3+): named in the watch, gone from Home Assistant. */
  state?: string | null;
  unit?: string | null;
  entity_id?: string | null;
  device_id?: string | null;
  /** 0.2.2+: the summary row this device belongs to (an integration whose devices all went offline). */
  group?: string | null;
  /** 0.3.2+: for "Ignore" - its integration, the battery threshold, and "tv"/"speaker"/"console" (probably switched off). */
  integration?: string | null;
  threshold?: number | null;
  hint?: "tv" | "speaker" | "console" | string | null;
  /** 0.3.3+: listed but not counted (a TV left out by the TVs-and-speakers switch). */
  quiet?: boolean | null;
  /** 0.6.5+, a failing integration (local only): its entry, its title, why it fails, Home Assistant's own words, its devices. */
  entry_id?: string | null;
  title?: string | null;
  entry_state?: "unreachable" | "retrying" | "reauth" | "setup_error" | "migration_error" | string | null;
  detail?: string | null;
  device_ids?: string[] | null;
  /** An mdi icon for the row (0.7: System health's recorder, restarts, reboot-required rows). */
  icon?: string | null;
  /** 0.7.2, "error_spike" / "addon_stopped": what its Ignore names (an integration's error log, an app's slug). */
  key?: string | null;
}

/** 0.2.2+: an integration whose devices went offline together (device health suggests to stop watching it). */
export interface WfAbandoned {
  domain: string;
  name: string;
  count: number;
  since?: string | null;
}

/** 0.7.2: one Zigbee coordinator that can't speak, and what it hides from a watch. */
export interface WfZigbeeHeld {
  name: string;
  count: number;
  unit: "devices" | "sensors";
}

export interface WfWatch {
  id: string;
  name: string;
  kind?: "preset" | "custom" | string | null;
  state?: WatchState | string | null;
  reason?: string | null;
  /** Optional, requested: number of problems, structured items, an mdi icon hint. */
  problems?: number | null;
  items?: WfWatchItem[] | null;
  icon?: string | null;
  /** When Home Assistant last reported this watch and how WatchFor waits (integration 0.2.1+). */
  last_ping_at?: string | null;
  ping_every_s?: number | null;
  alert_after_s?: number | null;
  /** Device health only (0.2.2+): running integrations, how many it watches, how many for batteries. */
  scope?: { integrations: number; watched: number; batteries: number } | null;
  /** Device health only (0.3.2+): watched devices per integration of the problems, the battery threshold, how many are left out. */
  integrations?: Record<string, { name: string; devices: number }> | null;
  battery_threshold?: number | null;
  ignored?: number | null;
  /** 0.4.5+: offline TVs, speakers and consoles the switch doesn't count now ("Not counted: N"; before, part of ignored). */
  not_counted?: number | null;
  /** 0.3.1+: how WatchFor alerts on this watch; a failing "warning" watch is amber, "critical" red. */
  severity?: "critical" | "warning" | string | null;
  /** 0.7.1+: every check of it turned off in WatchFor (WatchFor won't alert; the card says so on a problem). */
  alerts_off?: boolean | null;
  abandoned?: WfAbandoned[] | null;
  /** The watch's binary sensor and the organization device (0.3.0+), for device automations. */
  entity_id?: string | null;
  device_id?: string | null;
  /** The device triggers Home Assistant offers for it (0.3.0+): Automate… shows only these. */
  triggers?: string[] | null;
  /** 0.4.3+: entities the watch names that Home Assistant no longer has (removed or renamed). */
  missing?: string[] | null;
  /** Backups (0.4.5+): when the last successful backup was. */
  last_success_at?: string | null;
  /** 0.5.0+: sensors gone from Home Assistant (counted), with the best replacement found. */
  sensors_gone?: WfGoneSensor[] | null;
  /** 0.5.0+: sensors turned off by the person (not checked). */
  sensors_off?: { entity_id: string; name: string }[] | null;
  /** 0.5.0+: sensors that can't report, with the integration that isn't running (if known). */
  cant_report?: { entity_id: string; name: string; integration?: string | null; turned_off?: boolean | null }[] | null;
  /** 0.5.0+: waiting for a sensor (its check paused in WatchFor, history kept), and the sensors it waits to replace. */
  waiting?: boolean | null;
  waiting_for?: { entity_id: string; name: string }[] | null;
  /** 0.6.5+: why it has no verdict (starting, first_check, waiting_for_sensor, …) and until when, if known. */
  pending?: string | null;
  pending_until?: string | null;
  /** 0.7.1 QA: "not_seen_yet": the sensors it waits for, by name (the card says it in the user's language). */
  pending_sensors?: string[] | null;
  /**
   * 0.7.1+, held after a restart: of what it reads that reported before (`total`), how much is back (`back`), and what
   * that is ("devices" or "sensors"). The hold ends once all are back; `pending_until` stays the latest it ends.
   */
  back?: number | null;
  total?: number | null;
  back_unit?: string | null;
  /**
   * 0.7.2: what a Zigbee coordinator away past its grace hides from it (Zigbee2MQTT Bridge offline), per coordinator:
   * its name, how many, and what ("devices" for Device health, "sensors" for a watch). The card says they aren't
   * checked.
   */
  zigbee_held?: WfZigbeeHeld[] | null;
  /** 0.7.2 QA: with `zigbee_held`, how many it watches in all (held ones too): "Not checked: 6 of 7". */
  zigbee_total?: number | null;
  /** 0.7.2 QA final: OK on the rest, some of it held: its reason without the held part (the status says that). */
  reason_checked?: string | null;
  /**
   * 0.7.1 QA (pending "grace"): bad, but not alerting yet by design (the Zigbee bridge's 2 min, a watch's "for 10
   * minutes"): what it waits on, how it reads now (null: private, or not the same for all), when WatchFor alerts.
   */
  grace_until?: string | null;
  grace_name?: string | null;
  grace_what?: string | null;
  /** 0.7.4: "app_not_started" | "app_stopped" (apps that should start at boot, stopped, not alerting yet), and how many. */
  grace_kind?: string | null;
  grace_count?: number | null;
  /** 0.6.5+, a home's watch: the names WatchFor's rules carry for this watch's checks (its recent incidents). */
  check_names?: string[] | null;
  /** 0.7+ (QA): its checks' keys (an incident's rule names its check by key, in any language). */
  check_keys?: string[] | null;
  /** 0.7+: a Safety watch (leak, smoke, a door): the card nudges about it first. */
  safety?: boolean | null;
  /** 0.7+: every sensor it checks can't report (outside a start or a planned outage), each since when and how many watches check it. */
  /** 0.7.2 QA: `cause`, the integration that keeps it from reporting ("Zigbee2MQTT"), when that is known. */
  cant_check?: { entity_id: string; name: string; since?: string | null; watches?: number | null; cause?: string | null }[] | null;
  /**
   * 0.7 (contract v3.2): sensors whose last reading was the alarm and that can't report now. The watch stays failing
   * (its alarm stands); the card adds "sensor offline since …" beside it, never "can't check".
   */
  alarm_offline?: WfAlarmOffline[] | null;
  /** 0.7.1, Device health only: every battery device (local: the card's payload), lowest first. */
  batteries?: WfBattery[] | null;
  /** 0.5.0+: what it does when every sensor is gone: critical, warning or notify. */
  gone_mode?: string | null;
  fix_url?: string | null;
}

export interface WfCandidate {
  entity_id: string;
  name: string;
  /** same_sensor | same_device | similar_name | new | same_kind */
  reason?: string | null;
  strong?: boolean | null;
  integration?: string | null;
}

export interface WfGoneSensor {
  entity_id: string;
  name: string;
  since?: string | null;
  /** leak or smoke: nothing protects that spot now. */
  safety?: "leak" | "smoke" | string | null;
  suggestion?: WfCandidate | null;
}

/** 0.5.0+: Zigbee2MQTT's Availability is off (or waiting for a restart) and a sensor here would miss it. */
export interface WfZ2mAvailability {
  state: "off" | "restart" | "on" | string;
  dismissed?: boolean | null;
  hours?: number | null;
  sensors?: number | null;
  url?: string | null;
}

/** What "Needs attention" adds when all is clear (integration 0.4.5+): only data the integration already has. */
export interface WfExtras {
  /** Maintenance windows starting within two weeks for monitors shown in Home Assistant (soonest first). */
  maintenance?: { id: string; name: string; starts_at: string; duration_minutes?: number | null; monitor_ids?: string[] | null; url?: string | null }[] | null;
  /** The incident seen resolving last (any monitor of the organization). */
  last_resolved?: {
    id: string | number;
    title?: string | null;
    monitor_id?: string | null;
    monitor_name?: string | null;
    started_at?: string | null;
    resolved_at?: string | null;
    url?: string | null;
  } | null;
  /** What automations already do with WatchFor. */
  usage?: { automations?: boolean; flash?: boolean; announce?: boolean } | null;
  /** Tips someone closed for good (every user and device). */
  tips_dismissed?: string[] | null;
}

/** Requested pass-through of the API summary's `expiring.soonest` (certificate + domain expiries). */
export interface WfExpiry {
  monitor_id?: string | null;
  name?: string | null;
  kind?: "certificate" | "domain" | string | null;
  target?: string | null;
  expires_at?: string | null;
  days_left?: number | null;
}

export interface WfOrganization {
  id?: string | null;
  name?: string | null;
  dashboard_url?: string | null;
}

export interface WfEntry {
  entry_id: string;
  organization?: WfOrganization | null;
  updated_at?: string | number | null;
  open_incidents?: number | null;
  /** All monitors in the organization; the payload may carry fewer (problems first). */
  monitors_total?: number | null;
  monitors_truncated?: boolean | null;
  /** Monitors whose certificate/domain expiry the integration hasn't read yet (a few per poll). */
  expiry_pending?: number | null;
  /** false while the integration can't reach WatchFor (data is the last known state). */
  available?: boolean | null;
  health_score?: number | null;
  expiring?: WfExpiry[] | null;
  incidents?: WfIncident[] | null;
  monitors?: WfMonitor[] | null;
  hosts?: WfHost[] | null;
  watches?: WfWatch[] | null;
  extras?: WfExtras | null;
  /** 0.5.0+: the Zigbee2MQTT Availability tip (null when there's nothing to offer). */
  z2m_availability?: WfZ2mAvailability | null;
  /** 0.7+: the machine Home Assistant runs on (the Host tile and dialog). */
  host?: WfHaHost | null;
  /** 0.6.0+: the home in WatchFor (null before it is registered); 0.6.5+ also its monitor (a watch's incidents are that monitor's). */
  home?: WfHome | null;
  /** 0.7+: what this connection may change in WatchFor (absent: "write"). */
  access?: WfAccess | null;
  /** 0.7+: WatchFor Homes isn't available for this organization (404): nothing is sent, watches are checked in Home Assistant only. */
  homes_unavailable?: boolean | null;
  /** QA 0.7: updated from 0.5/0.6 (told to stay on 0.6.x while Homes isn't available); false: a new install. */
  upgraded?: boolean | null;
  /** 0.7+: this connection can't add the home (403: a member, a read scope, a "this home only" key of another install); Repairs offers Reconnect. */
  home_blocked?: boolean | null;
  /** 0.7+: the home was removed in WatchFor (nothing watches it from outside); Repairs offers to add it again. */
  home_removed?: boolean | null;
  /** 0.7+: other homes in the organization with a problem (never shown here), and the Homes page; null: none. */
  other_homes?: { problems: number; url: string } | null;
  /** 0.6.5+: integrations Device health can't reach for a long time (a gentle nudge, never an alert). */
  long_offline?: WfLongOffline[] | null;
  /** 0.6.7+: "Administrators only" and this user isn't one: monitors, hosts and incidents are left out. */
  monitors_hidden?: boolean | null;
  /** 0.5.0+: Ignored & paused, and the "silenced for a while" reminder. */
  silenced?: { rows?: WfSilencedRow[] | null; reminder?: { count: number; signature: string } | null } | null;
}

/**
 * 0.7+: "write" may change anything an admin can; "home_only" (scope homes:own) may change only this home in WatchFor
 * (not monitors, incidents or maintenance windows); "read" changes nothing (and has no home).
 */
export type WfAccess = "write" | "home_only" | "read";

/** The home in WatchFor (0.6.0+). */
export interface WfHome {
  state?: string | null;
  url?: string | null;
  last_report_at?: string | null;
  monitor_id?: string | null;
  /** 0.7+: the watches beyond the home's check limit, by name: not sent to WatchFor. */
  over_limit?: string[] | null;
  /** 0.7+: how many checks a home sends at most (64). */
  check_limit?: number | null;
  /** 0.7+, waiting for a slot: where to free one (WatchFor's Homes page) and the plans. */
  slots_url?: string | null;
  plans_url?: string | null;
  /** 0.7.1+: the home's Alerting page in WatchFor (administrators only; null for anyone else). */
  alerting_url?: string | null;
}

/** 0.7+: the machine Home Assistant runs on: readings, limits, verdicts and its sensors. */
export interface WfHaHost {
  /** supervisor | psutil; null: no source on this install. */
  source?: string | null;
  /** no_source | permission | error (why there is no reading now). */
  unavailable?: string | null;
  /** Switched off in the settings: the check is paused, the numbers still show. */
  enabled?: boolean | null;
  /** The host_resources check: ok | problem | unknown | paused. */
  status?: string | null;
  installation?: string | null;
  /** Settings › System › Hardware (Home Assistant OS only). */
  hardware_page?: string | null;
  limits?: {
    cpu_pct: number;
    cpu_for_s: number;
    mem_pct: number;
    mem_for_s: number;
    disk_pct: number;
    disk_free_min_bytes: number;
    db_max_bytes?: number | null;
  } | null;
  /** Per resource (host_cpu, host_memory, host_disk, host_database): ok | over (not long enough yet) | problem. */
  verdicts?: Record<string, string> | null;
  over_since?: Record<string, string> | null;
  reading?: {
    cpu_pct: number;
    mem_pct: number;
    disk_pct: number;
    disk_free_bytes: number;
    disk_total_bytes: number;
    mem_used_bytes: number;
    mem_total_bytes: number;
    db_bytes?: number | null;
    sampled_at?: string | null;
  } | null;
  /** The sensors' entity ids by key (host_cpu, host_memory, host_disk, host_disk_free, host_database). */
  sensors?: Record<string, string | null> | null;
  /** One of the home's checks in WatchFor now (registered, not off): Home health counts it. */
  check?: boolean | null;
}

/** 0.6.5+: an integration whose device has been out of reach for long (Device health's "remove it or fix it?"). */
export interface WfLongOffline {
  entry_id: string;
  name: string;
  domain: string;
  device_ids?: string[] | null;
  offline_since?: string | null;
  days?: number | null;
}

export interface WfSilencedRow {
  group: "muted" | "ignored" | "waiting" | string;
  kind: "device" | "battery" | "entity" | "media" | "watch" | "integration" | string;
  key: string;
  name: string;
  /** unsnooze_device | unsnooze_battery | include_device | include_entity | count_media_device | pick,
   *  0.6.5: unsnooze_config_entry | include_config_entry (an integration),
   *  0.7.2: unsnooze_error_log | unignore_error_log ("errors"), unsnooze_addon | unignore_addon ("addon"). */
  action: string;
  /** 0.6.5, an integration muted for a while: "until_loaded" (until it works again) or when it ends;
   *  0.7.2: "until_calm" (an error log), "until_running" (an app). */
  until?: string | null;
  id?: string | null;
  watch?: string | null;
  since?: string | null;
  by?: string | null;
  offline_since?: string | null;
  still_offline?: boolean | null;
  stale?: boolean | null;
  hint?: string | null;
}

export interface StatusPayload {
  entries: WfEntry[];
}

/** `watchfor/history` response (proposal in FRONTEND-NOTES.md §3). */
export interface HistoryPoint {
  t: string | number;
  avg_ms: number | null;
}
export interface HistoryDay {
  date: string;
  uptime_pct: number | null;
  downtime_ms?: number | null;
  incidents?: number | null;
  /** up | degraded | down when the server classified the bar itself. */
  status?: string | null;
}
/** Status-page bar from the integration (`bars[]`). */
export interface HistoryBar {
  start: string;
  end?: string | null;
  status?: string | null;
  uptime_pct?: number | null;
  downtime_s?: number | null;
}
export interface HistoryIncident {
  id?: string | number | null;
  started_at: string | number;
  resolved_at?: string | number | null;
  downtime_ms?: number | null;
}
export interface HistoryPayload {
  monitor_id: string;
  /** Requested for the detail dialog: incidents in the range (newest first). */
  recent_incidents?:
    | {
        id?: string | number | null;
        title?: string | null;
        /** 0.3.1+: why it opened, and a link to it in WatchFor. */
        reason?: string | null;
        url?: string | null;
        started_at?: string | null;
        resolved_at?: string | null;
        severity?: string | null;
        /** 0.6.5+: the alert rule's name (a home-mode watch keeps the incidents of its own checks). */
        rule_name?: string | null;
      }[]
    | null;
  range?: string | null;
  bucket_seconds?: number | null;
  /** Integration contract (DECISIONS / websocket.py): `points` + `bars`, `uptime_pct` for the range. */
  points?: HistoryPoint[] | null;
  bars?: HistoryBar[] | null;
  uptime_pct?: number | null;
  error?: string | null;
  retry_after?: number | null;
  /** Earlier proposal (FRONTEND-NOTES §3), still accepted. */
  response_time?: HistoryPoint[] | null;
  uptime_30d?: number | null;
  days?: HistoryDay[] | null;
  incidents?: HistoryIncident[] | null;
}

export type HistoryRange = "24h" | "7d" | "30d";

/* ------------------------------------------------------------------ */
/* Minimal Home Assistant frontend surface we rely on (no HA imports). */

export interface HassConnection {
  subscribeMessage<T>(
    callback: (msg: T) => void,
    msg: Record<string, unknown>,
    options?: { resubscribe?: boolean },
  ): Promise<() => Promise<void> | void>;
  /** home-assistant-js-websocket fires "ready" after every (re)connect. */
  addEventListener?(event: string, cb: () => void): void;
  removeEventListener?(event: string, cb: () => void): void;
}

export interface HassLocale {
  language?: string;
  number_format?: string;
  time_format?: string;
  /** "local" (the browser's zone) or "server" (Home Assistant's). */
  time_zone?: string;
}

/** 0.7: a sensor whose alarm stands while it can't report: its word then ("wet", Home Assistant's language). */
export interface WfAlarmOffline {
  entity_id: string;
  name: string;
  since?: string | null;
  last?: string | null;
  /** 0.7.1 QA: the reading as kept, so the card words it in the user's language ("uždaryta", never "closed"). */
  reading?: WfReading | null;
  /** 0.7.1 QA: online without a number ("nan", "inf"): "no reading since …", never "offline". */
  no_reading?: boolean | null;
}

/** A kept reading (the integration's describe.reading_of): a state and what translates it, a number and its unit. */
export interface WfReading {
  kind?: "state" | "number" | "value" | string;
  state?: string;
  unit?: string;
  domain?: string;
  device_class?: string;
  platform?: string;
  translation_key?: string;
}

export interface HassEntityLike {
  entity_id: string;
  state: string;
  attributes: Record<string, unknown>;
}

export interface HomeAssistant {
  connection: HassConnection;
  callWS<T>(msg: Record<string, unknown>): Promise<T>;
  callService(domain: string, service: string, data?: Record<string, unknown>): Promise<unknown>;
  user?: { is_admin?: boolean; name?: string } | null;
  locale?: HassLocale;
  language?: string;
  /** Home Assistant's own settings: its time zone ("Europe/London"). */
  config?: { time_zone?: string };
  states: Record<string, HassEntityLike>;
  /** Home Assistant's entity registry (for display): a new object whenever it changes. */
  entities?: Record<string, unknown>;
  /** Home Assistant's own state words in the user's language (2023.9+), and its translations. */
  formatEntityState?(stateObj: HassEntityLike, state?: string): string;
  localize?(key: string, ...args: unknown[]): string;
  themes?: { darkMode?: boolean };
  hassUrl?(path?: string): string;
}

/* ------------------------------------------------------------------ */
/* Card configuration. */

export type ShowKind = "monitors" | "hosts" | "watches";
export type Layout = "list" | "grid" | "compact";
export type SortMode = "problems_first" | "name";
export type StatusFilter = "all" | "problems" | "incidents";
/** "details" (0.6.5): a monitor pinned on the WatchFor dashboard opens its Details there, like its tile. */
export type TapAction = "more-info" | "open-watchfor" | "none" | "details";

export interface StatusCardConfig {
  type: string;
  title?: string;
  entry_id?: string;
  show?: ShowKind[];
  tags?: string[];
  status_filter?: StatusFilter;
  layout?: Layout;
  sort?: SortMode;
  show_response_time?: boolean;
  show_uptime?: boolean;
  show_sparklines?: boolean;
  show_header?: boolean;
  show_search?: boolean;
  tap_action?: TapAction | { action?: string };
  max_rows?: number;
  monitor_types?: string[];
}

export interface MonitorCardConfig {
  type: string;
  monitor_id?: string;
  entity?: string;
  entry_id?: string;
  name?: string;
  icon?: string;
  image?: string;
  image_entity?: string;
  show_sparkline?: boolean;
  show_uptime_bar?: boolean;
  tap_action?: TapAction | { action?: string };
}

export interface StrategyConfig {
  type: string;
  tags?: string[];
  entry_id?: string;
  sections?: (StrategySection | LegacyStrategySection)[];
}

export type StrategySection = "hero" | "incidents" | "attention" | "watches" | "monitors" | "hosts" | "certificates";
/** v0.1 section names, still accepted in saved dashboards. */
export type LegacyStrategySection = "problems" | "incidents" | "websites" | "servers" | "home";

/** 0.7.1: one battery device in Device health's list (the Batteries view). */
export interface WfBattery {
  entity_id: string;
  device_id?: string | null;
  name: string;
  area?: string | null;
  /** Percent (0–100), the last known one when offline; null for a binary sensor or no reading. */
  level?: number | null;
  binary?: boolean;
  /** A binary sensor's "low" (null when it has no reading). */
  low?: boolean | null;
  /** ok, low, critical, offline, snoozed (ignored until replaced), not_checked (left out of device health). */
  status: string;
  last_changed?: string | null;
  safety?: boolean;
}
