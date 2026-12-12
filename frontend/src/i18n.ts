/* Card strings in English and Lithuanian. Plural forms use Intl.PluralRules. */

export type Lang = "en" | "lt";

type Forms = { one: string; few?: string; other: string };

const pluralRulesCache = new Map<string, Intl.PluralRules>();
function plural(lang: Lang, n: number, forms: Forms): string {
  let rules = pluralRulesCache.get(lang);
  if (!rules) {
    rules = new Intl.PluralRules(lang);
    pluralRulesCache.set(lang, rules);
  }
  const cat = rules.select(n);
  if (cat === "one") return forms.one;
  if (cat === "few" && forms.few) return forms.few;
  return forms.other;
}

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
  acknowledged: string;
  acknowledge: string;
  acknowledging: string;
  ackDone: string;
  ackFailed(msg: string): string;
  sslDays(n: number): string;
  cpu: string;
  ram: string;
  disk: string;
  lastSeen(rel: string): string;
  checked(rel: string): string;
  lastPing(rel: string): string;
  uptime30d: string;
  responseTime: string;
  openInWatchfor: string;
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
  sinceYesterday(time: string): string;
  sinceDay(weekday: string, time: string): string;
  sinceDate(date: string): string;
  kpiHa: string;
  kpiHaOk: string;
  kpiHaDown: string;
  kpiHaNone: string;
  kpiHaSub: string;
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
}

