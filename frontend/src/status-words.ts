/**
 * 0.7.1, the owner's rule: everything is understood at the first glance. A good state is green, a check mark and a
 * plain positive word ("All OK", "All up", "All online", "None"); a bad one names the problem with its colour ("2 open",
 * "1 offline"); no data says so in grey words ("No report yet"). Never a bare 0, 1 or "—" where it means good or bad.
 */
import type { TemplateResult } from "lit";
import { capitalize } from "./format";
import type { Strings } from "./i18n";
import { icon, ICONS } from "./icons";
import { needsAttention, pendingLabel, type Item, type WatchItem } from "./model";
import type { HomeHealth } from "./overview";
import { plural } from "./plural";
import { gluedOnce } from "./nbsp";

export interface StatusWords {
  allOk: string;
  allUp: string;
  allOnline: string;
  /** No data yet (a host's first reading, a server that never reported). */
  noReport: string;
  /** A metric this agent never sends (an older agent): the caption says which version sends it. */
  notSent: string;
  /** Open incidents: "1 open", "2 open". */
  open(n: number): string;
  /** Under "All online": "2 servers". */
  servers(n: number): string;
}

const LANGS: Record<string, StatusWords> = {
  en: { allOk: "All OK", allUp: "All up", allOnline: "All online", noReport: "No report yet", notSent: "Not sent", open: (n) => `${n} open`, servers: (n) => `${n} ${plural("en", n, { one: "server", other: "servers" })}` },
  lt: {
    allOk: "Viskas gerai",
    allUp: "Visi veikia",
    allOnline: "Visi prisijungę",
    noReport: "Dar nėra duomenų",
    notSent: "Nesiunčiama",
    open: (n) => `${n} ${plural("lt", n, { one: "atviras", few: "atviri", other: "atvirų" })}`,
    servers: (n) => `${n} ${plural("lt", n, { one: "serveris", few: "serveriai", other: "serverių" })}`,
  },
  de: { allOk: "Alles OK", allUp: "Alle laufen", allOnline: "Alle online", noReport: "Noch keine Daten", notSent: "Nicht gesendet", open: (n) => `${n} offen`, servers: (n) => `${n} ${plural("de", n, { one: "Server", other: "Server" })}` },
  nl: { allOk: "Alles OK", allUp: "Alle up", allOnline: "Alle online", noReport: "Nog geen gegevens", notSent: "Niet verzonden", open: (n) => `${n} open`, servers: (n) => `${n} ${plural("nl", n, { one: "server", other: "servers" })}` },
  fr: {
    allOk: "Tout est OK",
    allUp: "Tous en ligne",
    allOnline: "Tous en ligne",
    noReport: "Pas encore de données",
    notSent: "Non envoyé",
    open: (n) => `${n} ${plural("fr", n, { one: "ouvert", other: "ouverts" })}`,
    servers: (n) => `${n} ${plural("fr", n, { one: "serveur", other: "serveurs" })}`,
  },
  pl: {
    allOk: "Wszystko OK",
    allUp: "Wszystkie działają",
    allOnline: "Wszystkie online",
    noReport: "Brak danych",
    notSent: "Niewysyłane",
    open: (n) => `${n} ${plural("pl", n, { one: "otwarty", few: "otwarte", many: "otwartych", other: "otwartych" })}`,
    servers: (n) => `${n} ${plural("pl", n, { one: "serwer", few: "serwery", many: "serwerów", other: "serwerów" })}`,
  },
  es: {
    allOk: "Todo bien",
    allUp: "Todos funcionan",
    allOnline: "En línea",
    noReport: "Aún sin datos",
    notSent: "Sin enviar",
    open: (n) => `${n} ${plural("es", n, { one: "abierto", other: "abiertos" })}`,
    servers: (n) => `${n} ${plural("es", n, { one: "servidor", other: "servidores" })}`,
  },
  pt: {
    allOk: "Tudo OK",
    allUp: "Todos a funcionar",
    allOnline: "Todos online",
    noReport: "Ainda sem dados",
    notSent: "Não enviado",
    open: (n) => `${n} ${plural("pt", n, { one: "aberto", other: "abertos" })}`,
    servers: (n) => `${n} ${plural("pt", n, { one: "servidor", other: "servidores" })}`,
  },
  "pt-BR": {
    allOk: "Tudo OK",
    allUp: "Todos funcionando",
    allOnline: "Todos online",
    noReport: "Ainda sem dados",
    notSent: "Não enviado",
    open: (n) => `${n} ${plural("pt-BR", n, { one: "aberto", other: "abertos" })}`,
    servers: (n) => `${n} ${plural("pt-BR", n, { one: "servidor", other: "servidores" })}`,
  },
};

export const STATUS_WORD_LANGS = Object.keys(LANGS);


