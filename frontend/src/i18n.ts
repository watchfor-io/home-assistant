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
    "sections.problems": "Problems now",
    "sections.incidents": "Open incidents",
    "sections.websites": "Websites & APIs",
    "sections.servers": "Servers",
    "sections.home": "Home health (watches)",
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
    entity: "Monitoriaus esybė",
    name: "Pavadinimas (nebūtina)",
    icon: "Piktograma (nebūtina)",
    image: "Fono nuotrauka (nebūtina)",
    image_helper: "Jūsų nuotraukos /local/… kelias arba https adresas, pvz., /local/namas.jpg",
    image_entity: "…arba vaizdo esybė",
    show_sparkline: "Atsako laiko kreivė (24 val.)",
    show_uptime_bar: "Veikimo juosta (30 d.)",
    sections: "Skiltys",
    "sections.problems": "Problemos dabar",
    "sections.incidents": "Atviri incidentai",
    "sections.websites": "Svetainės ir API",
    "sections.servers": "Serveriai",
    "sections.home": "Namų sveikata (patikros)",
    strategy_tags: "Tik monitoriai su šiomis žymomis",
  },
};

export function pickLang(language: string | undefined): Lang {
  return language && language.toLowerCase().startsWith("lt") ? "lt" : "en";
}

export function strings(language: string | undefined): Strings {
  return pickLang(language) === "lt" ? lt : en;
}
