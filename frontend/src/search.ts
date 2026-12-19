/*
 * Smart search over monitors, servers, watches and the HA devices behind them.
 * Query language (words in every supported language): free text (all words must match), status words ("down", "neveikia", "incident"),
 * comparisons ("ssl<14", "domain < 30", "rt>500", "uptime<99.9", "cpu>80"), "tag:x", "type:http", "is:paused".
 * Pure and fast: the index is built once per data push; matching is substring tests on lower-cased strings.
 */

import { monitorGroup, type DetailItem, type WatchDetails } from "./groups";
import { LANGS, strings } from "./i18n";
import { itemIncident, type Item, type Severity } from "./model";

export type StatusWord = "problem" | "warning" | "ok" | "paused" | "neutral" | "incident" | "acked" | "attention";

// Status words people type, per language (lower-case single words). All languages count, whatever the UI language:
// a home's names and habits are often in another language than Home Assistant's.
export const STATUS_WORDS_BY_LANG: Record<string, Record<string, StatusWord>> = {
  en: {
    down: "problem",
    offline: "problem",
    failing: "problem",
    failed: "problem",
    error: "problem",
    problem: "attention",
    problems: "attention",
    attention: "attention",
    degraded: "warning",
    slow: "warning",
    warning: "warning",
    up: "ok",
    online: "ok",
    ok: "ok",
    healthy: "ok",
    paused: "paused",
    maintenance: "paused",
    pending: "neutral",
    unknown: "neutral",
    incident: "incident",
    incidents: "incident",
    acknowledged: "acked",
    acked: "acked",
    "not reporting": "problem",
  },
  lt: {
    neveikia: "problem",
    atsijungęs: "problem",
    problema: "attention",
    problemos: "attention",
    dėmesio: "attention",
    sutrikęs: "warning",
    lėtas: "warning",
    veikia: "ok",
    gerai: "ok",
    pristabdytas: "paused",
    priežiūra: "paused",
    laukia: "neutral",
    incidentas: "incident",
    incidentai: "incident",
    patvirtintas: "acked",
    perimtas: "acked",
    perimti: "acked",
    "nesiunčia duomenų": "problem",
  },
  de: {
    ausgefallen: "problem",
    offline: "problem",
    fehler: "problem",
    ausfall: "problem",
    fehlgeschlagen: "problem",
    problem: "attention",
    probleme: "attention",
    aufmerksamkeit: "attention",
    beachten: "attention",
    eingeschränkt: "warning",
    eingeschraenkt: "warning",
    eingeschrankt: "warning",
    langsam: "warning",
    warnung: "warning",
    online: "ok",
    ok: "ok",
    pausiert: "paused",
    wartung: "paused",
    unbekannt: "neutral",
    wartet: "neutral",
    ausstehend: "neutral",
    vorfall: "incident",
    vorfälle: "incident",
    vorfaelle: "incident",
    vorfalle: "incident",
    quittiert: "acked",
    bestätigt: "acked",
    bestaetigt: "acked",
    "meldet sich nicht": "problem",
    "nicht erreichbar": "problem",
  },
  nl: {
    offline: "problem",
    storingen: "problem",
    uitgevallen: "problem",
    onbereikbaar: "problem",
    mislukt: "problem",
    faalt: "problem",
    probleem: "attention",
    problemen: "attention",
    aandacht: "attention",
    verstoord: "warning",
    traag: "warning",
    waarschuwing: "warning",
    online: "ok",
    werkt: "ok",
    gezond: "ok",
    gepauzeerd: "paused",
    pauze: "paused",
    onderhoud: "paused",
    onbekend: "neutral",
    wachtend: "neutral",
    wacht: "neutral",
    incident: "incident",
    incidenten: "incident",
    bevestigd: "acked",
    opgepakt: "acked",
    "rapporteert niet": "problem",
    "niet bereikbaar": "problem",
  },
  fr: {
    panne: "problem",
    hs: "problem",
    hors: "problem",
    échec: "problem",
    echec: "problem",
    erreur: "problem",
    injoignable: "problem",
    indisponible: "problem",
    problème: "attention",
    probleme: "attention",
    problèmes: "attention",
    problemes: "attention",
    vérifier: "attention",
    verifier: "attention",
    attention: "attention",
    dégradé: "warning",
    degrade: "warning",
    dégradés: "warning",
    degrades: "warning",
    lent: "warning",
    avertissement: "warning",
    ok: "ok",
    opérationnel: "ok",
    operationnel: "ok",
    fonctionnel: "ok",
    pause: "paused",
    maintenance: "paused",
    suspendu: "paused",
    attente: "neutral",
    inconnu: "neutral",
    incident: "incident",
    incidents: "incident",
    acquitté: "acked",
    acquitte: "acked",
    acquittés: "acked",
    acquittes: "acked",
    "en ligne": "ok",
    "hors ligne": "problem",
    "en pause": "paused",
    "sans nouvelles": "problem",
  },
  pl: {
    awaria: "problem",
    awarie: "problem",
    awarii: "problem",
    offline: "problem",
    nieosiągalny: "problem",
    nieosiagalny: "problem",
    problem: "attention",
    problemy: "attention",
    problemów: "attention",
    problemow: "attention",
    uwagi: "attention",
    wymaga: "attention",
    wymagają: "attention",
    wymagaja: "attention",
    zakłócenia: "warning",
    zaklocenia: "warning",
    ostrzeżenie: "warning",
    ostrzezenie: "warning",
    działa: "ok",
    dziala: "ok",
    działają: "ok",
    dzialaja: "ok",
    online: "ok",
    ok: "ok",
    wstrzymany: "paused",
    wstrzymane: "paused",
    konserwacja: "paused",
    nieznany: "neutral",
    czeka: "neutral",
    incydent: "incident",
    incydenty: "incident",
    incydentów: "incident",
    incydentow: "incident",
    potwierdzony: "acked",
    potwierdzone: "acked",
    "nie raportuje": "problem",
    "nie działa": "problem",
  },
  es: {
    caído: "problem",
    caido: "problem",
    caídos: "problem",
    caidos: "problem",
    desconectado: "problem",
    desconectados: "problem",
    fallando: "problem",
    fallo: "problem",
    problema: "attention",
    problemas: "attention",
    atención: "attention",
    atencion: "attention",
    degradado: "warning",
    degradados: "warning",
    lento: "warning",
    advertencia: "warning",
    operativo: "ok",
    operativos: "ok",
    pausa: "paused",
    pausado: "paused",
    mantenimiento: "paused",
    pendiente: "neutral",
    esperando: "neutral",
    desconocido: "neutral",
    incidente: "incident",
    incidentes: "incident",
    incidencia: "incident",
    incidencias: "incident",
    reconocido: "acked",
    reconocidos: "acked",
    "en línea": "ok",
    "sin conexión": "problem",
    "en pausa": "paused",
    "no informa": "problem",
  },
  pt: {
    falha: "problem",
    falhas: "problem",
    erro: "problem",
    erros: "problem",
    inacessível: "problem",
    inacessivel: "problem",
    problema: "attention",
    problemas: "attention",
    atenção: "attention",
    atencao: "attention",
    degradado: "warning",
    degradados: "warning",
    lento: "warning",
    lentos: "warning",
    aviso: "warning",
    avisos: "warning",
    operacional: "ok",
    operacionais: "ok",
    pausa: "paused",
    pausado: "paused",
    pausados: "paused",
    manutenção: "paused",
    manutencao: "paused",
    desconhecido: "neutral",
    desconhecidos: "neutral",
    pendente: "neutral",
    pendentes: "neutral",
    aguardar: "neutral",
    incidente: "incident",
    incidentes: "incident",
    assumido: "acked",
    assumidos: "acked",
    "em falha": "problem",
    "em pausa": "paused",
    "não comunica": "problem",
  },
  "pt-BR": {
    offline: "problem",
    falhando: "problem",
    falha: "problem",
    falhas: "problem",
    caído: "problem",
    caido: "problem",
    inoperante: "problem",
    inacessível: "problem",
    inacessivel: "problem",
    indisponível: "problem",
    indisponivel: "problem",
    problema: "attention",
    problemas: "attention",
    atenção: "attention",
    atencao: "attention",
    degradado: "warning",
    degradados: "warning",
    lento: "warning",
    online: "ok",
    ok: "ok",
    funcionando: "ok",
    saudável: "ok",
    saudavel: "ok",
    pausado: "paused",
    pausados: "paused",
    manutenção: "paused",
    manutencao: "paused",
    desconhecido: "neutral",
    pendente: "neutral",
    aguardando: "neutral",
    incidente: "incident",
    incidentes: "incident",
    reconhecido: "acked",
    reconhecidos: "acked",
    "no ar": "ok",
    "fora do ar": "problem",
    "sem comunicação": "problem",
  },
};
export const STATUS_WORDS: Record<string, StatusWord> = Object.assign({}, ...Object.values(STATUS_WORDS_BY_LANG));
// Status labels of more than one word ("hors ligne", "fora do ar"), longest first, matched before the query is split.
const STATUS_PHRASES: [RegExp, StatusWord][] = Object.keys(STATUS_WORDS)
  .filter((w) => w.includes(" "))
  .sort((a, b) => b.length - a.length)
  .map((w) => [new RegExp(`(^|\\s)${w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?=\\s|$)`, "u"), STATUS_WORDS[w]!]);

