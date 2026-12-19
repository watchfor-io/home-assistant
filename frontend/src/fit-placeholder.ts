/*
 * A search field's placeholder, never cut off (0.7): the long one ("Search monitors, servers, watches, devices…") when
 * it fits the field, else a short one ("Search…"). Measured with the field's own font against its content box, again
 * whenever the field changes size (a narrow phone, a column, a resized window). Used by the panel and the card.
 */

import { noChange } from "lit";
import { AsyncDirective, directive, PartType, type ElementPart, type PartInfo } from "lit/async-directive.js";

/** The short placeholder per language (its base language, else English). */
const SHORT: Record<string, string> = {
  en: "Search…",
  lt: "Ieškoti…",
  de: "Suchen…",
  nl: "Zoeken…",
  fr: "Rechercher…",
  pl: "Szukaj…",
  es: "Buscar…",
  pt: "Procurar…",
  "pt-BR": "Pesquisar…",
};

export const SHORT_PLACEHOLDER_LANGS = Object.keys(SHORT);

export function shortPlaceholder(language: string | undefined): string {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(SHORT).find((k) => k.toLowerCase() === code);
  return SHORT[exact ?? code.split("-")[0] ?? "en"] ?? SHORT.en!;
}

let canvas: HTMLCanvasElement | null = null;

/** Whether `text` fits the input's content box in its font (true while it isn't laid out: measured again then). */
export function placeholderFits(input: HTMLInputElement, text: string): boolean {
  const cs = getComputedStyle(input);
  const width = input.clientWidth - (parseFloat(cs.paddingLeft) || 0) - (parseFloat(cs.paddingRight) || 0);
  if (!(width > 0)) return true;
  canvas ??= document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  if (!ctx) return true;
  ctx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
  // A pixel or two of slack: the field's own rounding.
  return ctx.measureText(text).width <= width - 2;
}

class FitPlaceholder extends AsyncDirective {
  private input: HTMLInputElement | null = null;
  private long = "";
  private short = "";
  private observer: ResizeObserver | null = null;

  constructor(part: PartInfo) {
    super(part);
    if (part.type !== PartType.ELEMENT) throw new Error("fitPlaceholder goes on an <input>");
  }

  render(_long: string, _short: string): unknown {
    return noChange;
  }

  override update(part: ElementPart, [long, short]: [string, string]): unknown {
    this.input = part.element as HTMLInputElement;
    this.long = long;
    this.short = short;
    this.observe();
    this.fit();
    return noChange;
  }

  private observe(): void {
    if (this.observer || !this.input || typeof ResizeObserver === "undefined") return;
    this.observer = new ResizeObserver(() => this.fit());
    this.observer.observe(this.input);
  }

  private fit(): void {
    const input = this.input;
    if (!input) return;
    const text = placeholderFits(input, this.long) ? this.long : this.short;
    if (input.placeholder !== text) input.placeholder = text;
  }

  protected override disconnected(): void {
    this.observer?.disconnect();
    this.observer = null;
  }

  protected override reconnected(): void {
    this.observe();
    this.fit();
  }
}

/** `<input ${fitPlaceholder(long, short)}>`: the long placeholder when it fits, else the short one. */
export const fitPlaceholder = directive(FitPlaceholder);
