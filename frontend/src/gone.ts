/*
 * Sensors a watch names that left Home Assistant (integration 0.5.0): what happened, in plain words, and the same three
 * fixes everywhere — Replace… (the best match first, one click), Remove from this watch, Wait for a sensor. Also a watch
 * that waits for a sensor, sensors turned off and sensors that can't report.
 * Administrators get the buttons; everyone gets the explanation.
 */

import { css, html, LitElement, nothing, type TemplateResult } from "lit";
import { goneStrings, type GoneStrings } from "./gone-i18n";
import { languageOf, navigate, toast } from "./ha";
import { cantCheckStrings } from "./cant-check-i18n";
import { clockTime } from "./format";
import { icon, ICONS } from "./icons";
import { baseStyles } from "./styles";
import type { HomeAssistant, WfCandidate, WfGoneSensor, WfWatch } from "./types";

type Action = "replace" | "remove" | "wait";

/** Whether a watch has anything for this element to show. */
export function hasGoneFacts(w: WfWatch): boolean {
  return !!(w.sensors_gone?.length || w.waiting || w.sensors_off?.length || w.cant_report?.length || w.cant_check?.length);
}

/**
 * "Kitchen leak isn't running…" lines: one per integration that keeps sensors from reporting. 0.7.2 QA final: a sensor
 * the can't-check line already names with its cause ("… is unavailable since 07:01: Zigbee2MQTT isn't running") isn't
 * counted here again (one cause, said once).
 */
export function cantReportLines(w: WfWatch, g: GoneStrings): string[] {
  const said = new Set((w.cant_check ?? []).filter((x) => !!x.cause).map((x) => x.entity_id));
  const by = new Map<string, { n: number; off: boolean }>();
  for (const x of w.cant_report ?? []) {
    if (!x.integration || said.has(x.entity_id)) continue;
    const key = `${x.integration}|${x.turned_off ? 1 : 0}`;
    const cur = by.get(key) ?? { n: 0, off: !!x.turned_off };
    by.set(key, { n: cur.n + 1, off: cur.off });
  }
  return [...by].map(([key, v]) => (v.off ? g.cantReportOff(key.split("|")[0]!, v.n) : g.cantReport(key.split("|")[0]!, v.n)));
}

/** Where "Settings › Repairs" goes: the watch's own repair when the integration names one, else the list. */
export function repairsPath(w: Pick<WfWatch, "fix_url">): string {
  const url = w.fix_url ?? "";
  return url.startsWith("/config/") ? url : "/config/repairs";
}

export class WatchforGone extends LitElement {
  static override properties = {
    hass: { attribute: false },
    entryId: { attribute: false },
    watch: { attribute: false },
    compact: { type: Boolean },
    _busy: { state: true },
    _picking: { state: true },
    _candidates: { state: true },
    _all: { state: true },
    _done: { state: true },
  };
  declare hass: HomeAssistant | undefined;
  declare entryId: string | null;
  declare watch: WfWatch | undefined;
  declare compact: boolean;
  declare _busy: string;
  /** The gone sensor whose replacement is being picked. */
  declare _picking: string;
  declare _candidates: WfCandidate[] | null;
  declare _all: boolean;
  declare _done: string;

  constructor() {
    super();
    this.entryId = null;
    this.compact = false;
    this._busy = "";
    this._picking = "";
    this._candidates = null;
    this._all = false;
    this._done = "";
  }

  private get _g(): GoneStrings {
    return goneStrings(this.hass?.locale?.language ?? this.hass?.language);
  }

  private get _admin(): boolean {
    return !!this.hass?.user?.is_admin;
  }

  private _msg(extra: Record<string, unknown>): Record<string, unknown> {
    return { ...(this.entryId ? { entry_id: this.entryId } : {}), watch: this.watch?.id ?? "", ...extra };
  }

