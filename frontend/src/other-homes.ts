/*
 * Other homes in the organization (integration 0.7): this Home Assistant shows its own home and the organization's
 * monitors, never another home's checks (the integration leaves them out). One quiet line says how many other homes
 * have a problem, with a link to the Homes page in WatchFor. Texts kept apart from i18n.ts (like cant-check-i18n.ts).
 */

import { css, html, nothing, type TemplateResult } from "lit";
import { safeUrl } from "./ha";
import { icon } from "./icons";
import { glue } from "./nbsp";
import { plural } from "./plural";
import type { WfEntry } from "./types";

type Line = (n: number) => string;

const LINES: Record<string, Line> = {
  en: (n) => (n === 1 ? "1 other home in this organization has a problem" : `${n} other homes in this organization have problems`),
  lt: (n) => `${n} ${plural("lt", n, { one: "kitas šios organizacijos namas", few: "kiti šios organizacijos namai", other: "kitų šios organizacijos namų" })} turi problemų`,
  de: (n) => (n === 1 ? "1 anderes Zuhause in dieser Organisation hat ein Problem" : `${n} andere Zuhause in dieser Organisation haben Probleme`),
  nl: (n) => (n === 1 ? "1 ander huis in deze organisatie heeft een probleem" : `${n} andere huizen in deze organisatie hebben problemen`),
  fr: (n) => `${n} ${plural("fr", n, { one: "autre maison de cette organisation a un problème", other: "autres maisons de cette organisation ont des problèmes" })}`,
  pl: (n) => `${n} ${plural("pl", n, { one: "inny dom w tej organizacji ma problem", few: "inne domy w tej organizacji mają problemy", other: "innych domów w tej organizacji ma problemy" })}`,
  es: (n) => (n === 1 ? "1 otro hogar de esta organización tiene un problema" : `${n} otros hogares de esta organización tienen problemas`),
  pt: (n) => (n === 1 ? "1 outra casa desta organização tem um problema" : `${n} outras casas desta organização têm problemas`),
  "pt-BR": (n) => `${n} ${plural("pt-BR", n, { one: "outra casa desta organização tem um problema", other: "outras casas desta organização têm problemas" })}`,
};

export const OTHER_HOMES_LANGS = Object.keys(LINES);

/** "2 other homes in this organization have problems", in `language` (its base language, else English). */
export function otherHomesText(language: string | undefined, n: number): string {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(LINES).find((k) => k.toLowerCase() === code);
  return glue((LINES[exact ?? code.split("-")[0] ?? "en"] ?? LINES.en!)(n));
}

/** The organizations' other homes with a problem (summed), and where to see them; null when none. */
export function otherHomesOf(entries: readonly WfEntry[]): { problems: number; url: string } | null {
  let problems = 0;
  let url = "";
  for (const e of entries) {
    const o = e.other_homes;
    if (!o || !(o.problems > 0)) continue;
    problems += o.problems;
    // Only a web link (the shared check every WatchFor link goes through).
    url ||= safeUrl(o.url) ?? "";
  }
  return problems > 0 ? { problems, url } : null;
}

/** The one quiet line (nothing when no other home has a problem). */
export function renderOtherHomes(entries: readonly WfEntry[], language: string | undefined, openLabel: string): TemplateResult | typeof nothing {
  const o = otherHomesOf(entries);
  if (!o) return nothing;
  // The text and its link flow as one line of text (wrapping under it, never beside a lone icon).
  return html`<div class="hidden-note other-homes" role="note">
    ${icon("mdi:home-group")}<span class="oh-t">${otherHomesText(language, o.problems)}${o.url
      ? html` <a class="link" href=${o.url} target="_blank" rel="noopener noreferrer">${openLabel}</a>`
      : nothing}</span>
  </div>`;
}

export const otherHomesStyles = css`
  .other-homes {
    align-items: flex-start;
  }
  .other-homes .oh-t {
    min-width: 0;
  }
  /* Inside a line of text a link is underlined (told apart without colour). */
  .other-homes a.link {
    margin-inline-start: 6px;
    text-decoration: underline;
    text-underline-offset: 2px;
    white-space: nowrap;
    border-radius: 4px;
  }
  .other-homes a.link:focus-visible {
    outline: 2px solid var(--wf-primary);
    outline-offset: 2px;
  }
`;
