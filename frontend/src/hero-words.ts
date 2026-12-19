/*
 * The hero's words for several things at once (0.7, QA): each item with its reason and, when it has one, its
 * incident's state on it ("Device health — 23 devices offline (someone's on it) · Shop — certificate expires in 9
 * days"). Kept apart from i18n.ts (like cant-check-i18n.ts): a language missing a text falls back to English.
 */

import { plural } from "./plural";

export interface HeroWords {
  /** An acknowledged incident: someone is on it. */
  onIt: string;
  /** An incident nobody has acknowledged yet. */
  notOnIt: string;
  /** A certificate close to expiry (or expired). */
  certIn(days: number): string;
  /** QA 3, an incident's row: "opened 1 h ago · lasted 59 min" ("· open for 59 min" while open). */
  opened(when: string): string;
  lasted(duration: string): string;
  openFor(duration: string): string;
}

const LANGS: Record<string, HeroWords> = {
  en: {
    onIt: "someone's on it",
    notOnIt: "incident open",
    certIn: (n) => (n <= 0 ? "certificate expired" : `certificate expires in ${n} ${plural("en", n, { one: "day", other: "days" })}`),
    opened: (when) => `opened ${when}`,
    lasted: (duration) => `lasted ${duration}`,
    openFor: (duration) => `open for ${duration}`,
  },
  lt: {
    onIt: "kažkas jau tvarko",
    notOnIt: "incidentas atviras",
    certIn: (n) => (n <= 0 ? "sertifikatas nebegalioja" : `sertifikatas baigiasi po ${n} ${plural("lt", n, { one: "dienos", few: "dienų", other: "dienų" })}`),
    opened: (when) => `atidarytas ${when}`,
    lasted: (duration) => `truko ${duration}`,
    openFor: (duration) => `atidarytas jau ${duration}`,
  },
  de: {
    onIt: "jemand kümmert sich",
    notOnIt: "Vorfall offen",
    certIn: (n) => (n <= 0 ? "Zertifikat abgelaufen" : `Zertifikat läuft in ${n} ${plural("de", n, { one: "Tag", other: "Tagen" })} ab`),
    opened: (when) => `geöffnet ${when}`,
    lasted: (duration) => `dauerte ${duration}`,
    openFor: (duration) => `seit ${duration} offen`,
  },
  nl: {
    onIt: "iemand pakt het op",
    notOnIt: "incident open",
    certIn: (n) => (n <= 0 ? "certificaat verlopen" : `certificaat verloopt over ${n} ${plural("nl", n, { one: "dag", other: "dagen" })}`),
    opened: (when) => `geopend ${when}`,
    lasted: (duration) => `duurde ${duration}`,
    openFor: (duration) => `al ${duration} open`,
  },
  fr: {
    onIt: "quelqu'un s'en occupe",
    notOnIt: "incident ouvert",
    certIn: (n) => (n <= 0 ? "certificat expiré" : `le certificat expire dans ${n} ${plural("fr", n, { one: "jour", other: "jours" })}`),
    opened: (when) => `ouvert ${when}`,
    lasted: (duration) => `a duré ${duration}`,
    openFor: (duration) => `ouvert depuis ${duration}`,
  },
  pl: {
    onIt: "ktoś się tym zajmuje",
    notOnIt: "incydent otwarty",
    certIn: (n) => (n <= 0 ? "certyfikat wygasł" : `certyfikat wygasa za ${n} ${plural("pl", n, { one: "dzień", few: "dni", other: "dni" })}`),
    opened: (when) => `otwarty ${when}`,
    lasted: (duration) => `trwał ${duration}`,
    openFor: (duration) => `otwarty od ${duration}`,
  },
  es: {
    onIt: "alguien se encarga",
    notOnIt: "incidente abierto",
    certIn: (n) => (n <= 0 ? "certificado caducado" : `el certificado caduca en ${n} ${plural("es", n, { one: "día", other: "días" })}`),
    opened: (when) => `abierto ${when}`,
    lasted: (duration) => `duró ${duration}`,
    openFor: (duration) => `abierto desde hace ${duration}`,
  },
  pt: {
    onIt: "alguém está a tratar",
    notOnIt: "incidente aberto",
    certIn: (n) => (n <= 0 ? "certificado expirado" : `o certificado expira em ${n} ${plural("pt", n, { one: "dia", other: "dias" })}`),
    opened: (when) => `aberto ${when}`,
    lasted: (duration) => `durou ${duration}`,
    openFor: (duration) => `aberto há ${duration}`,
  },
  "pt-BR": {
    onIt: "alguém está cuidando",
    notOnIt: "incidente aberto",
    certIn: (n) => (n <= 0 ? "certificado expirado" : `o certificado expira em ${n} ${plural("pt-BR", n, { one: "dia", other: "dias" })}`),
    opened: (when) => `aberto ${when}`,
    lasted: (duration) => `durou ${duration}`,
    openFor: (duration) => `aberto há ${duration}`,
  },
};

export const HERO_WORD_LANGS = Object.keys(LANGS);

export function heroWords(language: string | undefined): HeroWords {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(LANGS).find((k) => k.toLowerCase() === code);
  return LANGS[exact ?? code.split("-")[0] ?? "en"] ?? LANGS.en!;
}
