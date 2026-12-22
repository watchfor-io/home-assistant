/**
 * 0.7.1: the Batteries view. Every battery device Home Assistant knows (Device health's own list, local only: the
 * card's payload, never WatchFor's report), lowest first, with a filter and a search box. Opened from the Device
 * health tile ("42 batteries · see all") and from search ("batteries", or a battery device's name).
 */
import { css, html, nothing, type TemplateResult } from "lit";
import { plural } from "./plural";
import { okMark } from "./status-words";
import type { WfBattery, WfEntry } from "./types";
import { gluedOnce, NBSP } from "./nbsp";

// 0.7.1 QA: "no_reading" (online, its level not a number: "nan"), never "Offline". Its filter shows only when some
// battery has it (batteryFilters).
export type BatteryFilter = "all" | "low" | "offline" | "no_reading" | "ignored";
export const BATTERY_FILTERS: BatteryFilter[] = ["all", "low", "offline", "no_reading", "ignored"];
export type BatteryStatus = "ok" | "low" | "critical" | "offline" | "no_reading" | "snoozed" | "not_checked";

export interface BatteryRow extends WfBattery {
  entryId: string;
  /** The Device health watch item's key (its Ignore lines and their Undo). */
  watchKey: string;
}

export interface BatteryStrings {
  title: string;
  /** On the Device health tile: "42 batteries · see all". */
  seeAll(n: number): string;
  count(n: number): string;
  /** In search: "42 batteries · 3 low". */
  summary(n: number, low: number): string;
  filter: Record<BatteryFilter, string>;
  filterLabel: string;
  searchPlaceholder: string;
  colDevice: string;
  colLevel: string;
  colChanged: string;
  /** QA batch 8: the narrow layout has no column header: the time says what it is ("Last changed 15:16"), short
   * enough to stay on the line beside the row's button ("Pasikeitė 11:34"). */
  changedAt(time: string): string;
  colState: string;
  /** The action column's header (read out only): Ignore or Stop ignoring, whichever the row offers. */
  colActions: string;
  status: Record<BatteryStatus, string>;
  /** A binary battery sensor's level: "Low" / "OK". */
  binaryLow: string;
  binaryOk: string;
  noLevel: string;
  empty: string;
  stopIgnoring: string;
  /** 0.7.4 (owner): a row's ⋯ menu ("Don't watch this battery", an OK one too): where it comes back; its button there. */
  dontWatchSub: string;
  watchAgain: string;
  openDevice(name: string): string;
  /** Words that find the view in search (any case), besides the English ones. */
  words: string[];
}

const EN_WORDS = ["battery", "batteries"];

const en: BatteryStrings = {
  title: "Batteries",
  seeAll: (n) => `${n} ${plural("en", n, { one: "battery", other: "batteries" })} · see all`,
  count: (n) => `${n} ${plural("en", n, { one: "battery", other: "batteries" })}`,
  summary: (n, low) => `${n} ${plural("en", n, { one: "battery", other: "batteries" })}${low ? ` · ${low} low` : ""}`,
  filter: { all: "All", low: "Low", offline: "Offline", no_reading: "No reading", ignored: "Ignored" },
  filterLabel: "Show",
  searchPlaceholder: "Search batteries",
  colDevice: "Device",
  colLevel: "Level",
  colChanged: "Last changed",
  changedAt: (time) => `Last changed ${time}`,
  colState: "State",
  colActions: "Actions",
  status: { ok: "OK", low: "Low", critical: "Critical", offline: "Offline", no_reading: "No reading", snoozed: "Ignored until replaced", not_checked: "Not checked" },
  binaryLow: "Low",
  binaryOk: "OK",
  noLevel: "No reading",
  empty: "No batteries match",
  stopIgnoring: "Stop ignoring",
  dontWatchSub: "Bring it back under Ignored",
  watchAgain: "Watch again",
  openDevice: (name) => `Open ${name} in Home Assistant`,
  words: EN_WORDS,
};

