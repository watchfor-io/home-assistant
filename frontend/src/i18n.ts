/* Card strings. English and Lithuanian live here; the other languages in src/lang/. Plural forms: see plural.ts. */

import { de } from "./lang/de";
import { es } from "./lang/es";
import { fr } from "./lang/fr";
import { nl } from "./lang/nl";
import { pl } from "./lang/pl";
import { pt } from "./lang/pt";
import { ptBR } from "./lang/pt-BR";
import { plural } from "./plural";
import { gluedOnce } from "./nbsp";

/** Home Assistant language codes the card has strings for ("pt" is Portugal, "pt-BR" Brazil). */
export type Lang = "en" | "lt" | "de" | "nl" | "fr" | "pl" | "es" | "pt" | "pt-BR";

export interface Strings {
  lang: Lang;
  status: Record<string, string>;
  hostStatus: Record<string, string>;
  watchState: Record<string, string>;
  hostStale: string;
  maintenance: string;
  monitorsN(n: number): string;
  hostsN(n: number): string;
  watchesN(n: number): string;
  allMonitorsUp(n: number): string;
  allGood: string;
  /** Unit abbreviations for compact durations ("3 h 5 min", "2 d"). */
  durUnits: { m: string; h: string; d: string };
  /** ": " between a label and its value (French puts a no-break space before the colon). */
  colon: string;
  monitorsUp(n: number): string;
  hostsOnline(n: number): string;
  watchesOk(n: number): string;
  paused(n: number): string;
  pending(n: number): string;
  problems(n: number): string;
  needAttention(n: number): string;
  incidentsOpen(n: number, acked: number): string;
  updated(rel: string): string;
  andMore(n: number): string;
  issueDown(name: string): string;
  issueDegraded(name: string): string;
  issueOffline(name: string): string;
  issueFailing(name: string): string;
  issueResource(name: string, what: string, pct: string): string;
  issueSsl(name: string, days: number): string;
  issueIncident(name: string): string;
  sectionMonitors: string;
  sectionHosts: string;
  sectionWatches: string;
  moreUp(n: number, kind: "monitors" | "hosts" | "watches"): string;
  show: string;
  hide: string;
  showMore(n: number): string;
  incident: string;
  severityCritical: string;
  severityWarning: string;
  /** QA batch 8: an "info" incident (a low battery), amber like a warning but called what it is. */
  severityInfo: string;
  acknowledged: string;
  acknowledge: string;
  acknowledging: string;
  ackDone: string;
  settingsTitle: string;
  settingsHealthTitle: string;
  settingsHealthSub: string;
  settingsHealthLead: string;
  settingsMonitorsTitle: string;
  settingsMonitorsSub: string;
  settingsWatchesTitle: string;
  settingsWatchesSub: string;
  allSettings: string;
  allSettingsSub: string;
  settingsQuick: string;
  quickMqtt: string;
  quickNone: string;
  quickAll: string;
  settingsOffline: string;
  settingsBatteries: string;
  settingsThreshold: string;
  includeAgain: string;
  settingsShow: string;
  settingsScope: Record<"all" | "tags" | "none", string>;
  settingsTags: string;
  addTag: string;
  removeTag(tag: string): string;
  settingsHosts: string;
  save: string;
  saving: string;
  settingsSaved: string;
  settingsUnchanged: string;
  back: string;
  settingsOpen: string;
  watchingN(watched: number, total: number): string;
  groupOffline(n: number): string;
  abandonedTitle(name: string, count: number, since: string): string;
  abandonedHelp: string;
  stopWatching(name: string): string;
  openIntegration(name: string): string;
  keepWatching: string;
  stoppedWatching(name: string): string;
  keptWatching: string;
  resolvedStill: string;
  resolvedStillShort: string;
  stoppedChecking(name: string): string;
  /** Toast after "Stop checking" on a low-battery line: only the battery leaves Device health. */
  stoppedCheckingBattery(name: string): string;
  ignore: string;
  ignoreTitle: string;
  ignoreStopDevice: string;
  ignoreUntilOnline: string;
  ignoreAllOf(integration: string): string;
  ignoreMedia: string;
  ignoreOnlyThis(kind: "tv" | "speaker" | "console"): string;
  ignoreBelow(percent: number): string;
  ignoreBelowSub: string;
  ignoreUntilReplaced: string;
  ignoreStopBattery: string;
  ghostStopped(name: string): string;
  ghostBatteryStopped(name: string): string;
  ghostUntilOnline(name: string): string;
  ghostUntilReplaced(name: string): string;
  ghostMedia: string;
  ghostIntegration(integration: string): string;
  ghostBelow(percent: number): string;
  undo: string;
  undoSkipped: string;
  probablyOff(kind: "tv" | "speaker" | "console"): string;
  notCounted: string;
  notInHa: string;
  missingNote: string;
  notInHaCount(n: number): string;
  ignoredChip(n: number): string;
  notCountedChip(n: number): string;
  settingsLeftOut: string;
  excludedByYou: string;
  mediaNotCounted(kind: "tv" | "speaker" | "console"): string;
  countAnyway: string;
  countedAnyway: string;
  stopCounting: string;
  rowIncluded: string;
  rowCounted: string;
  rowUncounted: string;
  settingsOfflineAfter: string;
  settingsMedia: string;
  untilOnline: string;
  untilReplaced: string;
  ackHint: string;
  resolveHint: string;
  stopWatchingTitle(name: string): string;
  stopWatchingBody: string;
  stopWatchingOk: string;
  settingsKept: string;
  askAgain: string;
  chooseShown: string;
  addWatch: string;
  editWatches: string;
  editThisWatch: string;
  openDevice: string;
  excludeFromHealth: string;
  excludedFromHealth: string;
  watchScope(watched: number, total: number, batteries: number): string;
  change: string;
  ackFailed(msg: string): string;
  latestCheck: string;
  runFor(duration: string): string;
  metric: Record<string, string>;
  metricBool: Record<string, [string, string]>;
  metricNone: string;
  metricOf(n: number, of: number): string;
  yes: string;
  no: string;
  automate: string;
  /**
   * Automate… menu: `automateHeading(name)` followed by one of the auto* labels, and `automationName(name, label)` for the
   * automation it creates. Translators: keep the monitor / server / watch as the subject of every auto* label ("has a
   * certificate expiring…", not "its certificate expires…") so both the menu and the name read as one sentence.
   */
  automateHeading(name: string): string;
  /** Name of the automation Automate… creates, from the monitor's name and the chosen trigger's label. */
  automationName(name: string, label: string): string;
  autoWentDown: string;
  autoRecovered: string;
  autoCertDays(n: number): string;
  autoDomainDays(n: number): string;
  autoIncidentOpened: string;
  autoOffline: string;
  autoOnline: string;
  autoDisk(n: number): string;
  autoWatchProblem: string;
  autoWatchOk: string;
  autoDevicePage: string;
  autoDescription: string;
  resolve: string;
  resolving: string;
  resolveDone: string;
  resolveFailed(msg: string): string;
  resolveTitle: string;
  resolveBody(title: string): string;
  resolveStillFailing: string;
  resolveMaybeFailing: string;
  cancel: string;
  sslDays(n: number): string;
  cpu: string;
  ram: string;
  disk: string;
  lastSeen(rel: string): string;
  checked(rel: string): string;
  uptime30d: string;
  responseTime: string;
  openInWatchfor: string;
  openNamedInWatchfor(name: string): string;
  watchPreset: string;
  watchCustom: string;
  notSetUpTitle: string;
  notSetUpBody: string;
  addIntegration: string;
  noItemsTitle: string;
  noItemsBody: string;
  openWatchfor: string;
  filteredEmptyTitle(tags: string): string;
  filteredEmptyBody: string;
  allClearTitle: string;
  allClearBody: string;
  comingUp: string;
  recently: string;
  tryThis: string;
  recentDown(name: string, lasted: string): string;
  recentProblem(name: string, lasted: string): string;
  recentResolved(name: string): string;
  resolvedAgo(ago: string): string;
  recentBackup: string;
  lastBackup(ago: string): string;
  /**
   * QA 0.7.1 (real HA): Backups' item by its state code (watches.py), mid-sentence ("Backups — automatic backups not
   * set up"); a row or a tile capitalizes it. "too_old" says lastBackup(ago).
   */
  backupNotSetUp: string;
  backupNever: string;
  backupFailed: string;
  /**
   * QA 0.7.1 batch 10: the Zigbee coordinator's item by its state code (zigbee.py), mid-sentence, the coordinator by its
   * name: "Zigbee2MQTT Bridge offline"; "unavailable" (Zigbee2MQTT or its broker away) "Zigbee2MQTT Bridge: no status
   * from Zigbee2MQTT". "since 18:59" follows where the line has room for times.
   */
  coordinatorOffline(name: string): string;
  coordinatorUnavailable(name: string): string;
  /** zigbee.py mqtt_not_loaded: the Zigbee2MQTT bridge's MQTT integration isn't running (describe.py zigbee_mqtt_not_loaded). */
  coordinatorMqttNotLoaded(name: string): string;
  /** zigbee.py no_entity: the bridge's Connection state sensor is missing or disabled (describe.py zigbee_no_entity). */
  coordinatorNoEntity(name: string): string;
  /** zigbee.py not_loaded: ZHA isn't running (describe.py zigbee_not_loaded; the radio's question stays in its reason). */
  coordinatorNotLoaded(name: string): string;
  /** zigbee.py repair: ZHA reports a problem in Repairs (describe.py zigbee_repair). */
  coordinatorRepair(name: string): string;
  /**
   * QA 0.7.1 batch 10: the open incidents the hero doesn't name (each one it names says its own: "(incident open)"):
   * "1 other open incident, not acknowledged", "2 other open incidents, all acknowledged".
   */
  headIncidentsOther(n: number, acked: number): string;
  tipFlash: string;
  tipAnnounce: string;
  tipBattery: string;
  tipBatteryAction: string;
  tipDismiss: string;
  lastCheckFailed: string;
  noIncidentsTitle: string;
  loading: string;
  loadError: string;
  retrying: string;
  stale(rel: string): string;
  unavailable: string;
  truncated(shown: number, total: number): string;
  justNow: string;
  ago(n: number, unit: "m" | "h" | "d"): string;
  inFuture(n: number, unit: "m" | "h" | "d"): string;
  daysAgoShort(n: number): string;
  today: string;
  noData: string;
  uptimeDay(date: string, pct: string): string;
  incidentsN(n: number): string;
  monitorNotFound: string;
  pickMonitor: string;
  editor: Record<string, string>;
  /* ---- dashboard v2 ---- */
  group: Record<string, string>;
  detailCount(kind: string, n: number): string;
  sinceToday(time: string): string;
  sinceDate(date: string): string;
  kpiHa: string;
  kpiHaOk: string;
  kpiHaDown: string;
  kpiHaNone: string;
  kpiHaSub: string;
  /** The Home Assistant tile's line when the home was removed in WatchFor (0.7). */
  kpiHaRemoved: string;
  kpiHealth: string;
  kpiHealthOk(ok: number, total: number): string;
  kpiMonitors: string;
  kpiUp(n: number): string;
  kpiDown(n: number): string;
  kpiServers: string;
  kpiOnline(n: number): string;
  kpiIncidents: string;
  kpiNone: string;
  kpiExpiring: string;
  kpiExpiringSub(name: string): string;
  daysShort(n: number): string;
  needsAttention: string;
  homeHealth: string;
  pinned: string;
  showAll(n: number): string;
  showLess: string;
  groupAllUp(n: number): string;
  groupIssues(n: number): string;
  certsTitle: string;
  certificate: string;
  domain: string;
  daysLeft(n: number): string;
  expiredAgo(n: number): string;
  expires: string;
  noExpiries: string;
  viewAll: string;
  searchPlaceholder: string;
  searchLabel: string;
  searchHint: string;
  noMatches: string;
  matchesN(n: number): string;
  clearFilter: string;
  filterLabel: Record<string, string>;
  device: string;
  entity: string;
  details: string;
  whatsWrong: string;
  moreItems(n: number): string;
  close: string;
  checkNow: string;
  checkRequested: string;
  pause: string;
  resume: string;
  pin: string;
  unpin: string;
  openInHa: string;
  recentIncidents: string;
  noRecentIncidents: string;
  downtimeOn(date: string, dur: string): string;
  lastCheck: string;
  target: string;
  type: string;
  tags: string;
  actionFailed(msg: string): string;
  ago24h: string;
  statusTitle: string;
  overview: string;
  lastPingTitle: string;
  lastSeenTitle: string;
  /* ---- dashboard v3 ---- */
  noResults: string;
  noResultsFor(q: string): string;
  resultsN(n: number): string;
  domMonitors(total: number, down: number, warn: number, up: number, paused: number): string;
  domWatches(total: number, failing: number): string;
  domHosts(total: number, offline: number): string;
  domIncidents(n: number, acked: number): string;
  domCerts(certs: number, domains: number, soon: number): string;
  domHa: string;
  kpiMonitorsSub(down: number, warn: number, up: number, paused: number, total: number): string;
  kpiHostsSub(offline: number, online: number, total: number): string;
  kpiHealthSub(total: number): string;
  kpiHaPing(rel: string): string;
  kpiIncidentsSub(name: string, acked: boolean): string;
  kpiIncidentsMany(open: number, acked: number): string;
  incidentsTitle: string;
  /** 0.7.3: a Needs attention row's "Incident open" chip, read out: it shows its incident in Open incidents. */
  showInIncidents: string;
  incidentOpen: string;
  incidentAcked: string;
  incidentNotAcked: string;
  incidentFrom(area: string, name: string): string;
  watchWord: string;
  fromHa: string;
  fromWatchfor: string;
  headOne(name: string, what: string): string;
  headMany(n: number, names: string): string;
  headIncident(acked: boolean): string;
  headIncidentNamed(title: string, acked: boolean): string;
  headIncidents(n: number, acked: number): string;
  headAllClear: string;
  alsoAttention(names: string): string;
  pulse: Record<string, string>;
  lastPing(rel: string): string;
  alertsAfter(min: number): string;
  certsSummary(certs: number, domains: number, soon: number): string;
  colName: string;
  colKind: string;
  colExpiresOn: string;
  colDaysLeft: string;
  dateEstimated: string;
  noExpiriesTitle: string;
  noExpiriesBody: string;
  certsReading(n: number): string;
  readingExpiriesTitle: string;
  readingExpiriesBody(n: number): string;
  addMonitor: string;
}

