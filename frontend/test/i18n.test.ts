import { describe, expect, it } from "vitest";
import { pickLang, strings } from "../src/i18n";

describe("i18n", () => {
  it("picks Lithuanian for lt / lt-LT, English otherwise", () => {
    expect(pickLang("lt")).toBe("lt");
    expect(pickLang("lt-LT")).toBe("lt");
    expect(pickLang("de")).toBe("en");
    expect(pickLang(undefined)).toBe("en");
  });
  it("Lithuanian covers every English key (incl. editor labels and status words)", () => {
    const en = strings("en");
    const lt = strings("lt");
    expect(Object.keys(lt).sort()).toEqual(Object.keys(en).sort());
    expect(Object.keys(lt.editor).sort()).toEqual(Object.keys(en.editor).sort());
    expect(Object.keys(lt.status).sort()).toEqual(Object.keys(en.status).sort());
    expect(Object.keys(lt.hostStatus).sort()).toEqual(Object.keys(en.hostStatus).sort());
    expect(Object.keys(lt.watchState).sort()).toEqual(Object.keys(en.watchState).sort());
  });
  it("no empty strings", () => {
    for (const t of [strings("en"), strings("lt")]) {
      for (const [k, v] of Object.entries(t)) if (typeof v === "string") expect(v.length, k).toBeGreaterThan(0);
      for (const [k, v] of Object.entries(t.editor)) expect(v.length, k).toBeGreaterThan(0);
    }
  });
});
