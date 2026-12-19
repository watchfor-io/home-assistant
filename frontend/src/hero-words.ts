/*
 * The hero's words for several things at once (0.7, QA): each item with its reason and, when it has one, its
 * incident's state on it ("Device health — 23 devices offline (someone's on it) · Shop — certificate expires in 9
 * days"). Kept apart from i18n.ts (like cant-check-i18n.ts): a language missing a text falls back to English.
 */

import { plural } from "./plural";
import { gluedOnce } from "./nbsp";

export interface HeroWords {
  /** An acknowledged incident: someone is on it. */
  onIt: string;
  /** An incident nobody has acknowledged yet. */
  notOnIt: string;
  /** A certificate close to expiry (or expired). */
  certIn(days: number): string;
  /** 0.7.1: a domain about to expire ("domain expires in 23 days"). */
  domainIn(days: number): string;
  /** 0.7.1: things coming up (an amber dot, nothing needs attention yet): "1 thing coming up". */
  comingUp(n: number): string;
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
    domainIn: (n) => (n <= 0 ? "domain expired" : `domain expires in ${n} ${plural("en", n, { one: "day", other: "days" })}`),
    comingUp: (n) => `${n} ${plural("en", n, { one: "thing", other: "things" })} coming up`,
    opened: (when) => `opened ${when}`,
    lasted: (duration) => `lasted ${duration}`,
    openFor: (duration) => `open for ${duration}`,
  },
  lt: {
    onIt: "kažkas jau tvarko",
    notOnIt: "incidentas atviras",
    certIn: (n) => (n <= 0 ? "sertifikatas nebegalioja" : `sertifikatas baigiasi po ${n} ${plural("lt", n, { one: "dienos", few: "dienų", other: "dienų" })}`),
    domainIn: (n) => (n <= 0 ? "domenas nebegalioja" : `domenas baigiasi po ${n} ${plural("lt", n, { one: "dienos", few: "dienų", other: "dienų" })}`),
    comingUp: (n) => `${n} ${plural("lt", n, { one: "dalykas artėja", few: "dalykai artėja", other: "dalykų artėja" })}`,
    opened: (when) => `atidarytas ${when}`,
    lasted: (duration) => `truko ${duration}`,
    openFor: (duration) => `atidarytas jau ${duration}`,
  },
  de: {
    onIt: "jemand kümmert sich",
    notOnIt: "Vorfall offen",
    certIn: (n) => (n <= 0 ? "Zertifikat abgelaufen" : `Zertifikat läuft in ${n} ${plural("de", n, { one: "Tag", other: "Tagen" })} ab`),
    domainIn: (n) => (n <= 0 ? "Domain abgelaufen" : `Domain läuft in ${n} ${plural("de", n, { one: "Tag", other: "Tagen" })} ab`),
    comingUp: (n) => `${n} ${plural("de", n, { one: "Sache steht", other: "Sachen stehen" })} an`,
    opened: (when) => `geöffnet ${when}`,
    lasted: (duration) => `dauerte ${duration}`,
    openFor: (duration) => `seit ${duration} offen`,
  },
  nl: {
    onIt: "iemand pakt het op",
    notOnIt: "incident open",
    certIn: (n) => (n <= 0 ? "certificaat verlopen" : `certificaat verloopt over ${n} ${plural("nl", n, { one: "dag", other: "dagen" })}`),
    domainIn: (n) => (n <= 0 ? "domein verlopen" : `domein verloopt over ${n} ${plural("nl", n, { one: "dag", other: "dagen" })}`),
    comingUp: (n) => `${n} ${plural("nl", n, { one: "ding komt", other: "dingen komen" })} eraan`,
    opened: (when) => `geopend ${when}`,
    lasted: (duration) => `duurde ${duration}`,
    openFor: (duration) => `al ${duration} open`,
  },
  fr: {
    onIt: "quelqu'un s'en occupe",
    notOnIt: "incident ouvert",
    certIn: (n) => (n <= 0 ? "certificat expiré" : `le certificat expire dans ${n} ${plural("fr", n, { one: "jour", other: "jours" })}`),
    domainIn: (n) => (n <= 0 ? "domaine expiré" : `le domaine expire dans ${n} ${plural("fr", n, { one: "jour", other: "jours" })}`),
    comingUp: (n) => `${n} ${plural("fr", n, { one: "échéance", other: "échéances" })} à venir`,
    opened: (when) => `ouvert ${when}`,
    lasted: (duration) => `a duré ${duration}`,
    openFor: (duration) => `ouvert depuis ${duration}`,
  },
  pl: {
    onIt: "ktoś się tym zajmuje",
    notOnIt: "incydent otwarty",
    certIn: (n) => (n <= 0 ? "certyfikat wygasł" : `certyfikat wygasa za ${n} ${plural("pl", n, { one: "dzień", few: "dni", other: "dni" })}`),
    domainIn: (n) => (n <= 0 ? "domena wygasła" : `domena wygasa za ${n} ${plural("pl", n, { one: "dzień", few: "dni", other: "dni" })}`),
    comingUp: (n) => `${n} ${plural("pl", n, { one: "rzecz", few: "rzeczy", many: "rzeczy", other: "rzeczy" })} wkrótce`,
    opened: (when) => `otwarty ${when}`,
    lasted: (duration) => `trwał ${duration}`,
    openFor: (duration) => `otwarty od ${duration}`,
  },
  es: {
    onIt: "alguien se encarga",
    notOnIt: "incidente abierto",
    certIn: (n) => (n <= 0 ? "certificado caducado" : `el certificado caduca en ${n} ${plural("es", n, { one: "día", other: "días" })}`),
    domainIn: (n) => (n <= 0 ? "dominio caducado" : `el dominio caduca en ${n} ${plural("es", n, { one: "día", other: "días" })}`),
    comingUp: (n) => `${n} ${plural("es", n, { one: "cosa próxima", other: "cosas próximas" })}`,
    opened: (when) => `abierto ${when}`,
    lasted: (duration) => `duró ${duration}`,
    openFor: (duration) => `abierto desde hace ${duration}`,
  },
  pt: {
    onIt: "alguém está a tratar",
    notOnIt: "incidente aberto",
    certIn: (n) => (n <= 0 ? "certificado expirado" : `o certificado expira em ${n} ${plural("pt", n, { one: "dia", other: "dias" })}`),
    domainIn: (n) => (n <= 0 ? "domínio expirado" : `o domínio expira em ${n} ${plural("pt", n, { one: "dia", other: "dias" })}`),
    comingUp: (n) => `${n} ${plural("pt", n, { one: "coisa a chegar", other: "coisas a chegar" })}`,
    opened: (when) => `aberto ${when}`,
    lasted: (duration) => `durou ${duration}`,
    openFor: (duration) => `aberto há ${duration}`,
  },
  "pt-BR": {
    onIt: "alguém está cuidando",
    notOnIt: "incidente aberto",
    certIn: (n) => (n <= 0 ? "certificado expirado" : `o certificado expira em ${n} ${plural("pt-BR", n, { one: "dia", other: "dias" })}`),
    domainIn: (n) => (n <= 0 ? "domínio expirado" : `o domínio expira em ${n} ${plural("pt-BR", n, { one: "dia", other: "dias" })}`),
    comingUp: (n) => `${n} ${plural("pt-BR", n, { one: "coisa chegando", other: "coisas chegando" })}`,
    opened: (when) => `aberto ${when}`,
    lasted: (duration) => `durou ${duration}`,
    openFor: (duration) => `aberto há ${duration}`,
  },
};