const glued = gluedOnce<StatusWords>();
export function statusWords(language: string | undefined): StatusWords {
  const code = String(language ?? "en");
  const exact = Object.keys(LANGS).find((k) => k.toLowerCase() === code.toLowerCase());
  return glued(LANGS[exact ?? code.split("-")[0] ?? "en"] ?? LANGS.en!);
}

/** The check mark beside a good state's word (green, decorative: the word says it). */
export function okMark(): TemplateResult {
  return icon(ICONS.check, "okmark");
}

/**
 * A Monitors group's header at a glance: problems red, warnings amber ("1 needs attention"); all up green with its
 * check mark ("all 15 up · 1 paused": a paused one is never counted as up); nothing up yet says why.
 */
export function groupStatus(list: readonly Item[], t: Strings, language: string): { tone: "error" | "warning" | "success" | "neutral"; text: string } {
  const issues = list.filter((m) => needsAttention(m)).length;
  const up = list.filter((m) => m.severity === "ok").length;
  const paused = list.filter((m) => m.severity === "paused").length;
  const waiting = list.filter((m) => m.severity === "neutral").map((m) => m.name);
  const tone = issues ? (list.some((m) => m.severity === "problem") ? "error" : "warning") : up ? "success" : "neutral";
  // QA batch 8: capitalised like the other headers' words, one family per language ("✓ Up" beside "✓ All 2 up",
  // German "Online" beside "Alle 2 online"), never a lone lower-case "up".
  const text = issues
    ? t.groupIssues(issues)
    : capitalize([up ? t.groupAllUp(up) : null, paused ? t.paused(paused) : null, waiting.length ? pendingLabel(t, waiting) : null].filter(Boolean).join(" · ")) ||
      statusWords(language).noReport;
  return { tone, text };
}

/** What the hero names under Home health: how many things, how many of them critical. */
export interface HomeAttention {
  critical: number;
  count: number;
}

/**
 * What the hero names under Home health, from its attention list (in its order): the watches, and the host when it is
 * over a limit (counted by WatchFor or local only: the hero names it either way).
 */
export function homeAttention(attention: readonly Item[], hostOver: boolean): HomeAttention & { items: WatchItem[] } {
  const items = attention.filter((i): i is WatchItem => i.kind === "watches");
  return { items, critical: items.filter((i) => i.severity === "problem").length, count: items.length + (hostOver ? 1 : 0) };
}

/**
 * QA 0.7.1 (real HA): what the Home health tile's line names under its word, short. One watch: it with its phrase
 * (`named`: "Backups — automatic backups not set up"). Two or more the word counts ("2 need attention", "2 problems"):
 * each by its name ("Backups · Device health"), the first three then "+2 more"; the hero and Needs attention say what
 * each one is. It named only the first ("Backups — 1 needs attention") under "2 need attention". A critical one leads
 * and the rest are counted after it ("1 needs attention"), as before.
 */
export function healthTileLead(
  att: HomeAttention & { items: readonly WatchItem[] },
  named: (i: WatchItem) => string,
  t: Pick<Strings, "andMore" | "needAttention">,
): { lead: string | null; rest: string | null } {
  const critical = att.items.filter((i) => i.severity === "problem");
  // What the tile's word counts: the critical ones, else every one.
  const counted = critical.length ? critical : att.items;
  const names = counted.map((i) => i.name);
  const lead =
    counted.length === 1 ? named(counted[0]!) : counted.length ? [...names.slice(0, 3), ...(names.length > 3 ? [t.andMore(names.length - 3)] : [])].join(" · ") : null;
  return { lead, rest: att.critical && att.count > att.critical ? t.needAttention(att.count - att.critical) : null };
}

/**
 * 0.7.1 (owner): the Home health tile's word, the hero's: "1 problem" when something critical, "2 need attention" when
 * something needs a look (a watch, the host over a limit, also a local one); "All OK" only when nothing does; else the
 * count ("5 of 8 OK": not judged yet, can't check). 0.7.3 (owner: never a bare 0): none judged OK yet is a word,
 * "Checking" while something is still being checked, else "Can't check"; never "0 of 8 OK", which reads as all failing.
 */
export function healthTileValue(
  h: Pick<HomeHealth, "ok" | "total"> & Partial<Pick<HomeHealth, "failing" | "cantCheck">>,
  att: HomeAttention,
  allOk: boolean,
  t: Strings,
  sw: StatusWords,
  cantState?: string,
): string {
  if (att.critical) return t.problems(att.critical);
  if (att.count) return t.needAttention(att.count);
  if (allOk) return sw.allOk;
  if (h.ok === 0 && h.total > 0) {
    const cant = h.cantCheck?.length ?? 0;
    if ((h.failing ?? 0) + cant < h.total) return t.watchState.unknown ?? t.kpiHealthOk(h.ok, h.total);
    if (cant && cantState) return cantState;
  }
  return t.kpiHealthOk(h.ok, h.total);
}