  private async _fix(entityId: string, action: Action, replacement?: string): Promise<void> {
    if (!this.hass || this._busy) return;
    this._busy = `${action}:${entityId}`;
    try {
      await this.hass.callWS(
        this._msg({ type: "watchfor/sensors/fix", entity_id: entityId, action, ...(replacement ? { replacement } : {}) }),
      );
      this._done = entityId;
      this._picking = "";
      toast(this, this._g.saved);
    } catch (err) {
      toast(this, `${this._g.failed}: ${(err as { message?: string })?.message ?? ""}`.trim());
    } finally {
      this._busy = "";
    }
  }

  /**
   * "Choose sensors" from Ignored & paused (0.6.5): open the picker for the first sensor this watch waits for (or
   * the first one gone) and bring it into view, instead of the top of the dialog.
   */
  async pickFirst(): Promise<boolean> {
    const w = this.watch;
    // 0.7: or the first sensor of a watch that can't check (its sensors unavailable).
    const first = w?.waiting_for?.[0]?.entity_id ?? w?.sensors_gone?.[0]?.entity_id ?? w?.cant_check?.[0]?.entity_id;
    if (!first || !this._admin) return false;
    if (this._picking !== first) void this._pick(first);
    await this.updateComplete;
    const box = this.renderRoot.querySelector<HTMLElement>(".pick");
    box?.scrollIntoView({ block: "nearest" });
    box?.querySelector<HTMLElement>("button")?.focus();
    return !!box;
  }

  private async _pick(entityId: string, all = false): Promise<void> {
    if (!this.hass) return;
    this._picking = entityId;
    this._all = all;
    this._candidates = null;
    try {
      const res = await this.hass.callWS<{ candidates: WfCandidate[] }>(
        this._msg({ type: "watchfor/sensors/candidates", entity_id: entityId, ...(all ? { limit: 50 } : {}) }),
      );
      if (this._picking === entityId) this._candidates = res.candidates ?? [];
    } catch {
      if (this._picking === entityId) this._candidates = [];
    }
  }

  private _picker(entityId: string, name: string): TemplateResult {
    const g = this._g;
    const list = this._candidates;
    return html`<div class="pick" role="group" aria-label=${g.pickTitle(name)}>
      <div class="pt">${g.pickTitle(name)}</div>
      ${list === null
        ? html`<div class="note">…</div>`
        : list.length
          ? html`<ul class="cands">${list.map(
              (c) => html`<li><button class="cand" ?disabled=${!!this._busy} @click=${() => this._fix(entityId, "replace", c.entity_id)}>
                <span class="cn">${c.name}</span><span class="ci">${c.entity_id}</span>
                ${c.strong ? html`<span class="chip tone-success">${icon(ICONS.check)}</span>` : nothing}
              </button></li>`,
            )}</ul>`
          : html`<div class="note">${g.pickNone}</div>`}
      <div class="acts">
        ${!this._all && list?.length ? html`<button class="btn text sm" @click=${() => this._pick(entityId, true)}>${g.showAll}</button>` : nothing}
        <button class="btn text sm" @click=${() => ((this._picking = ""), (this._candidates = null))}>${g.cancel}</button>
      </div>
    </div>`;
  }

  private _goneRow(s: WfGoneSensor): TemplateResult {
    const g = this._g;
    const sugg = s.suggestion ?? null;
    const busy = !!this._busy;
    const done = this._done === s.entity_id;
    return html`<li class="row">
      <div class="head">${icon(ICONS.warning)}<span class="n">${s.name}</span><span class="s">${g.notInHa}</span></div>
      <div class="note">${g.goneLine(s.name)}${s.safety === "leak" || s.safety === "smoke" ? html` <strong>${g.unprotected[s.safety]}</strong>` : nothing}</div>
      ${sugg && this._admin && !done
        ? html`<div class="sugg">
            <span>${sugg.strong ? g.goneSame(s.name, sugg.name) : g.goneMaybe(sugg.name)}</span>
            <button class="btn sm" ?disabled=${busy} @click=${() => this._fix(s.entity_id, "replace", sugg.entity_id)}>${icon(ICONS.check)}${g.use}</button>
          </div>`
        : nothing}
      ${this._admin && !done
        ? html`<div class="acts">
            <button class="btn outline sm" ?disabled=${busy} aria-expanded=${this._picking === s.entity_id ? "true" : "false"}
              @click=${() => (this._picking === s.entity_id ? (this._picking = "") : this._pick(s.entity_id))}>${g.replace}</button>
            <button class="btn text sm" ?disabled=${busy} @click=${() => this._fix(s.entity_id, "remove")}>${g.remove}</button>
            <button class="btn text sm" ?disabled=${busy} @click=${() => this._fix(s.entity_id, "wait")}>${g.wait}</button>
          </div>`
        : nothing}
      ${done ? html`<div class="note ok">${icon(ICONS.check)}${g.saved}</div>` : nothing}
      ${this._picking === s.entity_id ? this._picker(s.entity_id, s.name) : nothing}
    </li>`;
  }

