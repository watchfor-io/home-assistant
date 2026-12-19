/**
 * 0.7.1: the Batteries view. Every battery device Home Assistant knows (Device health's own list, local only: the
 * card's payload, never WatchFor's report), lowest first, with a filter and a search box. Opened from the Device
 * health tile ("42 batteries · see all") and from search ("batteries", or a battery device's name).
 */
import { css, html, nothing, type TemplateResult } from "lit";
import { plural } from "./plural";
import type { WfBattery, WfEntry } from "./types";

export type BatteryFilter = "all" | "low" | "offline" | "ignored";
export const BATTERY_FILTERS: BatteryFilter[] = ["all", "low", "offline", "ignored"];
export type BatteryStatus = "ok" | "low" | "critical" | "offline" | "snoozed" | "not_checked";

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
  colState: string;
  status: Record<BatteryStatus, string>;
  /** A binary battery sensor's level: "Low" / "OK". */
  binaryLow: string;
  binaryOk: string;
  noLevel: string;
  empty: string;
  stopIgnoring: string;
  openDevice(name: string): string;
  yesterday(time: string): string;
  /** Words that find the view in search (any case), besides the English ones. */
  words: string[];
}

const EN_WORDS = ["battery", "batteries"];

const en: BatteryStrings = {
  title: "Batteries",
  seeAll: (n) => `${n} ${plural("en", n, { one: "battery", other: "batteries" })} · see all`,
  count: (n) => `${n} ${plural("en", n, { one: "battery", other: "batteries" })}`,
  summary: (n, low) => `${n} ${plural("en", n, { one: "battery", other: "batteries" })}${low ? ` · ${low} low` : ""}`,
  filter: { all: "All", low: "Low", offline: "Offline", ignored: "Ignored" },
  filterLabel: "Show",
  searchPlaceholder: "Search batteries",
  colDevice: "Device",
  colLevel: "Level",
  colChanged: "Last changed",
  colState: "State",
  status: { ok: "OK", low: "Low", critical: "Critical", offline: "Offline", snoozed: "Ignored until replaced", not_checked: "Not checked" },
  binaryLow: "Low",
  binaryOk: "OK",
  noLevel: "No reading",
  empty: "No batteries match",
  stopIgnoring: "Stop ignoring",
  openDevice: (name) => `Open ${name} in Home Assistant`,
  yesterday: (time) => `yesterday ${time}`,
  words: EN_WORDS,
};

