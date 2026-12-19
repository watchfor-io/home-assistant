import { describe, expect, it } from "vitest";
import { SHORT_PLACEHOLDER_LANGS, shortPlaceholder } from "../src/fit-placeholder";
import { strings } from "../src/i18n";

// 0.7: a search field's placeholder is never cut off: a short one per language when the long one doesn't fit.
describe("the short search placeholder", () => {
  it("in every card language, shorter than the long one; else English", () => {
    expect(SHORT_PLACEHOLDER_LANGS).toEqual(["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"]);
    expect(shortPlaceholder("de")).toBe("Suchen…");
    expect(shortPlaceholder("lt")).toBe("Ieškoti…");
    expect(shortPlaceholder("pt-br")).toBe("Pesquisar…");
    expect(shortPlaceholder("pt")).toBe("Procurar…");
    expect(shortPlaceholder("de-AT")).toBe("Suchen…");
    expect(shortPlaceholder("xx")).toBe("Search…");
    expect(shortPlaceholder(undefined)).toBe("Search…");
    for (const lang of SHORT_PLACEHOLDER_LANGS) {
      const short = shortPlaceholder(lang);
      expect(short.endsWith("…"), lang).toBe(true);
      expect(short.length, lang).toBeLessThan(strings(lang).searchPlaceholder.length / 2);
    }
  });
});