const LANGS: Record<string, BatteryStrings> = {
  en,
  lt: {
    title: "Baterijos",
    seeAll: (n) => `${n} ${plural("lt", n, { one: "baterija", few: "baterijos", other: "baterijų" })} · rodyti visas`,
    count: (n) => `${n} ${plural("lt", n, { one: "baterija", few: "baterijos", other: "baterijų" })}`,
    summary: (n, low) => `${n} ${plural("lt", n, { one: "baterija", few: "baterijos", other: "baterijų" })}${low ? ` · senka: ${low}` : ""}`,
    filter: { all: "Visos", low: "Senkančios", offline: "Be ryšio", no_reading: "Nėra duomenų", ignored: "Ignoruojamos" },
    filterLabel: "Rodyti",
    searchPlaceholder: "Ieškoti baterijų",
    colDevice: "Įrenginys",
    colLevel: "Lygis",
    colChanged: "Paskutinį kartą keitėsi",
    changedAt: (time) => `Pasikeitė ${time}`,
    colState: "Būsena",
    colActions: "Veiksmai",
    status: { ok: "Gerai", low: "Senka", critical: "Kritinė", offline: "Be ryšio", no_reading: "Nėra duomenų", snoozed: "Ignoruojama, kol bus pakeista", not_checked: "Netikrinama" },
    binaryLow: "Senka",
    binaryOk: "Gerai",
    noLevel: "Nėra duomenų",
    empty: "Tokių baterijų nėra",
    stopIgnoring: "Nebeignoruoti",
    dontWatchSub: "Grąžinti galėsite per „Ignoruojamos“",
    watchAgain: "Vėl stebėti",
    openDevice: (name) => `Atidaryti „${name}“ Home Assistant`,
    words: ["baterija", "baterijos", "baterijų", "akumuliatorius"],
  },
  de: {
    title: "Batterien",
    seeAll: (n) => `${n} ${plural("de", n, { one: "Batterie", other: "Batterien" })} · alle ansehen`,
    count: (n) => `${n} ${plural("de", n, { one: "Batterie", other: "Batterien" })}`,
    summary: (n, low) => `${n} ${plural("de", n, { one: "Batterie", other: "Batterien" })}${low ? ` · ${low} schwach` : ""}`,
    filter: { all: "Alle", low: "Schwach", offline: "Offline", no_reading: "Kein Wert", ignored: "Ignoriert" },
    filterLabel: "Anzeigen",
    searchPlaceholder: "Batterien durchsuchen",
    colDevice: "Gerät",
    colLevel: "Stand",
    colChanged: "Zuletzt geändert",
    changedAt: (time) => `Geändert ${time}`,
    colState: "Status",
    colActions: "Aktionen",
    status: { ok: "OK", low: "Schwach", critical: "Kritisch", offline: "Offline", no_reading: "Kein Wert", snoozed: "Ignoriert bis zum Wechsel", not_checked: "Nicht geprüft" },
    binaryLow: "Schwach",
    binaryOk: "OK",
    noLevel: "Kein Wert",
    empty: "Keine passenden Batterien",
    stopIgnoring: "Nicht mehr ignorieren",
    dontWatchSub: "Zurückholen unter „Ignoriert“",
    watchAgain: "Wieder überwachen",
    openDevice: (name) => `${name} in Home Assistant öffnen`,
    words: ["batterie", "batterien", "akku"],
  },
  nl: {
    title: "Batterijen",
    seeAll: (n) => `${n} ${plural("nl", n, { one: "batterij", other: "batterijen" })} · alles bekijken`,
    count: (n) => `${n} ${plural("nl", n, { one: "batterij", other: "batterijen" })}`,
    summary: (n, low) => `${n} ${plural("nl", n, { one: "batterij", other: "batterijen" })}${low ? ` · ${low} bijna leeg` : ""}`,
    filter: { all: "Alle", low: "Bijna leeg", offline: "Offline", no_reading: "Geen waarde", ignored: "Genegeerd" },
    filterLabel: "Tonen",
    searchPlaceholder: "Batterijen zoeken",
    colDevice: "Apparaat",
    colLevel: "Niveau",
    colChanged: "Laatst gewijzigd",
    changedAt: (time) => `Gewijzigd ${time}`,
    colState: "Status",
    colActions: "Acties",
    status: { ok: "OK", low: "Bijna leeg", critical: "Kritiek", offline: "Offline", no_reading: "Geen waarde", snoozed: "Genegeerd tot vervangen", not_checked: "Niet gecontroleerd" },
    binaryLow: "Bijna leeg",
    binaryOk: "OK",
    noLevel: "Geen waarde",
    empty: "Geen batterijen gevonden",
    stopIgnoring: "Niet meer negeren",
    dontWatchSub: "Terughalen onder ‘Genegeerd’",
    watchAgain: "Weer bewaken",
    openDevice: (name) => `${name} openen in Home Assistant`,
    words: ["batterij", "batterijen", "accu"],
  },
  fr: {
    title: "Batteries",
    seeAll: (n) => `${n} ${plural("fr", n, { one: "batterie", other: "batteries" })} · tout voir`,
    count: (n) => `${n} ${plural("fr", n, { one: "batterie", other: "batteries" })}`,
    summary: (n, low) => `${n} ${plural("fr", n, { one: "batterie", other: "batteries" })}${low ? ` · ${low} faible${low > 1 ? "s" : ""}` : ""}`,
    filter: { all: "Toutes", low: "Faibles", offline: "Hors ligne", no_reading: "Aucune valeur", ignored: "Ignorées" },
    filterLabel: "Afficher",
    searchPlaceholder: "Rechercher une batterie",
    colDevice: "Appareil",
    colLevel: "Niveau",
    colChanged: "Dernier changement",
    changedAt: (time) => `Modifié : ${time}`,
    colState: "État",
    colActions: "Actions",
    status: { ok: "OK", low: "Faible", critical: "Critique", offline: "Hors ligne", no_reading: "Aucune valeur", snoozed: "Ignorée jusqu'au remplacement", not_checked: "Non vérifiée" },
    binaryLow: "Faible",
    binaryOk: "OK",
    noLevel: "Aucune valeur",
    empty: "Aucune batterie trouvée",
    stopIgnoring: "Ne plus ignorer",
    dontWatchSub: "À retrouver sous « Ignorées »",
    watchAgain: "Surveiller à nouveau",
    openDevice: (name) => `Ouvrir ${name} dans Home Assistant`,
    words: ["batterie", "batteries", "pile", "piles"],
  },
  pl: {
    title: "Baterie",
    seeAll: (n) => `${n} ${plural("pl", n, { one: "bateria", few: "baterie", many: "baterii", other: "baterii" })} · zobacz wszystkie`,
    count: (n) => `${n} ${plural("pl", n, { one: "bateria", few: "baterie", many: "baterii", other: "baterii" })}`,
    summary: (n, low) => `${n} ${plural("pl", n, { one: "bateria", few: "baterie", many: "baterii", other: "baterii" })}${low ? ` · słabe: ${low}` : ""}`,
    filter: { all: "Wszystkie", low: "Słabe", offline: "Offline", no_reading: "Brak odczytu", ignored: "Ignorowane" },
    filterLabel: "Pokaż",
    searchPlaceholder: "Szukaj baterii",
    colDevice: "Urządzenie",
    colLevel: "Poziom",
    colChanged: "Ostatnia zmiana",
    changedAt: (time) => `Zmiana: ${time}`,
    colState: "Stan",
    colActions: "Akcje",
    status: { ok: "OK", low: "Słaba", critical: "Krytyczna", offline: "Offline", no_reading: "Brak odczytu", snoozed: "Ignorowana do wymiany", not_checked: "Niesprawdzana" },
    binaryLow: "Słaba",
    binaryOk: "OK",
    noLevel: "Brak odczytu",
    empty: "Brak pasujących baterii",
    stopIgnoring: "Przestań ignorować",
    dontWatchSub: "Przywrócisz ją w „Ignorowane”",
    watchAgain: "Obserwuj ponownie",
    openDevice: (name) => `Otwórz ${name} w Home Assistant`,
    words: ["bateria", "baterie", "baterii", "akumulator"],
  },
  es: {
    title: "Baterías",
    seeAll: (n) => `${n} ${plural("es", n, { one: "batería", other: "baterías" })} · ver todas`,
    count: (n) => `${n} ${plural("es", n, { one: "batería", other: "baterías" })}`,
    summary: (n, low) => `${n} ${plural("es", n, { one: "batería", other: "baterías" })}${low ? ` · ${low} baja${low > 1 ? "s" : ""}` : ""}`,
    filter: { all: "Todas", low: "Bajas", offline: "Sin conexión", no_reading: "Sin lectura", ignored: "Ignoradas" },
    filterLabel: "Mostrar",
    searchPlaceholder: "Buscar baterías",
    colDevice: "Dispositivo",
    colLevel: "Nivel",
    colChanged: "Último cambio",
    changedAt: (time) => `Cambio: ${time}`,
    colState: "Estado",
    colActions: "Acciones",
    status: { ok: "OK", low: "Baja", critical: "Crítica", offline: "Sin conexión", no_reading: "Sin lectura", snoozed: "Ignorada hasta cambiarla", not_checked: "Sin comprobar" },
    binaryLow: "Baja",
    binaryOk: "OK",
    noLevel: "Sin lectura",
    empty: "Ninguna batería coincide",
    stopIgnoring: "Dejar de ignorar",
    dontWatchSub: "Recupérala en «Ignoradas»",
    watchAgain: "Vigilar de nuevo",
    openDevice: (name) => `Abrir ${name} en Home Assistant`,
    words: ["batería", "baterías", "bateria", "pila", "pilas"],
  },
  pt: {
    title: "Baterias",
    seeAll: (n) => `${n} ${plural("pt", n, { one: "bateria", other: "baterias" })} · ver todas`,
    count: (n) => `${n} ${plural("pt", n, { one: "bateria", other: "baterias" })}`,
    summary: (n, low) => `${n} ${plural("pt", n, { one: "bateria", other: "baterias" })}${low ? ` · ${low} fraca${low > 1 ? "s" : ""}` : ""}`,
    filter: { all: "Todas", low: "Fracas", offline: "Sem ligação", no_reading: "Sem leitura", ignored: "Ignoradas" },
    filterLabel: "Mostrar",
    searchPlaceholder: "Procurar baterias",
    colDevice: "Dispositivo",
    colLevel: "Nível",
    colChanged: "Última alteração",
    changedAt: (time) => `Alteração: ${time}`,
    colState: "Estado",
    colActions: "Ações",
    status: { ok: "OK", low: "Fraca", critical: "Crítica", offline: "Sem ligação", no_reading: "Sem leitura", snoozed: "Ignorada até ser trocada", not_checked: "Não verificada" },
    binaryLow: "Fraca",
    binaryOk: "OK",
    noLevel: "Sem leitura",
    empty: "Nenhuma bateria corresponde",
    stopIgnoring: "Deixar de ignorar",
    dontWatchSub: "Recupere-a em «Ignoradas»",
    watchAgain: "Vigiar de novo",
    openDevice: (name) => `Abrir ${name} no Home Assistant`,
    words: ["bateria", "baterias", "pilha", "pilhas"],
  },
  "pt-BR": {
    title: "Baterias",
    seeAll: (n) => `${n} ${plural("pt-BR", n, { one: "bateria", other: "baterias" })} · ver todas`,
    count: (n) => `${n} ${plural("pt-BR", n, { one: "bateria", other: "baterias" })}`,
    summary: (n, low) => `${n} ${plural("pt-BR", n, { one: "bateria", other: "baterias" })}${low ? ` · ${low} fraca${low > 1 ? "s" : ""}` : ""}`,
    filter: { all: "Todas", low: "Fracas", offline: "Sem conexão", no_reading: "Sem leitura", ignored: "Ignoradas" },
    filterLabel: "Mostrar",
    searchPlaceholder: "Buscar baterias",
    colDevice: "Dispositivo",
    colLevel: "Nível",
    colChanged: "Última alteração",
    changedAt: (time) => `Alteração: ${time}`,
    colState: "Status",
    colActions: "Ações",
    status: { ok: "OK", low: "Fraca", critical: "Crítica", offline: "Sem conexão", no_reading: "Sem leitura", snoozed: "Ignorada até a troca", not_checked: "Não verificada" },
    binaryLow: "Fraca",
    binaryOk: "OK",
    noLevel: "Sem leitura",
    empty: "Nenhuma bateria encontrada",
    stopIgnoring: "Parar de ignorar",
    dontWatchSub: "Recupere em “Ignoradas”",
    watchAgain: "Vigiar de novo",
    openDevice: (name) => `Abrir ${name} no Home Assistant`,
    words: ["bateria", "baterias", "pilha", "pilhas"],
  },
};