const LANGS: Record<string, BatteryStrings> = {
  en,
  lt: {
    title: "Baterijos",
    seeAll: (n) => `${n} ${plural("lt", n, { one: "baterija", few: "baterijos", other: "baterijų" })} · rodyti visas`,
    count: (n) => `${n} ${plural("lt", n, { one: "baterija", few: "baterijos", other: "baterijų" })}`,
    summary: (n, low) => `${n} ${plural("lt", n, { one: "baterija", few: "baterijos", other: "baterijų" })}${low ? ` · senka: ${low}` : ""}`,
    filter: { all: "Visos", low: "Senkančios", offline: "Be ryšio", ignored: "Ignoruojamos" },
    filterLabel: "Rodyti",
    searchPlaceholder: "Ieškoti baterijų",
    colDevice: "Įrenginys",
    colLevel: "Lygis",
    colChanged: "Paskutinį kartą keitėsi",
    colState: "Būsena",
    status: { ok: "Gerai", low: "Senka", critical: "Kritinė", offline: "Be ryšio", snoozed: "Ignoruojama, kol bus pakeista", not_checked: "Netikrinama" },
    binaryLow: "Senka",
    binaryOk: "Gerai",
    noLevel: "Nėra duomenų",
    empty: "Tokių baterijų nėra",
    stopIgnoring: "Nebeignoruoti",
    openDevice: (name) => `Atidaryti „${name}“ Home Assistant`,
    yesterday: (time) => `vakar ${time}`,
    words: ["baterija", "baterijos", "baterijų", "akumuliatorius"],
  },
  de: {
    title: "Batterien",
    seeAll: (n) => `${n} ${plural("de", n, { one: "Batterie", other: "Batterien" })} · alle ansehen`,
    count: (n) => `${n} ${plural("de", n, { one: "Batterie", other: "Batterien" })}`,
    summary: (n, low) => `${n} ${plural("de", n, { one: "Batterie", other: "Batterien" })}${low ? ` · ${low} schwach` : ""}`,
    filter: { all: "Alle", low: "Schwach", offline: "Offline", ignored: "Ignoriert" },
    filterLabel: "Anzeigen",
    searchPlaceholder: "Batterien durchsuchen",
    colDevice: "Gerät",
    colLevel: "Stand",
    colChanged: "Zuletzt geändert",
    colState: "Status",
    status: { ok: "OK", low: "Schwach", critical: "Kritisch", offline: "Offline", snoozed: "Ignoriert bis zum Wechsel", not_checked: "Nicht geprüft" },
    binaryLow: "Schwach",
    binaryOk: "OK",
    noLevel: "Kein Wert",
    empty: "Keine passenden Batterien",
    stopIgnoring: "Nicht mehr ignorieren",
    openDevice: (name) => `${name} in Home Assistant öffnen`,
    yesterday: (time) => `gestern ${time}`,
    words: ["batterie", "batterien", "akku"],
  },
  nl: {
    title: "Batterijen",
    seeAll: (n) => `${n} ${plural("nl", n, { one: "batterij", other: "batterijen" })} · alles bekijken`,
    count: (n) => `${n} ${plural("nl", n, { one: "batterij", other: "batterijen" })}`,
    summary: (n, low) => `${n} ${plural("nl", n, { one: "batterij", other: "batterijen" })}${low ? ` · ${low} bijna leeg` : ""}`,
    filter: { all: "Alle", low: "Bijna leeg", offline: "Offline", ignored: "Genegeerd" },
    filterLabel: "Tonen",
    searchPlaceholder: "Batterijen zoeken",
    colDevice: "Apparaat",
    colLevel: "Niveau",
    colChanged: "Laatst gewijzigd",
    colState: "Status",
    status: { ok: "OK", low: "Bijna leeg", critical: "Kritiek", offline: "Offline", snoozed: "Genegeerd tot vervangen", not_checked: "Niet gecontroleerd" },
    binaryLow: "Bijna leeg",
    binaryOk: "OK",
    noLevel: "Geen waarde",
    empty: "Geen batterijen gevonden",
    stopIgnoring: "Niet meer negeren",
    openDevice: (name) => `${name} openen in Home Assistant`,
    yesterday: (time) => `gisteren ${time}`,
    words: ["batterij", "batterijen", "accu"],
  },
  fr: {
    title: "Batteries",
    seeAll: (n) => `${n} ${plural("fr", n, { one: "batterie", other: "batteries" })} · tout voir`,
    count: (n) => `${n} ${plural("fr", n, { one: "batterie", other: "batteries" })}`,
    summary: (n, low) => `${n} ${plural("fr", n, { one: "batterie", other: "batteries" })}${low ? ` · ${low} faible${low > 1 ? "s" : ""}` : ""}`,
    filter: { all: "Toutes", low: "Faibles", offline: "Hors ligne", ignored: "Ignorées" },
    filterLabel: "Afficher",
    searchPlaceholder: "Rechercher une batterie",
    colDevice: "Appareil",
    colLevel: "Niveau",
    colChanged: "Dernier changement",
    colState: "État",
    status: { ok: "OK", low: "Faible", critical: "Critique", offline: "Hors ligne", snoozed: "Ignorée jusqu'au remplacement", not_checked: "Non vérifiée" },
    binaryLow: "Faible",
    binaryOk: "OK",
    noLevel: "Aucune valeur",
    empty: "Aucune batterie trouvée",
    stopIgnoring: "Ne plus ignorer",
    openDevice: (name) => `Ouvrir ${name} dans Home Assistant`,
    yesterday: (time) => `hier ${time}`,
    words: ["batterie", "batteries", "pile", "piles"],
  },
  pl: {
    title: "Baterie",
    seeAll: (n) => `${n} ${plural("pl", n, { one: "bateria", few: "baterie", many: "baterii", other: "baterii" })} · zobacz wszystkie`,
    count: (n) => `${n} ${plural("pl", n, { one: "bateria", few: "baterie", many: "baterii", other: "baterii" })}`,
    summary: (n, low) => `${n} ${plural("pl", n, { one: "bateria", few: "baterie", many: "baterii", other: "baterii" })}${low ? ` · słabe: ${low}` : ""}`,
    filter: { all: "Wszystkie", low: "Słabe", offline: "Offline", ignored: "Ignorowane" },
    filterLabel: "Pokaż",
    searchPlaceholder: "Szukaj baterii",
    colDevice: "Urządzenie",
    colLevel: "Poziom",
    colChanged: "Ostatnia zmiana",
    colState: "Stan",
    status: { ok: "OK", low: "Słaba", critical: "Krytyczna", offline: "Offline", snoozed: "Ignorowana do wymiany", not_checked: "Niesprawdzana" },
    binaryLow: "Słaba",
    binaryOk: "OK",
    noLevel: "Brak odczytu",
    empty: "Brak pasujących baterii",
    stopIgnoring: "Przestań ignorować",
    openDevice: (name) => `Otwórz ${name} w Home Assistant`,
    yesterday: (time) => `wczoraj ${time}`,
    words: ["bateria", "baterie", "baterii", "akumulator"],
  },
  es: {
    title: "Baterías",
    seeAll: (n) => `${n} ${plural("es", n, { one: "batería", other: "baterías" })} · ver todas`,
    count: (n) => `${n} ${plural("es", n, { one: "batería", other: "baterías" })}`,
    summary: (n, low) => `${n} ${plural("es", n, { one: "batería", other: "baterías" })}${low ? ` · ${low} baja${low > 1 ? "s" : ""}` : ""}`,
    filter: { all: "Todas", low: "Bajas", offline: "Sin conexión", ignored: "Ignoradas" },
    filterLabel: "Mostrar",
    searchPlaceholder: "Buscar baterías",
    colDevice: "Dispositivo",
    colLevel: "Nivel",
    colChanged: "Último cambio",
    colState: "Estado",
    status: { ok: "OK", low: "Baja", critical: "Crítica", offline: "Sin conexión", snoozed: "Ignorada hasta cambiarla", not_checked: "Sin comprobar" },
    binaryLow: "Baja",
    binaryOk: "OK",
    noLevel: "Sin lectura",
    empty: "Ninguna batería coincide",
    stopIgnoring: "Dejar de ignorar",
    openDevice: (name) => `Abrir ${name} en Home Assistant`,
    yesterday: (time) => `ayer ${time}`,
    words: ["batería", "baterías", "bateria", "pila", "pilas"],
  },
  pt: {
    title: "Baterias",
    seeAll: (n) => `${n} ${plural("pt", n, { one: "bateria", other: "baterias" })} · ver todas`,
    count: (n) => `${n} ${plural("pt", n, { one: "bateria", other: "baterias" })}`,
    summary: (n, low) => `${n} ${plural("pt", n, { one: "bateria", other: "baterias" })}${low ? ` · ${low} fraca${low > 1 ? "s" : ""}` : ""}`,
    filter: { all: "Todas", low: "Fracas", offline: "Sem ligação", ignored: "Ignoradas" },
    filterLabel: "Mostrar",
    searchPlaceholder: "Procurar baterias",
    colDevice: "Dispositivo",
    colLevel: "Nível",
    colChanged: "Última alteração",
    colState: "Estado",
    status: { ok: "OK", low: "Fraca", critical: "Crítica", offline: "Sem ligação", snoozed: "Ignorada até ser trocada", not_checked: "Não verificada" },
    binaryLow: "Fraca",
    binaryOk: "OK",
    noLevel: "Sem leitura",
    empty: "Nenhuma bateria corresponde",
    stopIgnoring: "Deixar de ignorar",
    openDevice: (name) => `Abrir ${name} no Home Assistant`,
    yesterday: (time) => `ontem ${time}`,
    words: ["bateria", "baterias", "pilha", "pilhas"],
  },
  "pt-BR": {
    title: "Baterias",
    seeAll: (n) => `${n} ${plural("pt-BR", n, { one: "bateria", other: "baterias" })} · ver todas`,
    count: (n) => `${n} ${plural("pt-BR", n, { one: "bateria", other: "baterias" })}`,
    summary: (n, low) => `${n} ${plural("pt-BR", n, { one: "bateria", other: "baterias" })}${low ? ` · ${low} fraca${low > 1 ? "s" : ""}` : ""}`,
    filter: { all: "Todas", low: "Fracas", offline: "Sem conexão", ignored: "Ignoradas" },
    filterLabel: "Mostrar",
    searchPlaceholder: "Buscar baterias",
    colDevice: "Dispositivo",
    colLevel: "Nível",
    colChanged: "Última alteração",
    colState: "Status",
    status: { ok: "OK", low: "Fraca", critical: "Crítica", offline: "Sem conexão", snoozed: "Ignorada até a troca", not_checked: "Não verificada" },
    binaryLow: "Fraca",
    binaryOk: "OK",
    noLevel: "Sem leitura",
    empty: "Nenhuma bateria encontrada",
    stopIgnoring: "Parar de ignorar",
    openDevice: (name) => `Abrir ${name} no Home Assistant`,
    yesterday: (time) => `ontem ${time}`,
    words: ["bateria", "baterias", "pilha", "pilhas"],
  },
};