export const HERO_WORD_LANGS = Object.keys(LANGS);


const glued = gluedOnce<HeroWords>();
export function heroWords(language: string | undefined): HeroWords {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(LANGS).find((k) => k.toLowerCase() === code);
  return glued(LANGS[exact ?? code.split("-")[0] ?? "en"] ?? LANGS.en!);
}

/** A monitor's host ("shop.maplestreet.studio" from "https://shop.maplestreet.studio/x" or "…:443"), lower-case. */
export function hostOf(target: string | null | undefined): string {
  const t = String(target ?? "").trim().toLowerCase();
  return t.replace(/^[a-z][a-z0-9+.-]*:\/\//, "").split(/[/?#]/)[0]!.replace(/:\d+$/, "");
}

export interface CertItem {
  key: string;
  /** A dedicated certificate monitor (its own tile under Certificates). */
  dedicated: boolean;
  /** Its certificate's host and days left, when that is (part of) what needs attention. */
  host: string | null;
  days: number | null;
}

/**
 * QA: one certificate, said once. A dedicated certificate monitor whose host and days another item already names
 * ("Shop — certificate expires in 9 days") is left out of the hero's list.
 */
export function withoutRepeatedCertificates<T>(items: readonly T[], cert: (i: T) => CertItem | null): T[] {
  const named = new Set(
    items
      .map(cert)
      .filter((c): c is CertItem => !!c && !c.dedicated && !!c.host && c.days !== null)
      .map((c) => `${c.host}|${c.days}`),
  );
  return items.filter((i) => {
    const c = cert(i);
    return !(c && c.dedicated && c.host && c.days !== null && named.has(`${c.host}|${c.days}`));
  });
}

/** The certificate and domain nouns the hero's expiry words use, in every language (certIn / domainIn above). */
const EXPIRY_NOUNS = new Set([
  "certificate",
  "domain",
  "sertifikatas",
  "domenas",
  "zertifikat",
  "certificaat",
  "domein",
  "certificat",
  "domaine",
  "certyfikat",
  "domena",
  "certificado",
  "dominio",
  "domínio",
]);

/**
 * QA: never the same noun twice: "shop.maplestreet.studio certificate" + "certificate expires …" →
 * "shop.maplestreet.studio". Only a certificate or domain noun is dropped, and only when the words after it say it
 * again: a name the user typed ("qa071 down" — "Down · …") always stays whole.
 */
export function withoutRepeatedNoun(name: string, what: string): string {
  const words = name.trim().split(/\s+/);
  const last = words[words.length - 1]?.toLowerCase() ?? "";
  if (words.length < 2 || !EXPIRY_NOUNS.has(last)) return name;
  const said = what.toLowerCase().split(/[^\p{L}]+/u);
  return said.includes(last) ? words.slice(0, -1).join(" ") : name;
}