export const BATTERY_LANGS = Object.keys(LANGS);


const glued = gluedOnce<BatteryStrings>();
export function batteryStrings(language: string | undefined): BatteryStrings {
  const code = String(language ?? "en");
  const exact = Object.keys(LANGS).find((k) => k.toLowerCase() === code.toLowerCase());
  return glued(LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en);
}

const STATUSES = new Set<BatteryStatus>(["ok", "low", "critical", "offline", "no_reading", "snoozed", "not_checked"]);

/** Every battery the payload lists (Device health of each home in scope), as the integration sorted them. */
export function batteryRows(entries: readonly WfEntry[], keyOf: (entryId: string, watchId: string) => string): BatteryRow[] {
  const out: BatteryRow[] = [];
  for (const e of entries) {
    for (const w of e.watches ?? []) {
      if (w.id !== "device_health" || !Array.isArray(w.batteries)) continue;
      for (const b of w.batteries) {
        if (!b || typeof b.entity_id !== "string" || typeof b.name !== "string") continue;
        const status = STATUSES.has(b.status as BatteryStatus) ? b.status : "ok";
        out.push({ ...b, status, entryId: e.entry_id, watchKey: keyOf(e.entry_id, w.id) });
      }
    }
  }
  return out;
}

export function batteryLow(r: WfBattery): boolean {
  return r.status === "low" || r.status === "critical";
}