  protected override render(): TemplateResult | typeof nothing {
    const w = this.watch;
    if (!w || !hasGoneFacts(w)) return nothing;
    const g = this._g;
    const gone = w.sensors_gone ?? [];
    const waitingFor = w.waiting_for ?? [];
    const lines = cantReportLines(w, g);
    return html`<div class="gone ${this.compact ? "compact" : ""}">
      ${w.waiting
        ? html`<div class="box tone-neutral">${icon(ICONS.pending)}<div class="grow">
            <div class="bt">${g.waitingTitle}</div>
            <div class="note">${g.waitingBody}</div>
            ${waitingFor.length ? html`<div class="note">${g.waitingFor(waitingFor.map((x) => x.name).join(", "))}</div>` : nothing}
            ${this._admin && waitingFor[0]
              ? html`<div class="acts"><button class="btn outline sm" ?disabled=${!!this._busy}
                  @click=${() => (this._picking === waitingFor[0]!.entity_id ? (this._picking = "") : this._pick(waitingFor[0]!.entity_id))}>${g.pickSensor}</button></div>
                  ${this._picking === waitingFor[0].entity_id ? this._picker(waitingFor[0].entity_id, waitingFor[0].name) : nothing}`
              : nothing}
          </div></div>`
        : nothing}
      ${gone.length ? html`<ul class="rows">${gone.map((s) => this._goneRow(s))}</ul>` : nothing}
      ${(w.sensors_off ?? []).map(
        (x) => html`<div class="box tone-neutral">${icon(ICONS.hide)}<div class="grow">
          <div class="bt">${x.name}</div><div class="note">${g.turnedOff}</div>
          ${this._admin
            ? html`<div class="acts"><button class="btn text sm" ?disabled=${!!this._busy} @click=${() => this._fix(x.entity_id, "remove")}>${g.stopWatching}</button></div>`
            : nothing}
        </div></div>`,
      )}
      ${lines.map((l) => html`<div class="box tone-warning">${icon(ICONS.devices)}<div class="note">${l}</div></div>`)}
      ${(w.cant_check ?? []).map((x) => {
        // 0.7: a sensor that can't report while the watch can't check: since when, and another sensor in its place.
        const time = clockTime(x.since ?? null, this.hass?.locale) ?? "";
        const cs = cantCheckStrings(languageOf(this.hass));
        // 0.7.2 QA: its integration keeps it from reporting (Zigbee2MQTT not running): named, and no "Replace…".
        return html`<div class="box tone-warning">${icon("mdi:access-point-network-off")}<div class="grow">
          <div class="note">${x.cause ? cs.sensorSinceCause(x.name, time, x.cause) : cs.sensorSince(x.name, time)}</div>
          ${this._admin && !x.cause
            ? html`<div class="acts"><button class="btn outline sm" ?disabled=${!!this._busy} aria-expanded=${this._picking === x.entity_id ? "true" : "false"}
                @click=${() => (this._picking === x.entity_id ? (this._picking = "") : this._pick(x.entity_id))}>${g.replace}</button></div>
                ${this._picking === x.entity_id ? this._picker(x.entity_id, x.name) : nothing}`
            : nothing}
        </div></div>`;
      })}
      ${gone.length && !this.compact
        ? html`<a class="note hint" href=${repairsPath(w)} @click=${(ev: Event) => {
            ev.preventDefault();
            this.dispatchEvent(new CustomEvent("watchfor-leave", { bubbles: true, composed: true }));
            navigate(repairsPath(w));
          }}>${g.repairsHint}</a>`
        : nothing}
    </div>`;
  }

