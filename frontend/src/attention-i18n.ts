/*
 * 0.7.5 (owner): Needs attention is one block, its open incidents in it. A row's title names the thing and says what is
 * wrong in a word ("2 devices offline", "2 batteries low"); the header sums it up at the right ("1 incident · 1 more").
 * Kept apart from i18n.ts (as host-i18n.ts): every language the card ships has every text (a test checks them).
 */

import { plural } from "./plural";

/** A row's title in two parts: the thing ("2 devices", a device's name) and what is wrong ("offline", "low"). */
export interface TitleParts {
  thing: string;
  status: string;
}

export interface AttentionStrings {
  /** Devices offline, counted: { "2 devices", "offline" }. */
  devicesOffline(n: number): TitleParts;
  /** One device offline, after its name ("Garage plug offline"). */
  deviceOffline: string;
  /** Batteries low or critical, counted: { "2 batteries", "low" }. */
  batteries(n: number, critical: boolean): TitleParts;
  /** One battery low or critical, after its device's name ("Kitchen door sensor battery low"). */
  batteryOne(critical: boolean): string;
  /** A Device health row without an incident: how long its devices have been offline ("offline for 3 h"). */
  offlineFor(duration: string): string;
  /** Low (or critical) batteries: for how long, since WatchFor's digest incident opened ("low for 2 d"). */
  lowFor(duration: string, critical: boolean): string;
  /** The header's summary: "1 incident", "2 incidents". */
  incidents(n: number): string;
  /** …every one of them acknowledged: "acknowledged" (one), "all acknowledged" (several). */
  allAcked(n: number): string;
  /** …some of them: "1 acknowledged". */
  someAcked(n: number): string;
  /** …and the rows with no incident: "1 more", "2 more". */
  more(n: number): string;
}

const en: AttentionStrings = {
  devicesOffline: (n) => ({ thing: `${n} ${plural("en", n, { one: "device", other: "devices" })}`, status: "offline" }),
  deviceOffline: "offline",
  batteries: (n, critical) => ({ thing: `${n} ${plural("en", n, { one: "battery", other: "batteries" })}`, status: critical ? "critical" : "low" }),
  batteryOne: (critical) => (critical ? "battery critical" : "battery low"),
  offlineFor: (d) => `offline for ${d}`,
  lowFor: (d, critical) => (critical ? `critical for ${d}` : `low for ${d}`),
  incidents: (n) => `${n} ${plural("en", n, { one: "incident", other: "incidents" })}`,
  allAcked: (n) => (n === 1 ? "acknowledged" : "all acknowledged"),
  someAcked: (n) => `${n} acknowledged`,
  more: (n) => `${n} more`,
};

const lt: AttentionStrings = {
  devicesOffline: (n) => ({ thing: `${n} ${plural("lt", n, { one: "prietaisas", few: "prietaisai", other: "prietaisų" })}`, status: "be ryšio" }),
  deviceOffline: "be ryšio",
  batteries: (n, critical) => ({
    thing: `${n} ${plural("lt", n, { one: "baterija", few: "baterijos", other: "baterijų" })}`,
    status: critical ? plural("lt", n, { one: "kritinė", few: "kritinės", other: "kritinės" }) : plural("lt", n, { one: "senka", other: "senka" }),
  }),
  batteryOne: (critical) => (critical ? "baterija kritinė" : "baterija senka"),
  offlineFor: (d) => `be ryšio jau ${d}`,
  lowFor: (d, critical) => (critical ? `kritinės jau ${d}` : `senka jau ${d}`),
  incidents: (n) => `${n} ${plural("lt", n, { one: "incidentas", few: "incidentai", other: "incidentų" })}`,
  allAcked: (n) => (n === 1 ? "perimtas" : "visi perimti"),
  someAcked: (n) => `${n} ${plural("lt", n, { one: "perimtas", few: "perimti", other: "perimtų" })}`,
  more: (n) => `dar ${n}`,
};

