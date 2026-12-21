/*
 * 0.7.4: Matter and Thread in Device health, as the card shows them. The payloads are what the integration sends
 * (test/fixtures/v074-matter.json, written by tests/test_v074_matter.py::test_the_cards_matter_payloads).
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { entryStateText } from "../src/entry-row";
import { goneStrings, groupAdvice } from "../src/gone-i18n";
import { detailSummary, rowDevices, watchDetails } from "../src/groups";
import { LANGS, strings } from "../src/i18n";
import type { WfWatch } from "../src/types";

const FIXTURES = JSON.parse(readFileSync(fileURLToPath(new URL("./fixtures/v074-matter.json", import.meta.url)), "utf8")) as Record<string, WfWatch>;
const NOW = Date.parse("2026-12-11T12:30:00Z");
const details = (key: string) => {
  const d = watchDetails(FIXTURES[key]!, NOW);
  if (!d) throw new Error(key);
  return d;
};

describe("0.7.4: Thread devices offline together", () => {
  it("one row for the group, counted by node (a strip's outlets are one device)", () => {
    const d = details("thread_en");
    expect(d.items).toHaveLength(1);
    const [group] = d.items;
    expect(group!.name).toBe("Thread");
    expect(group!.members).toHaveLength(6);
    expect(rowDevices(group!)).toBe(4);
    expect(d.counts).toEqual({ offline: 4 });
    expect(detailSummary(d, strings("en"))).toBe("4 devices offline");
    expect(d.partial).toBe(false);
  });

  it("says where to look under the group, in the card's language", () => {
    const [group] = details("thread_en").items;
    expect(groupAdvice(group!, goneStrings("en"))).toBe("Check your Thread border router, or Home Assistant's IPv6 network.");
    const [lt] = details("thread_lt").items;
    expect(groupAdvice(lt!, goneStrings("lt"))).toContain("Thread maršrutizatorių (border router)");
  });

  it("every Matter device offline while the server runs: Home Assistant's network", () => {
    const d = details("network_en");
    const [group] = d.items;
    expect(group!.name).toBe("Matter");
    expect(rowDevices(group!)).toBe(7);
    expect(groupAdvice(group!, goneStrings("en"))).toMatch(/Matter needs IPv6/);
  });

  it("a Zigbee group (no hint) has no advice line", () => {
    expect(groupAdvice({ hint: null }, goneStrings("en"))).toBeNull();
    expect(groupAdvice({ hint: "tv" }, goneStrings("en"))).toBeNull();
  });
});

describe("0.7.4: Matter can't reach its server", () => {
  it("its devices offline, as many as can't report; never 'the device seems off'", () => {
    const d = details("matter_down_en");
    const [row] = d.items;
    expect(row!.kind).toBe("offline");
    expect(row!.entryState).toBe("matter_down");
    expect(rowDevices(row!)).toBe(7);
    expect(detailSummary(d, strings("en"))).toBe("7 devices offline");
    expect(d.partial).toBe(false);
    const why = entryStateText(row!.entryState, goneStrings("en"));
    expect(why).toMatch(/^Can't reach the Matter Server/);
    expect(why).not.toMatch(/seems off/);
  });

  it("its app running again: Home Assistant reconnects within 10 minutes", () => {
    const [row] = details("matter_back_en").items;
    expect(entryStateText(row!.entryState, goneStrings("en"))).toMatch(/within 10 minutes/);
    const [lt] = details("matter_back_lt").items;
    expect(entryStateText(lt!.entryState, goneStrings("lt"))).toMatch(/per 10 minučių/);
  });

  it("a one-device integration that can't connect still counts one", () => {
    expect(rowDevices({ kind: "offline", entryId: "e", num: null })).toBe(1);
    expect(rowDevices({ kind: "battery", entryId: null, num: 15 })).toBe(1);
  });
});

describe("0.7.4: the new words exist in every language", () => {
  it("entry states and group advice", () => {
    const en = goneStrings("en");
    for (const lang of LANGS) {
      const g = goneStrings(lang);
      for (const code of ["matter_down", "matter_back", "zwave_down", "zwave_back"] as const) {
        expect(g.entryState[code], `${lang} ${code}`).toBeTruthy();
        if (lang !== "en") expect(g.entryState[code], `${lang} ${code}`).not.toBe(en.entryState[code]);
      }
      for (const hint of ["thread", "matter_network"] as const) {
        expect(g.groupAdvice[hint], `${lang} ${hint}`).toBeTruthy();
        if (lang !== "en") expect(g.groupAdvice[hint], `${lang} ${hint}`).not.toBe(en.groupAdvice[hint]);
      }
    }
  });
});
