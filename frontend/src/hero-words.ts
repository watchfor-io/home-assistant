/*
 * The hero's few words of its own ("Degraded", "1 thing coming up") and an incident's row ("opened 1 h ago · lasted 59
 * min"). 0.7.3: the hero says a status and a count, never names (hero-verdict.ts). Kept apart from i18n.ts (like
 * cant-check-i18n.ts): a language missing a text falls back to English.
 */

import { plural } from "./plural";
import { gluedOnce } from "./nbsp";

export interface HeroWords {
  /** 0.7.1: things coming up (an amber dot, nothing needs attention yet): "1 thing coming up". */
  comingUp(n: number): string;
  /** 0.7.3 (owner, variant A1): the hero when only warnings need attention, no number ("Degraded"). */
  degraded: string;
  /** QA 3, an incident's row: "opened 1 h ago · lasted 59 min" ("· open for 59 min" while open). */
  opened(when: string): string;
  lasted(duration: string): string;
  openFor(duration: string): string;
}

const LANGS: Record<string, HeroWords> = {
  en: {
    comingUp: (n) => `${n} ${plural("en", n, { one: "thing", other: "things" })} coming up`,
    degraded: "Degraded",
    opened: (when) => `opened ${when}`,
    lasted: (duration) => `lasted ${duration}`,
    openFor: (duration) => `open for ${duration}`,
  },
  lt: {
    comingUp: (n) => `${n} ${plural("lt", n, { one: "dalykas artėja", few: "dalykai artėja", other: "dalykų artėja" })}`,
    degraded: "Veikia su trikdžiais",
    opened: (when) => `atidarytas ${when}`,
    lasted: (duration) => `truko ${duration}`,
    openFor: (duration) => `atidarytas jau ${duration}`,
  },
  de: {
    comingUp: (n) => `${n} ${plural("de", n, { one: "Sache steht", other: "Sachen stehen" })} an`,
    degraded: "Eingeschränkt",
    opened: (when) => `geöffnet ${when}`,
    lasted: (duration) => `dauerte ${duration}`,
    openFor: (duration) => `seit ${duration} offen`,
  },
  nl: {
    comingUp: (n) => `${n} ${plural("nl", n, { one: "ding komt", other: "dingen komen" })} eraan`,
    degraded: "Werkt met storingen",
    opened: (when) => `geopend ${when}`,
    lasted: (duration) => `duurde ${duration}`,
    openFor: (duration) => `al ${duration} open`,
  },
  fr: {
    comingUp: (n) => `${n} ${plural("fr", n, { one: "échéance", other: "échéances" })} à venir`,
    degraded: "Dégradé",
    opened: (when) => `ouvert ${when}`,
    lasted: (duration) => `a duré ${duration}`,
    openFor: (duration) => `ouvert depuis ${duration}`,
  },
  pl: {
    comingUp: (n) => `${n} ${plural("pl", n, { one: "rzecz", few: "rzeczy", many: "rzeczy", other: "rzeczy" })} wkrótce`,
    degraded: "Działa z zakłóceniami",
    opened: (when) => `otwarty ${when}`,
    lasted: (duration) => `trwał ${duration}`,
    openFor: (duration) => `otwarty od ${duration}`,
  },
  es: {
    comingUp: (n) => `${n} ${plural("es", n, { one: "cosa próxima", other: "cosas próximas" })}`,
    degraded: "Degradado",
    opened: (when) => `abierto ${when}`,
    lasted: (duration) => `duró ${duration}`,
    openFor: (duration) => `abierto desde hace ${duration}`,
  },
  pt: {
    comingUp: (n) => `${n} ${plural("pt", n, { one: "coisa a chegar", other: "coisas a chegar" })}`,
    degraded: "Degradado",
    opened: (when) => `aberto ${when}`,
    lasted: (duration) => `durou ${duration}`,
    openFor: (duration) => `aberto há ${duration}`,
  },
  "pt-BR": {
    comingUp: (n) => `${n} ${plural("pt-BR", n, { one: "coisa chegando", other: "coisas chegando" })}`,
    degraded: "Degradado",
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
