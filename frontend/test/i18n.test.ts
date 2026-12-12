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

describe("tile sublines don't repeat the tile's value", () => {
  it("monitors", () => {
    const en = strings("en");
    expect(en.kpiMonitorsSub(0, 0, 36, 0, 36)).toBe("all 36 monitors up");
    expect(en.kpiMonitorsSub(0, 2, 34, 1, 37)).toBe("37 monitors · 2 need attention · 1 paused");
    expect(en.kpiMonitorsSub(2, 1, 33, 0, 36)).toBe("33 up · 1 needs attention");
    expect(strings("lt").kpiMonitorsSub(0, 0, 0, 1, 1)).toBe("monitorių: 1 · pristabdyta: 1");
  });
});