const de: AttentionStrings = {
  devicesOffline: (n) => ({ thing: `${n} ${plural("de", n, { one: "Gerät", other: "Geräte" })}`, status: "offline" }),
  deviceOffline: "offline",
  batteries: (n, critical) => ({ thing: `${n} ${plural("de", n, { one: "Batterie", other: "Batterien" })}`, status: critical ? "kritisch" : "schwach" }),
  batteryOne: (critical) => (critical ? "Batterie kritisch" : "Batterie schwach"),
  offlineFor: (d) => `seit ${d} offline`,
  lowFor: (d, critical) => (critical ? `seit ${d} kritisch` : `seit ${d} schwach`),
  incidents: (n) => `${n} ${plural("de", n, { one: "Vorfall", other: "Vorfälle" })}`,
  allAcked: (n) => (n === 1 ? "bestätigt" : "alle bestätigt"),
  someAcked: (n) => `${n} bestätigt`,
  more: (n) => `${n} weitere`,
};

const nl: AttentionStrings = {
  devicesOffline: (n) => ({ thing: `${n} ${plural("nl", n, { one: "apparaat", other: "apparaten" })}`, status: "offline" }),
  deviceOffline: "offline",
  batteries: (n, critical) => ({ thing: `${n} ${plural("nl", n, { one: "batterij", other: "batterijen" })}`, status: critical ? "kritiek" : "bijna leeg" }),
  batteryOne: (critical) => (critical ? "batterij kritiek" : "batterij bijna leeg"),
  offlineFor: (d) => `al ${d} offline`,
  lowFor: (d, critical) => (critical ? `al ${d} kritiek` : `al ${d} bijna leeg`),
  incidents: (n) => `${n} ${plural("nl", n, { one: "incident", other: "incidenten" })}`,
  allAcked: (n) => (n === 1 ? "bevestigd" : "alle bevestigd"),
  someAcked: (n) => `${n} bevestigd`,
  more: (n) => `nog ${n}`,
};

const fr: AttentionStrings = {
  devicesOffline: (n) => ({ thing: `${n} ${plural("fr", n, { one: "appareil", other: "appareils" })}`, status: "hors ligne" }),
  deviceOffline: "hors ligne",
  batteries: (n, critical) => ({
    thing: `${n} ${plural("fr", n, { one: "batterie", other: "batteries" })}`,
    status: critical ? plural("fr", n, { one: "critique", other: "critiques" }) : plural("fr", n, { one: "faible", other: "faibles" }),
  }),
  batteryOne: (critical) => (critical ? "batterie critique" : "batterie faible"),
  offlineFor: (d) => `hors ligne depuis ${d}`,
  lowFor: (d, critical) => (critical ? `critiques depuis ${d}` : `faibles depuis ${d}`),
  incidents: (n) => `${n} ${plural("fr", n, { one: "incident", other: "incidents" })}`,
  allAcked: (n) => (n <= 1 ? "pris en charge" : "tous pris en charge"),
  someAcked: (n) => `${n} pris en charge`,
  more: (n) => `${n} de plus`,
};

const pl: AttentionStrings = {
  devicesOffline: (n) => ({ thing: `${n} ${plural("pl", n, { one: "urządzenie", few: "urządzenia", other: "urządzeń" })}`, status: "offline" }),
  deviceOffline: "offline",
  batteries: (n, critical) => ({
    thing: `${n} ${plural("pl", n, { one: "bateria", few: "baterie", other: "baterii" })}`,
    status: critical ? plural("pl", n, { one: "krytyczna", few: "krytyczne", other: "krytycznych" }) : plural("pl", n, { one: "słaba", few: "słabe", other: "słabych" }),
  }),
  batteryOne: (critical) => (critical ? "bateria krytyczna" : "bateria słaba"),
  offlineFor: (d) => `offline od ${d}`,
  lowFor: (d, critical) => (critical ? `krytyczne od ${d}` : `słabe od ${d}`),
  incidents: (n) => `${n} ${plural("pl", n, { one: "incydent", few: "incydenty", other: "incydentów" })}`,
  allAcked: (n) => (n === 1 ? "potwierdzony" : "wszystkie potwierdzone"),
  someAcked: (n) => `${n} ${plural("pl", n, { one: "potwierdzony", few: "potwierdzone", other: "potwierdzonych" })}`,
  more: (n) => `jeszcze ${n}`,
};