export function batteryIgnored(r: WfBattery): boolean {
  return r.status === "snoozed" || r.status === "not_checked";
}

/* ----- QA: Ignore and Stop ignoring show the row's new state at once ----- */

/**
 * A state shown before Home Assistant's next report says it (that takes 2–3 s): Ignore → "Ignored until replaced"
 * (or "Not checked"), Stop ignoring → Low or Critical again, and the filter counts with it. The report replaces it
 * as soon as it moves on from what the row said when clicked; an error puts the row back; BATTERY_OVERRIDE_MS after
 * the answer the report wins whatever it says.
 */
export interface BatteryOverride {
  status: BatteryStatus;
  /** What the report said when clicked: while it still says that, the row shows `status`. */
  from: string;
  /** When it was set (ms). */
  at: number;
  /** The click that set it (an error takes back only its own). */
  id: number;
  /** The settings call is still on its way. */
  pending: boolean;
}

export const BATTERY_OVERRIDE_MS = 15_000;

/** Home Assistant's own limits when nobody changed them (the card isn't told them): critical at 5 %, Safety 10 %. */
const CRITICAL_PCT = 5;
const CRITICAL_SAFETY_PCT = 10;

export function batteryKey(r: { entryId: string; entity_id: string }): string {
  return `${r.entryId}|${r.entity_id}`;
}