// The words for a watch, a server and a device in every language ("Wächter", "servidores"). A typed word must equal
// one of them: matched as part of the text, "monitor" would also find every Portuguese "monitorização" (a watch).
const KIND_WORDS: Record<"watch" | "host" | "device", Set<string>> = (() => {
  const words = { watch: new Set<string>(), host: new Set<string>(), device: new Set<string>() };
  const add = (set: Set<string>, text: string) => {
    for (const w of text.replace(/[()\d]/g, " ").toLowerCase().split(/\s+/)) if (w.length > 2) set.add(w);
  };
  for (const lang of LANGS) {
    const t = strings(lang);
    add(words.watch, t.watchWord);
    add(words.watch, t.watchesN(2));
    add(words.host, t.kpiServers);
    add(words.host, t.hostsN(1));
    add(words.device, t.device);
  }
  return words;
})();

function kindWord(d: SearchDoc, w: string): boolean {
  const kind = d.device ? "device" : d.type === "host" ? "host" : d.type === "watch" ? "watch" : null;
  return kind !== null && KIND_WORDS[kind].has(w);
}

export type CmpField = "ssl" | "domain" | "rt" | "uptime" | "cpu" | "ram" | "disk";
export const CMP_FIELDS_BY_LANG: Record<string, Record<string, CmpField>> = {
  en: {
    ssl: "ssl",
    cert: "ssl",
    certificate: "ssl",
    domain: "domain",
    rt: "rt",
    ms: "rt",
    response: "rt",
    uptime: "uptime",
    cpu: "cpu",
    ram: "ram",
    mem: "ram",
    disk: "disk",
  },
  lt: {
    sertifikatas: "ssl",
    domenas: "domain",
    veikimas: "uptime",
    diskas: "disk",
  },
  de: {
    zertifikat: "ssl",
    domain: "domain",
    verfügbarkeit: "uptime",
    verfuegbarkeit: "uptime",
    antwortzeit: "rt",
    arbeitsspeicher: "ram",
    festplatte: "disk",
    laufwerk: "disk",
  },
  nl: {
    certificaat: "ssl",
    domein: "domain",
    uptime: "uptime",
    beschikbaarheid: "uptime",
    reactietijd: "rt",
    responstijd: "rt",
    reactie: "rt",
    geheugen: "ram",
    schijf: "disk",
  },
  fr: {
    certificat: "ssl",
    domaine: "domain",
    disponibilité: "uptime",
    disponibilite: "uptime",
    dispo: "uptime",
    réponse: "rt",
    reponse: "rt",
    latence: "rt",
    mémoire: "ram",
    memoire: "ram",
    disque: "disk",
    processeur: "cpu",
  },
  pl: {
    certyfikat: "ssl",
    domena: "domain",
    dostępność: "uptime",
    dostepnosc: "uptime",
    odpowiedź: "rt",
    odpowiedz: "rt",
    pamięć: "ram",
    pamiec: "ram",
    dysk: "disk",
  },
  es: {
    certificado: "ssl",
    dominio: "domain",
    respuesta: "rt",
    disponibilidad: "uptime",
    memoria: "ram",
    disco: "disk",
  },
  pt: {
    certificado: "ssl",
    dominio: "domain",
    domínio: "domain",
    resposta: "rt",
    disponibilidade: "uptime",
    disco: "disk",
    memoria: "ram",
    memória: "ram",
  },
  "pt-BR": {
    certificado: "ssl",
    domínio: "domain",
    dominio: "domain",
    resposta: "rt",
    latência: "rt",
    latencia: "rt",
    atividade: "uptime",
    disponibilidade: "uptime",
    disco: "disk",
    memória: "ram",
    memoria: "ram",
  },
};
export const CMP_FIELDS: Record<string, CmpField> = Object.assign({}, ...Object.values(CMP_FIELDS_BY_LANG));