function certsSummaryEn(certs: number, domains: number, soon: number): string {
  return [
    certs ? `${certs} ${plural("en", certs, { one: "certificate", other: "certificates" })}` : null,
    domains ? `${domains} ${plural("en", domains, { one: "domain", other: "domains" })}` : null,
    soon ? `${soon} ${soon === 1 ? "expires" : "expire"} within 30 days` : "none expires within 30 days",
  ]
    .filter(Boolean)
    .join(" · ");
}
function certsSummaryLt(certs: number, domains: number, soon: number): string {
  return [
    certs ? `${certs} ${plural("lt", certs, { one: "sertifikatas", few: "sertifikatai", other: "sertifikatų" })}` : null,
    domains ? `${domains} ${plural("lt", domains, { one: "domenas", few: "domenai", other: "domenų" })}` : null,
    soon ? `per 30 d. baigsis: ${soon}` : "per 30 d. niekas nesibaigia",
  ]
    .filter(Boolean)
    .join(" · ");
}

const en: Strings = {
  lang: "en",
  status: {
    up: "Up",
    down: "Down",
    degraded: "Degraded",
    paused: "Paused",
    pending: "Waiting for first check",
    unknown: "No recent result",
  },
  hostStatus: {
    up: "Online",
    down: "Offline",
    degraded: "Degraded",
    paused: "Paused",
    pending: "Waiting for agent",
    unknown: "Not reporting",
  },
  watchState: { ok: "OK", failing: "Failing", unknown: "Checking" },
  hostStale: "Not reporting",
  maintenance: "Maintenance",
  monitorsN: (n) => `${n} ${plural("en", n, { one: "monitor", other: "monitors" })}`,
  hostsN: (n) => `${n} ${plural("en", n, { one: "host", other: "hosts" })}`,
  watchesN: (n) => `${n} ${plural("en", n, { one: "watch", other: "watches" })}`,
  allMonitorsUp: (n) => (n === 1 ? "Your monitor is up" : n === 2 ? "Both monitors up" : `All ${n} monitors up`),
  allGood: "All good",
  durUnits: { m: "min", h: "h", d: "d" },
  colon: ": ",
  monitorsUp: (n) => `${n} ${plural("en", n, { one: "monitor", other: "monitors" })} up`,
  hostsOnline: (n) => `${n} ${plural("en", n, { one: "host", other: "hosts" })} online`,
  watchesOk: (n) => `${n} ${plural("en", n, { one: "watch", other: "watches" })} OK`,
  paused: (n) => `${n} paused`,
  pending: (n) => `${n} waiting for first check`,
  problems: (n) => `${n} ${plural("en", n, { one: "problem", other: "problems" })}`,
  needAttention: (n) => `${n} ${plural("en", n, { one: "needs", other: "need" })} attention`,
  incidentsOpen: (n, acked) => {
    if (n === 1) return acked ? "1 incident open (acknowledged)" : "1 incident open";
    const base = `${n} incidents open`;
    if (!acked) return base;
    return acked === n ? `${base} (all acknowledged)` : `${base} (${acked} acknowledged)`;
  },
  updated: (rel) => `Updated ${rel}`,
  andMore: (n) => `+${n} more`,
  issueDown: (name) => `${name} down`,
  issueDegraded: (name) => `${name} degraded`,
  issueOffline: (name) => `${name} offline`,
  issueFailing: (name) => `${name} failing`,
  issueResource: (name, what, pct) => `${name} ${what} ${pct}`,
  issueSsl: (name, days) =>
    days <= 0 ? `${name} SSL expired` : `${name} SSL expires in ${days} ${plural("en", days, { one: "day", other: "days" })}`,
  issueIncident: (name) => `${name}: incident open`,
  sectionMonitors: "Monitors",
  sectionHosts: "Hosts",
  sectionWatches: "Home Assistant watches",
  moreUp: (n, kind) => `${n} more ${kind === "monitors" ? "up" : kind === "hosts" ? "online" : "OK"}`,
  show: "Show",
  hide: "Hide",
  showMore: (n) => `Show ${n} more`,
  incident: "Incident",
  severityCritical: "Critical",
  severityWarning: "Warning",
  severityInfo: "Info",
  acknowledged: "Acknowledged",
  acknowledge: "Acknowledge",
  acknowledging: "Acknowledging…",
  ackDone: "Incident acknowledged",
  settingsTitle: "WatchFor settings",
  settingsHealthTitle: "Device health: what's watched",
  settingsHealthSub: "Integrations for offline devices and low batteries, battery level, excluded devices",
  settingsHealthLead: "Device health reports devices that go offline and low batteries — only for the integrations ticked here. Saving reloads WatchFor.",
  settingsMonitorsTitle: "Monitors and servers shown",
  settingsMonitorsSub: "All monitors, only some tags, or none; servers on or off",
  settingsWatchesTitle: "Add or edit watches",
  settingsWatchesSub: "In Home Assistant: Configure on the WatchFor row",
  allSettings: "All settings in Home Assistant",
  allSettingsSub: "Everything else, in Configure",
  settingsQuick: "Quick choice",
  quickMqtt: "Only MQTT",
  quickNone: "None",
  quickAll: "All",
  settingsOffline: "Offline devices",
  settingsBatteries: "Low batteries",
  settingsThreshold: "A battery is low below",
  includeAgain: "Include again",
  settingsShow: "Show in Home Assistant",
  settingsScope: { all: "All monitors", tags: "Only monitors with these tags", none: "No monitors" },
  settingsTags: "Tags",
  addTag: "Add a tag and press Enter",
  removeTag: (tag) => `Remove ${tag}`,
  settingsHosts: "Show servers",
  save: "Save",
  saving: "Saving…",
  settingsSaved: "Saved — WatchFor reloads",
  settingsUnchanged: "Nothing changed",
  back: "Back",
  settingsOpen: "WatchFor settings",
  watchingN: (w, n) => `Watching ${w} of ${n} ${plural("en", n, { one: "integration", other: "integrations" })}`,
  groupOffline: (n) => `${n} ${plural("en", n, { one: "device", other: "devices" })} offline`,
  abandonedTitle: (name, count, since) =>
    `If you no longer use ${name}: its ${count} ${plural("en", count, { one: "device has", other: "devices have" })} been offline${since ? ` ${since}` : ""}.`,
  abandonedHelp: "Removing or disabling it in Home Assistant clears this too. WatchFor never removes or disables another integration.",
  stopWatching: (name) => `Stop watching ${name}`,
  openIntegration: (name) => `Open ${name}`,
  keepWatching: "Keep watching",
  stoppedWatching: (name) => `${name} is no longer watched — WatchFor reloads`,
  keptWatching: "OK — this won't be suggested again",
  resolvedStill: "Incident resolved · the check still fails — WatchFor opens a new incident if it continues.",
  resolvedStillShort: "Incident resolved · the check still fails",
  stoppedChecking: (name) => `${name} is no longer checked — WatchFor reloads`,
  stoppedCheckingBattery: (name) => `${name}'s battery is no longer checked — WatchFor reloads`,
  ignore: "Ignore",
  ignoreTitle: "Ignore this: choose how",
  ignoreStopDevice: "Stop checking this device",
  ignoreUntilOnline: "Ignore until it's back online",
  ignoreAllOf: (integration) => `Stop checking all ${integration} devices`,
  ignoreMedia: "Stop checking TVs, speakers and consoles",
  ignoreOnlyThis: (kind) => ({ tv: "Only this TV", speaker: "Only this speaker", console: "Only this console" })[kind] ?? "Only this TV",
  ignoreBelow: (percent) => `Alert only below ${percent} %`,
  ignoreBelowSub: "Applies to all batteries",
  ignoreUntilReplaced: "Ignore until the battery is replaced",
  ignoreStopBattery: "Stop checking this battery",
  ghostStopped: (name) => `${name} — not checked any more`,
  ghostBatteryStopped: (name) => `${name}'s battery — not checked any more`,
  ghostUntilOnline: (name) => `${name} — ignored until it's back online`,
  ghostUntilReplaced: (name) => `${name} — ignored until the battery is replaced`,
  ghostMedia: "TVs, speakers and consoles — not checked any more",
  ghostIntegration: (integration) => `${integration} devices — not checked any more`,
  ghostBelow: (percent) => `Batteries alert below ${percent} % now`,
  undo: "Undo",
  undoSkipped: "Not undone: that setting was changed since",
  probablyOff: (kind) => ({ tv: "TV — probably switched off", speaker: "Speaker — probably switched off", console: "Console — probably switched off" })[kind] ?? "TV — probably switched off",
  notCounted: "not counted",
  notInHa: "no longer in Home Assistant",
  missingNote: "Removed or renamed in Home Assistant: nothing checks these until you pick them again in the watch.",
  notInHaCount: (n) => `no longer in Home Assistant: ${n}`,
  ignoredChip: (n) => `Ignored: ${n}`,
  notCountedChip: (n) => `Not counted: ${n}`,
  settingsLeftOut: "Ignored or not counted",
  excludedByYou: "excluded by you",
  mediaNotCounted: (kind) => ({ tv: "TV, not counted", speaker: "speaker, not counted", console: "console, not counted" })[kind] ?? "TV, not counted",
  countAnyway: "Count it anyway",
  countedAnyway: "Counted although it's a TV, speaker or console",
  stopCounting: "Don't count it",
  rowIncluded: "checked again",
  rowCounted: "counted from now on",
  rowUncounted: "not counted from now on",
  settingsOfflineAfter: "Count as offline after",
  settingsMedia: "Don't count TVs, speakers and consoles as offline (they are often switched off)",
  untilOnline: "until back online",
  untilReplaced: "until replaced",
  ackHint: "I'm on it: stops repeat notifications, the incident stays open",
  resolveHint: "Close the incident now; if the problem continues, WatchFor opens a new one",
  stopWatchingTitle: (name) => `Stop watching ${name}?`,
  stopWatchingBody: "Its devices will no longer be checked for going offline or low batteries. You can turn it back on in Settings.",
  stopWatchingOk: "Stop watching",
  settingsKept: "Kept although their devices went offline",
  askAgain: "Ask again",
  chooseShown: "Choose what's shown",
  addWatch: "Add a watch",
  editWatches: "Edit watches",
  editThisWatch: "Edit this watch",
  openDevice: "Open in Home Assistant",
  excludeFromHealth: "Exclude from device health",
  excludedFromHealth: "Excluded from device health — WatchFor reloads",
  watchScope: (w, n, b) =>
    `Watching ${w} of ${n} ${plural("en", n, { one: "integration", other: "integrations" })} for offline devices, ${b} for low batteries`,
  change: "Change",
  ackFailed: (msg) => `Couldn't acknowledge: ${msg}`,
  latestCheck: "Latest check",
  runFor: (d) => `run ${d}`,
  metric: {
    response_time: "Response time",
    ssl_certificate: "Certificate",
    status_code: "Status code",
    ttfb: "Time to first byte",
    assertions_failed: "Assertions failed",
    connect_time: "Connect time",
    tls_handshake: "TLS handshake",
    first_byte: "First byte",
    packet_loss: "Packet loss",
    jitter: "Jitter",
    response_received: "Response received",
    ping_rtt: "Ping",
    lookup_time: "Lookup time",
    rcode: "Response code",
    answers: "Answers",
    tls: "TLS",
    open_relay: "Relay",
    fcrdns: "Reverse DNS (FCrDNS)",
    url_count: "URLs",
    broken_percent: "Broken URLs",
    broken_urls: "Broken URL count",
    destination_latency: "Latency to destination",
    destination_loss: "Loss at destination",
    destination_reached: "Destination reached",
    hops: "Hops",
    offset: "Offset",
    stratum: "Stratum",
    delay: "Delay",
    handshake: "Handshake",
    message_matched: "Response matches",
    total_time: "Total time",
    listed: "Listed on",
    listed_on: "Lists",
    timeouts: "Timeouts",
    breaches: "Breaches",
    recent: "In the last 2 years",
    safe_browsing: "Google Safe Browsing",
    threat_types: "Threats",
    missing_open: "Should be open, isn't",
    unexpected_open: "Open, shouldn't be",
    open_ports: "Open ports",
    grpc_status: "gRPC status",
    health: "Health",
    rpc_time: "RPC time",
    indexability_mismatch: "Indexability differs",
    canonical_mismatch: "Canonical differs",
    changed_pages: "Changed pages",
    robots_txt: "robots.txt",
    spf: "SPF",
    dmarc: "DMARC",
    dmarc_policy: "DMARC policy",
    dkim: "DKIM",
    provider: "CDN",
    cache_status: "Cache status",
    cache_hit_ratio: "Cache hit ratio",
    cms: "CMS",
    cms_detected: "Detected",
    match_source: "Matched by",
    brotli: "Brotli",
    favicon: "Favicon",
    size: "Size",
    content_type_ok: "Content type OK",
    tools: "Tools",
    server: "Server",
    lcp: "Largest Contentful Paint",
    cls: "Cumulative Layout Shift",
    tbt: "Total Blocking Time",
    performance: "Performance",
    last_run: "Last run",
    run_time: "Run time",
    tests_passed: "Tests passed",
    failed_step: "Failed at",
    security_findings: "Security findings",
    pages_changed: "Pages changed",
    pages: "Pages",
    text_change: "Largest text change",
    login: "Login",
    messages: "Messages",
    tls_version: "TLS version",
    delivered: "Delivered",
    delivery_time: "Delivery time",
    in_spam: "In spam",
    players: "Players",
    ping: "Ping",
    map: "Map",
    last_ping: "Last ping",
    next_ping: "Next ping due",
    missed: "Missed",
    exit_code: "Exit code",
    issuer: "Issued by",
    protocol: "Protocol",
    tls_grade: "TLS grade",
    domain_expiry: "Domain",
    registrar: "Registrar",
    nameservers: "Name servers",
    connect: "Connect",
    ftps: "FTPS",
  },
  metricBool: {
    open_relay: ["Open", "Closed"],
    safe_browsing: ["Listed", "Not listed"],
    brotli: ["Supported", "Not supported"],
    favicon: ["Found", "Not found"],
    delivered: ["Delivered", "Not delivered"],
    destination_reached: ["Reached", "Not reached"],
    message_matched: ["Matches", "Doesn't match"],
    login: ["OK", "Failed"],
    connect: ["OK", "Failed"],
  },
  metricNone: "None",
  metricOf: (n, of) => `${n} of ${of}`,
  yes: "Yes",
  no: "No",
  automate: "Automate…",
  automateHeading: (name) => `New automation when ${name}…`,
  automationName: (name, label) => `${name}: ${label}`,
  autoWentDown: "goes down",
  autoRecovered: "recovers",
  autoCertDays: (n) => `certificate has ${n} days or fewer left`,
  autoDomainDays: (n) => `domain has ${n} days or fewer left`,
  autoIncidentOpened: "gets a new incident",
  autoOffline: "goes offline",
  autoOnline: "comes back online",
  autoDisk: (n) => `disk use goes above ${n} %`,
  autoWatchProblem: "reports a problem",
  autoWatchOk: "is OK again",
  autoDevicePage: "All triggers, conditions and actions…",
  autoDescription: "Started from the WatchFor dashboard.",
  resolve: "Resolve",
  resolving: "Resolving…",
  resolveDone: "Resolve requested",
  resolveFailed: (msg) => `Couldn't resolve: ${msg}`,
  resolveTitle: "Resolve this incident?",
  resolveBody: (title) => `"${title}" will be closed in WatchFor.`,
  resolveStillFailing: "The check is still failing, so WatchFor opens a new incident when the alert rule fires again — its failure count starts over.",
  resolveMaybeFailing: "If the check is still failing, WatchFor opens a new incident when the alert rule fires again.",
  cancel: "Cancel",
  sslDays: (n) => (n <= 0 ? "SSL expired" : `SSL ${n} d`),
  cpu: "CPU",
  ram: "RAM",
  disk: "Disk",
  lastSeen: (rel) => `Seen ${rel}`,
  checked: (rel) => `Checked ${rel}`,
  lastPing: (rel) => `Last ping ${rel}`,
  uptime30d: "Uptime (30 days)",
  responseTime: "Response time",
  openInWatchfor: "Open in WatchFor",
  openNamedInWatchfor: (name) => `Open ${name} in WatchFor`,
  watchPreset: "Home Assistant watch",
  watchCustom: "Your watch",
  notSetUpTitle: "WatchFor isn't connected yet",
  notSetUpBody:
    "Add the WatchFor integration to see your monitors here: Settings › Devices & services › Add integration › WatchFor.",
  addIntegration: "Add integration",
  noItemsTitle: "Nothing to show yet",
  noItemsBody: "Create your first monitor in WatchFor — it shows up here within a minute.",
  openWatchfor: "Open WatchFor",
  filteredEmptyTitle: (tags) => `Nothing tagged ${tags}`,
  filteredEmptyBody: "Check the tag filter in this card's settings.",
  allClearTitle: "All clear",
  allClearBody: "Nothing needs your attention right now.",
  comingUp: "Coming up",
  recently: "Recently",
  tryThis: "Try",
  recentDown: (name, d) => `${name} was down ${d}`,
  recentProblem: (name, d) => `${name} had a problem for ${d}`,
  recentResolved: (name) => `${name}: incident resolved`,
  resolvedAgo: (ago) => `resolved ${ago}`,
  recentBackup: "Backups OK",
  lastBackup: (ago) => `last backup ${ago}`,
  backupNotSetUp: "automatic backups not set up",
  backupNever: "no backup yet",
  backupFailed: "last backup failed",
  coordinatorOffline: (name) => `${name} offline`,
  coordinatorUnavailable: (name) => `${name}: no status from Zigbee2MQTT`,
  coordinatorMqttNotLoaded: (name) => `${name}: MQTT integration not running`,
  coordinatorNoEntity: (name) => `${name}: Connection state sensor missing or disabled`,
  coordinatorNotLoaded: (name) => `${name} not running`,
  coordinatorRepair: (name) => `${name} reports a problem`,
  headIncidentsOther: (n, acked) =>
    `${n} other open ${plural("en", n, { one: "incident", other: "incidents" })}${acked === n ? (n === 1 ? ", acknowledged" : ", all acknowledged") : acked ? `, ${n - acked} not acknowledged` : ", not acknowledged"}`,
  tipFlash: "Flash your lights when a website goes down",
  tipAnnounce: "Say it on your speaker when a monitor goes down",
  tipBattery: "Get warned before a battery runs flat",
  tipBatteryAction: "Choose batteries",
  tipDismiss: "Don't show this tip again",
  lastCheckFailed: "Last check failed, not confirmed from other locations: no incident",
  noIncidentsTitle: "No open incidents",
  loading: "Loading WatchFor status…",
  loadError: "Couldn't load WatchFor status",
  retrying: "Retrying automatically.",
  stale: (rel) => `Last update ${rel} — WatchFor data may be out of date`,
  unavailable: "Can't reach WatchFor right now — showing the last known status.",
  truncated: (shown, total) => `Showing ${shown} of ${total} monitors (problems first).`,
  justNow: "just now",
  ago: (n, u) => `${n} ${u === "m" ? "min" : u === "h" ? "h" : "d"} ago`,
  inFuture: (n, u) => `in ${n} ${u === "m" ? "min" : u === "h" ? "h" : "d"}`,
  daysAgoShort: (n) => `${n} d ago`,
  today: "Today",
  noData: "No data",
  uptimeDay: (date, pct) => `${date}: ${pct} uptime`,
  incidentsN: (n) => `${n} ${plural("en", n, { one: "incident", other: "incidents" })}`,
  monitorNotFound: "This monitor isn't in WatchFor any more (or it's hidden by the integration's monitor filter).",
  pickMonitor: "Pick a monitor in the card settings.",
  group: {
    web: "Websites & APIs",
    certs: "Certificates & domains",
    dnsmail: "DNS & mail",
    heartbeats: "Heartbeats & cron",
    network: "Network, ping & ports",
    other: "Games & other",
  },
  detailCount: (k, n) => {
    const p = (one: string, other: string) => `${n} ${plural("en", n, { one, other })}`;
    switch (k) {
      case "offline":
        return `${p("device", "devices")} offline`;
      case "battery":
        return p("low battery", "low batteries");
      case "update":
        return p("update waiting", "updates waiting");
      case "repair":
        return p("open repair", "open repairs");
      case "integration":
        return p("integration failing", "integrations failing");
      // 0.7: System health's own rows: their own words, never "1 integration failing" or "1 problem".
      case "recorder":
        return "Recorder stopped saving history";
      case "restarts":
        return `${p("unexpected restart", "unexpected restarts")} in the last 24 hours`;
      default:
        return p("problem", "problems");
    }
  },
  sinceToday: (time) => `since ${time}`,
  sinceDate: (date) => `since ${date}`,
  kpiHa: "Home Assistant",
  kpiHaOk: "Online",
  kpiHaDown: "Not reachable",
  kpiHaNone: "Not watched",
  kpiHaSub: "watched from outside",
  kpiHaRemoved: "this home was removed in WatchFor",
  kpiHealth: "Home health",
  kpiHealthOk: (ok, total) => `${ok} of ${total} OK`,
  kpiMonitors: "Monitors",
  kpiUp: (n) => `${n} up`,
  kpiDown: (n) => `${n} down`,
  kpiServers: "Servers",
  kpiOnline: (n) => `${n} online`,
  kpiIncidents: "Open incidents",
  kpiNone: "None",
  kpiExpiring: "Expiring soon",
  kpiExpiringSub: (name) => `soonest: ${name}`,
  daysShort: (n) => `${n} d`,
  needsAttention: "Needs attention",
  homeHealth: "Home health",
  pinned: "Pinned",
  showAll: (n) => `Show all ${n}`,
  showLess: "Show less",
  groupAllUp: (n) => (n === 1 ? "up" : `all ${n} up`),
  groupIssues: (n) => `${n} need${n === 1 ? "s" : ""} attention`,
  certsTitle: "Certificates & domains",
  certificate: "SSL certificate",
  domain: "Domain",
  daysLeft: (n) => `${n} ${plural("en", n, { one: "day", other: "days" })} left`,
  expiredAgo: (n) => (n === 0 ? "expires today" : `expired ${n} ${plural("en", n, { one: "day", other: "days" })} ago`),
  expires: "Expires",
  noExpiries: "No certificates or domains yet.",
  viewAll: "All certificates & domains",
  searchPlaceholder: "Search monitors, servers, watches, devices…",
  searchLabel: "Search WatchFor",
  searchHint: "Try: down · ssl<14 · tag:shop · garage",
  noMatches: "No results",
  matchesN: (n) => `${n} ${plural("en", n, { one: "result", other: "results" })}`,
  clearFilter: "Clear filter",
  filterLabel: {
    ha: "Home Assistant online",
    health: "Home health",
    monitors: "Monitors",
    hosts: "Servers",
    incidents: "Open incidents",
    expiring: "Expiring soon",
  },
  device: "Device",
  entity: "Entity",
  details: "Details",
  whatsWrong: "What's wrong",
  moreItems: (n) => `+${n} more not listed`,
  close: "Close",
  checkNow: "Check now",
  checkRequested: "Check requested — results in a few seconds",
  pause: "Pause",
  resume: "Resume",
  pin: "Pin to dashboard",
  unpin: "Unpin",
  openInHa: "Open in Home Assistant",
  recentIncidents: "Recent incidents",
  noRecentIncidents: "No downtime in the last 30 days.",
  downtimeOn: (date, dur) => `${date} · down ${dur}`,
  lastCheck: "Last check",
  target: "Target",
  type: "Type",
  tags: "Tags",
  actionFailed: (msg) => `Couldn't do that: ${msg}`,
  ago24h: "24 h",
  noResults: "No results",
  noResultsFor: (q) => `No results for “${q}”`,
  resultsN: (n) => `${n} ${plural("en", n, { one: "result", other: "results" })}`,
  domMonitors: (total, down, warn, up, paused) => {
    const head = `${total} ${plural("en", total, { one: "monitor", other: "monitors" })}`;
    if (!down && !warn && !paused) return `${head} · ${total === 1 ? "up" : "all up"}`;
    return [head, down ? `${down} down` : null, warn ? `${warn} need${warn === 1 ? "s" : ""} attention` : null, up ? `${up} up` : null, paused ? `${paused} paused` : null].filter(Boolean).join(" · ");
  },
  domWatches: (total, failing) => `${total} ${plural("en", total, { one: "watch", other: "watches" })} · ${failing ? `${failing} ${plural("en", failing, { one: "problem", other: "problems" })}` : total === 1 ? "OK" : "all OK"}`,
  domHosts: (total, offline) => `${total} ${plural("en", total, { one: "server", other: "servers" })} · ${offline ? `${offline} offline` : total === 1 ? "online" : "all online"}`,
  domIncidents: (n, acked) =>
    `${n} open ${plural("en", n, { one: "incident", other: "incidents" })} · ${acked === n ? (n === 1 ? "acknowledged" : "all acknowledged") : acked ? `${n - acked} not acknowledged` : "not acknowledged"}`,
  domCerts: (certs, domains, soon) => certsSummaryEn(certs, domains, soon),
  domHa: "This Home Assistant, checked from outside by WatchFor",
  kpiMonitorsSub: (down, warn, up, paused, total) => {
    // The tile's value already says "N up" (or "N down"): the line adds what it doesn't.
    if (!down && !warn && !paused) return total === 1 ? "the monitor is up" : `all ${total} monitors up`;
    return [down ? `${up} up` : `${total} ${plural("en", total, { one: "monitor", other: "monitors" })}`, warn ? `${warn} need${warn === 1 ? "s" : ""} attention` : null, paused ? `${paused} paused` : null].filter(Boolean).join(" · ");
  },
  kpiHostsSub: (offline, online, total) => (offline ? `${offline} offline · ${online} online` : total === 1 ? "the server is online" : `all ${total} servers online`),
  kpiHealthSub: (total) => `${total} ${plural("en", total, { one: "watch", other: "watches" })} · all OK`,
  kpiHaPing: (rel) => `checked from outside · last ping ${rel}`,
  kpiIncidentsSub: (name, acked) => `${name} · ${acked ? "acknowledged" : "not acknowledged"}`,
  kpiIncidentsMany: (open, acked) => (acked === open ? "all acknowledged" : acked ? `${open - acked} not acknowledged` : "none acknowledged"),
  incidentsTitle: "Open incidents",
  showInIncidents: "Show in Open incidents",
  incidentOpen: "Incident open",
  incidentAcked: "Acknowledged",
  incidentNotAcked: "Not acknowledged",
  incidentFrom: (area, name) => `${area} › ${name}`,
  watchWord: "watch",
  fromHa: "checked by Home Assistant",
  fromWatchfor: "from WatchFor",
  headOne: (name, what) => (what ? `1 problem: ${name} — ${what}` : `1 problem: ${name}`),
  headMany: (n, names) => `${n} problems: ${names}`,
  headIncident: (acked) => (acked ? "incident open, acknowledged" : "incident open, not acknowledged"),
  headIncidentNamed: (title, acked) => `Incident open: ${title} · ${acked ? "acknowledged" : "not acknowledged"}`,
  headIncidents: (n, acked) => `${n} open incidents${acked === n ? ", all acknowledged" : acked ? `, ${n - acked} not acknowledged` : ", not acknowledged"}`,
  headAllClear: "All clear",
  alsoAttention: (names) => `Also needs attention: ${names}`,
  pulse: { problem: "Problem", warning: "Needs attention", acked: "Being handled", ok: "All clear", none: "No data" },
  alertsAfter: (min) => `WatchFor alerts after ${min} min without a ping`,
  certsSummary: (certs, domains, soon) => certsSummaryEn(certs, domains, soon),
  colName: "Name",
  colKind: "Kind",
  colExpiresOn: "Expires on",
  colDaysLeft: "Days left",
  dateEstimated: "Estimated from the days left (WatchFor sent no exact date)",
  certsReading: (n) => `reading ${n} more from WatchFor`,
  readingExpiriesTitle: "Reading expiry dates from WatchFor…",
  readingExpiriesBody: (n) => `${n} ${n === 1 ? "monitor" : "monitors"} to go — a few are read each minute, so this fills in shortly after Home Assistant starts.`,
  noExpiriesTitle: "No certificates or domains yet",
  noExpiriesBody: "Add an SSL certificate or domain (RDAP) monitor in WatchFor — or a website monitor for an https address — and its expiry shows up here.",
  addMonitor: "Add a monitor in WatchFor",
  statusTitle: "Status",
  overview: "Overview",
  lastPingTitle: "Last ping",
  lastSeenTitle: "Last seen",
  editor: {
    title: "Title",
    entry_id: "Organization",
    show: "Show",
    monitors: "Monitors",
    hosts: "Hosts",
    watches: "Home Assistant watches",
    tags: "Only items with these tags (monitors)",
    status_filter: "Which items",
    "status_filter.all": "All",
    "status_filter.problems": "Problems only",
    "status_filter.incidents": "Open incidents only",
    layout: "Layout",
    "layout.list": "List",
    "layout.grid": "Grid",
    "layout.compact": "Compact",
    sort: "Sort",
    "sort.problems_first": "Problems first",
    "sort.name": "By name",
    show_response_time: "Response time",
    show_uptime: "Uptime (30 days)",
    show_sparklines: "Response-time sparklines",
    show_header: "Summary header",
    tap_action: "When I tap an item",
    "tap_action.more-info": "Show details in Home Assistant",
    "tap_action.open-watchfor": "Open it in WatchFor",
    "tap_action.none": "Nothing",
    max_rows: "Healthy rows shown before collapsing",
    max_rows_helper: "Problems are always shown. Larger organizations collapse healthy items into one line.",
    display: "Display",
    monitor_id: "Monitor",
    entity: "Monitor entity",
    name: "Name (optional)",
    icon: "Icon (optional)",
    image: "Background image (optional)",
    image_helper: "A /local/… path or https URL of your own photo, e.g. /local/house.jpg",
    image_entity: "…or an image entity",
    show_sparkline: "Response-time sparkline (24 h)",
    show_uptime_bar: "Uptime bar (30 days)",
    sections: "Sections",
    "sections.hero": "Status, search and key numbers",
    "sections.incidents": "Open incidents",
    "sections.attention": "Needs attention",
    "sections.watches": "Home health (watches)",
    "sections.monitors": "Monitors",
    "sections.hosts": "Servers",
    "sections.certificates": "Certificates & domains",
    part: "Panel",
    "part.hero": "Status, search and key numbers",
    "part.incidents": "Open incidents",
    "part.attention": "Needs attention",
    "part.watches": "Home health (watches)",
    "part.monitors": "Monitors (grid by type)",
    "part.hosts": "Servers",
    "part.certificates": "Certificates & domains",
    show_search: "Search box",
    limit: "Rows before “view all” (0 = all)",
    strategy_tags: "Only monitors with these tags",
  },
};

