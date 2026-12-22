import { css } from "lit";

/**
 * 0.7.1 QA (owner: straight, never a ragged wrap): Home health's tiles in balanced rows (8 → 4 + 4, not 5 + 3 or
 * 3 + 3 + 2 where 4 fit; 7 → 4 + 3; 6 → 3 + 3), every column wide enough for the line that must stay whole (Device
 * health's "11 batteries · see all" under its name). The grid says so with data-fit="cols" and --wcols; until it is
 * measured (or without script) its columns fill as the CSS can (auto-fill, --wmin each). A single tile (".one")
 * keeps its own width.
 */
export class TidyGrid {
  private _el: HTMLElement | null = null;
  private _ro: ResizeObserver | null = null;
  private _frame = 0;

  /** Watches `el` (Home health's grid; null when the panel has none). Call after every render. */
  attach(el: HTMLElement | null): void {
    if (el !== this._el) {
      this.detach();
      this._el = el;
      if (el && typeof ResizeObserver !== "undefined") {
        this._ro = new ResizeObserver(() => this._schedule());
        this._ro.observe(el);
      }
    }
    // Its tiles or their words may have changed (a watch added, "2 batteries" → "11 batteries", the language).
    this._schedule();
  }

  detach(): void {
    this._ro?.disconnect();
    this._ro = null;
    this._el = null;
    if (this._frame && typeof cancelAnimationFrame !== "undefined") cancelAnimationFrame(this._frame);
    this._frame = 0;
  }

  // In the next frame: never inside the observer's own callback (a change of height there loops).
  private _schedule(): void {
    if (typeof requestAnimationFrame === "undefined") return;
    if (this._frame) cancelAnimationFrame(this._frame);
    this._frame = requestAnimationFrame(() => {
      this._frame = 0;
      if (this._el?.isConnected) fitGrid(this._el);
    });
  }
}

/** Lays `el` out once (see TidyGrid). */
export function fitGrid(el: HTMLElement): void {
  delete el.dataset.link;
  delete el.dataset.last;
  if (el.classList.contains("one")) {
    delete el.dataset.fit;
    el.style.removeProperty("--wcols");
    return;
  }
  const cells = [...el.children].filter((c): c is HTMLElement => c instanceof HTMLElement && c.getClientRects().length > 0);
  const cs = getComputedStyle(el);
  const gap = parseFloat(cs.columnGap) || 0;
  const room = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  const min = parseFloat(cs.getPropertyValue("--wmin")) || 0;
  // Each line that must stay whole at its one-line width, and its width starting under the icon (its indent under
  // the name saved: the same padding on both sides).
  el.dataset.fit = "measure";
  let whole = 0;
  let tight = 0;
  for (const l of el.querySelectorAll<HTMLElement>(".wlink")) {
    const w = Math.ceil(l.getBoundingClientRect().width);
    const ls = getComputedStyle(l);
    whole = Math.max(whole, w);
    tight = Math.max(tight, w - (parseFloat(ls.paddingLeft) || 0) + (parseFloat(ls.paddingRight) || 0));
  }
  const fit = gridFit(room, gap, min, whole, tight);
  const cols = balancedColumns(cells.length, fit.most);
  el.dataset.fit = "cols";
  if (fit.tight) el.dataset.link = "tight";
  // One tile left over (19 in 3 columns: no count of columns that fit avoids it): it takes the whole last row, as
  // a KPI tile does, never one alone under full rows.
  if (cols > 1 && cells.length % cols === 1) el.dataset.last = "whole";
  el.style.setProperty("--wcols", String(cols));
}

/**
 * At most how many columns: as many as hold the tiles (`min` px) and the line that must stay whole (`whole` px).
 * Never one column because of that line where the tiles fit two: it then starts under the icon (`tight` px), and if
 * even that is too wide, it wraps between its parts as before.
 */
export function gridFit(room: number, gap: number, min: number, whole: number, tight: number): { most: number; tight: boolean } {
  const tiles = fitColumns(room, min, gap);
  const most = fitColumns(room, Math.max(min, whole), gap);
  if (most >= 2 || tiles < 2) return { most, tight: false };
  return { most: 2, tight: fitColumns(room, Math.max(min, tight), gap) >= 2 };
}

/** How many columns of at least `min` px fit in `room` px with `gap` px between them (one at least). */
export function fitColumns(room: number, min: number, gap: number): number {
  return Math.max(1, Math.floor((room + gap + 0.5) / (min + gap)));
}

/**
 * The columns for `count` tiles when at most `most` fit: as few rows as `most` allows, and no more columns than
 * those rows need, so the rows are even (8 in at most 5 → 4 + 4; 7 → 4 + 3; 6 in at most 4 → 3 + 3).
 */
export function balancedColumns(count: number, most: number): number {
  if (count <= 1) return 1;
  const cap = Math.max(1, Math.min(count, most));
  // As few rows as the columns allow, then one more row at a time until no row is short by more than one (0.7.5,
  // Home health across the whole width: 19 in at most 7 → 5 + 5 + 5 + 4, never 7 + 7 + 5), or one tile is left over
  // (it takes the whole last row).
  for (let rows = Math.ceil(count / cap); rows <= count; rows++) {
    const cols = Math.ceil(count / rows);
    if (cols * rows - count <= 1 || count % cols === 1) return cols;
  }
  return 1;
}

/** The grid's measured layout (the auto-fill columns are its CSS's own, in panel-styles). */
export const tidyGridStyles = css`
  .wgrid[data-fit="cols"]:not(.one) {
    grid-template-columns: repeat(var(--wcols, 1), minmax(0, 1fr));
  }
  .wgrid[data-fit="measure"] .wlink {
    width: max-content;
    white-space: nowrap;
  }
  .wgrid[data-fit="cols"][data-last="whole"]:not(.one) > :last-child {
    grid-column: 1 / -1;
  }
  /* Two columns only so: the line starts under the icon, as its right side ends (see gridFit). */
  .wgrid[data-link="tight"] .wlink {
    padding-left: 10px;
  }
`;
