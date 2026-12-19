import { describe, expect, it } from "vitest";
import { rowColumns } from "../src/tidy-row";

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