export const BATTERY_LANGS = Object.keys(LANGS);

export function batteryStrings(language: string | undefined): BatteryStrings {
  const code = String(language ?? "en");
  const exact = Object.keys(LANGS).find((k) => k.toLowerCase() === code.toLowerCase());
  return LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en;
}

const STATUSES = new Set<BatteryStatus>(["ok", "low", "critical", "offline", "snoozed", "not_checked"]);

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

/** The rows a filter and a search show (every word in the name, the area or the state). */
export function filterBatteries(rows: readonly BatteryRow[], filter: BatteryFilter, query: string, s: BatteryStrings): BatteryRow[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return rows.filter((r) => {
    if (filter === "low" && !batteryLow(r)) return false;
    if (filter === "offline" && r.status !== "offline") return false;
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
    ignored: rows.filter(batteryIgnored).length,
  };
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
    return { text: `${new Intl.NumberFormat(numLocale ?? "en").format(Math.round(r.level))} %`, pct, tone };
  }
  if (r.binary && typeof r.low === "boolean") return { text: r.low ? s.binaryLow : s.binaryOk, pct: r.low ? 10 : 100, tone };
  return { text: s.noLevel, pct: null, tone };
}

/** The state chip's tone. */
export function batteryTone(status: string): string {
  return status === "critical" ? "error" : status === "low" ? "warning" : status === "ok" ? "success" : status === "offline" ? "neutral" : "paused";
}