/** What a battery ignored until replaced shows again once it isn't: its level graded as Home Assistant does. */
export function unsnoozedStatus(r: WfBattery, threshold: number): BatteryStatus {
  if (r.binary && typeof r.low === "boolean") return r.low ? (r.safety ? "critical" : "low") : "ok";
  if (typeof r.level !== "number" || !Number.isFinite(r.level)) return "offline";
  if (r.level <= (r.safety ? CRITICAL_SAFETY_PCT : CRITICAL_PCT)) return "critical";
  return r.level <= threshold ? "low" : "ok";
}

/**
 * The rows of one home a settings change turns into something else, and into what: until replaced, stop checking
 * it, Stop ignoring, and "Alert only below N %" (every low one above it turns OK). Others change nothing here.
 */
export function batteryStatusesAfter(rows: readonly BatteryRow[], entryId: string | null, changes: Record<string, unknown>, threshold: number): Map<string, BatteryStatus> {
  const out = new Map<string, BatteryStatus>();
  for (const r of rows) {
    if (entryId !== null && r.entryId !== entryId) continue;
    let next: BatteryStatus | null = null;
    if (changes.snooze_battery === r.entity_id) next = "snoozed";
    else if (changes.exclude_entity === r.entity_id) next = "not_checked";
    else if (changes.unsnooze_battery === r.entity_id && r.status === "snoozed") next = unsnoozedStatus(r, threshold);
    // 0.7.4: "Watch again" (a battery you left out): graded again at once, as Stop ignoring does.
    else if (changes.include_entity === r.entity_id && r.status === "not_checked") next = unsnoozedStatus(r, threshold);
    else if (typeof changes.battery_threshold === "number" && (r.status === "low" || r.status === "ok") && typeof r.level === "number") {
      next = r.level <= changes.battery_threshold ? "low" : "ok";
    }
    if (next && next !== r.status) out.set(batteryKey(r), next);
  }
  return out;
}

/** While the report still says what the row said when clicked: until the call answers, then for a while. */
function live(o: BatteryOverride, r: BatteryRow | undefined, now: number): boolean {
  return !!r && r.status === o.from && (o.pending || now - o.at < BATTERY_OVERRIDE_MS);
}

/** The overrides the report hasn't caught up with yet; the rest are done (the report says what is true now). */
export function liveBatteryOverrides(rows: readonly BatteryRow[], overrides: ReadonlyMap<string, BatteryOverride>, now: number): Map<string, BatteryOverride> {
  const byKey = new Map(rows.map((r) => [batteryKey(r), r]));
  return new Map([...overrides].filter(([k, o]) => live(o, byKey.get(k), now)));
}

/** The rows as shown: each live override's state in place of the report's. */
export function withBatteryOverrides(rows: readonly BatteryRow[], overrides: ReadonlyMap<string, BatteryOverride>, now: number): BatteryRow[] {
  if (!overrides.size) return [...rows];
  return rows.map((r) => {
    const o = overrides.get(batteryKey(r));
    return o && live(o, r, now) ? { ...r, status: o.status } : r;
  });
}

/** The rows a filter and a search show (every word in the name, the area or the state). */
export function filterBatteries(rows: readonly BatteryRow[], filter: BatteryFilter, query: string, s: BatteryStrings): BatteryRow[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return rows.filter((r) => {
    if (filter === "low" && !batteryLow(r)) return false;
    if (filter === "offline" && r.status !== "offline") return false;
    if (filter === "no_reading" && r.status !== "no_reading") return false;
    if (filter === "ignored" && !batteryIgnored(r)) return false;
    if (!words.length) return true;
    const hay = `${r.name} ${r.area ?? ""} ${s.status[r.status as BatteryStatus] ?? ""}`.toLowerCase();
    return words.every((w) => hay.includes(w));
  });
}

/** How many each filter would show. */
export function batteryCounts(rows: readonly BatteryRow[]): Record<BatteryFilter, number> {
  return {
    all: rows.length,
    low: rows.filter(batteryLow).length,
    offline: rows.filter((r) => r.status === "offline").length,
    no_reading: rows.filter((r) => r.status === "no_reading").length,
    ignored: rows.filter(batteryIgnored).length,
  };
}

