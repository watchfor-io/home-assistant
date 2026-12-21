/*
 * 0.7.3: WatchFor no longer adds a sidebar dashboard (HACS review); the person adds it in Settings › Dashboards ›
 * Add dashboard › WatchFor. Its description there is in their language; opening it tells Home Assistant once per
 * page, so the note on adding it goes.
 */
import { afterEach, describe, expect, it, vi } from "vitest";
import { LANGS } from "../src/i18n";
import { pageLanguage, strategyDescription } from "../src/strategy-i18n";
import type { HomeAssistant } from "../src/types";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
});

describe("Add dashboard: the WatchFor description", () => {
  it("is worded in every language the card speaks, each its own", () => {
    const texts = LANGS.map((l) => strategyDescription(l));
    expect(new Set(texts).size).toBe(LANGS.length);
    for (const t of texts) {
      expect(t).toContain("WatchFor");
      expect(t.length).toBeLessThan(160);
    }
    expect(strategyDescription("en")).toBe(
      "Your home's health and your WatchFor monitors on one page, with what needs attention at the top. Builds and updates itself.",
    );
    expect(strategyDescription("lt")).toBe(
      "Namų būklė ir jūsų WatchFor monitoriai viename puslapyje, o tai, kam reikia dėmesio, – viršuje. Susikuria ir atsinaujina pats.",
    );
  });

  it("falls back the way the card does (de-CH → de, pt-BR its own, unknown → English)", () => {
    expect(strategyDescription("de-CH")).toBe(strategyDescription("de"));
    expect(strategyDescription("pt-BR")).not.toBe(strategyDescription("pt"));
    expect(strategyDescription("ja")).toBe(strategyDescription("en"));
    expect(strategyDescription(undefined)).toBe(strategyDescription("en"));
  });

  it("follows the signed-in person's language, else the page's", () => {
    const page = (hass: unknown, lang: string) =>
      vi.stubGlobal("document", { querySelector: () => (hass === undefined ? null : { hass }), documentElement: { lang } });
    page({ locale: { language: "lt" }, language: "en" }, "de");
    expect(pageLanguage()).toBe("lt");
    page({ language: "fr" }, "de");
    expect(pageLanguage()).toBe("fr");
    page(undefined, "es");
    expect(pageLanguage()).toBe("es");
    page(undefined, "");
    expect(pageLanguage()).toBeUndefined();
  });
});

describe("opening the WatchFor dashboard", () => {
  it("tells Home Assistant once per page (the note on adding it goes), and a refusal changes nothing", async () => {
    vi.stubGlobal("HTMLElement", class {});
    const { WatchforDashboardStrategy } = await import("../src/strategy");
    const sent: string[] = [];
    const hass = {
      language: "en",
      locale: { language: "en" },
      states: {},
      entities: {},
      connection: { subscribeMessage: () => Promise.resolve(() => undefined) },
      callWS: (msg: { type: string }) => {
        sent.push(msg.type);
        return msg.type === "watchfor/dashboard_opened" ? Promise.reject(new Error("unknown command")) : Promise.resolve(undefined);
      },
    } as unknown as HomeAssistant;
    await WatchforDashboardStrategy.generate({ type: "custom:watchfor" }, hass);
    await WatchforDashboardStrategy.generate({ type: "custom:watchfor" }, hass);
    expect(sent.filter((t) => t === "watchfor/dashboard_opened")).toEqual(["watchfor/dashboard_opened"]);
  });

  it("prefills the new dashboard: WatchFor, with its icon", async () => {
    vi.stubGlobal("HTMLElement", class {});
    const { WatchforDashboardStrategy } = await import("../src/strategy");
    expect(WatchforDashboardStrategy.getCreateSuggestions()).toEqual({ title: "WatchFor", icon: "mdi:pulse" });
  });
});
