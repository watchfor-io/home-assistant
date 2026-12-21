/*
 * The WatchFor dashboard in Settings › Dashboards › Add dashboard: its description there, in the person's language
 * (0.7.3). Home Assistant shows a custom strategy's name and description as given, so the card words it itself.
 */

import { type Lang, pickLang } from "./i18n";
import type { HomeAssistant } from "./types";

const DESCRIPTION: Record<Lang, string> = {
  en: "Your home's health and your WatchFor monitors on one page, with what needs attention at the top. Builds and updates itself.",
  lt: "Namų būklė ir jūsų WatchFor monitoriai viename puslapyje, o tai, kam reikia dėmesio, – viršuje. Susikuria ir atsinaujina pats.",
  de: "Der Hausstatus und deine WatchFor-Monitore auf einer Seite, mit dem, was zu beachten ist, ganz oben. Baut sich selbst auf und bleibt aktuell.",
  nl: "De thuisstatus en je WatchFor-monitors op één pagina, met wat aandacht vraagt bovenaan. Bouwt zichzelf op en blijft actueel.",
  fr: "La santé de la maison et vos moniteurs WatchFor sur une seule page, avec ce qui demande votre attention en haut. Se construit et se met à jour tout seul.",
  pl: "Kondycja domu i twoje monitory WatchFor na jednej stronie, a to, co wymaga uwagi, na górze. Buduje się i aktualizuje sam.",
  es: "La salud del hogar y tus monitores de WatchFor en una sola página, con lo que requiere atención arriba. Se crea y se actualiza solo.",
  pt: "A saúde da casa e os seus monitores WatchFor numa só página, com o que requer atenção no topo. Cria-se e atualiza-se sozinho.",
  "pt-BR": "A saúde da casa e seus monitores do WatchFor em uma só página, com o que precisa de atenção no topo. Se monta e se atualiza sozinho.",
};

/** The description in `language` (English for any other). */
export function strategyDescription(language: string | undefined): string {
  return DESCRIPTION[pickLang(language)];
}

/** The language of the page Home Assistant shows: the signed-in person's, else the page's own. */
export function pageLanguage(): string | undefined {
  const root = document.querySelector("home-assistant") as (Element & { hass?: HomeAssistant }) | null;
  const hass = root?.hass;
  return hass?.locale?.language || hass?.language || document.documentElement.lang || undefined;
}