/** The filters shown: "No reading" only when some battery has none (or it is the one picked). */
export function batteryFilters(counts: Record<BatteryFilter, number>, picked: BatteryFilter): BatteryFilter[] {
  return BATTERY_FILTERS.filter((f) => f !== "no_reading" || counts.no_reading > 0 || picked === f);
}

/**
 * Search: the view itself is a result for "batteries" (in the card's language or English) and for a battery
 * device's name; the query it opens with (empty for the word itself).
 */
export function batterySearch(rows: readonly BatteryRow[], query: string, s: BatteryStrings): { query: string } | null {
  const q = query.trim().toLowerCase();
  if (q.length < 3 || !rows.length) return null;
  if ([...s.words, ...EN_WORDS, s.title.toLowerCase()].some((w) => w.startsWith(q) || q.startsWith(w))) return { query: "" };
  const words = q.split(/\s+/).filter(Boolean);
  return rows.some((r) => words.every((w) => `${r.name} ${r.area ?? ""}`.toLowerCase().includes(w))) ? { query: query.trim() } : null;
}

/** The level cell: "64 %", binary "Low"/"OK", or "No reading"; its bar width (0–100) and tone. */
export function batteryLevel(r: WfBattery, s: BatteryStrings, numLocale?: string): { text: string; pct: number | null; tone: string } {
  const tone = r.status === "critical" ? "error" : r.status === "low" ? "warning" : r.status === "ok" ? "success" : "neutral";
  if (typeof r.level === "number" && Number.isFinite(r.level)) {
    const pct = Math.max(0, Math.min(100, r.level));
    return { text: `${new Intl.NumberFormat(numLocale ?? "en").format(Math.round(r.level))}${NBSP}%`, pct, tone };
  }
  if (r.binary && typeof r.low === "boolean") return { text: r.low ? s.binaryLow : s.binaryOk, pct: r.low ? 10 : 100, tone };
  return { text: s.noLevel, pct: null, tone };
}

/** The state chip's tone. */
export function batteryTone(status: string): string {
  return status === "critical" ? "error" : status === "low" ? "warning" : status === "ok" ? "success" : status === "offline" || status === "no_reading" ? "neutral" : "paused";
}

export interface BatteryTableOpts {
  rows: readonly BatteryRow[];
  s: BatteryStrings;
  numLocale?: string;
  /** "14:12", "Dec 11, 14:12" (another day, as the rest of the card says it; the user's time format). */
  changed: (iso: string | null | undefined) => string | null;
  open: (r: BatteryRow) => void;
  /** Ignore (low or critical, admins) / Stop ignoring (ignored until replaced, admins). */
  action: (r: BatteryRow, index: number) => TemplateResult | typeof nothing;
  /**
   * QA 0.7.1: false for someone who isn't an administrator: no actions, so no action column at all (no empty cells, no
   * "Actions" header for a screen reader).
   */
  actions?: boolean;
}

/** The table (the panel's table pattern: sentence-case headers, rows that never cut a name). */
export function renderBatteryTable(o: BatteryTableOpts): TemplateResult {
  const s = o.s;
  const acts = o.actions !== false;
  return html`<div class="btable ${acts ? "" : "no-act"}" role="table" aria-label=${s.title}>
    <div class="b-head" role="row">
      <span role="columnheader">${s.colDevice}</span>
      <span role="columnheader">${s.colLevel}</span>
      <span role="columnheader">${s.colChanged}</span>
      <span role="columnheader">${s.colState}</span>
      ${acts ? html`<span role="columnheader" class="b-act"><span class="visually-hidden">${s.colActions}</span></span>` : nothing}
    </div>
    ${o.rows.length
      ? o.rows.map((r, n) => {
          const level = batteryLevel(r, s, o.numLocale);
          const changed = o.changed(r.last_changed);
          return html`<div class="brow" role="row" data-entity=${r.entity_id}>
            <span role="cell" class="b-n">
              <button class="b-name" @click=${() => o.open(r)} aria-label=${s.openDevice(r.name)}>${r.name}</button>
              ${r.area ? html`<span class="b-area">${r.area}</span>` : nothing}
            </span>
            <span role="cell" class="b-level tone-${level.tone}">
              ${level.pct !== null
                ? html`<span class="b-bar" aria-hidden="true"><span style="width:${level.pct}%"></span></span>`
                : html`<span class="b-bar none" aria-hidden="true"></span>`}
              <span class="b-v">${level.text}</span>
            </span>
            <span role="cell" class="b-changed">${changed
              ? html`<span class="b-wide">${changed}</span><span class="b-narrow">${s.changedAt(changed.replace(/ /g, "\u00a0"))}</span>`
              : nothing}</span>
            <span role="cell" class="b-state"><span class="chip tone-${batteryTone(r.status)}">${r.status === "ok" ? okMark() : nothing}${s.status[r.status as BatteryStatus] ?? r.status}</span></span>
            ${acts ? html`<span role="cell" class="b-act">${o.action(r, n)}</span>` : nothing}
          </div>`;
        })
      : html`<div class="b-empty" role="row"><span role="cell">${s.empty}</span></div>`}
  </div>`;
}