/** Own entries only: a typed "constructor" or "tostring" is a plain word, not Object.prototype's. */
function lookup<T>(table: Record<string, T>, key: string): T | undefined {
  return Object.prototype.hasOwnProperty.call(table, key) ? table[key] : undefined;
}

export interface Comparison {
  field: CmpField;
  op: "<" | ">" | "<=" | ">=" | "=";
  value: number;
}

export interface Query {
  raw: string;
  words: string[];
  status: StatusWord[];
  cmp: Comparison[];
  tags: string[];
  types: string[];
  empty: boolean;
}

export function parseQuery(input: string): Query {
  const raw = input.trim();
  let norm = raw.toLowerCase().replace(/\s*(<=|>=|<|>|=)\s*/g, "$1");
  const q: Query = { raw, words: [], status: [], cmp: [], tags: [], types: [], empty: true };
  for (const [re, status] of STATUS_PHRASES) {
    if (!re.test(norm)) continue;
    q.status.push(status);
    norm = norm.replace(re, " ");
  }
  for (const tok of norm.split(/\s+/).filter(Boolean)) {
    const c = /^(\p{L}+)(<=|>=|<|>|=)(\d+(?:[.,]\d+)?)$/u.exec(tok);
    const field = c ? lookup(CMP_FIELDS, c[1]!) : undefined;
    if (c && field) {
      q.cmp.push({ field, op: c[2] as Comparison["op"], value: Number(c[3]!.replace(",", ".")) });
      continue;
    }
    if (tok.startsWith("tag:") && tok.length > 4) {
      q.tags.push(tok.slice(4));
      continue;
    }
    if (tok.startsWith("type:") && tok.length > 5) {
      q.types.push(tok.slice(5));
      continue;
    }
    const word = tok.startsWith("is:") ? tok.slice(3) : tok;
    const st = lookup(STATUS_WORDS, word);
    if (st) {
      q.status.push(st);
      continue;
    }
    q.words.push(tok);
  }
  q.empty = !q.words.length && !q.status.length && !q.cmp.length && !q.tags.length && !q.types.length;
  return q;
}

