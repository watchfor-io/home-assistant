/*
 * Is WatchFor watching this home (0.7, QA)? Never "All good" when it isn't: a home waiting for a slot in the plan,
 * Homes not available (404), a connection that can't add the home (403), a home removed in WatchFor, or none yet.
 * Then the hero is amber and says so, "Home Assistant" reads "Not watched from outside", and while it waits for a
 * slot Needs attention has one line with where to free one (or change the plan). Texts in 9 languages.
 */

import { html, nothing, type TemplateResult } from "lit";
import { icon, ICONS } from "./icons";
import type { WfEntry } from "./types";
import { gluedOnce } from "./nbsp";

export type HomeWatch = "watched" | "waiting" | "none";

export interface HomeWatchInfo {
  state: HomeWatch;
  /** While it waits: where to free a slot (WatchFor's Homes page) and the plans (built by the integration). */
  slotsUrl: string | null;
  plansUrl: string | null;
}

const web = (url: unknown): string | null => (typeof url === "string" && /^https?:\/\//.test(url) ? url : null);

/** The home of these entries: waiting for a slot, not watched at all, or watched. */
export function homeWatch(entries: readonly WfEntry[]): HomeWatchInfo {
  const waiting = entries.find((e) => e.home?.state === "waiting_for_slot");
  if (waiting) return { state: "waiting", slotsUrl: web(waiting.home?.slots_url), plansUrl: web(waiting.home?.plans_url) };
  // One mode: every install is a home. No home (404/403/removed, or not registered yet): nothing watches from outside.
  const none = entries.some((e) => e.homes_unavailable === true || e.home_blocked === true || e.home_removed === true || (e.home === null && e.available !== false));
  return { state: none ? "none" : "watched", slotsUrl: null, plansUrl: null };
}

export interface HomeWatchStrings {
  /** Hero, waiting: the headline and why. */
  waitingHead: string;
  waitingWhy: string;
  /** "Home Assistant" tile, waiting: under "Not watched from outside". */
  waitingTile: string;
  /** Needs attention, waiting: what to do. */
  waitingFix: string;
  freeSlot: string;
  plans: string;
  /** Hero, no home: why nothing watches it from outside. */
  noneWhy: string;
  /** QA, Home health: watches over the home's check limit, not sent to WatchFor ("2 not sent"). */
  notSent(n: number): string;
}

const en: HomeWatchStrings = {
  waitingHead: "Waiting for a home slot",
  waitingWhy: "WatchFor isn't watching this home yet",
  waitingTile: "waiting for a slot",
  waitingFix: "Free a slot in WatchFor or change your plan; Home Assistant switches over by itself.",
  freeSlot: "Free a slot",
  plans: "Plans",
  noneWhy: "WatchFor isn't watching this home",
  notSent: (n) => `${n} not sent`,
};
const LANGS: Record<string, HomeWatchStrings> = {
  en,
  lt: {
    waitingHead: "Laukiama vietos namams",
    waitingWhy: "WatchFor šių namų dar nestebi",
    waitingTile: "laukiama vietos",
    waitingFix: "Atlaisvinkite vietą WatchFor arba pakeiskite planą; Home Assistant persijungs pats.",
    freeSlot: "Atlaisvinti vietą",
    plans: "Planai",
    noneWhy: "WatchFor šių namų nestebi",
    notSent: (n) => `nesiunčiama: ${n}`,
  },
  de: {
    waitingHead: "Wartet auf einen freien Platz",
    waitingWhy: "WatchFor überwacht dieses Zuhause noch nicht",
    waitingTile: "wartet auf einen Platz",
    waitingFix: "Gib in WatchFor einen Platz frei oder ändere deinen Tarif; Home Assistant wechselt von selbst.",
    freeSlot: "Platz freigeben",
    plans: "Tarife",
    noneWhy: "WatchFor überwacht dieses Zuhause nicht",
    notSent: (n) => `${n} nicht gesendet`,
  },
  nl: {
    waitingHead: "Wacht op een vrije plek",
    waitingWhy: "WatchFor bewaakt dit huis nog niet",
    waitingTile: "wacht op een plek",
    waitingFix: "Maak een plek vrij in WatchFor of wijzig je abonnement; Home Assistant schakelt vanzelf over.",
    freeSlot: "Plek vrijmaken",
    plans: "Abonnementen",
    noneWhy: "WatchFor bewaakt dit huis niet",
    notSent: (n) => `${n} niet verzonden`,
  },
  fr: {
    waitingHead: "En attente d'une place",
    waitingWhy: "WatchFor ne surveille pas encore cette maison",
    waitingTile: "en attente d'une place",
    waitingFix: "Libérez une place dans WatchFor ou changez d'offre ; Home Assistant bascule tout seul.",
    freeSlot: "Libérer une place",
    plans: "Offres",
    noneWhy: "WatchFor ne surveille pas cette maison",
    notSent: (n) => `${n} non envoyée${n > 1 ? "s" : ""}`,
  },
  pl: {
    waitingHead: "Czeka na wolne miejsce",
    waitingWhy: "WatchFor jeszcze nie obserwuje tego domu",
    waitingTile: "czeka na miejsce",
    waitingFix: "Zwolnij miejsce w WatchFor lub zmień plan; Home Assistant przełączy się sam.",
    freeSlot: "Zwolnij miejsce",
    plans: "Plany",
    noneWhy: "WatchFor nie obserwuje tego domu",
    notSent: (n) => `niewysłane: ${n}`,
  },
  es: {
    waitingHead: "Esperando una plaza",
    waitingWhy: "WatchFor aún no vigila este hogar",
    waitingTile: "esperando una plaza",
    waitingFix: "Libera una plaza en WatchFor o cambia de plan; Home Assistant cambia solo.",
    freeSlot: "Liberar una plaza",
    plans: "Planes",
    noneWhy: "WatchFor no vigila este hogar",
    notSent: (n) => `${n} sin enviar`,
  },
  pt: {
    waitingHead: "À espera de um lugar",
    waitingWhy: "O WatchFor ainda não monitoriza esta casa",
    waitingTile: "à espera de um lugar",
    waitingFix: "Liberte um lugar no WatchFor ou mude de plano; o Home Assistant muda sozinho.",
    freeSlot: "Libertar um lugar",
    plans: "Planos",
    noneWhy: "O WatchFor não monitoriza esta casa",
    notSent: (n) => `${n} não enviada${n === 1 ? "" : "s"}`,
  },
  "pt-BR": {
    waitingHead: "Aguardando uma vaga",
    waitingWhy: "O WatchFor ainda não monitora esta casa",
    waitingTile: "aguardando uma vaga",
    waitingFix: "Libere uma vaga no WatchFor ou mude de plano; o Home Assistant muda sozinho.",
    freeSlot: "Liberar uma vaga",
    plans: "Planos",
    noneWhy: "O WatchFor não monitora esta casa",
    notSent: (n) => `${n} não enviada${n === 1 ? "" : "s"}`,
  },
};

export const HOME_WATCH_LANGS = Object.keys(LANGS);


const glued = gluedOnce<HomeWatchStrings>();
export function homeWatchStrings(language: string | undefined): HomeWatchStrings {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(LANGS).find((k) => k.toLowerCase() === code);
  return glued(LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en);
}

/** Needs attention, while the home waits for a slot: one line and where to act (nothing otherwise). */
export function renderWaitingRow(info: HomeWatchInfo, s: HomeWatchStrings): TemplateResult | typeof nothing {
  if (info.state !== "waiting") return nothing;
  const link = (url: string | null, label: string) =>
    url ? html`<a class="btn text sm" href=${url} target="_blank" rel="noopener noreferrer">${label}</a>` : nothing;
  return html`<li class="att-row tone-warning slot-row">
    <div class="att-main">
      <div class="att-hit">
        <span class="status-icon">${icon(ICONS.ha)}</span>
        <span class="att-text">
          <span class="att-name">${s.waitingHead}</span>
          <span class="att-sum">${s.waitingWhy}. ${s.waitingFix}</span>
        </span>
      </div>
      <div class="att-actions">${link(info.slotsUrl, s.freeSlot)}${link(info.plansUrl, s.plans)}</div>
    </div>
  </li>`;
}
