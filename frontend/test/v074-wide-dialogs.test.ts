import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// 0.7.4 (owner): Device health's settings, Edit watches and Add a watch as wide as Batteries, from one shared width
// (never a width per dialog); a phone keeps its own full-width rules.
const src = (name: string) => readFileSync(fileURLToPath(new URL(`../src/${name}`, import.meta.url)), "utf8");

describe("0.7.4: one width for the wide dialogs", () => {
  it("defined once, in the shared tokens", () => {
    expect(src("styles.ts")).toContain("--wf-dialog-wide: min(920px, calc(100vw - 32px));");
  });
  it("Batteries, the settings dialog (every section) and How it works use it", () => {
    expect(src("batteries.ts")).toMatch(/dialog\.bat-dlg \{\s*width: var\(--wf-dialog-wide\);/);
    expect(src("settings.ts")).toMatch(/dialog \{\s*\/\*[^*]*\*\/\s*width: var\(--wf-dialog-wide\);/);
    expect(src("help.ts")).toMatch(/dialog\.help-dlg \{\s*width: var\(--wf-dialog-wide\);/);
    for (const f of ["batteries.ts", "settings.ts", "help.ts"]) expect(src(f), f).not.toMatch(/min\(920px/);
  });
  it("the settings dialog keeps its phone sheet", () => {
    expect(src("settings.ts")).toMatch(/@media \(max-width: 540px\)/);
  });
});
