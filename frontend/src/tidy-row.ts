import { css } from "lit";

/**
 * 0.7.1 (owner: never a ragged wrap): a dialog's row of buttons stays on one line while it fits; else its buttons go
 * in whole rows of equal width, never one alone on its last line ("Open in WatchFor" under four others). The row
 * says which with data-fit="line" | "rows" (and --cols); a note in it takes a row of its own, a spacer goes away.
 */
export class TidyRow {
  private _el: HTMLElement | null = null;
  private _ro: ResizeObserver | null = null;
  private _frame = 0;

  /** Watches `el` (the dialog's footer; null when it has none). Call after every render. */
  attach(el: HTMLElement | null): void {
    if (el !== this._el) {
      this.detach();
      this._el = el;
      if (el && typeof ResizeObserver !== "undefined") {
        this._ro = new ResizeObserver(() => this._schedule());
        this._ro.observe(el);
      }
    }
    // Its texts may have changed ("Pause" / "Resume", "Checking…").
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
      if (this._el?.isConnected) fitRow(this._el);
    });
  }
}

/** Lays `el` out once: one line when everything fits at its own width, else whole rows (see TidyRow). */
export function fitRow(el: HTMLElement): void {
  el.dataset.fit = "measure";
  // A spacer has no width of its own, but a gap on each side like any item.
  const shown = [...el.children].filter((c): c is HTMLElement => c instanceof HTMLElement && c.getClientRects().length > 0);
  const kids = shown.filter((c) => !c.classList.contains("spacer"));
  const buttons = kids.filter((c) => !c.classList.contains("access-note"));
  const cs = getComputedStyle(el);
  const gap = parseFloat(cs.columnGap) || 0;
  const room = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  const widths = kids.map((c) => c.getBoundingClientRect().width);
  const total = widths.reduce((a, w) => a + w, 0) + gap * Math.max(0, shown.length - 1);
  if (total <= room + 0.5 || buttons.length < 2) {
    el.dataset.fit = "line";
    el.style.removeProperty("--cols");
    el.style.removeProperty("--tidy-gap");
    return;
  }
  const widest = Math.max(...buttons.map((c) => c.getBoundingClientRect().width));
  el.dataset.fit = "rows";
  el.style.setProperty("--cols", String(rowColumns(buttons.length, room, widest, gap)));
  el.style.setProperty("--tidy-gap", `${gap}px`);
}

/**
 * How many equal columns `count` buttons take in `room` px when the widest is `widest` px: as many as fit, but never
 * one alone on the last row (4 → 2 + 2, 5 → 3 + 2, 3 → one a row).
 */
export function rowColumns(count: number, room: number, widest: number, gap: number): number {
  let cols = Math.max(1, Math.min(count, Math.floor((room + gap) / (widest + gap))));
  while (cols > 1 && count % cols === 1) cols--;
  return cols;
}

/**
 * The row's two layouts (its own gap and padding stay). In rows, every item's basis is its border box: a link styled
 * as a button ("Open in WatchFor", an <a>) is content-box by default, so its padding came on top of its column and it
 * fell to a row of its own (QA 0.7.1: 3 + 2 + 1). Basis and gap are the same sums rowColumns made, so `--cols` items
 * fill a line and one more never fits.
 */
export const tidyRowStyles = css`
  [data-fit="measure"] {
    flex-wrap: nowrap !important;
  }
  [data-fit="measure"] > * {
    flex: none !important;
  }
  [data-fit="rows"] > .spacer {
    display: none;
  }
  [data-fit="rows"] > * {
    box-sizing: border-box;
    margin-inline: 0;
  }
  [data-fit="rows"] > .access-note {
    flex-basis: 100%;
    order: -1;
  }
  /* Equal columns; the last row's buttons share its width (each row whole). */
  [data-fit="rows"] > :not(.spacer):not(.access-note) {
    flex: 1 1 calc((100% - (var(--cols, 1) - 1) * var(--tidy-gap, 8px)) / var(--cols, 1) - 0.5px);
    min-width: 0;
  }
`;