export interface SearchDoc {
  key: string;
  item: Item;
  /** 0.7.1: the Batteries view as a result (opens with this query). */
  batteries?: { query: string; count: number; low: number };
  /** An HA device behind a watch (search result that opens more-info). */
  device?: DetailItem;
  name: string;
  nameLc: string;
  hay: string;
  severity: Severity;
  incident: boolean;
  acked: boolean;
  tags: string[];
  type: string;
  nums: Partial<Record<CmpField, number>>;
}

function num(v: unknown): number | undefined {
  return typeof v === "number" && Number.isFinite(v) ? v : undefined;
}

/** Build the search index for the items on screen (call once per data push). */
export function buildIndex(items: Item[], details: Map<string, WatchDetails | null>, groupNames: (g: string) => string): SearchDoc[] {
  const docs: SearchDoc[] = [];
  for (const i of items) {
    const inc = itemIncident(i);
    const base = {
      item: i,
      severity: i.severity,
      incident: !!inc,
      acked: !!inc?.acknowledged,
    };
    if (i.kind === "monitors") {
      const m = i.m;
      const type = String(m.type ?? "").toLowerCase();
      const tags = (m.tags ?? []).map((x) => String(x).toLowerCase());
      docs.push({
        ...base,
        key: i.key,
        name: i.name,
        nameLc: i.name.toLowerCase(),
        hay: [i.name, m.target, type, groupNames(monitorGroup(type)), ...tags, inc?.title].filter(Boolean).join(" ").toLowerCase(),
        tags,
        type,
        nums: { ssl: num(m.ssl_days_left), domain: num(m.domain_days_left), rt: num(m.response_time_ms), uptime: num(m.uptime_pct_30d) },
      });
    } else if (i.kind === "hosts") {
      docs.push({
        ...base,
        key: i.key,
        name: i.name,
        nameLc: i.name.toLowerCase(),
        hay: `${i.name} server host serveris ${i.h.status ?? ""}`.toLowerCase(),
        tags: [],
        type: "host",
        nums: { cpu: num(i.h.cpu_pct), ram: num(i.h.mem_pct), disk: num(i.h.disk_pct) },
      });
    } else {
      const d = details.get(i.key) ?? null;
      const deviceNames = d ? d.items.map((x) => x.name).join(" ") : "";
      docs.push({
        ...base,
        key: i.key,
        name: i.name,
        nameLc: i.name.toLowerCase(),
        // 0.7.1 QA: also Home Assistant's own name when the card shows the user's ("Device health" / "Prietaisų būklė").
        hay: [i.name, i.w.name !== i.name ? i.w.name : null, "watch patikra home assistant", i.w.reason, deviceNames, inc?.title].filter(Boolean).join(" ").toLowerCase(),
        tags: [],
        type: "watch",
        nums: {},
      });
      // Each HA device behind a failing watch is findable on its own ("MotionSensorPIR1").
      for (const dev of d?.items ?? []) {
        docs.push({
          ...base,
          key: `${i.key}|${dev.name}`,
          item: i,
          device: dev,
          name: dev.name,
          nameLc: dev.name.toLowerCase(),
          hay: `${dev.name} ${dev.kind} device prietaisas`.toLowerCase(),
          tags: [],
          type: "device",
          nums: {},
        });
      }
    }
  }
  return docs;
}

