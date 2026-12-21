import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { afterEach, describe, expect, it } from "vitest";
import { HELP_SEEN_KEY, helpSeen, helpStrings, loadHelpSeen, markHelpSeen, resetHelpSeen, type HelpStrings } from "../src/help";
import { LANGS } from "../src/i18n";
import type { HomeAssistant } from "../src/types";

// 0.7.4 (owner): "How it works" in the hero, the "How WatchFor works" dialog, a first-visit ring per Home Assistant user.
const src = (name: string) => readFileSync(fileURLToPath(new URL(`../src/${name}`, import.meta.url)), "utf8");
const plain = (s: string) => s.replace(/\u00a0/g, " ");

function fakeHass(value: unknown, fail = false): { hass: HomeAssistant; calls: Record<string, unknown>[] } {
  const calls: Record<string, unknown>[] = [];
  const hass = {
    callWS: (msg: Record<string, unknown>) => {
      calls.push(msg);
      if (fail) return Promise.reject(new Error("unknown_command"));
      return Promise.resolve(msg.type === "frontend/get_user_data" ? { value } : null);
    },
  } as unknown as HomeAssistant;
  return { hass, calls };
}

afterEach(() => resetHelpSeen());

describe("0.7.4: How it works", () => {
  it("every text in every language, none empty; the two that name a part of the dashboard take its name", () => {
    for (const lang of LANGS) {
      const h = helpStrings(lang);
      for (const [k, v] of Object.entries(h) as [keyof HelpStrings, unknown][]) {
        if (typeof v === "function") continue;
        expect(String(v).trim().length, `${lang}.${k}`).toBeGreaterThan(1);
      }
      expect(h.whoText("NEEDS"), lang).toContain("NEEDS");
      expect(h.dontWatchText("IGNORED"), lang).toContain("IGNORED");
      // Facts kept in every language: 15 minutes after a restart; every minute from Home Assistant.
      expect(plain(h.checkingText), lang).toMatch(/15/);
    }
    expect(helpStrings("xx")).toBe(helpStrings("en"));
  });

  it("English and Lithuanian (the owner's, from the mockup; LT in the card's polite form)", () => {
    const en = helpStrings("en");
    expect(en.button).toBe("How it works");
    expect(en.title).toBe("How WatchFor works");
    // Fact-checked: Home Assistant checks in with WatchFor (nothing has to reach it from the internet).
    expect(en.outText).toContain("checks in with WatchFor every minute");
    expect(en.outText).not.toMatch(/reached from the internet/);
    const lt = helpStrings("lt");
    expect(lt.button).toBe("Kaip tai veikia");
    expect(lt.title).toBe("Kaip veikia WatchFor");
    expect(lt.gotIt).toBe("Supratau");
    for (const v of Object.values(lt)) if (typeof v === "string") expect(v).not.toMatch(/\btavo\b|\brenkiesi\b|\bnustatei\b/);
  });

  it("first visit: a ring until it is opened once, kept in Home Assistant's per-user storage", async () => {
    expect(helpSeen()).toBe(true); // not known yet: no ring that blinks away
    const { hass, calls } = fakeHass(null);
    await loadHelpSeen(hass);
    expect(helpSeen()).toBe(false);
    expect(calls[0]).toEqual({ type: "frontend/get_user_data", key: HELP_SEEN_KEY });
    await markHelpSeen(hass);
    expect(helpSeen()).toBe(true);
    expect(calls[1]).toEqual({ type: "frontend/set_user_data", key: HELP_SEEN_KEY, value: true });
    await markHelpSeen(hass);
    expect(calls).toHaveLength(2);
  });

  it("seen before: no ring; storage not there: no ring that never goes", async () => {
    await loadHelpSeen(fakeHass(true).hass);
    expect(helpSeen()).toBe(true);
    resetHelpSeen();
    await loadHelpSeen(fakeHass(null, true).hass);
    expect(helpSeen()).toBe(true);
  });

  it("the hero: search, How it works and the gear in one row; the dialog opens from the button only", () => {
    const panel = src("panel-card.ts");
    const hero = panel.slice(panel.indexOf("private _hero(b: Base)"), panel.indexOf("/** The line next to the active filter"));
    expect(hero).toMatch(/<div class="hero-tools[^>]*>\s*\$\{showSearch \? this\._search\(results\) : nothing\}\s*\$\{helpButton\(/);
    expect(hero.indexOf("helpButton(")).toBeLessThan(hero.indexOf('class="icon-btn gear"'));
    // Never opened by itself: only _helpOpen shows it, and only the button calls _helpOpen.
    expect(panel.match(/_helpOpen\b/g)?.length).toBe(2);
    const css = src("panel-styles.ts");
    expect(css).not.toMatch(/\.gear \{\s*position: absolute/);
    const help = src("help.ts");
    expect(help).toContain("width: var(--wf-dialog-wide)");
    expect(help).toMatch(/\.help-btn \{[^}]*height: 40px/);
    // Focus ring from the keyboard only (the shared rule), never from the mouse.
    expect(help).not.toMatch(/:focus\s*[,{]/);
  });

  it("the colours use the dashboard's own tones and icons", () => {
    const help = src("help.ts");
    const legend = help.slice(help.indexOf("function legend("), help.indexOf("export function helpDialog("));
    for (const want of ['["success", ICONS.ok', '["neutral", ICONS.pending', '["warning", ICONS.warning', '["error", ICONS.problem', '["work", ICONS.incident', '["neutral", ICONS.hide']) {
      expect(legend).toContain(want);
    }
  });
});