const en: Strings = {
  lang: "en",
  status: {
    up: "Up",
    down: "Down",
    degraded: "Degraded",
    paused: "Paused",
    pending: "Waiting for first check",
    unknown: "Unknown",
  },
  hostStatus: {
    up: "Online",
    down: "Offline",
    degraded: "Degraded",
    paused: "Paused",
    pending: "Waiting for agent",
    unknown: "Unknown",
  },
  watchState: { ok: "OK", failing: "Failing", unknown: "Unknown" },
  hostStale: "Not reporting",
  maintenance: "Maintenance",
  monitorsN: (n) => `${n} ${plural("en", n, { one: "monitor", other: "monitors" })}`,
  hostsN: (n) => `${n} ${plural("en", n, { one: "host", other: "hosts" })}`,
  watchesN: (n) => `${n} ${plural("en", n, { one: "watch", other: "watches" })}`,
  allMonitorsUp: (n) => (n === 1 ? "Your monitor is up" : n === 2 ? "Both monitors up" : `All ${n} monitors up`),
  allGood: "All good",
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
  acknowledged: "Acknowledged",
  acknowledge: "Acknowledge",
  acknowledging: "Acknowledging…",
  ackDone: "Incident acknowledged",
  ackFailed: (msg) => `Couldn't acknowledge: ${msg}`,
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
      default:
        return p("problem", "problems");
    }
  },
  sinceToday: (time) => `since ${time}`,
  sinceYesterday: (time) => `since yesterday ${time}`,
  sinceDay: (wd, time) => `since ${wd} ${time}`,
  sinceDate: (date) => `since ${date}`,
  kpiHa: "Home Assistant",
  kpiHaOk: "Online",
  kpiHaDown: "Not reachable",
  kpiHaNone: "Not watched",
  kpiHaSub: "watched from outside",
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
  noExpiries: "No certificate or domain expiries known yet. SSL and domain (RDAP) monitors report them.",
  viewAll: "All certificates & domains",
  searchPlaceholder: "Search monitors, servers, watches, devices…",
  searchLabel: "Search WatchFor",
  searchHint: "Try: down · ssl<14 · tag:shop · garage",
  noMatches: "Nothing matches",
  matchesN: (n) => `${n} ${plural("en", n, { one: "match", other: "matches" })}`,
  clearFilter: "Clear filter",
  filterLabel: {
    ha: "Home Assistant online",
    health: "Home health",
    monitors: "Monitors with problems",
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
    "sections.attention": "Needs attention",
    "sections.watches": "Home health (watches)",
    "sections.monitors": "Monitors",
    "sections.hosts": "Servers",
    "sections.certificates": "Certificates & domains",
    part: "Panel",
    "part.hero": "Status, search and key numbers",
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
    unknown: "Nežinoma",
  },
  hostStatus: {
    up: "Prisijungęs",
    down: "Atsijungęs",
    degraded: "Sutrikęs",
    paused: "Pristabdytas",
    pending: "Laukia agento",
    unknown: "Nežinoma",
  },
  watchState: { ok: "Gerai", failing: "Problema", unknown: "Nežinoma" },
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
  monitorsUp: (n) => `${n} ${plural("lt", n, { one: "monitorius", few: "monitoriai", other: "monitorių" })} veikia`,
  hostsOnline: (n) =>
    `${n} ${plural("lt", n, { one: "serveris prisijungęs", few: "serveriai prisijungę", other: "serverių prisijungę" })}`,
  watchesOk: (n) => `${n} ${plural("lt", n, { one: "patikra", few: "patikros", other: "patikrų" })} gerai`,
  paused: (n) => `pristabdyta: ${n}`,
  pending: (n) => `laukia pirmos patikros: ${n}`,
  problems: (n) => `${n} ${plural("lt", n, { one: "problema", few: "problemos", other: "problemų" })}`,
  needAttention: (n) => `Reikia dėmesio: ${n}`,
  incidentsOpen: (n, acked) => {
    const base = `${n} ${plural("lt", n, { one: "atviras incidentas", few: "atviri incidentai", other: "atvirų incidentų" })}`;
    if (!acked) return base;
    if (n === 1) return `${base} (patvirtintas)`;
    return acked === n ? `${base} (visi patvirtinti)` : `${base} (patvirtinta: ${acked})`;
  },
  updated: (rel) => `Atnaujinta ${rel}`,
  andMore: (n) => `ir dar ${n}`,
  issueDown: (name) => `${name} neveikia`,
  issueDegraded: (name) => `${name} sutrikęs`,
  issueOffline: (name) => `${name} atsijungęs`,
  issueFailing: (name) => `${name}: problema`,
  issueResource: (name, what, pct) => `${name} ${what} ${pct}`,
  issueSsl: (name, days) => (days <= 0 ? `${name} SSL baigė galioti` : `${name} SSL galioja dar ${days} d.`),
  issueIncident: (name) => `${name}: atviras incidentas`,
  sectionMonitors: "Monitoriai",
  sectionHosts: "Serveriai",
  sectionWatches: "Home Assistant patikros",
  moreUp: (n, kind) =>
    kind === "monitors"
      ? `dar ${n} veikia`
      : kind === "hosts"
        ? `dar ${n} prisijungę`
        : `dar ${n} gerai`,
  show: "Rodyti",
  hide: "Slėpti",
  showMore: (n) => `Rodyti dar ${n}`,
  incident: "Incidentas",
  acknowledged: "Patvirtintas",
  acknowledge: "Patvirtinti",
  acknowledging: "Tvirtinama…",
  ackDone: "Incidentas patvirtintas",
  ackFailed: (msg) => `Nepavyko patvirtinti: ${msg}`,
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
      default:
        return p("problema", "problemos", "problemų");
    }
  },
  sinceToday: (time) => `nuo ${time}`,
  sinceYesterday: (time) => `nuo vakar ${time}`,
  sinceDay: (wd, time) => `nuo ${wd} ${time}`,
  sinceDate: (date) => `nuo ${date}`,
  kpiHa: "Home Assistant",
  kpiHaOk: "Prisijungęs",
  kpiHaDown: "Nepasiekiamas",
  kpiHaNone: "Nestebimas",
  kpiHaSub: "stebima iš išorės",
  kpiHealth: "Namų sveikata",
  kpiHealthOk: (ok, total) => `${ok} iš ${total} gerai`,
  kpiMonitors: "Monitoriai",
  kpiUp: (n) => `veikia ${n}`,
  kpiDown: (n) => `neveikia ${n}`,
  kpiServers: "Serveriai",
  kpiOnline: (n) => `prisijungę ${n}`,
  kpiIncidents: "Atviri incidentai",
  kpiNone: "Nėra",
  kpiExpiring: "Greitai baigsis",
  kpiExpiringSub: (name) => `pirmiausia: ${name}`,
  daysShort: (n) => `${n} d.`,
  needsAttention: "Reikia dėmesio",
  homeHealth: "Namų sveikata",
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
  noExpiries: "Sertifikatų ir domenų galiojimo duomenų dar nėra. Juos praneša SSL ir domeno (RDAP) monitoriai.",
  viewAll: "Visi sertifikatai ir domenai",
  searchPlaceholder: "Ieškoti monitorių, serverių, patikrų, prietaisų…",
  searchLabel: "Paieška WatchFor",
  searchHint: "Pvz.: neveikia · ssl<14 · tag:shop · garažas",
  noMatches: "Nieko nerasta",
  matchesN: (n) => `rasta: ${n}`,
  clearFilter: "Išvalyti filtrą",
  filterLabel: {
    ha: "Home Assistant prisijungęs",
    health: "Namų sveikata",
    monitors: "Monitoriai su problemomis",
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
    "sections.attention": "Reikia dėmesio",
    "sections.watches": "Namų sveikata (patikros)",
    "sections.monitors": "Monitoriai",
    "sections.hosts": "Serveriai",
    "sections.certificates": "Sertifikatai ir domenai",
    part: "Skydelis",
    "part.hero": "Būsena, paieška ir pagrindiniai skaičiai",
    "part.attention": "Reikia dėmesio",
    "part.watches": "Namų sveikata (patikros)",
    "part.monitors": "Monitoriai (tinklelis pagal tipą)",
    "part.hosts": "Serveriai",
    "part.certificates": "Sertifikatai ir domenai",
    show_search: "Paieškos laukas",
    limit: "Eilučių iki „rodyti visus“ (0 – visos)",
    strategy_tags: "Tik monitoriai su šiomis žymomis",
  },
};

export function pickLang(language: string | undefined): Lang {
  return language && language.toLowerCase().startsWith("lt") ? "lt" : "en";
}

export function strings(language: string | undefined): Strings {
  return pickLang(language) === "lt" ? lt : en;
}
