import { describe, expect, it } from "vitest";
import { cantCheckStrings } from "../src/cant-check-i18n";
import { LANGS, strings } from "../src/i18n";
import { homeHealth } from "../src/overview";
import { healthTileValue, statusWords } from "../src/status-words";
import { collectItems } from "../src/model";
import type { StatusPayload, WfWatch } from "../src/types";

const watches = (list: WfWatch[]) =>
  collectItems({ entries: [{ entry_id: "e", watches: list }] } as unknown as StatusPayload, { show: ["watches"], tags: [], monitorTypes: [], statusFilter: "all" });
const w = (id: string, state: string): WfWatch => ({ id, name: id, kind: "custom", state }) as WfWatch;
const none = { critical: 0, count: 0 };

// 0.7.3 (owner: never a bare 0 for good or bad): the Home health tile.
describe("0.7.3: Home health's word when nothing is judged OK yet", () => {
  it("all being checked (after a restart): 'Checking', never '0 of 8 OK'", () => {
    for (const lang of LANGS) {
      const t = strings(lang);
      const h = homeHealth(watches(["a", "b", "c"].map((id) => w(id, "unknown"))));
      const v = healthTileValue(h, none, false, t, statusWords(lang), cantCheckStrings(lang).state);
      expect(v, lang).toBe(t.watchState.unknown);
      expect(v, lang).not.toMatch(/\b0\b/);
    }
    expect(healthTileValue(homeHealth(watches([w("a", "unknown")])), none, false, strings("lt"), statusWords("lt"))).toBe("Tikrinama");
    expect(healthTileValue(homeHealth(watches([w("a", "unknown")])), none, false, strings("es"), statusWords("es"))).toBe("Comprobando");
  });

  it("some judged OK: the count stays ('1 of 2 OK')", () => {
    const h = homeHealth(watches([w("a", "ok"), w("b", "unknown")]));
    expect(healthTileValue(h, none, false, strings("en"), statusWords("en"))).toBe("1 of 2 OK");
  });

  it("problems and needs attention still lead", () => {
    const h = homeHealth(watches([w("a", "unknown"), w("b", "unknown")]));
    expect(healthTileValue(h, { critical: 1, count: 2 }, false, strings("en"), statusWords("en"))).toBe("1 problem");
    expect(healthTileValue(h, { critical: 0, count: 2 }, false, strings("en"), statusWords("en"))).toBe("2 need attention");
  });
});

// 0.7.3 (owner: nothing orphaned): "Reikia dėmesio (1)" wrapped "(1)" alone on a tile; the number leads everywhere.
describe("0.7.3: the count leads the words, in every language", () => {
  it("needs attention and problems start with the number", () => {
    for (const lang of LANGS) {
      const t = strings(lang);
      for (const n of [1, 2, 5]) {
        expect(t.needAttention(n), `${lang} ${n}`).toMatch(new RegExp(`^${n}\\s`));
        expect(t.problems(n), `${lang} ${n}`).toMatch(new RegExp(`^${n}\\s`));
      }
    }
    expect(strings("lt").needAttention(1)).toBe("1 reikia dėmesio");
  });
});