function cmp(v: number | undefined, c: Comparison): boolean {
  if (v === undefined) return false;
  switch (c.op) {
    case "<":
      return v < c.value;
    case ">":
      return v > c.value;
    case "<=":
      return v <= c.value;
    case ">=":
      return v >= c.value;
    default:
      return v === c.value;
  }
}

function statusOk(d: SearchDoc, s: StatusWord): boolean {
  switch (s) {
    case "attention":
      return d.severity === "problem" || d.severity === "warning" || d.incident;
    case "incident":
      return d.incident;
    case "acked":
      return d.acked;
    default:
      return d.severity === s;
  }
}

export function matches(d: SearchDoc, q: Query): boolean {
  if (q.empty) return true;
  for (const w of q.words) if (!d.hay.includes(w) && !kindWord(d, w)) return false;
  // Several status words are alternatives ("down degraded"), every other filter must hold.
  if (q.status.length && !q.status.some((s) => statusOk(d, s))) return false;
  for (const c of q.cmp) if (!cmp(d.nums[c.field], c)) return false;
  for (const t of q.tags) if (!d.tags.some((x) => x.includes(t))) return false;
  for (const t of q.types) if (!d.type.startsWith(t)) return false;
  return true;
}

export function score(d: SearchDoc, q: Query): number {
  let s = 0;
  for (const w of q.words) {
    if (d.nameLc.startsWith(w)) s += 30;
    else if (d.nameLc.includes(` ${w}`)) s += 20;
    else if (d.nameLc.includes(w)) s += 12;
    else s += 2;
  }
  if (d.severity === "problem") s += 6;
  else if (d.severity === "warning") s += 4;
  if (d.device) s -= 1;
  return s;
}

export interface SearchResult {
  doc: SearchDoc;
  score: number;
}

/** Ranked matches (for the suggestion list). */
export function search(docs: SearchDoc[], q: Query, limit = 8): SearchResult[] {
  if (q.empty) return [];
  const out: SearchResult[] = [];
  for (const d of docs) if (matches(d, q)) out.push({ doc: d, score: score(d, q) });
  out.sort((a, b) => b.score - a.score || a.doc.name.localeCompare(b.doc.name));
  return out.slice(0, limit);
}

/**
 * The Batteries view among the results: first when the query names it ("batteries"); found through a battery
 * device's name, after every result whose own name has the query (QA: "Freezer" finds the Freezer watch first,
 * "Hallway motion" the device itself), before the rest.
 */
export function withBatteriesView(found: readonly SearchResult[], view: SearchResult | null, q: Query, limit = 8): SearchResult[] {
  if (!view) return found.slice(0, limit);
  if (!view.doc.batteries?.query) return [view, ...found].slice(0, limit);
  const named = (r: SearchResult) => q.words.every((w) => r.doc.nameLc.includes(w));
  return [...found.filter(named), view, ...found.filter((r) => !named(r))].slice(0, limit);
}

/** Keys of the items (not devices) that match — what the dashboard shows while a query is active. */
export function matchingItemKeys(docs: SearchDoc[], q: Query): Set<string> | null {
  if (q.empty) return null;
  const keys = new Set<string>();
  for (const d of docs) if (matches(d, q)) keys.add(d.item.key);
  return keys;
}

/** [start, end) ranges of the query words inside `text`, merged, for <mark>. */
export function highlightRanges(text: string, q: Query): [number, number][] {
  if (!q.words.length) return [];
  const lc = text.toLowerCase();
  const ranges: [number, number][] = [];
  for (const w of q.words) {
    let from = 0;
    for (;;) {
      const at = lc.indexOf(w, from);
      if (at < 0) break;
      ranges.push([at, at + w.length]);
      from = at + w.length;
    }
  }
  ranges.sort((a, b) => a[0] - b[0]);
  const merged: [number, number][] = [];
  for (const r of ranges) {
    const last = merged[merged.length - 1];
    if (last && r[0] <= last[1]) last[1] = Math.max(last[1], r[1]);
    else merged.push([r[0], r[1]]);
  }
  return merged;
}
