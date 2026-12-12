import { describe, expect, it } from "vitest";
import { type Lang, pickLang, strings } from "../src/i18n";
import { plural } from "../src/plural";

const LANGS: Lang[] = ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"];
type Dict = Record<string, unknown>;

describe("i18n", () => {
  it("picks the Home Assistant language, English otherwise", () => {
    const cases: [string | undefined, Lang][] = [
      ["lt", "lt"],
      ["lt-LT", "lt"],
      ["de", "de"],
      ["de-CH", "de"],
      ["nl", "nl"],
      ["fr", "fr"],
      ["pl", "pl"],
      ["es", "es"],
      ["es-419", "es"],
      ["pt", "pt"],
      ["pt-BR", "pt-BR"],
      ["pt-br", "pt-BR"],
      ["en-GB", "en"],
      ["ru", "en"],
      ["constructor", "en"],
      ["", "en"],
      [undefined, "en"],
    ];
    for (const [language, lang] of cases) expect(pickLang(language), String(language)).toBe(lang);
  });

  it("every language has exactly the English keys (nested ones too) and the same function arity", () => {
    const en = strings("en") as unknown as Dict;
    for (const lang of LANGS) {
      const t = strings(lang) as unknown as Dict;
      expect(t.lang).toBe(lang);
      expect(Object.keys(t).sort(), lang).toEqual(Object.keys(en).sort());
      for (const [key, value] of Object.entries(en)) {
        const other = t[key];
        expect(typeof other, `${lang}.${key}`).toBe(typeof value);
        if (typeof value === "function") expect((other as () => string).length, `${lang}.${key} arity`).toBe(value.length);
        if (value && typeof value === "object") {
          expect(Object.keys(other as Dict).sort(), `${lang}.${key}`).toEqual(Object.keys(value).sort());
        }
      }
    }
  });

  it("no empty strings", () => {
    for (const lang of LANGS) {
      for (const [key, value] of Object.entries(strings(lang))) {
        if (typeof value === "string") expect(value.trim().length, `${lang}.${key}`).toBeGreaterThan(0);
        if (value && typeof value === "object") {
          for (const [k, v] of Object.entries(value as Dict)) expect(String(v).trim().length, `${lang}.${key}.${k}`).toBeGreaterThan(0);
        }
      }
    }
  });

  it("every sentence renders for 0, 1, 2, 5, 12, 22 and text arguments", () => {
    for (const lang of LANGS) {
      for (const [key, value] of Object.entries(strings(lang))) {
        if (typeof value !== "function") continue;
        const fn = value as (...args: unknown[]) => unknown;
        for (const arg of [0, 1, 2, 5, 12, 22, "Shop API", true, false]) {
          const out = fn(...Array.from({ length: fn.length }, () => arg));
          expect(typeof out, `${lang}.${key}(${String(arg)})`).toBe("string");
          expect(out as string, `${lang}.${key}(${String(arg)})`).not.toMatch(/undefined|NaN|\[object|^\s*$/);
        }
      }
    }
  });
});

describe("plural forms", () => {
  it("Polish: one form for 1, another for 2–4 and 22–24, a third for 0, 5–21 and 25", () => {
    const pl = strings("pl");
    const [one, few, many] = [1, 3, 5].map((n) => pl.monitorsN(n).replace(String(n), "#"));
    expect(new Set([one, few, many]).size).toBe(3);
    for (const n of [2, 4, 22, 24, 102]) expect(pl.monitorsN(n).replace(String(n), "#"), String(n)).toBe(few);
    for (const n of [0, 12, 14, 21, 25, 112]) expect(pl.monitorsN(n).replace(String(n), "#"), String(n)).toBe(many);
  });
  it("French and Brazilian Portuguese use the singular for 0; Portugal's Portuguese does not", () => {
    for (const lang of ["fr", "pt-BR"] as const) {
      const t = strings(lang);
      expect(t.monitorsN(0).replace("0", "1"), lang).toBe(t.monitorsN(1));
    }
    const pt = strings("pt");
    expect(pt.monitorsN(0).replace("0", "2")).toBe(pt.monitorsN(2));
  });
  it("plural() maps CLDR categories, with `other` as the fallback", () => {
    const forms = { one: "one", few: "few", other: "other" };
    expect(plural("pl", 5, forms)).toBe("other");
    expect(plural("pl", 5, { ...forms, many: "many" })).toBe("many");
    expect(plural("pt", 0, forms)).toBe("other");
    expect(plural("pt-BR", 0, forms)).toBe("one");
    expect(plural("lt", 21, forms)).toBe("one");
  });
});

describe("tile sublines don't repeat the tile's value", () => {
  it("monitors", () => {
    const en = strings("en");
    expect(en.kpiMonitorsSub(0, 0, 36, 0, 36)).toBe("all 36 monitors up");
    expect(en.kpiMonitorsSub(0, 2, 34, 1, 37)).toBe("37 monitors · 2 need attention · 1 paused");
    expect(en.kpiMonitorsSub(2, 1, 33, 0, 36)).toBe("33 up · 1 needs attention");
    expect(strings("lt").kpiMonitorsSub(0, 0, 0, 1, 1)).toBe("monitorių: 1 · pristabdyta: 1");
  });
});
