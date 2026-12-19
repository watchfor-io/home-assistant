/*
 * A failing integration in a watch's list (0.6.5), the same in Needs attention and the watch's dialog:
 *
 *   [puzzle]  Hue Bridge · Philips Hue                               since 18:52   [Open device] [Ignore ▾]
 *             Failed to set up — it won't retry by itself.
 *             HA says: Error communicating with the bridge at …            (one muted line; tap shows all)
 *
 * In a watch's dialog (``whole``, 0.7.1) Home Assistant's words show whole, wrapped: the dialog is where to read them.
 *
 * One primary action (open what fails: its device when there is exactly one, else the integration's entry), the
 * rest in the Ignore menu. The name opens the same place for a mouse; the keyboard has the button. Home Assistant's
 * words stay in Home Assistant (they never go to WatchFor).
 */

import { css, html, LitElement, nothing, type TemplateResult } from "lit";
import type { GoneStrings } from "./gone-i18n";
import { sinceLabel, type DetailItem } from "./groups";
import { navigate } from "./ha";
import type { Strings } from "./i18n";
import { icon, ICONS } from "./icons";
import { entryLabel, type IgnoreContext } from "./ignore";
import { baseStyles } from "./styles";
import type { HomeAssistant } from "./types";

/** Where "Open device" goes: its one device, else the integration with this entry picked. */
export function entryTarget(x: Pick<DetailItem, "entryId" | "integration" | "deviceIds">): { path: string; device: boolean } | null {
  const devices = x.deviceIds ?? [];
  if (devices.length === 1) return { path: `/config/devices/device/${encodeURIComponent(devices[0]!)}`, device: true };
  if (!x.integration) return null;
  const hash = x.entryId ? `#config_entry=${encodeURIComponent(x.entryId)}` : "";
  return { path: `/config/integrations/integration/${encodeURIComponent(x.integration)}${hash}`, device: false };
}

/** The plain-words state ("Can't connect — the device seems off. …"); never Home Assistant's own state names. */
export function entryStateText(state: string | null | undefined, g: GoneStrings): string {
  const known = g.entryState as Record<string, string>;
  return (state && known[state]) || known.setup_error!;
}

export class WatchforEntryRow extends LitElement {
  static override properties = {
    hass: { attribute: false },
    entryId: { attribute: false },
    watchKey: { attribute: false },
    item: { attribute: false },
    index: { attribute: false },
    ctx: { attribute: false },
    t: { attribute: false },
    g: { attribute: false },
    now: { attribute: false },
    lang: { attribute: false },
    h12: { attribute: false },
    leave: { attribute: false },
    whole: { attribute: false },
    _full: { state: true },
  };
  declare hass: HomeAssistant | undefined;
  /** WatchFor's own config entry (the settings command's target). */
  declare entryId: string | null;
  declare watchKey: string;
  declare item: DetailItem | undefined;
  declare index: number;
  declare ctx: IgnoreContext | undefined;
  declare t: Strings | undefined;
  declare g: GoneStrings | undefined;
  declare now: number;
  declare lang: string;
  declare h12: boolean | undefined;
  /** Called before leaving the panel (a dialog closes first). */
  declare leave: (() => void) | undefined;
  /** Home Assistant's words whole (a watch's dialog), not one line with a tap for the rest (Needs attention). */
  declare whole: boolean;
  declare _full: boolean;

  constructor() {
    super();
    this.entryId = null;
    this.watchKey = "";
    this.index = 0;
    this.now = Date.now();
    this.lang = "en";
    this.whole = false;
    this._full = false;
  }

  private _go = (ev: Event): void => {
    const target = this.item ? entryTarget(this.item) : null;
    if (!target) return;
    ev.preventDefault();
    this.leave?.();
    navigate(target.path);
  };

  protected override render(): TemplateResult | typeof nothing {
    const { item: x, t, g } = this;
    if (!x || !t || !g) return nothing;
    const name = entryLabel(x);
    // Home Assistant's device and integration pages are for administrators (like the device lines' links).
    const target = this.ctx?.admin ? entryTarget(x) : null;
    const when = sinceLabel(x.sinceMs, this.now, t, this.lang, this.h12);
    const open = target ? (target.device ? g.openDevice : g.openIntegration) : null;
    return html`<span class="ic">${icon(ICONS.puzzle)}</span>
      <span class="txt">
        ${target
          ? html`<a class="nm" href=${target.path} tabindex="-1" @click=${this._go}>${name}</a>`
          : html`<span class="nm">${name}</span>`}
        <span class="why">${entryStateText(x.entryState, g)}</span>
        ${x.detail
          ? this.whole
            ? html`<span class="ha full">${g.haSays(x.detail)}</span>`
            : html`<button type="button" class="ha ${this._full ? "full" : ""}" title=${x.detail} aria-expanded=${this._full ? "true" : "false"}
                @click=${() => (this._full = !this._full)}>${g.haSays(x.detail)}</button>`
          : nothing}
      </span>
      ${when ? html`<span class="s">${when}</span>` : nothing}
      <span class="acts">
        ${target && open
          ? html`<a class="btn outline sm" href=${target.path} @click=${this._go} aria-label=${`${open}${t.colon}${name}`}>${open}</a>`
          : nothing}
        ${this.ctx?.admin
          ? html`<watchfor-ignore .hass=${this.hass} .entryId=${this.entryId} .watchKey=${this.watchKey} .item=${x} .index=${this.index}
              .ctx=${this.ctx} .t=${t} .g=${g}></watchfor-ignore>`
          : nothing}
      </span>`;
  }

  static override styles = [
    baseStyles,
    css`
      :host {
        display: grid;
        grid-template-columns: 18px minmax(0, 1fr) auto auto;
        align-items: start;
        column-gap: 10px;
        width: 100%;
        font-size: var(--wf-fs-s);
      }
      .ic {
        display: flex;
        padding-top: 1px;
      }
      .ic .icon {
        width: 16px;
        height: 16px;
        color: var(--wf-text2);
      }
      .txt {
        display: flex;
        flex-direction: column;
        gap: 2px;
        min-width: 0;
      }
      .nm {
        color: var(--wf-text);
        font-weight: 500;
        text-decoration: none;
        overflow-wrap: anywhere;
      }
      a.nm:hover {
        text-decoration: underline;
      }
      .why {
        color: var(--wf-text);
      }
      /* Home Assistant's own words: muted, one line; a tap shows them all. */
      .ha {
        display: block;
        max-width: 100%;
        padding: 0;
        border: 0;
        background: none;
        color: var(--wf-text2);
        font: inherit;
        text-align: left;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        cursor: pointer;
      }
      .ha.full {
        white-space: normal;
        overflow-wrap: anywhere;
      }
      span.ha {
        cursor: auto;
      }
      .ha:focus-visible {
        outline: 2px solid var(--wf-focus, var(--primary-color));
        outline-offset: 2px;
        border-radius: 4px;
      }
      .s {
        color: var(--wf-text2);
        white-space: nowrap;
        padding-top: 1px;
      }
      .acts {
        display: inline-flex;
        align-items: center;
        gap: 4px;
      }
      .btn.sm {
        min-height: 28px;
        padding: 0 12px;
      }
      /* Narrow: the actions go under the words, on the right; "since" stays at the top. */
      @media (max-width: 600px) {
        :host {
          grid-template-columns: 18px minmax(0, 1fr) auto;
          row-gap: 6px;
        }
        .acts {
          grid-column: 2 / span 2;
          justify-content: flex-end;
        }
      }
    `,
  ];
}