const lt: Strings = {
  lang: "lt",
  status: {
    up: "Veikia",
    down: "Neveikia",
    degraded: "Sutrikęs",
    paused: "Pristabdytas",
    pending: "Laukia pirmos patikros",
    unknown: "Nėra naujo rezultato",
  },
  hostStatus: {
    up: "Prisijungęs",
    down: "Atsijungęs",
    degraded: "Sutrikęs",
    paused: "Pristabdytas",
    pending: "Laukia agento",
    unknown: "Nesiunčia duomenų",
  },
  watchState: { ok: "Gerai", failing: "Problema", unknown: "Tikrinama" },
  hostStale: "Nesiunčia duomenų",
  maintenance: "Priežiūra",
  monitorsN: (n) => `${n} ${plural("lt", n, { one: "monitorius", few: "monitoriai", other: "monitorių" })}`,
  hostsN: (n) => `${n} ${plural("lt", n, { one: "serveris", few: "serveriai", other: "serverių" })}`,
  watchesN: (n) => `${n} ${plural("lt", n, { one: "patikra", few: "patikros", other: "patikrų" })}`,
  allMonitorsUp: (n) =>
    n === 1
      ? "Monitorius veikia"
      : `Visi ${n} ${plural("lt", n, { one: "monitorius", few: "monitoriai", other: "monitorių" })} veikia`,
  allGood: "Viskas gerai",
  durUnits: { m: "min.", h: "val.", d: "d." },
  colon: ": ",
  monitorsUp: (n) => `${n} ${plural("lt", n, { one: "monitorius", few: "monitoriai", other: "monitorių" })} veikia`,
  hostsOnline: (n) =>
    `${n} ${plural("lt", n, { one: "serveris prisijungęs", few: "serveriai prisijungę", other: "serverių prisijungę" })}`,
  watchesOk: (n) => `${n} ${plural("lt", n, { one: "patikra", few: "patikros", other: "patikrų" })} gerai`,
  paused: (n) => `pristabdyta: ${n}`,
  pending: (n) => `laukia pirmos patikros: ${n}`,
  problems: (n) => `${n} ${plural("lt", n, { one: "problema", few: "problemos", other: "problemų" })}`,
  // 0.7.3 (owner: nothing orphaned): the number first, as in the other languages; "(1)" wrapped alone on a tile.
  needAttention: (n) => `${n} reikia dėmesio`,
  incidentsOpen: (n, acked) => {
    const base = `${n} ${plural("lt", n, { one: "atviras incidentas", few: "atviri incidentai", other: "atvirų incidentų" })}`;
    if (!acked) return base;
    if (n === 1) return `${base} (perimtas)`;
    return acked === n ? `${base} (visi perimti)` : `${base} (perimta: ${acked})`;
  },
  updated: (rel) => `Atnaujinta ${rel}`,
  andMore: (n) => `ir dar ${n}`,
  issueDown: (name) => `${name} neveikia`,
  issueDegraded: (name) => `${name}: veikia su sutrikimais`,
  issueOffline: (name) => `${name}: nėra ryšio`,
  issueFailing: (name) => `${name}: problema`,
  issueResource: (name, what, pct) => `${name}: ${what} ${pct}`,
  issueSsl: (name, days) => (days <= 0 ? `${name}: SSL baigė galioti` : `${name}: SSL galioja dar ${days} d.`),
  issueIncident: (name) => `${name}: atviras incidentas`,
  sectionMonitors: "Monitoriai",
  sectionHosts: "Serveriai",
  sectionWatches: "Home Assistant patikros",
  moreUp: (n, kind) =>
    kind === "monitors"
      ? `dar ${n} veikia`
      : kind === "hosts"
        ? `dar ${n} ${plural("lt", n, { one: "prisijungęs", other: "prisijungę" })}`
        : `dar ${n} gerai`,
  show: "Rodyti",
  hide: "Slėpti",
  showMore: (n) => `Rodyti dar ${n}`,
  incident: "Incidentas",
  severityCritical: "Kritinis",
  severityWarning: "Įspėjimas",
  severityInfo: "Informacija",
  acknowledged: "Perimtas",
  acknowledge: "Perimti",
  acknowledging: "Perimama…",
  ackDone: "Incidentas perimtas",
  settingsTitle: "WatchFor nustatymai",
  settingsHealthTitle: "Prietaisų būklė: kas stebima",
  settingsHealthSub: "Integracijos atsijungusiems prietaisams ir senkančioms baterijoms, baterijos lygis, neįtraukti prietaisai",
  settingsHealthLead: "Prietaisų būklė praneša apie atsijungusius prietaisus ir senkančias baterijas – tik čia pažymėtų integracijų. Išsaugojus WatchFor persikrauna.",
  settingsMonitorsTitle: "Rodomi monitoriai ir serveriai",
  settingsMonitorsSub: "Visi monitoriai, tik su tam tikromis žymomis arba jokių; serveriai rodomi ar ne",
  settingsWatchesTitle: "Pridėti ar keisti patikras",
  settingsWatchesSub: "Home Assistant: „Konfigūruoti“ WatchFor eilutėje",
  allSettings: "Visi nustatymai Home Assistant",
  allSettingsSub: "Visa kita – „Konfigūruoti“",
  settingsQuick: "Greitas pasirinkimas",
  quickMqtt: "Tik MQTT",
  quickNone: "Jokių",
  quickAll: "Visos",
  settingsOffline: "Atsijungę prietaisai",
  settingsBatteries: "Senkančios baterijos",
  settingsThreshold: "Baterija senka žemiau",
  includeAgain: "Vėl įtraukti",
  settingsShow: "Rodyti Home Assistant",
  settingsScope: { all: "Visus monitorius", tags: "Tik su šiomis žymomis", none: "Jokių monitorių" },
  settingsTags: "Žymos",
  addTag: "Įveskite žymą ir spauskite Enter",
  removeTag: (tag) => `Pašalinti žymą ${tag}`,
  settingsHosts: "Rodyti serverius",
  save: "Išsaugoti",
  saving: "Saugoma…",
  settingsSaved: "Išsaugota – WatchFor persikrauna",
  settingsUnchanged: "Niekas nepakeista",
  back: "Atgal",
  settingsOpen: "WatchFor nustatymai",
  watchingN: (w, n) => `Stebima integracijų: ${w} iš ${n}`,
  groupOffline: (n) => `atsijungę prietaisai: ${n}`,
  abandonedTitle: (name, count, since) => `Jei nebenaudojate integracijos ${name}: jos prietaisai (${count}) atsijungę${since ? ` ${since}` : ""}.`,
  abandonedHelp: "Šis pasiūlymas dings ir tada, jei integraciją pašalinsite ar išjungsite Home Assistant nustatymuose. WatchFor niekada nešalina ir neišjungia kitų integracijų.",
  stopWatching: (name) => `Nebestebėti integracijos ${name}`,
  openIntegration: (name) => `Atidaryti integraciją ${name}`,
  keepWatching: "Toliau stebėti",
  stoppedWatching: (name) => `Integracija ${name} nebestebima – WatchFor persikrauna`,
  keptWatching: "Gerai – daugiau nesiūlysime",
  resolvedStill: "Incidentas išspręstas · patikra vis dar nepavyksta – jei tęsis, WatchFor atidarys naują incidentą.",
  resolvedStillShort: "Incidentas išspręstas · patikra vis dar nepavyksta",
  stoppedChecking: (name) => `${name}: nebetikrinama – WatchFor persikrauna`,
  stoppedCheckingBattery: (name) => `${name}: baterija nebetikrinama – WatchFor persikrauna`,
  ignore: "Ignoruoti",
  ignoreTitle: "Pasirinkite, kaip tai ignoruoti",
  ignoreStopDevice: "Nebetikrinti šio prietaiso",
  ignoreUntilOnline: "Ignoruoti, kol vėl prisijungs",
  ignoreAllOf: (integration) => `Nebetikrinti jokių ${integration} prietaisų`,
  ignoreMedia: "Nebetikrinti televizorių, garsiakalbių ir konsolių",
  ignoreOnlyThis: (kind) => ({ tv: "Nebetikrinti tik šio televizoriaus", speaker: "Nebetikrinti tik šio garsiakalbio", console: "Nebetikrinti tik šios konsolės" })[kind] ?? "Nebetikrinti tik šio televizoriaus",
  ignoreBelow: (percent) => `Įspėti tik tada, kai liks mažiau nei ${percent} %`,
  ignoreBelowSub: "Galioja visoms baterijoms",
  ignoreUntilReplaced: "Ignoruoti, kol bus pakeista baterija",
  ignoreStopBattery: "Nebetikrinti šios baterijos",
  ghostStopped: (name) => `${name}: nebetikrinama`,
  ghostBatteryStopped: (name) => `${name}: baterija nebetikrinama`,
  ghostUntilOnline: (name) => `${name}: ignoruojama, kol vėl prisijungs`,
  ghostUntilReplaced: (name) => `${name}: baterija ignoruojama, kol bus pakeista`,
  ghostMedia: "Televizoriai, garsiakalbiai ir konsolės – nebetikrinami",
  ghostIntegration: (integration) => `${integration} prietaisai – nebetikrinami`,
  ghostBelow: (percent) => `Dabar įspėjama, kai baterijos lieka mažiau nei ${percent} %`,
  undo: "Atšaukti",
  undoSkipped: "Neatšaukta: nustatymas per tą laiką buvo pakeistas",
  probablyOff: (kind) => ({ tv: "Televizorius – tikriausiai išjungtas", speaker: "Garsiakalbis – tikriausiai išjungtas", console: "Konsolė – tikriausiai išjungta" })[kind] ?? "Televizorius – tikriausiai išjungtas",
  notCounted: "neskaičiuojama",
  notInHa: "nebėra Home Assistant",
  missingNote: "Pašalinti arba pervadinti Home Assistant: jų niekas netikrina, kol iš naujo jų nepasirinksite patikroje.",
  notInHaCount: (n) => `nebėra Home Assistant: ${n}`,
  ignoredChip: (n) => `Ignoruojama: ${n}`,
  notCountedChip: (n) => `Neskaičiuojama: ${n}`,
  settingsLeftOut: "Ignoruojama arba neskaičiuojama",
  excludedByYou: "neįtraukėte jūs",
  mediaNotCounted: (kind) => ({ tv: "televizorius, neskaičiuojama", speaker: "garsiakalbis, neskaičiuojama", console: "konsolė, neskaičiuojama" })[kind] ?? "televizorius, neskaičiuojama",
  countAnyway: "Vis tiek skaičiuoti",
  countedAnyway: "Skaičiuojama, nors tai televizorius, garsiakalbis ar konsolė",
  stopCounting: "Neskaičiuoti",
  rowIncluded: "vėl tikrinama",
  rowCounted: "nuo šiol skaičiuojama",
  rowUncounted: "nuo šiol neskaičiuojama",
  settingsOfflineAfter: "Prietaisas laikomas atsijungusiu po",
  settingsMedia: "Nelaikyti televizorių, garsiakalbių ir konsolių atsijungusiais (jie dažnai išjungiami)",
  untilOnline: "kol vėl prisijungs",
  untilReplaced: "kol bus pakeista",
  ackHint: "Imuosi: nebesiunčiami pakartotiniai pranešimai, incidentas lieka atviras",
  resolveHint: "Uždaryti incidentą dabar; jei problema išliks, WatchFor atidarys naują",
  stopWatchingTitle: (name) => `Nebestebėti integracijos ${name}?`,
  stopWatchingBody: "Jos prietaisai nebebus tikrinami (atsijungimai ir senkančios baterijos). Vėl įjungti galite nustatymuose.",
  stopWatchingOk: "Nebestebėti",
  settingsKept: "Stebimos, nors jų prietaisai atsijungę",
  askAgain: "Klausti vėl",
  chooseShown: "Pasirinkti, kas rodoma",
  addWatch: "Pridėti patikrą",
  editWatches: "Keisti patikras",
  editThisWatch: "Keisti šią patikrą",
  openDevice: "Atidaryti Home Assistant",
  excludeFromHealth: "Neįtraukti į prietaisų būklę",
  excludedFromHealth: "Neįtraukta į prietaisų būklę – WatchFor persikrauna",
  watchScope: (w, n, b) => `Stebima integracijų: ${w} iš ${n} (atsijungę prietaisai), ${b} (senkančios baterijos)`,
  change: "Keisti",
  ackFailed: (msg) => `Nepavyko perimti: ${msg}`,
  latestCheck: "Paskutinė patikra",
  runFor: (d) => `trukmė ${d}`,
  metric: {
    response_time: "Atsako laikas",
    ssl_certificate: "Sertifikatas",
    status_code: "Būsenos kodas",
    ttfb: "Laikas iki pirmo baito",
    assertions_failed: "Nepavykę tikrinimai",
    connect_time: "Prisijungimo laikas",
    tls_handshake: "TLS rankos paspaudimas",
    first_byte: "Pirmas baitas",
    packet_loss: "Paketų praradimas",
    jitter: "Svyravimas",
    response_received: "Atsakas gautas",
    ping_rtt: "Ping",
    lookup_time: "Užklausos laikas",
    rcode: "Atsako kodas",
    answers: "Atsakymai",
    tls: "TLS",
    open_relay: "Persiuntimas",
    fcrdns: "Atvirkštinis DNS (FCrDNS)",
    url_count: "URL",
    broken_percent: "Neveikiantys URL",
    broken_urls: "Neveikiančių URL",
    destination_latency: "Delsa iki tikslo",
    destination_loss: "Praradimas tiksle",
    destination_reached: "Tikslas pasiektas",
    hops: "Šuoliai",
    offset: "Poslinkis",
    stratum: "Stratum",
    delay: "Delsa",
    handshake: "Rankos paspaudimas",
    message_matched: "Atsakas atitinka",
    total_time: "Bendras laikas",
    listed: "Įtraukta į",
    listed_on: "Sąrašai",
    timeouts: "Neatsakė",
    breaches: "Nutekėjimai",
    recent: "Per 2 metus",
    safe_browsing: "Google Safe Browsing",
    threat_types: "Grėsmės",
    missing_open: "Turėtų būti atviri, bet ne",
    unexpected_open: "Atviri, nors neturėtų",
    open_ports: "Atviri prievadai",
    grpc_status: "gRPC būsena",
    health: "Sveikata",
    rpc_time: "RPC laikas",
    indexability_mismatch: "Indeksavimas skiriasi",
    canonical_mismatch: "Kanoninis skiriasi",
    changed_pages: "Pasikeitę puslapiai",
    robots_txt: "robots.txt",
    spf: "SPF",
    dmarc: "DMARC",
    dmarc_policy: "DMARC politika",
    dkim: "DKIM",
    provider: "CDN",
    cache_status: "Podėlio būsena",
    cache_hit_ratio: "Podėlio pataikymai",
    cms: "TVS",
    cms_detected: "Atpažinta",
    match_source: "Atpažinta pagal",
    brotli: "Brotli",
    favicon: "Favicon",
    size: "Dydis",
    content_type_ok: "Turinio tipas tinkamas",
    tools: "Įrankiai",
    server: "Serveris",
    lcp: "Didžiausio turinio atvaizdavimas",
    cls: "Išdėstymo poslinkis",
    tbt: "Blokavimo laikas",
    performance: "Našumas",
    last_run: "Paskutinis paleidimas",
    run_time: "Vykdymo trukmė",
    tests_passed: "Testai praėjo",
    failed_step: "Sustojo ties",
    security_findings: "Saugumo radiniai",
    pages_changed: "Pasikeitę puslapiai",
    pages: "Puslapiai",
    text_change: "Didžiausias teksto pokytis",
    login: "Prisijungimas",
    messages: "Laiškai",
    tls_version: "TLS versija",
    delivered: "Pristatyta",
    delivery_time: "Pristatymo laikas",
    in_spam: "Šlamšte",
    players: "Žaidėjai",
    ping: "Ping",
    map: "Žemėlapis",
    last_ping: "Paskutinis signalas",
    next_ping: "Kitas signalas",
    missed: "Praleista",
    exit_code: "Išėjimo kodas",
    issuer: "Išdavė",
    protocol: "Protokolas",
    tls_grade: "TLS įvertinimas",
    domain_expiry: "Domenas",
    registrar: "Registratorius",
    nameservers: "Vardų serveriai",
    connect: "Prisijungimas",
    ftps: "FTPS",
  },
  metricBool: {
    open_relay: ["Atviras", "Uždarytas"],
    safe_browsing: ["Įtraukta", "Neįtraukta"],
    brotli: ["Palaikoma", "Nepalaikoma"],
    favicon: ["Rasta", "Nerasta"],
    delivered: ["Pristatyta", "Nepristatyta"],
    destination_reached: ["Pasiektas", "Nepasiektas"],
    message_matched: ["Atitinka", "Neatitinka"],
    login: ["Pavyko", "Nepavyko"],
    connect: ["Pavyko", "Nepavyko"],
  },
  metricNone: "Nėra",
  metricOf: (n, of) => `${n} iš ${of}`,
  yes: "Taip",
  no: "Ne",
  automate: "Automatizuoti…",
  automateHeading: (name) => `${name}: nauja automatizacija, kai…`,
  automationName: (name, label) => `${name}: ${label}`,
  autoWentDown: "nustoja veikti",
  autoRecovered: "vėl veikia",
  autoCertDays: (n) => `sertifikatui liko ${n} d. ar mažiau`,
  autoDomainDays: (n) => `domenui liko ${n} d. ar mažiau`,
  autoIncidentOpened: "gauna naują incidentą",
  autoOffline: "atsijungia",
  autoOnline: "vėl prisijungia",
  autoDisk: (n) => `disko užimtumas viršija ${n} %`,
  autoWatchProblem: "praneša apie problemą",
  autoWatchOk: "vėl tvarkoje",
  autoDevicePage: "Visi paleidikliai, sąlygos ir veiksmai…",
  autoDescription: "Sukurta iš WatchFor skydelio.",
  resolve: "Išspręsti",
  resolving: "Sprendžiama…",
  resolveDone: "Prašymas išspręsti išsiųstas",
  resolveFailed: (msg) => `Nepavyko išspręsti: ${msg}`,
  resolveTitle: "Išspręsti šį incidentą?",
  resolveBody: (title) => `Incidentas „${title}“ bus uždarytas WatchFor sistemoje.`,
  resolveStillFailing: "Patikra vis dar nepavyksta, todėl WatchFor atidarys naują incidentą, kai įspėjimo taisyklė vėl suveiks – nesėkmės skaičiuojamos iš naujo.",
  resolveMaybeFailing: "Jei patikra vis dar nepavyksta, WatchFor atidarys naują incidentą, kai įspėjimo taisyklė vėl suveiks.",
  cancel: "Atšaukti",
  sslDays: (n) => (n <= 0 ? "SSL nebegalioja" : `SSL ${n} d.`),
  cpu: "CPU",
  ram: "RAM",
  disk: "Diskas",
  lastSeen: (rel) => `Matytas ${rel}`,
  checked: (rel) => `Patikrinta ${rel}`,
  lastPing: (rel) => `Paskutinis signalas ${rel}`,
  uptime30d: "Veikimas (30 d.)",
  responseTime: "Atsako laikas",
  openInWatchfor: "Atidaryti WatchFor",
  openNamedInWatchfor: (name) => `Atidaryti WatchFor: ${name}`,
  watchPreset: "Home Assistant patikra",
  watchCustom: "Jūsų patikra",
  notSetUpTitle: "WatchFor dar neprijungtas",
  notSetUpBody:
    "Pridėkite WatchFor integraciją ir čia matysite savo monitorius: Nustatymai › Įrenginiai ir paslaugos › Pridėti integraciją › WatchFor.",
  addIntegration: "Pridėti integraciją",
  noItemsTitle: "Kol kas nėra ką rodyti",
  noItemsBody: "Sukurkite pirmą monitorių WatchFor — po minutės jis atsiras čia.",
  openWatchfor: "Atidaryti WatchFor",
  filteredEmptyTitle: (tags) => `Nėra elementų su žyma ${tags}`,
  filteredEmptyBody: "Patikrinkite žymų filtrą šios kortelės nustatymuose.",
  allClearTitle: "Viskas tvarkoje",
  allClearBody: "Šiuo metu niekas nereikalauja jūsų dėmesio.",
  comingUp: "Artėja",
  recently: "Neseniai",
  tryThis: "Išbandykite",
  recentDown: (name, d) => `${name} neveikė ${d}`,
  recentProblem: (name, d) => `${name}: problema truko ${d}`,
  recentResolved: (name) => `${name}: incidentas išspręstas`,
  resolvedAgo: (ago) => `išspręsta ${ago}`,
  recentBackup: "Atsarginės kopijos tvarkoje",
  lastBackup: (ago) => `paskutinė kopija ${ago}`,
  backupNotSetUp: "automatinės atsarginės kopijos neįjungtos",
  backupNever: "dar nėra nė vienos kopijos",
  backupFailed: "paskutinė kopija nepavyko",
  coordinatorOffline: (name) => `${name} be ryšio`,
  coordinatorUnavailable: (name) => `${name}: Zigbee2MQTT nepraneša būsenos`,
  coordinatorMqttNotLoaded: (name) => `${name}: neveikia MQTT integracija`,
  coordinatorNoEntity: (name) => `${name}: jutiklis „Connection state“ pašalintas ar išjungtas`,
  coordinatorNotLoaded: (name) => `${name} neveikia`,
  coordinatorRepair: (name) => `${name} praneša apie problemą`,
  headIncidentsOther: (n, acked) =>
    `dar ${n} ${plural("lt", n, { one: "atviras incidentas", few: "atviri incidentai", other: "atvirų incidentų" })}${acked === n ? (n === 1 ? ", perimtas" : ", visi perimti") : acked ? `, neperimta: ${n - acked}` : n === 1 ? ", neperimtas" : ", neperimti"}`,
  tipFlash: "Sumirksėkite šviesomis, kai svetainė nustoja veikti",
  tipAnnounce: "Tegul garsiakalbis praneša, kai monitorius nustoja veikti",
  tipBattery: "Gaukite įspėjimą, kol baterija neišsikrovė",
  tipBatteryAction: "Pasirinkti baterijas",
  tipDismiss: "Daugiau nerodyti šio patarimo",
  lastCheckFailed: "Paskutinė patikra nepavyko, kitos vietos to nepatvirtino: incidento nėra",
  noIncidentsTitle: "Atvirų incidentų nėra",
  loading: "Įkeliama WatchFor būsena…",
  loadError: "Nepavyko įkelti WatchFor būsenos",
  retrying: "Bandoma iš naujo automatiškai.",
  stale: (rel) => `Paskutinis atnaujinimas ${rel} — duomenys gali būti pasenę`,
  unavailable: "Šiuo metu nepavyksta pasiekti WatchFor — rodoma paskutinė žinoma būsena.",
  truncated: (shown, total) => `Rodoma ${shown} iš ${total} monitorių (pirmiausia problemos).`,
  justNow: "ką tik",
  ago: (n, u) => `prieš ${n} ${u === "m" ? "min." : u === "h" ? "val." : "d."}`,
  inFuture: (n, u) => `po ${n} ${u === "m" ? "min." : u === "h" ? "val." : "d."}`,
  daysAgoShort: (n) => `prieš ${n} d.`,
  today: "Šiandien",
  noData: "Nėra duomenų",
  uptimeDay: (date, pct) => `${date}: veikė ${pct}`,
  incidentsN: (n) => `${n} ${plural("lt", n, { one: "incidentas", few: "incidentai", other: "incidentų" })}`,
  monitorNotFound: "Šio monitoriaus WatchFor nebėra (arba jį slepia integracijos monitorių filtras).",
  pickMonitor: "Kortelės nustatymuose pasirinkite monitorių.",
  group: {
    web: "Svetainės ir API",
    certs: "Sertifikatai ir domenai",
    dnsmail: "DNS ir paštas",
    heartbeats: "Heartbeat ir cron",
    network: "Tinklas, ping ir prievadai",
    other: "Žaidimai ir kita",
  },
  detailCount: (k, n) => {
    const p = (one: string, few: string, other: string) => `${n} ${plural("lt", n, { one, few, other })}`;
    switch (k) {
      case "offline":
        return `${p("prietaisas", "prietaisai", "prietaisų")} be ryšio`;
      case "battery":
        return p("senkanti baterija", "senkančios baterijos", "senkančių baterijų");
      case "update":
        return p("laukiantis atnaujinimas", "laukiantys atnaujinimai", "laukiančių atnaujinimų");
      case "repair":
        return p("atviras remontas", "atviri remontai", "atvirų remontų");
      case "integration":
        return p("neveikianti integracija", "neveikiančios integracijos", "neveikiančių integracijų");
      case "recorder":
        return "Istorijos įrašymas sustojo";
      case "restarts":
        return `${p("netikėtas persikrovimas", "netikėti persikrovimai", "netikėtų persikrovimų")} per paskutines 24 valandas`;
      default:
        return p("problema", "problemos", "problemų");
    }
  },
  sinceToday: (time) => `nuo ${time}`,
  sinceDate: (date) => `nuo ${date}`,
  kpiHa: "Home Assistant",
  kpiHaOk: "Prisijungęs",
  kpiHaDown: "Nepasiekiamas",
  kpiHaNone: "Nestebimas",
  kpiHaSub: "stebima iš išorės",
  kpiHaRemoved: "šie namai pašalinti iš WatchFor",
  kpiHealth: "Namų būklė",
  kpiHealthOk: (ok, total) => `${ok} iš ${total} gerai`,
  kpiMonitors: "Monitoriai",
  kpiUp: (n) => `${n} veikia`,
  kpiDown: (n) => `${n} neveikia`,
  kpiServers: "Serveriai",
  kpiOnline: (n) => `${n} ${plural("lt", n, { one: "prisijungęs", other: "prisijungę" })}`,
  kpiIncidents: "Atviri incidentai",
  kpiNone: "Nėra",
  kpiExpiring: "Greitai baigsis",
  kpiExpiringSub: (name) => `pirmiausia: ${name}`,
  daysShort: (n) => `${n} d.`,
  needsAttention: "Reikia dėmesio",
  homeHealth: "Namų būklė",
  pinned: "Prisegti",
  showAll: (n) => `Rodyti visus (${n})`,
  showLess: "Rodyti mažiau",
  groupAllUp: (n) => (n === 1 ? "veikia" : `visi ${n} veikia`),
  groupIssues: (n) => `reikia dėmesio: ${n}`,
  certsTitle: "Sertifikatai ir domenai",
  certificate: "SSL sertifikatas",
  domain: "Domenas",
  daysLeft: (n) => `liko ${n} d.`,
  expiredAgo: (n) => (n === 0 ? "baigiasi šiandien" : `baigėsi prieš ${n} d.`),
  expires: "Galioja iki",
  noExpiries: "Sertifikatų ir domenų dar nėra.",
  viewAll: "Visi sertifikatai ir domenai",
  searchPlaceholder: "Ieškoti monitorių, serverių, patikrų, prietaisų…",
  searchLabel: "Paieška WatchFor",
  searchHint: "Pvz.: neveikia · ssl<14 · tag:shop · garažas",
  noMatches: "Nieko nerasta",
  matchesN: (n) => `rasta: ${n}`,
  clearFilter: "Išvalyti filtrą",
  filterLabel: {
    ha: "Home Assistant prisijungęs",
    health: "Namų būklė",
    monitors: "Monitoriai",
    hosts: "Serveriai",
    incidents: "Atviri incidentai",
    expiring: "Greitai baigsis",
  },
  device: "Prietaisas",
  entity: "Subjektas",
  details: "Išsamiau",
  whatsWrong: "Kas negerai",
  moreItems: (n) => `ir dar ${n} neišvardyti`,
  close: "Uždaryti",
  checkNow: "Tikrinti dabar",
  checkRequested: "Patikra paprašyta — rezultatas po kelių sekundžių",
  pause: "Pristabdyti",
  resume: "Tęsti",
  pin: "Prisegti prie skydelio",
  unpin: "Atsegti",
  openInHa: "Atidaryti Home Assistant",
  recentIncidents: "Paskutiniai incidentai",
  noRecentIncidents: "Per 30 dienų prastovų nebuvo.",
  downtimeOn: (date, dur) => `${date} · neveikė ${dur}`,
  lastCheck: "Paskutinė patikra",
  target: "Tikslas",
  type: "Tipas",
  tags: "Žymos",
  actionFailed: (msg) => `Nepavyko: ${msg}`,
  ago24h: "24 val.",
  noResults: "Nieko nerasta",
  noResultsFor: (q) => `Pagal „${q}“ nieko nerasta`,
  resultsN: (n) => `rasta: ${n}`,
  domMonitors: (total, down, warn, up, paused) => {
    const head = `${total} ${plural("lt", total, { one: "monitorius", few: "monitoriai", other: "monitorių" })}`;
    if (!down && !warn && !paused) return `${head} · ${total === 1 ? "veikia" : "visi veikia"}`;
    return [head, down ? `neveikia: ${down}` : null, warn ? `reikia dėmesio: ${warn}` : null, up ? `veikia: ${up}` : null, paused ? `pristabdyta: ${paused}` : null].filter(Boolean).join(" · ");
  },
  domWatches: (total, failing) => `${total} ${plural("lt", total, { one: "patikra", few: "patikros", other: "patikrų" })} · ${failing ? `problemų: ${failing}` : "viskas gerai"}`,
  domHosts: (total, offline) => `${total} ${plural("lt", total, { one: "serveris", few: "serveriai", other: "serverių" })} · ${offline ? `atsijungę: ${offline}` : "visi prisijungę"}`,
  domIncidents: (n, acked) =>
    `${n} ${plural("lt", n, { one: "atviras incidentas", few: "atviri incidentai", other: "atvirų incidentų" })} · ${acked === n ? (n === 1 ? "perimtas" : "visi perimti") : acked ? `neperimta: ${n - acked}` : "neperimta"}`,
  domCerts: (certs, domains, soon) => certsSummaryLt(certs, domains, soon),
  domHa: "Šis Home Assistant, WatchFor tikrinamas iš išorės",
  kpiMonitorsSub: (down, warn, up, paused, total) => {
    if (!down && !warn && !paused) return total === 1 ? "monitorius veikia" : `visi ${total} monitoriai veikia`;
    return [down ? `veikia: ${up}` : `monitorių: ${total}`, warn ? `reikia dėmesio: ${warn}` : null, paused ? `pristabdyta: ${paused}` : null].filter(Boolean).join(" · ");
  },
  kpiHostsSub: (offline, online, total) => (offline ? `atsijungę: ${offline} · prisijungę: ${online}` : total === 1 ? "serveris prisijungęs" : `visi ${total} serveriai prisijungę`),
  kpiHealthSub: (total) => `${total} ${plural("lt", total, { one: "patikra", few: "patikros", other: "patikrų" })} · viskas gerai`,
  kpiHaPing: (rel) => `tikrinama iš išorės · signalas ${rel}`,
  kpiIncidentsSub: (name, acked) => `${name} · ${acked ? "perimta" : "neperimta"}`,
  kpiIncidentsMany: (open, acked) => (acked === open ? "visi perimti" : acked ? `neperimta: ${open - acked}` : "nė vienas neperimtas"),
  incidentsTitle: "Atviri incidentai",
  showInIncidents: "Rodyti skiltyje „Atviri incidentai“",
  incidentOpen: "Atviras incidentas",
  incidentAcked: "Perimtas",
  incidentNotAcked: "Neperimtas",
  incidentFrom: (area, name) => `${area} › ${name}`,
  watchWord: "(patikra)",
  fromHa: "tikrina Home Assistant",
  fromWatchfor: "iš WatchFor",
  headOne: (name, what) => (what ? `1 problema: ${name} — ${what}` : `1 problema: ${name}`),
  headMany: (n, names) => `${n} ${plural("lt", n, { one: "problema", few: "problemos", other: "problemų" })}: ${names}`,
  headIncident: (acked) => (acked ? "atviras incidentas, perimtas" : "atviras incidentas, neperimtas"),
  headIncidentNamed: (title, acked) => `Atviras incidentas: ${title} · ${acked ? "perimtas" : "neperimtas"}`,
  headIncidents: (n, acked) => `atvirų incidentų: ${n}${acked === n ? ", visi perimti" : acked ? `, neperimta: ${n - acked}` : ", neperimti"}`,
  headAllClear: "Viskas tvarkoje",
  alsoAttention: (names) => `Taip pat reikia dėmesio: ${names}`,
  pulse: { problem: "Problema", warning: "Reikia dėmesio", acked: "Sprendžiama", ok: "Viskas tvarkoje", none: "Nėra duomenų" },
  alertsAfter: (min) => `WatchFor įspėja po ${min} min. be signalo`,
  certsSummary: (certs, domains, soon) => certsSummaryLt(certs, domains, soon),
  colName: "Pavadinimas",
  colKind: "Rūšis",
  colExpiresOn: "Galioja iki",
  colDaysLeft: "Liko dienų",
  dateEstimated: "Apskaičiuota pagal likusias dienas (WatchFor tikslios datos neatsiuntė)",
  certsReading: (n) => `dar skaitoma iš WatchFor: ${n}`,
  readingExpiriesTitle: "Skaitomos galiojimo datos iš WatchFor…",
  readingExpiriesBody: (n) => `Liko monitorių: ${n}. Kas minutę nuskaitoma po kelis, tad netrukus po Home Assistant paleidimo viskas atsiras.`,
  noExpiriesTitle: "Sertifikatų ir domenų dar nėra",
  noExpiriesBody: "Pridėkite SSL sertifikato ar domeno (RDAP) monitorių WatchFor – arba svetainės monitorių https adresui – ir jo galiojimas atsiras čia.",
  addMonitor: "Pridėti monitorių WatchFor",
  statusTitle: "Būsena",
  overview: "Apžvalga",
  lastPingTitle: "Paskutinis signalas",
  lastSeenTitle: "Paskutinį kartą matytas",
  editor: {
    title: "Pavadinimas",
    entry_id: "Organizacija",
    show: "Rodyti",
    monitors: "Monitorius",
    hosts: "Serverius",
    watches: "Home Assistant patikras",
    tags: "Tik elementai su šiomis žymomis (monitoriai)",
    status_filter: "Kuriuos elementus",
    "status_filter.all": "Visus",
    "status_filter.problems": "Tik problemas",
    "status_filter.incidents": "Tik atvirus incidentus",
    layout: "Išdėstymas",
    "layout.list": "Sąrašas",
    "layout.grid": "Tinklelis",
    "layout.compact": "Kompaktiškas",
    sort: "Rikiavimas",
    "sort.problems_first": "Pirmiausia problemos",
    "sort.name": "Pagal pavadinimą",
    show_response_time: "Atsako laikas",
    show_uptime: "Veikimas (30 d.)",
    show_sparklines: "Atsako laiko kreivės",
    show_header: "Santraukos antraštė",
    tap_action: "Paspaudus elementą",
    "tap_action.more-info": "Rodyti informaciją Home Assistant",
    "tap_action.open-watchfor": "Atidaryti WatchFor",
    "tap_action.none": "Nieko",
    max_rows: "Kiek veikiančių eilučių rodyti prieš suskleidžiant",
    max_rows_helper: "Problemos rodomos visada. Didelėse organizacijose veikiantys elementai suskleidžiami į vieną eilutę.",
    display: "Rodymas",
    monitor_id: "Monitorius",
    entity: "Monitoriaus subjektas",
    name: "Pavadinimas (nebūtina)",
    icon: "Piktograma (nebūtina)",
    image: "Fono nuotrauka (nebūtina)",
    image_helper: "Jūsų nuotraukos /local/… kelias arba https adresas, pvz., /local/namas.jpg",
    image_entity: "…arba vaizdo subjektas",
    show_sparkline: "Atsako laiko kreivė (24 val.)",
    show_uptime_bar: "Veikimo juosta (30 d.)",
    sections: "Skiltys",
    "sections.hero": "Būsena, paieška ir pagrindiniai skaičiai",
    "sections.incidents": "Atviri incidentai",
    "sections.attention": "Reikia dėmesio",
    "sections.watches": "Namų būklė (patikros)",
    "sections.monitors": "Monitoriai",
    "sections.hosts": "Serveriai",
    "sections.certificates": "Sertifikatai ir domenai",
    part: "Skydelis",
    "part.hero": "Būsena, paieška ir pagrindiniai skaičiai",
    "part.incidents": "Atviri incidentai",
    "part.attention": "Reikia dėmesio",
    "part.watches": "Namų būklė (patikros)",
    "part.monitors": "Monitoriai (tinklelis pagal tipą)",
    "part.hosts": "Serveriai",
    "part.certificates": "Sertifikatai ir domenai",
    show_search: "Paieškos laukas",
    limit: "Eilučių iki „rodyti visus“ (0 – visos)",
    strategy_tags: "Tik monitoriai su šiomis žymomis",
  },
};

const DICTS: Record<Lang, Strings> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

/** Every language the card speaks. */
export const LANGS = Object.keys(DICTS) as Lang[];

/** "de-CH" → "de", "es-419" → "es", "pt-BR" → "pt-BR", "pt" → "pt"; anything else → English. */
export function pickLang(language: string | undefined): Lang {
  const code = (language || "").toLowerCase();
  if (code === "pt-br") return "pt-BR";
  const base = code.split("-")[0] ?? "";
  return Object.prototype.hasOwnProperty.call(DICTS, base) ? (base as Lang) : "en";
}

const glued = gluedOnce<Strings>();

/** The card's strings in `language`, every count and "just now" in them joined to its unit (nbsp.ts). */
export function strings(language: string | undefined): Strings {
  return glued(DICTS[pickLang(language)]);
}