const es: AttentionStrings = {
  devicesOffline: (n) => ({ thing: `${n} ${plural("es", n, { one: "dispositivo", other: "dispositivos" })}`, status: "sin conexión" }),
  deviceOffline: "sin conexión",
  batteries: (n, critical) => ({
    thing: `${n} ${plural("es", n, { one: "batería", other: "baterías" })}`,
    status: critical ? plural("es", n, { one: "crítica", other: "críticas" }) : plural("es", n, { one: "baja", other: "bajas" }),
  }),
  batteryOne: (critical) => (critical ? "batería crítica" : "batería baja"),
  offlineFor: (d) => `sin conexión desde hace ${d}`,
  lowFor: (d, critical) => (critical ? `críticas desde hace ${d}` : `bajas desde hace ${d}`),
  incidents: (n) => `${n} ${plural("es", n, { one: "incidente", other: "incidentes" })}`,
  allAcked: (n) => (n === 1 ? "confirmado" : "todos confirmados"),
  someAcked: (n) => `${n} ${plural("es", n, { one: "confirmado", other: "confirmados" })}`,
  more: (n) => `${n} más`,
};

const pt: AttentionStrings = {
  devicesOffline: (n) => ({ thing: `${n} ${plural("pt", n, { one: "dispositivo", other: "dispositivos" })}`, status: "sem ligação" }),
  deviceOffline: "sem ligação",
  batteries: (n, critical) => ({
    thing: `${n} ${plural("pt", n, { one: "bateria", other: "baterias" })}`,
    status: critical ? plural("pt", n, { one: "crítica", other: "críticas" }) : plural("pt", n, { one: "fraca", other: "fracas" }),
  }),
  batteryOne: (critical) => (critical ? "bateria crítica" : "bateria fraca"),
  offlineFor: (d) => `sem ligação há ${d}`,
  lowFor: (d, critical) => (critical ? `críticas há ${d}` : `fracas há ${d}`),
  incidents: (n) => `${n} ${plural("pt", n, { one: "incidente", other: "incidentes" })}`,
  allAcked: (n) => (n === 1 ? "confirmado" : "todos confirmados"),
  someAcked: (n) => `${n} ${plural("pt", n, { one: "confirmado", other: "confirmados" })}`,
  more: (n) => `mais ${n}`,
};

const ptBR: AttentionStrings = {
  ...pt,
  devicesOffline: (n) => ({ thing: `${n} ${plural("pt-BR", n, { one: "dispositivo", other: "dispositivos" })}`, status: "sem conexão" }),
  deviceOffline: "sem conexão",
  batteries: (n, critical) => ({
    thing: `${n} ${plural("pt-BR", n, { one: "bateria", other: "baterias" })}`,
    status: critical ? plural("pt-BR", n, { one: "crítica", other: "críticas" }) : plural("pt-BR", n, { one: "fraca", other: "fracas" }),
  }),
  offlineFor: (d) => `sem conexão há ${d}`,
  incidents: (n) => `${n} ${plural("pt-BR", n, { one: "incidente", other: "incidentes" })}`,
  allAcked: (n) => (n <= 1 ? "confirmado" : "todos confirmados"),
  someAcked: (n) => `${n} ${plural("pt-BR", n, { one: "confirmado", other: "confirmados" })}`,
};

const BY_LANG: Record<string, AttentionStrings> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

/** The languages it has every text in (a test keeps them in step with the card's). */
export const ATTENTION_LANGS: readonly string[] = Object.keys(BY_LANG);

export function attentionStrings(lang: string): AttentionStrings {
  return BY_LANG[lang] ?? BY_LANG[lang.split("-")[0] ?? ""] ?? en;
}
