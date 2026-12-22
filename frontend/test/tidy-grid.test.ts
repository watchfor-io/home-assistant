import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { balancedColumns, fitColumns, fitGrid, gridFit } from "../src/tidy-grid";

// 0.7.1 QA (P3-7): at 1440 px with Home Assistant's sidebar hidden, Home health had 3 columns (8 tiles 3 + 3 + 2) and
// "11 batteries · see all" broke over two lines. Columns now hold that line whole, and the rows are even.
describe("balancedColumns", () => {
  it("as few rows as fit, and no more columns than they need", () => {
    expect(balancedColumns(8, 4)).toBe(4); // 4 + 4
    expect(balancedColumns(8, 5)).toBe(4); // 4 + 4, not 5 + 3
    expect(balancedColumns(7, 5)).toBe(4); // 4 + 3
    expect(balancedColumns(6, 4)).toBe(3); // 3 + 3, not 4 + 2
    expect(balancedColumns(6, 5)).toBe(3);
  });
  it("0.7.5 (Home health across the whole width): never a row short by more than one", () => {
    expect(balancedColumns(19, 7)).toBe(5); // 5 + 5 + 5 + 4, never 7 + 7 + 5
    expect(balancedColumns(20, 7)).toBe(7); // 7 + 7 + 6
    expect(balancedColumns(19, 3)).toBe(3); // 3 × 6, the last tile across (no count avoids one left over)
    for (let n = 2; n <= 40; n++) {
      for (let most = 1; most <= 12; most++) {
        const c = balancedColumns(n, most);
        const short = c * Math.ceil(n / c) - n;
        expect(c).toBeLessThanOrEqual(Math.max(1, most));
        expect(short <= 1 || n % c === 1).toBe(true);
      }
    }
  });

  it("one row when all fit", () => {
    expect(balancedColumns(6, 6)).toBe(6);
    expect(balancedColumns(8, 12)).toBe(8);
  });
  it("fewer fit: still as even as they can be", () => {
    expect(balancedColumns(8, 3)).toBe(3); // 3 + 3 + 2
    expect(balancedColumns(5, 2)).toBe(2);
    expect(balancedColumns(8, 1)).toBe(1);
  });
  it("one tile, or none", () => {
    expect(balancedColumns(1, 4)).toBe(1);
    expect(balancedColumns(0, 4)).toBe(1);
  });
});

describe("fitColumns", () => {
  it("columns of at least the line's width", () => {
    // 1440 px, the sidebar hidden, the larger share: 759 px for "11 batteries · see all" (175 px in English).
    expect(fitColumns(759, 175, 8)).toBe(4);
    // German (212 px): 3.
    expect(fitColumns(759, 212, 8)).toBe(3);
    // The smaller share there (510 px): only 2 would hold it.
    expect(fitColumns(510, 175, 8)).toBe(2);
  });
  it("exactly fitting counts; never fewer than one", () => {
    expect(fitColumns(4 * 175 + 3 * 8, 175, 8)).toBe(4);
    expect(fitColumns(4 * 175 + 3 * 8 - 1, 175, 8)).toBe(3);
    expect(fitColumns(100, 175, 8)).toBe(1);
  });
});

describe("gridFit", () => {
  it("as many columns as hold the tiles and the line", () => {
    expect(gridFit(759, 8, 156, 175, 131)).toEqual({ most: 4, tight: false });
    expect(gridFit(759, 8, 156, 212, 168)).toEqual({ most: 3, tight: false });
  });
  it("never one column for the line where the tiles fit two: it starts under the icon", () => {
    // German, 1440 px with the sidebar: 408 px, "11 Batterien · alle ansehen" 212 px (168 px from the icon).
    expect(gridFit(408, 8, 156, 212, 168)).toEqual({ most: 2, tight: true });
  });
  it("even from the icon too wide: two columns, the line wraps between its parts", () => {
    expect(gridFit(408, 8, 156, 250, 206)).toEqual({ most: 2, tight: false });
  });
  it("one column when the tiles themselves fit one", () => {
    expect(gridFit(150, 8, 156, 212, 168)).toEqual({ most: 1, tight: false });
  });
});

type Box = { width?: number; cls?: string; hidden?: boolean };
class FakeEl {
  dataset: Record<string, string> = {};
  readonly props = new Map<string, string>();
  style = {
    setProperty: (k: string, v: string) => this.props.set(k, v),
    removeProperty: (k: string) => this.props.delete(k),
  };
  children: FakeEl[] = [];
  links: FakeEl[] = [];
  clientWidth = 0;
  classList: { contains: (c: string) => boolean };
  constructor(private readonly box: Box = {}) {
    this.classList = { contains: (c: string) => box.cls === c };
  }
  getClientRects() {
    return this.box.hidden ? [] : [{}];
  }
  getBoundingClientRect() {
    return { width: this.box.width ?? 0 };
  }
  querySelectorAll(_: string) {
    return this.links;
  }
}

describe("fitGrid", () => {
  const g = globalThis as unknown as Record<string, unknown>;
  const saved = { HTMLElement: g.HTMLElement, getComputedStyle: g.getComputedStyle };
  beforeEach(() => {
    g.HTMLElement = FakeEl;
    g.getComputedStyle = () => ({ columnGap: "8px", paddingLeft: "0px", paddingRight: "0px", getPropertyValue: (k: string) => (k === "--wmin" ? "156px" : "") });
  });
  afterEach(() => {
    g.HTMLElement = saved.HTMLElement;
    g.getComputedStyle = saved.getComputedStyle;
  });
  const grid = (tiles: number, link: number | null, opts: { cls?: string; room?: number; hidden?: number } = {}) => {
    const el = new FakeEl({ cls: opts.cls });
    el.clientWidth = opts.room ?? 759;
    el.children = Array.from({ length: tiles + (opts.hidden ?? 0) }, (_, n) => new FakeEl({ hidden: n >= tiles }));
    el.links = link === null ? [] : [new FakeEl({ width: link })];
    return el;
  };
  const fit = (el: FakeEl) => {
    fitGrid(el as unknown as HTMLElement);
    return { fit: el.dataset.fit, cols: el.props.get("--wcols") };
  };
  it("8 tiles, the English link (175 px) in 759 px: 4 + 4", () => {
    expect(fit(grid(8, 174.6))).toEqual({ fit: "cols", cols: "4" });
  });
  it("8 tiles, the German link (212 px): 3 + 3 + 2, the link whole", () => {
    expect(fit(grid(8, 212))).toEqual({ fit: "cols", cols: "3" });
  });
  it("no link: the tiles' own minimum (156 px), rows even (7 → 4 + 3)", () => {
    expect(fit(grid(7, null))).toEqual({ fit: "cols", cols: "4" });
  });
  it("hidden tiles don't count (6 shown → 3 + 3)", () => {
    expect(fit(grid(6, null, { hidden: 2 }))).toEqual({ fit: "cols", cols: "3" });
  });
  it("one tile left over (19 in at most 3 columns): it takes the whole last row", () => {
    const el = grid(19, 212);
    expect(fit(el)).toEqual({ fit: "cols", cols: "3" });
    expect(el.dataset.last).toBe("whole");
    const even = grid(8, 212);
    fit(even);
    expect(even.dataset.last).toBeUndefined();
  });
  it("a single tile keeps its own width", () => {
    const el = grid(1, null, { cls: "one" });
    el.dataset.fit = "cols";
    el.props.set("--wcols", "2");
    expect(fit(el)).toEqual({ fit: undefined, cols: undefined });
  });
});