  static override styles = [
    baseStyles,
    css`
      :host {
        display: block;
      }
      .gone {
        display: grid;
        gap: 10px;
        margin-top: 8px;
      }
      .rows {
        list-style: none;
        margin: 0;
        padding: 0;
        display: grid;
        gap: 10px;
      }
      .row {
        display: grid;
        gap: 6px;
        padding: 10px 12px;
        border-radius: 12px;
        background: color-mix(in srgb, var(--wf-warn) 8%, transparent);
        box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--wf-warn) 28%, transparent);
      }
      .head {
        display: flex;
        align-items: center;
        gap: 8px;
        min-width: 0;
      }
      .head .icon {
        color: var(--wf-warn);
        flex: none;
      }
      .n {
        font-weight: var(--wf-fw-medium);
        overflow-wrap: anywhere;
      }
      .s {
        margin-inline-start: auto;
        color: var(--secondary-text-color);
        font-size: var(--wf-fs-s);
        white-space: nowrap;
      }
      .note {
        color: var(--secondary-text-color);
        font-size: var(--wf-fs-s);
        line-height: 1.45;
      }
      .note strong {
        color: var(--primary-text-color);
        font-weight: var(--wf-fw-medium);
      }
      .note.ok {
        display: flex;
        align-items: center;
        gap: 6px;
        color: var(--wf-ok);
      }
      a.note.hint {
        display: block;
        color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
        text-decoration: underline;
        text-underline-offset: 2px;
      }
      .note.hint {
        font-style: italic;
      }
      .sugg {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px 12px;
        font-size: var(--wf-fs-s);
      }
      .sugg span {
        flex: 1 1 180px;
      }
      .acts {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
      }
      .btn.sm {
        min-height: 28px;
        padding: 0 12px;
      }
      .btn:focus {
        outline: none;
      }
      .btn:focus-visible,
      .cand:focus-visible {
        outline: 2px solid var(--wf-primary);
        outline-offset: 2px;
      }
      .box {
        display: flex;
        gap: 10px;
        align-items: flex-start;
        padding: 10px 12px;
        border-radius: 12px;
        background: color-mix(in srgb, var(--tone, var(--secondary-text-color)) 7%, transparent);
      }
      .box > .icon {
        color: var(--tone, var(--secondary-text-color));
        flex: none;
        margin-top: 1px;
      }
      .bt {
        font-weight: var(--wf-fw-medium);
      }
      .grow {
        flex: 1;
        min-width: 0;
        display: grid;
        gap: 6px;
      }
      .pick {
        display: grid;
        gap: 6px;
        padding: 8px;
        border-radius: 10px;
        background: var(--card-background-color, var(--ha-card-background, #fff));
        box-shadow: inset 0 0 0 1px var(--divider-color, rgba(0, 0, 0, 0.12));
      }
      .pt {
        font-size: var(--wf-fs-s);
        font-weight: var(--wf-fw-medium);
      }
      .cands {
        list-style: none;
        margin: 0;
        padding: 0;
        display: grid;
        gap: 2px;
        max-height: 240px;
        overflow: auto;
      }
      .cand {
        width: 100%;
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 6px 8px;
        border: 0;
        border-radius: 8px;
        background: transparent;
        color: inherit;
        font: inherit;
        text-align: start;
        cursor: pointer;
      }
      .cand:hover {
        background: color-mix(in srgb, var(--wf-primary) 8%, transparent);
      }
      .cand:focus {
        outline: none;
      }
      .cn {
        font-weight: var(--wf-fw-medium);
      }
      .ci {
        color: var(--secondary-text-color);
        font-size: var(--wf-fs-s);
        overflow-wrap: anywhere;
        flex: 1;
      }
      .compact .row {
        padding: 8px 10px;
      }
    `,
  ];
}

