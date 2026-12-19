import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { fitRow, rowColumns, tidyRowStyles } from "../src/tidy-row";

// 0.7.1 (owner: never a ragged wrap): a dialog's buttons in whole rows of equal width, never one alone on the last.
describe("rowColumns", () => {
  it("as many columns as fit", () => {
    expect(rowColumns(6, 600, 180, 8)).toBe(3);
    expect(rowColumns(2, 600, 180, 8)).toBe(2);
  });
  it("never one alone on the last row", () => {
    // 5 in 4 columns would leave one: 3 + 2.
    expect(rowColumns(5, 780, 185, 8)).toBe(3);
    // 4 in 3 columns would leave one: 2 + 2.
    expect(rowColumns(4, 600, 180, 8)).toBe(2);
    // 3 in 2 columns would leave one: one a row.
    expect(rowColumns(3, 400, 185, 8)).toBe(1);
  });
  it("one a row when even two don't fit", () => {
    expect(rowColumns(5, 358, 185, 8)).toBe(1);
  });
  it("never more columns than buttons, never fewer than one", () => {
    expect(rowColumns(2, 2000, 100, 8)).toBe(2);
    expect(rowColumns(3, 50, 185, 8)).toBe(1);
  });
});

// QA 0.7.1: a monitor's dialog at 1440 laid out 3 + 2 + 1 ("Open in WatchFor" alone), a limited connection 2 + 1 + 1.
// "Open in WatchFor" is an <a>, content-box by default: its 28 px of padding came on top of its column's basis, so it
// never fitted beside the others. Below: how a flex line fills (each item takes its basis plus whatever lies outside
// it), with the basis the rows layout gives.
const basis = (room: number, cols: number, gap: number) => (room - (cols - 1) * gap) / cols - 0.5;
const lines = (outer: number[], room: number, gap: number): number[] => {
  const out: number[] = [];
  let used = -1;
  let n = 0;
  for (const w of outer) {
    if (used >= 0 && used + gap + w <= room) {
      used += gap + w;
      n++;
    } else {
      if (n) out.push(n);
      n = 1;
      used = w;
    }
  }
  if (n) out.push(n);
  return out;
};

describe("rows: whole rows, as rowColumns meant", () => {
  const room = 592; // en/1440: the footer 424–1016
  const gap = 8;
  it("every item's basis is its border box, at the row's own gap", () => {
    const text = tidyRowStyles.cssText.replace(/\s+/g, " ");
    expect(text).toMatch(/\[data-fit="rows"\] > \* \{ box-sizing: border-box; margin-inline: 0; \}/);
    expect(text).toContain("calc((100% - (var(--cols, 1) - 1) * var(--tidy-gap, 8px)) / var(--cols, 1) - 0.5px)");
  });
  it("a monitor's six buttons: 3 + 3, the link's padding inside its column", () => {
    const cols = rowColumns(6, room, 186, gap);
    expect(cols).toBe(3);
    const b = basis(room, cols, gap);
    expect(lines(Array(6).fill(b), room, gap)).toEqual([3, 3]);
    // What it was: the padding of "Open in WatchFor" (the last) outside its basis.
    expect(lines([b, b, b, b, b, b + 28], room, gap)).toEqual([3, 2, 1]);
  });
  it("a limited connection: the note on a row of its own, then 2 + 2", () => {
    const cols = rowColumns(4, room, 186, gap);
    expect(cols).toBe(2);
    const b = basis(room, cols, gap);
    expect(lines([room, ...Array(4).fill(b)], room, gap)).toEqual([1, 2, 2]);
    expect(lines([room, b, b, b, b + 28], room, gap)).toEqual([1, 2, 1, 1]);
  });
  it("never one more than --cols on a line, never one fewer", () => {
    for (let cols = 1; cols <= 6; cols++) {
      const b = basis(room, cols, gap);
      expect(cols * b + (cols - 1) * gap).toBeLessThanOrEqual(room);
      expect((cols + 1) * b + cols * gap).toBeGreaterThan(room);
    }
  });
});

// fitRow on a footer measured like the one in the report: rows of 3, at the footer's own gap.
type Box = { width: number; cls?: string; hidden?: boolean };
class FakeEl {
  dataset: Record<string, string> = {};
  readonly props = new Map<string, string>();
  style = {
    setProperty: (k: string, v: string) => this.props.set(k, v),
    removeProperty: (k: string) => this.props.delete(k),
  };
  children: FakeEl[] = [];
  clientWidth = 0;
  classList: { contains: (c: string) => boolean };
  constructor(private readonly box: Box = { width: 0 }) {
    this.classList = { contains: (c: string) => box.cls === c };
  }
  getClientRects() {
    return this.box.hidden ? [] : [{}];
  }
  getBoundingClientRect() {
    return { width: this.box.width };
  }
}

describe("fitRow", () => {
  const g = globalThis as unknown as Record<string, unknown>;
  const saved = { HTMLElement: g.HTMLElement, getComputedStyle: g.getComputedStyle };
  beforeEach(() => {
    g.HTMLElement = FakeEl;
    g.getComputedStyle = () => ({ columnGap: "8px", paddingLeft: "24px", paddingRight: "24px" });
  });
  afterEach(() => {
    g.HTMLElement = saved.HTMLElement;
    g.getComputedStyle = saved.getComputedStyle;
  });
  const footer = (boxes: Box[]) => {
    const f = new FakeEl();
    f.clientWidth = 640; // 592 inside its padding
    f.children = boxes.map((b) => new FakeEl(b));
    return f as unknown as HTMLElement;
  };
  const six: Box[] = [
    { width: 128 }, // Automate…
    { width: 160 }, // Pin to dashboard
    { width: 0, cls: "spacer" },
    { width: 118 }, // Check now
    { width: 86 }, // Pause
    { width: 186 }, // Open in Home Assistant
    { width: 158 }, // Open in WatchFor
  ];
  it("a monitor's six buttons: rows of 3 at the footer's gap", () => {
    const f = footer(six);
    fitRow(f);
    expect(f.dataset.fit).toBe("rows");
    const props = (f as unknown as FakeEl).props;
    expect(props.get("--cols")).toBe("3");
    expect(props.get("--tidy-gap")).toBe("8px");
  });
  it("a limited connection: the note apart, the four buttons 2 + 2", () => {
    const f = footer([
      { width: 128 },
      { width: 160 },
      { width: 0, cls: "spacer" },
      { width: 330, cls: "access-note" },
      { width: 186 },
      { width: 158 },
    ]);
    fitRow(f);
    expect(f.dataset.fit).toBe("rows");
    expect((f as unknown as FakeEl).props.get("--cols")).toBe("2");
  });
  it("one line when everything fits, and the row's own values go", () => {
    const f = footer([{ width: 160 }, { width: 0, cls: "spacer" }, { width: 158 }, { width: 99, hidden: true }]);
    (f as unknown as FakeEl).props.set("--cols", "3");
    (f as unknown as FakeEl).props.set("--tidy-gap", "8px");
    fitRow(f);
    expect(f.dataset.fit).toBe("line");
    expect((f as unknown as FakeEl).props.size).toBe(0);
  });
});
