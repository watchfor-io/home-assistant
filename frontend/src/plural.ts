/* Plural forms by CLDR category (Intl.PluralRules), the same rules Home Assistant's own frontend uses.
 *
 * Counts here are whole numbers, so per language:
 *   en, de, nl, es, pt (Portugal): one = 1, other = everything else
 *   fr, pt-BR:                     one = 0 and 1, other = 2+
 *   lt:                            one = 1, 21, 31…; few = 2–9, 22–29…; other = 0, 10–20, 30…
 *   pl:                            one = 1; few = 2–4, 22–24…; many = 0, 5–21, 25–31…
 * A missing `few` or `many` falls back to `other`, so Polish can give { one, few, other } with the genitive
 * plural ("monitorów") as `other`.
 */

export type Forms = { one: string; few?: string; many?: string; other: string };

// Intl's plain "pt" is Brazilian Portuguese; Home Assistant's "pt" is the Portugal variant.
const INTL_LOCALE: Record<string, string> = { pt: "pt-PT" };

const rulesCache = new Map<string, Intl.PluralRules>();

export function plural(lang: string, n: number, forms: Forms): string {
  let rules = rulesCache.get(lang);
  if (!rules) {
    rules = new Intl.PluralRules(INTL_LOCALE[lang] ?? lang);
    rulesCache.set(lang, rules);
  }
  const cat = rules.select(n);
  if (cat === "one") return forms.one;
  if (cat === "few" && forms.few) return forms.few;
  if (cat === "many" && forms.many) return forms.many;
  return forms.other;
}
