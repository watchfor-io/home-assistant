/* <watchfor-spark>: a response-time sparkline that fetches history only while it is on screen. */

import { LitElement, css, html, nothing } from "lit";
import { downsample, historySeries, sparkline } from "./charts";
import { cachedHistory, fetchHistory, historyRefreshIn, historySupported } from "./data";
import type { HomeAssistant } from "./types";

let observer: IntersectionObserver | undefined;
function sharedObserver(): IntersectionObserver {
  if (!observer) {
    observer = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          const el = e.target as WatchforSpark;
          el.setVisible(e.isIntersecting);
        }
      },
      { rootMargin: "120px" },
    );
  }
  return observer;
}

export class WatchforSpark extends LitElement {
  static override properties = {
    monitorId: { attribute: false },
    entryId: { attribute: false },
    label: { attribute: false },
    width: { type: Number },
    height: { type: Number },
    _values: { state: true },
  };

  declare monitorId: string;
  declare entryId: string | undefined;
  declare label: string;
  declare width: number;
  declare height: number;
  declare _values: (number | null)[] | null;
  hass: HomeAssistant | undefined;
  private visible = false;

  constructor() {
    super();
    this.width = 72;
    this.height = 24;
    this.label = "";
    this._values = null;
  }

  static override styles = css`
    :host {
      display: block;
    }
    .spark {
      display: block;
      overflow: visible;
    }
    :host([fluid]) .spark {
      width: 100%;
      height: 100%;
    }
    .spark-line {
      fill: none;
      stroke: var(--spark-color, var(--primary-color, #009ac7));
      stroke-width: 1.5;
      stroke-linejoin: round;
      stroke-linecap: round;
    }
    .spark-area {
      fill: color-mix(in srgb, var(--spark-color, var(--primary-color, #009ac7)) 14%, transparent);
    }
  `;

  override connectedCallback(): void {
    super.connectedCallback();
    const series = this.monitorId ? historySeries(cachedHistory(this.monitorId, "24h")) : null;
    if (series) this._values = downsample(series, 48);
    sharedObserver().observe(this);
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    sharedObserver().unobserve(this);
    this.visible = false;
  }

  protected override willUpdate(changed: Map<PropertyKey, unknown>): void {
    if (changed.has("monitorId") && changed.get("monitorId") !== undefined) {
      // Element reused for another monitor: show that monitor's cached series (or nothing) and refresh.
      const series = historySeries(cachedHistory(this.monitorId, "24h"));
      this._values = series ? downsample(series, 48) : null;
      if (this.visible) queueMicrotask(() => this.maybeFetch());
    }
  }

  setVisible(v: boolean): void {
    this.visible = v;
    if (v) this.maybeFetch();
  }

  /** Called by the parent card on each data push; refreshes only when visible and stale. */
  poke(): void {
    if (this.visible) this.maybeFetch();
  }

  private maybeFetch(): void {
    if (!this.hass || !this.monitorId || !historySupported()) return;
    if (this._values && historyRefreshIn(this.monitorId, "24h") > 0) return;
    const id = this.monitorId;
    void fetchHistory(this.hass, id, this.entryId, "24h").then((p) => {
      if (id !== this.monitorId) return;
      const series = historySeries(p);
      if (series) this._values = downsample(series, 48);
    });
  }

  protected override render() {
    if (!this._values) return nothing;
    return html`${sparkline(this._values, this.width, this.height, this.label) ?? nothing}`;
  }
}