export const batteryStyles = css`
  dialog.bat-dlg {
    width: var(--wf-dialog-wide);
  }
  /* The table follows the dialog's own width (a phone: name, level and when stacked; state and action beside). */
  .bat-dlg .sd {
    container-type: inline-size;
  }
  .bat-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
    padding: 12px 24px 8px;
  }
  .bat-filter {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  /* 0.7.1 (owner: never a ragged wrap): on a phone the four filters in two whole rows of equal width (one left alone
     under three in Lithuanian and German before); wider, all four fit on one line in every language. */
  @container (max-width: 520px) {
    .bat-filter {
      flex-basis: 100%;
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .bat-filter button {
      justify-content: center;
    }
    .bat-filter > :last-child:nth-child(odd) {
      grid-column: 1 / -1;
    }
  }
  .bat-filter button {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 12px;
    border-radius: 999px;
    border: 1px solid var(--wf-divider);
    background: transparent;
    color: var(--wf-text);
    font: inherit;
    font-size: var(--wf-fs-s);
    cursor: pointer;
  }
  .bat-filter button[aria-pressed="true"] {
    background: color-mix(in srgb, var(--primary-color) 14%, transparent);
    border-color: color-mix(in srgb, var(--primary-color) 55%, transparent);
    color: var(--wf-text);
  }
  .bat-filter button:focus-visible,
  .bat-search:focus-visible,
  .b-name:focus-visible {
    outline: 2px solid var(--primary-color);
    outline-offset: 2px;
  }
  .bat-filter .n {
    color: var(--wf-text2);
  }
  .bat-search {
    flex: 1 1 200px;
    min-width: 0;
    padding: 6px 12px;
    border-radius: 999px;
    border: 1px solid var(--wf-divider);
    background: transparent;
    color: var(--wf-text);
    font: inherit;
    font-size: var(--wf-fs-s);
  }
  .bat-body {
    padding: 0 16px 16px;
    overflow: auto;
  }
  /* One set of columns for every row (subgrid): a row with Ignore never shifts the others. 0.7.1 (owner: numbers on
     the right): the level is two columns, its bar and its value (right-aligned); the state as wide as its longest. */
  .btable {
    display: grid;
    grid-template-columns: minmax(0, 2.4fr) 48px auto minmax(0, 1.1fr) max-content auto;
    column-gap: 12px;
    overflow: hidden;
    border: 1px solid var(--wf-divider);
    border-radius: 12px;
  }
  /* Without actions: the same columns less the last (the level is two of them: a 4-track grid put each row's state
     on a line of its own under the name). */
  .btable.no-act {
    grid-template-columns: minmax(0, 2.4fr) 48px auto minmax(0, 1.1fr) max-content;
  }
  .b-head,
  .brow,
  .b-empty {
    grid-column: 1 / -1;
  }
  .b-head,
  .brow {
    display: grid;
    grid-template-columns: subgrid;
    align-items: center;
    padding: 8px 12px;
  }
  /* 0.7.1 (owner: one baseline): a row's texts on the name's baseline; its button (32 px) level with that line (the
     name's 20 px line centred in the button's height). */
  .brow {
    align-items: baseline;
    padding-top: 2px;
  }
  .b-n {
    padding-top: 6px;
  }
  .b-name {
    line-height: 20px;
  }
  .b-act {
    align-self: start;
  }
  /* A button of words ("Stop ignoring") on the baseline itself. */
  .b-act:has(> .btn) {
    align-self: baseline;
  }
  /* 0.7.4: the line after Ignore or Don't watch, with its Undo: one line at the foot of the list, kept in view while
     the list scrolls (Home Assistant's own toast can't take a click while this dialog is open: everything outside a
     modal dialog is inert). It was an unstyled list above the table before. */
  .bat-ghosts {
    position: sticky;
    bottom: 0;
    z-index: 1;
    display: grid;
    gap: 6px;
    margin: 8px 0 0;
    padding: 0;
    list-style: none;
  }
  .bat-ghosts li.ghost {
    display: grid;
    grid-template-columns: 18px minmax(0, 1fr) auto;
    align-items: center;
    gap: 10px;
    min-height: 44px;
    padding: 4px 8px 4px 12px;
    border: 1px solid var(--wf-divider);
    border-radius: 12px;
    background: var(--card-background-color, var(--primary-background-color, #fff));
    box-shadow: 0 4px 16px rgb(0 0 0 / 16%);
    font-size: var(--wf-fs-s);
    color: var(--wf-text);
    transition: opacity 0.3s ease;
  }
  .bat-ghosts li.ghost .icon {
    width: 18px;
    height: 18px;
    color: var(--wf-ok);
  }
  .bat-ghosts li.ghost.leaving {
    opacity: 0;
  }
  @media (prefers-reduced-motion: reduce) {
    .bat-ghosts li.ghost {
      transition: none;
    }
  }
  /* 0.7.4: a row's buttons: Ignore or Stop ignoring, then its ⋯ menu, always last (one column of ⋯ down the table). */
  .b-acts {
    display: inline-flex;
    align-items: center;
    justify-content: flex-end;
    gap: 4px;
  }
  /* Where a row has no ⋯ (Watch again), its place: the word buttons end on one line. */
  .b-more-gap {
    flex: none;
    width: 32px;
  }
  .b-head > :nth-child(2) {
    grid-column: span 2;
  }
  .b-head {
    font-size: var(--wf-fs-xs);
    font-weight: var(--wf-fw-medium);
    color: var(--wf-text);
    background: color-mix(in srgb, var(--wf-text) 4%, transparent);
    border-bottom: 1px solid var(--wf-divider);
  }
  .brow + .brow {
    border-top: 1px solid var(--wf-divider);
  }
  .b-n {
    display: grid;
    min-width: 0;
  }
  .b-name {
    padding: 0;
    border: 0;
    background: none;
    font: inherit;
    font-size: var(--wf-fs-m);
    color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
    text-align: start;
    cursor: pointer;
    overflow-wrap: anywhere;
  }
  .b-name:hover {
    text-decoration: underline;
  }
  .b-area,
  .b-changed {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    overflow-wrap: break-word;
  }
  /* QA batch 8: under its column header the time alone; in the narrow layout (no header) with its words. */
  .b-narrow {
    display: none;
  }
  .b-level {
    grid-column: span 2;
    display: grid;
    grid-template-columns: subgrid;
    align-items: baseline;
    min-width: 0;
    font-size: var(--wf-fs-s);
  }
  .b-v {
    justify-self: end;
    white-space: nowrap;
  }
  .b-bar.none {
    visibility: hidden;
  }
  .b-bar {
    flex: 0 0 48px;
    height: 6px;
    border-radius: 3px;
    background: color-mix(in srgb, var(--wf-text) 10%, transparent);
    overflow: hidden;
  }
  .b-bar > span {
    display: block;
    height: 100%;
    background: var(--tone, var(--wf-neutral));
  }
  /* 0.7.1 (owner: a chip is one line): its column is as wide as the longest. */
  .b-state .chip {
    white-space: nowrap;
  }
  .b-act {
    display: flex;
    justify-content: flex-end;
    min-width: 0;
  }
  .b-empty {
    padding: 16px;
    color: var(--wf-text2);
  }
  @container (max-width: 640px) {
    .btable,
    .btable.no-act {
      grid-template-columns: minmax(0, 1fr) auto;
    }
    .b-head {
      display: none;
    }
    .brow {
      row-gap: 4px;
      padding-top: 8px;
    }
    .b-n {
      padding-top: 0;
    }
    /* 0.7.1: the name has the row's width (a long state no longer squeezes it); the level with its state, when it
       changed with its button. */
    .b-n {
      grid-column: 1 / -1;
    }
    .b-level {
      grid-column: 1;
      grid-row: 2;
      grid-template-columns: 48px minmax(4.5em, max-content);
      column-gap: 8px;
    }
    .b-changed {
      grid-column: 1;
      grid-row: 3;
    }
    .b-changed .b-wide {
      display: none;
    }
    .b-changed .b-narrow {
      display: inline;
    }
    .b-state {
      grid-column: 2;
      grid-row: 2;
      justify-self: end;
    }
    .b-act {
      grid-column: 2;
      grid-row: 3;
      align-self: center;
    }
    /* 0.7.4: a phone: the ⋯ at the end of the name's line (a list's own menu), so the column of Ignore and Stop
       ignoring keeps its width and a time with its date ("Last changed Dec 21, 20:10") stays on one line. */
    .brow {
      position: relative;
    }
    .brow:has(watchfor-ignore[more]) .b-n {
      padding-inline-end: 40px;
    }
    .b-acts > watchfor-ignore[more] {
      position: absolute;
      top: 2px;
      inset-inline-end: 12px;
    }
    .b-more-gap {
      display: none;
    }
    .bat-controls {
      padding: 12px 16px 8px;
    }
    .bat-body {
      padding: 0 8px 12px;
    }
  }
`;