export interface BatteryTableOpts {
  rows: readonly BatteryRow[];
  s: BatteryStrings;
  numLocale?: string;
  /** "14:12", "yesterday 14:12", "Mon 14:12", "12 Dec" (the user's time format). */
  changed: (iso: string | null | undefined) => string | null;
  open: (r: BatteryRow) => void;
  /** Ignore (low or critical, admins) / Stop ignoring (ignored until replaced, admins). */
  action: (r: BatteryRow, index: number) => TemplateResult | typeof nothing;
}

/** The table (the panel's table pattern: sentence-case headers, rows that never cut a name). */
export function renderBatteryTable(o: BatteryTableOpts): TemplateResult {
  const s = o.s;
  return html`<div class="btable" role="table" aria-label=${s.title}>
    <div class="b-head" role="row">
      <span role="columnheader">${s.colDevice}</span>
      <span role="columnheader">${s.colLevel}</span>
      <span role="columnheader">${s.colChanged}</span>
      <span role="columnheader">${s.colState}</span>
      <span role="columnheader" class="b-act"><span class="visually-hidden">${s.stopIgnoring}</span></span>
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
              ${level.pct !== null ? html`<span class="b-bar" aria-hidden="true"><span style="width:${level.pct}%"></span></span>` : nothing}
              <span class="b-v">${level.text}</span>
            </span>
            <span role="cell" class="b-changed">${changed ?? ""}</span>
            <span role="cell" class="b-state"><span class="chip tone-${batteryTone(r.status)}">${s.status[r.status as BatteryStatus] ?? r.status}</span></span>
            <span role="cell" class="b-act">${o.action(r, n)}</span>
          </div>`;
        })
      : html`<div class="b-empty" role="row"><span role="cell">${s.empty}</span></div>`}
  </div>`;
}

export const batteryStyles = css`
  dialog.bat-dlg {
    width: min(920px, calc(100vw - 32px));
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
  /* One set of columns for every row (subgrid): a row with Ignore never shifts the others. */
  .btable {
    display: grid;
    grid-template-columns: minmax(0, 2.4fr) minmax(0, 1.1fr) minmax(0, 1.1fr) minmax(0, 1.3fr) auto;
    column-gap: 12px;
    overflow: hidden;
    border: 1px solid var(--wf-divider);
    border-radius: 12px;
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
  .b-level {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    font-size: var(--wf-fs-s);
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
  .b-state .chip {
    white-space: normal;
    max-width: 100%;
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
    .btable {
      grid-template-columns: minmax(0, 1fr) auto;
    }
    .b-head {
      display: none;
    }
    .brow {
      row-gap: 4px;
    }
    .b-n {
      grid-column: 1;
    }
    .b-level {
      grid-column: 1;
    }
    .b-changed {
      grid-column: 1;
    }
    .b-state {
      grid-column: 2;
      grid-row: 1;
      justify-self: end;
    }
    .b-act {
      grid-column: 2;
      grid-row: 2 / span 2;
    }
    .bat-controls {
      padding: 12px 16px 8px;
    }
    .bat-body {
      padding: 0 8px 12px;
    }
  }
`;
