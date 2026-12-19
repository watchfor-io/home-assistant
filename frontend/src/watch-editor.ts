/*
 * <watchfor-watch-editor> (integration 0.7.1): a watch of your own, changed in the panel. Shown inside the settings
 * dialog (its step, back chevron and "Unsaved changes" are the dialog's). Its name, its sensors (chips, and "Add a
 * sensor" over Home Assistant's entities), when it alerts and with what (a state: picked from the states the sensors
 * share, in Home Assistant's words, or typed as "Other value…"), how urgent, and what happens if its sensors are removed. Save sends every field to `watchfor/watches/update`; a save says "Saved" with Undo (the
 * values before it, saved back). Someone who can't change it sees it read-only, with why.
 */

import { css, html, LitElement, nothing, type TemplateResult } from "lit";
import { keyed } from "lit/directives/keyed.js";
import { live } from "lit/directives/live.js";
import { languageOf } from "./ha";
import { strings, type Strings } from "./i18n";
import { icon, ICONS } from "./icons";
import { nb } from "./nbsp";
import { baseStyles } from "./styles";
import type { HomeAssistant } from "./types";
import {
  choiceLabel,
  clientErrors,
  DEFAULT_CHOICES,
  draftDirty,
  draftPayload,
  editorFields,
  entityName,
  errorText,
  firstError,
  hiddenErrors,
  NAME_MAX,
  parseNumber,
  readOnlyReason,
  sensorMatches,
  OTHER_VALUE,
  startsOther,
  stateField,
  stateLabel,
  targetExtras,
  userStateLabels,
  valueUnit,
  watchDraft,
  withCondition,
  withValue,
  type EditorFieldSet,
  type StateChoices,
  type StatesResult,
  type WatchChoices,
  type WatchDraft,
  type WatchFields,
  type WatchGetResult,
  type WatchUpdateResult,
} from "./watch-edit";
import { editorStrings, type EditorStrings } from "./watch-editor-i18n";

type Names = { devices?: Record<string, { name?: string | null; name_by_user?: string | null }>; areas?: Record<string, { name?: string | null }> };

/** Form fields whose own error code is checked when you leave them (numbers, the time). */
const CHECK_ON_CHANGE = new Set(["value", "for_minutes", "stale_hours", "deadline"]);

export class WatchforWatchEditor extends LitElement {
  static override properties = {
    data: { attribute: false },
    hass: { attribute: false },
    entryId: { attribute: false },
    onAll: { attribute: false },
    _draft: { state: true },
    _base: { state: true },
    _errors: { state: true },
    _failure: { state: true },
    _busy: { state: true },
    _saved: { state: true },
    _query: { state: true },
    _open: { state: true },
    _active: { state: true },
    _states: { state: true },
    _other: { state: true },
  };
  declare data: WatchGetResult | null;
  declare hass: HomeAssistant | undefined;
  declare entryId: string | null;
  /** "All settings in Home Assistant" (the dialog closes and goes there). */
  declare onAll: (() => void) | null;
  declare _draft: WatchDraft | null;
  declare _base: WatchDraft | null;
  /** Field → error code (from the checks here or from the integration). */
  declare _errors: Record<string, string>;
  /** Not saved: why, above the Save row ("" = check the marked fields). */
  declare _failure: string | null;
  declare _busy: boolean;
  declare _saved: "saved" | "undone" | "same" | null;
  declare _query: string;
  declare _open: boolean;
  declare _active: number;
  /** What the chosen sensors can be (asked again when they change; null: not known, the value is typed). */
  declare _states: StateChoices | null;
  /** "Other value…" picked in the state select (the value is typed). */
  declare _other: boolean;
  /** The states of the sensors as saved (Discard goes back to them). */
  private _baseStates: StateChoices | null = null;
  private _statesTimer: ReturnType<typeof setTimeout> | undefined;
  private _statesAsked = 0;
  /** The values before the last save (Undo saves them back). */
  private _undo: WatchFields | null = null;
  private _loaded: WatchGetResult | null = null;

  constructor() {
    super();
    this.data = null;
    this.entryId = null;
    this.onAll = null;
    this._draft = null;
    this._base = null;
    this._errors = {};
    this._failure = null;
    this._busy = false;
    this._saved = null;
    this._query = "";
    this._open = false;
    this._active = 0;
    this._states = null;
    this._other = false;
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    clearTimeout(this._statesTimer);
  }

  private get _s(): EditorStrings {
    return editorStrings(languageOf(this.hass));
  }

  private get _t(): Strings {
    return strings(languageOf(this.hass));
  }

  private get _choices(): WatchChoices {
    const c = this.data?.choices ?? {};
    const pick = (k: keyof WatchChoices) => (Array.isArray(c[k]) && c[k]!.length ? c[k]! : DEFAULT_CHOICES[k]);
    return { conditions: pick("conditions"), severities: pick("severities"), gone_actions: pick("gone_actions"), triggers: pick("triggers"), stale_bases: pick("stale_bases") };
  }

  protected override willUpdate(changed: Map<string, unknown>): void {
    // A watch read (or read again): the form starts from it.
    if (changed.has("data") && this.data && this.data !== this._loaded) {
      this._loaded = this.data;
      this._base = watchDraft(this.data.watch);
      this._draft = { ...this._base, entities: [...this._base.entities] };
      this._errors = {};
      this._failure = null;
      this._saved = null;
      this._undo = null;
      this._query = "";
      this._open = false;
      this._states = this._baseStates = userStateLabels(this.data.states ?? null, this.hass);
      this._other = startsOther(this._states, this._draft.value);
    }
  }

  /**
   * The sensors changed: what they can be, asked again (a moment after the last change). A value they don't have
   * any more stays, as "Other value…" with its text (never dropped).
   */
  private _refreshStates(): void {
    clearTimeout(this._statesTimer);
    this._statesTimer = setTimeout(() => void this._askStates(), 250);
  }

  private async _askStates(): Promise<void> {
    const d = this._draft;
    if (!this.hass || !d) return;
    const asked = ++this._statesAsked;
    let r: StateChoices | null;
    try {
      r = await this.hass.callWS<StatesResult>({
        type: "watchfor/watches/states",
        ...(this.entryId ? { entry_id: this.entryId } : {}),
        target: { ...d.target, entity_id: [...d.entities] },
        integration: d.integration,
      });
    } catch {
      // Not known (an older integration, WatchFor not loaded): the value is typed.
      r = null;
    }
    if (asked !== this._statesAsked || !this._draft) return;
    this._states = userStateLabels(r, this.hass);
    if (startsOther(r, this._draft.value)) this._other = true;
  }
  get dirty(): boolean {
    return !!this._draft && !!this._base && this._editable && draftDirty(this._draft, this._base);
  }

  private get _editable(): boolean {
    return !!this.data && readOnlyReason(!!this.hass?.user?.is_admin, this.data, this._s) === null;
  }

  /** Back to the values as saved (Discard). */
  reset(): void {
    if (this._base) this._draft = { ...this._base, entities: [...this._base.entities] };
    clearTimeout(this._statesTimer);
    this._statesAsked++;
    this._states = this._baseStates;
    this._other = startsOther(this._states, this._draft?.value ?? "");
    this._errors = {};
    this._failure = null;
    this._query = "";
    this._open = false;
  }

  /** Escape: the sensor list closes first (true when there was one open). */
  closeList(): boolean {
    if (!this._open) return false;
    this._open = false;
    return true;
  }

  private _set(next: WatchDraft, field?: string): void {
    this._draft = next;
    // An edit after a save: its Undo no longer means "back to before".
    if (this._saved) {
      this._saved = null;
      this._undo = null;
    }
    if (field && field in this._errors) {
      const rest = { ...this._errors };
      delete rest[field];
      this._errors = rest;
    }
    if (this._failure !== null && !Object.keys(this._errors).length) this._failure = null;
  }

  /** A field left: its own light check (a number, the time), said under it. */
  private _check(field: string): void {
    if (!this._draft || !CHECK_ON_CHANGE.has(field)) return;
    const code = clientErrors(this._draft, this._base)[field];
    if (code) this._errors = { ...this._errors, [field]: code };
  }

  private async _focus(id: string): Promise<void> {
    await this.updateComplete;
    const el = this.renderRoot.querySelector<HTMLElement>(`#${id}`);
    el?.scrollIntoView({ block: "nearest" });
    el?.focus();
  }

  private _focusError(f: EditorFieldSet): void {
    const first = firstError(this._errors, f);
    // A typed state ("Other value…"): its text, not the select.
    const other = first === "value" && !!this.renderRoot.querySelector("#we-value-other");
    void this._focus(first === "target" ? "we-add" : other ? "we-value-other" : first ? `we-${first}` : "we-save");
  }

  private async _send(fields: WatchFields): Promise<WatchUpdateResult | null> {
    if (!this.hass || !this.data) return null;
    const s = this._s;
    try {
      return await this.hass.callWS<WatchUpdateResult>({
        type: "watchfor/watches/update",
        ...(this.entryId ? { entry_id: this.entryId } : {}),
        watch_id: this.data.watch.id,
        watch: fields,
      });
    } catch (err) {
      const code = err && typeof err === "object" && "code" in err ? String((err as { code: unknown }).code) : "";
      const msg = err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err);
      this._failure = code === "read_only" ? s.readOnly : code === "unauthorized" ? s.adminOnly : code === "not_found" ? s.notFound : this._t.actionFailed(msg);
      return null;
    }
  }

  /** Save (true once saved, or when there was nothing to save). Wrong fields: marked, the first one focused. */
  async save(): Promise<boolean> {
    const d = this._draft;
    if (!d || !this._base || this._busy || !this._editable) return false;
    const f = editorFields(d.condition, d.trigger);
    const local = clientErrors(d, this._base);
    if (Object.keys(local).length) {
      this._errors = local;
      this._failure = "";
      this._focusError(f);
      return false;
    }
    if (!draftDirty(d, this._base)) {
      this._saved = "same";
      return true;
    }
    const before = draftPayload(this._base);
    // Its fields and buttons are off while it saves: a focus in them would fall to the page, so it goes back.
    const focused = (this.renderRoot as ShadowRoot).activeElement as HTMLElement | null;
    this._busy = true;
    try {
      const r = await this._send(draftPayload(d));
      if (!r) return false;
      if (!r.saved) {
        this._errors = r.errors ?? {};
        this._failure = "";
        this._focusError(f);
        return false;
      }
      this._done(r, "saved");
      this._undo = before;
      if (focused?.id) void this._focus(focused.id);
      return true;
    } finally {
      this._busy = false;
    }
  }

  private _done(r: Extract<WatchUpdateResult, { saved: true }>, how: "saved" | "undone"): void {
    const sensors = [...(this._draft?.entities ?? [])].sort().join(",");
    this._base = watchDraft(r.watch);
    this._draft = { ...this._base, entities: [...this._base.entities] };
    // Undo can bring other sensors back: what they can be, asked again.
    if ([...this._base.entities].sort().join(",") !== sensors) this._refreshStates();
    else this._baseStates = this._states;
    this._other = startsOther(this._states, this._draft.value) || (this._other && this._draft.value !== "");
    this._errors = {};
    this._failure = null;
    this._saved = how;
    this.dispatchEvent(new CustomEvent("watchfor-watch-saved", { detail: { watch: r.watch }, bubbles: true, composed: true }));
  }

  private async _undoSave(): Promise<void> {
    const prev = this._undo;
    if (!prev || this._busy) return;
    this._busy = true;
    try {
      const r = await this._send(prev);
      if (!r) return;
      if (!r.saved) {
        this._errors = r.errors ?? {};
        this._failure = "";
        return;
      }
      this._done(r, "undone");
      this._undo = null;
    } finally {
      this._busy = false;
      // The Undo button is gone: the focus goes to Save, not to the page.
      void this._focus("we-save");
    }
  }

  /* ---------------- the sensors ---------------- */

  private _add(entityId: string): void {
    const d = this._draft;
    if (!d || d.entities.includes(entityId)) return;
    this._set({ ...d, entities: [...d.entities, entityId] }, "target");
    this._refreshStates();
    this._query = "";
    this._open = false;
    this._active = 0;
    void this._focus("we-add");
  }

  private _remove(entityId: string): void {
    const d = this._draft;
    if (!d) return;
    const at = d.entities.indexOf(entityId);
    const next = d.entities.filter((x) => x !== entityId);
    this._set({ ...d, entities: next });
    this._refreshStates();
    // The focus stays in the list: the next chip's ×, else the search.
    void this.updateComplete.then(() => {
      const xs = [...this.renderRoot.querySelectorAll<HTMLElement>(".chips .x")];
      (xs[Math.min(at, xs.length - 1)] ?? this.renderRoot.querySelector<HTMLElement>("#we-add"))?.focus();
    });
  }

  private _comboKey(ev: KeyboardEvent, matches: { entity_id: string }[]): void {
    const n = matches.length;
    if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
      ev.preventDefault();
      if (!this._query.trim()) return;
      if (!this._open) {
        this._open = true;
        this._active = 0;
        return;
      }
      if (n) this._active = (this._active + (ev.key === "ArrowDown" ? 1 : n - 1)) % n;
    } else if (ev.key === "Enter") {
      ev.preventDefault();
      const m = this._open ? matches[this._active] : undefined;
      if (m) this._add(m.entity_id);
    } else if (ev.key === "Escape" && this._open) {
      // Only the list closes (the dialog stays).
      ev.preventDefault();
      ev.stopPropagation();
      this._open = false;
    } else if (ev.key === "Tab") {
      this._open = false;
    }
  }

  /* ---------------- render ---------------- */

  private _names(): { device: (id: string) => string | undefined; area: (id: string) => string | undefined } {
    const h = this.hass as unknown as Names | undefined;
    return {
      device: (id) => h?.devices?.[id]?.name_by_user || h?.devices?.[id]?.name || undefined,
      area: (id) => h?.areas?.[id]?.name || undefined,
    };
  }

  private _unit(d: WatchDraft): string {
    const first = d.entities.find((id) => this.hass?.states[id]);
    const u = first ? this.hass?.states[first]?.attributes.unit_of_measurement : undefined;
    return typeof u === "string" ? u : "";
  }

  /** Label, control, hint and error for one field; the control is described by the hint and the error. */
  private _field(id: string, label: string, control: (describedBy: string | typeof nothing, invalid: boolean) => TemplateResult, hint = "", unit = ""): TemplateResult {
    const key = id.slice(3);
    const err = this._errors[key];
    const by = [hint ? `${id}-hint` : "", err ? `${id}-err` : ""].filter(Boolean).join(" ");
    return html`<div class="field ${err ? "bad" : ""}">
      <label for=${id}>${label}</label>
      ${unit ? html`<span class="with-unit">${control(by || nothing, !!err)}<span class="unit">${unit}</span></span>` : control(by || nothing, !!err)}
      ${hint ? html`<span class="hint" id=${`${id}-hint`}>${hint}</span>` : nothing}
      ${err ? html`<span class="err" id=${`${id}-err`}>${icon(ICONS.warning)}<span>${errorText(err, this._s)}</span></span>` : nothing}
    </div>`;
  }

  private _text(id: string, field: keyof WatchDraft, opts: { inputmode?: string; narrow?: boolean; type?: string; maxlength?: number } = {}) {
    return (by: string | typeof nothing, invalid: boolean) => html`<input id=${id} class=${opts.narrow ? "narrow" : ""} type=${opts.type ?? "text"}
      inputmode=${opts.inputmode ?? nothing} maxlength=${opts.maxlength ?? nothing} autocomplete="off" spellcheck="false"
      .value=${String(this._draft![field])} aria-describedby=${by} aria-invalid=${invalid ? "true" : "false"} ?disabled=${this._busy}
      @input=${(e: Event) => this._set({ ...this._draft!, [field]: (e.target as HTMLInputElement).value }, id.slice(3))}
      @change=${() => this._check(id.slice(3))} />`;
  }

  private _select(id: string, keys: string[], labels: Record<string, string>, value: string, set: (v: string) => void) {
    // A value the card has no option for (a newer integration's) stays selectable as it is.
    const all = keys.includes(value) || !value ? keys : [...keys, value];
    return (by: string | typeof nothing, invalid: boolean) => html`<select id=${id} .value=${live(value)} aria-describedby=${by} aria-invalid=${invalid ? "true" : "false"} ?disabled=${this._busy}
      @change=${(e: Event) => set((e.target as HTMLSelectElement).value)}>
      ${all.map((k) => html`<option value=${k} ?selected=${k === value}>${choiceLabel(labels, k)}</option>`)}
    </select>`;
  }

  private _sensors(d: WatchDraft, f: EditorFieldSet): TemplateResult | typeof nothing {
    if (!f.sensors) return nothing;
    const s = this._s;
    const states = this.hass?.states ?? {};
    const autos = f.sensors === "automations";
    const matches = this._open ? sensorMatches(states, this._query, d.entities, autos) : [];
    const err = this._errors.target;
    const extras = targetExtras(d.target, d.integration, s.kinds, this._names());
    const legend = autos ? s.automations : s.sensors;
    const add = autos ? s.addAutomation : s.addSensor;
    const active = matches[this._active] ? `we-opt-${this._active}` : nothing;
    return html`<fieldset class="field sensors ${err ? "bad" : ""}" aria-describedby=${err ? "we-target-err" : nothing}>
      <legend>${legend}</legend>
      ${d.entities.length
        ? html`<ul class="chips">
            ${d.entities.map((id) => {
              const name = entityName(id, this.data?.entities, states);
              // QA 0.7.1: one no longer in Home Assistant by the name it had, said removed (its id stays in the tooltip).
              return html`<li class="chip tone-neutral ${states[id] ? "" : "gone"}" title=${id}>
                <span class="cn">${name}</span>${states[id] ? nothing : html` <span class="cg">${s.removedTag}</span>`}
                <button class="x" type="button" aria-label=${s.remove(name)} ?disabled=${this._busy} @click=${() => this._remove(id)}>${icon(ICONS.close)}</button>
              </li>`;
            })}
          </ul>`
        : nothing}
      <div class="combo">
        ${icon(ICONS.search)}
        <input id="we-add" type="text" role="combobox" autocomplete="off" spellcheck="false" placeholder=${add} aria-label=${add}
          aria-autocomplete="list" aria-expanded=${this._open && matches.length ? "true" : "false"} aria-controls="we-list"
          aria-activedescendant=${this._open ? active : nothing} aria-describedby=${err ? "we-target-err" : nothing}
          aria-invalid=${err ? "true" : "false"} .value=${this._query} ?disabled=${this._busy}
          @input=${(e: Event) => {
            this._query = (e.target as HTMLInputElement).value;
            this._open = !!this._query.trim();
            this._active = 0;
          }}
          @keydown=${(e: KeyboardEvent) => this._comboKey(e, sensorMatches(states, this._query, d.entities, autos))}
          @blur=${() => (this._open = false)} />
      </div>
      <ul id="we-list" role="listbox" aria-label=${add} class="list" ?hidden=${!(this._open && matches.length)}>
        ${matches.map(
          (m, i) => html`<li id=${`we-opt-${i}`} role="option" aria-selected=${i === this._active ? "true" : "false"} class=${i === this._active ? "on" : ""}
            @mousedown=${(e: Event) => e.preventDefault()} @click=${() => this._add(m.entity_id)} @mousemove=${() => (this._active = i)}>
            <span class="on-name">${m.name}</span><span class="on-id">${m.entity_id}</span>
          </li>`,
        )}
      </ul>
      ${this._open && !matches.length ? html`<div class="none" role="status">${s.noMatch}</div>` : nothing}
      ${extras.length ? html`<p class="also"><span class="also-k">${s.alsoWatched}${this._t.colon}</span>${extras.join(" · ")}. ${s.alsoNote}</p>` : nothing}
      ${err ? html`<span class="err" id="we-target-err">${icon(ICONS.warning)}<span>${errorText(err, s)}</span></span>` : nothing}
    </fieldset>`;
  }

  /**
   * A state (the state is…, the state to reach): a select of the states the sensors share, in Home Assistant's words
   * ("Wet", "Wet / Open"), with "Other value…" last (its text under it); typed when their states aren't known or
   * they share none (said so).
   */
  private _stateValue(d: WatchDraft, f: EditorFieldSet): TemplateResult {
    const s = this._s;
    const reach = f.value === "reach";
    const label = reach ? s.reachState : s.state;
    const sf = stateField(this._states, d.value, this._other);
    if (sf.mode !== "select") return this._field("we-value", label, this._text("we-value", "value"), sf.mode === "none_shared" ? s.noneShared : reach ? s.reachHint : s.stateHint);
    const pick = (v: string) => {
      if (v === OTHER_VALUE) {
        this._other = true;
        this._set({ ...this._draft!, value: "" }, "value");
        void this._focus("we-value-other");
        return;
      }
      this._other = false;
      this._set({ ...this._draft!, value: v }, "value");
    };
    // A new select when its states change: Chrome doesn't measure a select again when an option's text changes
    // ("Wet" → "Wet / Open" would be cut off).
    const sig = sf.options.map((o) => `${o.value}\u0001${o.label}`).join("\u0002");
    const control = (by: string | typeof nothing, invalid: boolean) => html`${keyed(sig, html`<select id="we-value" .value=${live(sf.selected)} aria-describedby=${by}
        aria-invalid=${invalid && !sf.showText ? "true" : "false"} ?disabled=${this._busy} @change=${(e: Event) => pick((e.target as HTMLSelectElement).value)}>
        ${reach
          ? html`<option value="" ?selected=${sf.selected === ""}>${s.anyChange}</option>`
          : sf.selected === ""
            ? html`<option value="" disabled selected>${s.chooseState}</option>`
            : nothing}
        ${sf.options.map((o) => html`<option value=${o.value} ?selected=${o.value === sf.selected}>${o.label}</option>`)}
        <option value=${OTHER_VALUE} ?selected=${sf.selected === OTHER_VALUE}>${s.otherValue}</option>
      </select>`)}
      ${sf.showText
        ? html`<input id="we-value-other" type="text" autocomplete="off" spellcheck="false" aria-label=${s.otherLabel} .value=${live(d.value)}
            aria-describedby=${by} aria-invalid=${invalid ? "true" : "false"} ?disabled=${this._busy}
            @input=${(e: Event) => this._set({ ...this._draft!, value: (e.target as HTMLInputElement).value }, "value")} />`
        : nothing}`;
    return this._field("we-value", label, control);
  }

  private _form(d: WatchDraft): TemplateResult {
    const s = this._s;
    const t = this._t;
    const c = this._choices;
    const f = editorFields(d.condition, d.trigger);
    const states = this.hass?.states ?? {};
    const unit = valueUnit(this._states, this._unit(d));
    const hidden = hiddenErrors(this._errors, f);
    return html`<div class="form">
      ${this._field("we-name", s.name, this._text("we-name", "name", { maxlength: NAME_MAX }))}
      ${this._sensors(d, f)}
      ${this._field("we-condition", s.condition, this._select("we-condition", c.conditions, s.conditions, d.condition, (v) => {
        const next = withCondition(this._draft!, v);
        if (!next.value) this._other = false;
        this._set(next, "condition");
      }))}
      ${f.attribute ? this._field("we-attribute", s.attribute, this._text("we-attribute", "attribute"), s.attributeHint) : nothing}
      ${f.value === "number"
        ? this._field("we-value", d.condition === "above" ? s.above : s.below, this._text("we-value", "value", { inputmode: "decimal", narrow: true }), unit ? "" : s.numberHint, unit)
        : f.value === "state"
          ? this._stateValue(d, f)
          : f.value === "attribute"
            ? this._field("we-value", s.value, this._text("we-value", "value"))
            : nothing}
      ${f.stale
        ? html`${this._field("we-stale_hours", s.staleHours, this._text("we-stale_hours", "staleHours", { inputmode: "decimal", narrow: true }), "", s.hours)}
            ${this._field("we-stale_basis", s.staleBasis, this._select("we-stale_basis", c.stale_bases, s.staleBases, d.staleBasis, (v) => this._set({ ...this._draft!, staleBasis: v }, "stale_basis")))}`
        : nothing}
      ${f.deadline ? this._field("we-deadline", s.byTime, this._text("we-deadline", "deadline", { type: "time", narrow: true }), s.byHint) : nothing}
      ${f.trigger ? this._field("we-trigger", s.trigger, this._select("we-trigger", c.triggers, s.triggers, d.trigger, (v) => this._set(withCondition(this._draft!, this._draft!.condition, v), "trigger"))) : nothing}
      ${f.eventType ? this._field("we-event_type", s.eventType, this._text("we-event_type", "eventType"), s.eventHint) : nothing}
      ${f.value === "reach" ? this._stateValue(d, f) : nothing}
      ${f.forMinutes
        ? this._field("we-for_minutes", f.forMinutes === "grace" ? s.grace : s.forMinutes, this._text("we-for_minutes", "forMinutes", { inputmode: "decimal", narrow: true }), f.forMinutes === "grace" ? "" : s.forHint, s.minutes)
        : nothing}
      ${this._urgency()}
      ${f.gone ? this._field("we-gone_action", s.gone, this._select("we-gone_action", c.gone_actions, s.goneActions, d.goneAction, (v) => this._set({ ...this._draft!, goneAction: v }, "gone_action"))) : nothing}
      ${this._failure !== null
        ? html`<p class="alert" role="alert">${icon(ICONS.warning)}<span>${this._failure || s.notSaved}${hidden.map((k) => html` ${errorText(this._errors[k]!, s)}`)}</span></p>`
        : nothing}
      <div class="actions">
        ${this.onAll ? html`<button class="btn outline" type="button" @click=${() => this.onAll?.()}>${t.allSettings}</button>` : nothing}
        <span class="act-end">
          <span class="saved" role="status">${this._saved
            ? html`${icon(ICONS.check)}<span>${this._saved === "saved" ? s.saved : this._saved === "undone" ? s.undone : t.settingsUnchanged}</span>`
            : nothing}</span>
          ${this._saved === "saved" && this._undo
            ? html`<button class="btn text" type="button" ?disabled=${this._busy} @click=${() => void this._undoSave()}>${t.undo}</button>`
            : nothing}
          <button id="we-save" class="btn" type="button" ?disabled=${this._busy} @click=${() => void this.save()}>${this._busy ? t.saving : t.save}</button>
        </span>
      </div>
    </div>`;
  }

  /**
   * QA 0.7.1: how urgent its alerts are is set in WatchFor per group (Safety critical, the rest warnings, by default);
   * the watch's own choice was never used, so it isn't offered. Its value stays (sent along as a hint).
   */
  private _urgencyText(): string {
    const s = this._s;
    return this.data?.urgency?.group === "safety" ? s.urgencySafety : s.urgencyWatches;
  }

  private _urgency(): TemplateResult {
    const url = this.hass?.user?.is_admin ? this.data?.urgency?.url : null;
    return html`<div class="field urgency" role="group" aria-labelledby="we-urgency">
      <span class="k" id="we-urgency">${this._s.severity}</span>
      <span class="hint">${this._urgencyText()}</span>
      ${url
        ? html`<a class="btn text sm go" href=${url} target="_blank" rel="noopener noreferrer">${icon(ICONS.open)}${this._t.openInWatchfor}</a>`
        : nothing}
    </div>`;
  }

  /** Someone who can't change it: what it watches and when it alerts, in words, and why it can't be changed here. */
  private _readOnly(d: WatchDraft, why: string): TemplateResult {
    const s = this._s;
    const states = this.hass?.states ?? {};
    const f = editorFields(d.condition, d.trigger);
    const unit = valueUnit(this._states, this._unit(d));
    const dash = "–";
    // QA batch 9: the number keeps its unit ("20 °C").
    const num = (text: string, u: string) => (u ? nb(parseNumber(text) ?? text, u) : String(parseNumber(text) ?? text));
    const value = f.value === "number" ? num(d.value, unit) : f.value === "state" ? stateLabel(this._states, d.value) : f.value === "attribute" ? d.value : "";
    const rows: [string, string][] = [[s.name, d.name || dash]];
    if (f.sensors) rows.push([f.sensors === "automations" ? s.automations : s.sensors, d.entities.map((id) => entityName(id, this.data?.entities, states)).join(", ") || dash]);
    const extras = targetExtras(d.target, d.integration, s.kinds, this._names());
    if (extras.length) rows.push([s.alsoWatched, extras.join(" · ")]);
    rows.push([s.condition, withValue(choiceLabel(s.conditions, d.condition), value)]);
    if (f.attribute) rows.push([s.attribute, d.attribute || dash]);
    if (f.stale) rows.push([s.staleHours, num(d.staleHours, s.hours)], [s.staleBasis, choiceLabel(s.staleBases, d.staleBasis)]);
    if (f.deadline) rows.push([s.byTime, d.deadline]);
    if (f.trigger) rows.push([s.trigger, choiceLabel(s.triggers, d.trigger)]);
    if (f.eventType) rows.push([s.eventType, d.eventType || dash]);
    if (f.value === "reach") rows.push([s.reachState, d.value ? stateLabel(this._states, d.value) : s.anyChange]);
    if (f.forMinutes) rows.push([f.forMinutes === "grace" ? s.grace : s.forMinutes, num(d.forMinutes, s.minutes)]);
    rows.push([s.severity, this._urgencyText()]);
    if (f.gone) rows.push([s.gone, choiceLabel(s.goneActions, d.goneAction)]);
    return html`<p class="why" role="note">${icon(ICONS.lock)}<span>${why}</span></p>
      <dl class="ro">${rows.map(([k, v]) => html`<div><dt>${k}</dt><dd>${v}</dd></div>`)}</dl>`;
  }

  protected override render(): TemplateResult | typeof nothing {
    const d = this._draft;
    if (!this.data || !d) return nothing;
    const why = readOnlyReason(!!this.hass?.user?.is_admin, this.data, this._s);
    return why ? this._readOnly(d, why) : this._form(d);
  }

  static override styles = [
    baseStyles,
    css`
      :host {
        display: block;
      }
      .form {
        display: grid;
        gap: 14px;
      }
      .field {
        display: grid;
        /* One column no wider than the dialog: a long option never pushes a select past it. */
        grid-template-columns: minmax(0, 1fr);
        gap: 6px;
        margin: 0;
        min-width: 0;
        font-size: var(--wf-fs-s);
      }
      .field > label,
      .field > .k,
      legend {
        font-weight: var(--wf-fw-medium);
        color: var(--wf-text);
      }
      fieldset.field {
        padding: 0;
        border: 0;
      }
      legend {
        padding: 0;
        margin-bottom: 6px;
      }
      input,
      select {
        box-sizing: border-box;
        width: 100%;
        min-height: 36px;
        padding: 6px 10px;
        border: 1px solid color-mix(in srgb, var(--wf-text) 35%, transparent);
        border-radius: 8px;
        background: var(--card-background-color, transparent);
        color: var(--wf-text);
        font: inherit;
        font-size: var(--wf-fs-m);
      }
      /* 0.7.1 (owner: straight): every select as wide as the name and the search (one right edge). */
      input.narrow {
        width: 110px;
      }
      input:focus,
      select:focus {
        outline: none;
      }
      input:focus-visible,
      select:focus-visible {
        outline: 2px solid var(--wf-primary);
        outline-offset: 1px;
        border-color: var(--wf-primary);
      }
      input[disabled],
      select[disabled] {
        opacity: 0.6;
      }
      .bad input,
      .bad select {
        border-color: color-mix(in srgb, var(--wf-error) 80%, var(--wf-text));
      }
      .with-unit {
        display: inline-flex;
        align-items: center;
        gap: 8px;
      }
      .unit {
        color: var(--wf-text2);
        font-size: var(--wf-fs-m);
      }
      .hint {
        color: var(--wf-text2);
        line-height: 1.4;
      }
      .err,
      .alert {
        display: flex;
        align-items: flex-start;
        gap: 6px;
        margin: 0;
        /* Half tone, half text: AA contrast at this size in light and dark. */
        color: color-mix(in srgb, var(--wf-error) 62%, var(--wf-text));
        line-height: 1.4;
      }
      .err .icon,
      .alert .icon {
        width: 16px;
        height: 16px;
        margin-top: 1px;
      }
      .alert {
        padding: 8px 10px;
        border-radius: 10px;
        background: color-mix(in srgb, var(--wf-error) 10%, transparent);
        font-size: var(--wf-fs-s);
      }
      /* 0.7.1 (owner: never a ragged wrap): the watched sensors one a row, the name on the left and × on the right
         (never one chip left alone under the others). */
      .chips {
        display: grid;
        grid-template-columns: minmax(0, 1fr);
        gap: 6px;
        margin: 0 0 4px;
        padding: 0;
        list-style: none;
      }
      .chips .chip {
        display: flex;
        justify-content: space-between;
        border-radius: 8px;
        padding: 2px 4px 2px 10px;
        font-size: var(--wf-fs-s);
        line-height: 20px;
        white-space: normal;
        color: var(--wf-text);
      }
      .chips .chip .cg {
        color: var(--wf-text2);
      }
      .chip .cn {
        overflow-wrap: anywhere;
      }
      .chip .x {
        display: inline-grid;
        place-items: center;
        width: 24px;
        height: 24px;
        flex: none;
        padding: 0;
        border: 0;
        border-radius: 50%;
        background: none;
        color: var(--wf-text2);
        cursor: pointer;
      }
      .chip .x:hover {
        background: var(--wf-hover);
        color: var(--wf-text);
      }
      .chip .x .icon {
        width: 14px;
        height: 14px;
      }
      .combo {
        position: relative;
        display: flex;
        align-items: center;
      }
      .combo > .icon {
        position: absolute;
        inset-inline-start: 10px;
        width: 18px;
        height: 18px;
        color: var(--wf-text2);
        pointer-events: none;
      }
      .combo input {
        padding-inline-start: 34px;
      }
      .list {
        max-height: 240px;
        overflow: auto;
        margin: 4px 0 0;
        padding: 4px;
        list-style: none;
        border: 1px solid var(--wf-divider);
        border-radius: 10px;
        background: var(--card-background-color, transparent);
      }
      .list[hidden] {
        display: none;
      }
      .list li {
        display: grid;
        gap: 1px;
        padding: 6px 8px;
        border-radius: 8px;
        cursor: pointer;
      }
      .list li.on {
        background: color-mix(in srgb, var(--wf-primary) 12%, transparent);
      }
      .on-name {
        font-size: var(--wf-fs-m);
        overflow-wrap: anywhere;
      }
      .on-id {
        color: var(--wf-text2);
        font-size: var(--wf-fs-xs);
        overflow-wrap: anywhere;
      }
      .none {
        padding: 6px 2px;
        color: var(--wf-text2);
      }
      .urgency .go {
        justify-self: start;
        margin-inline-start: -8px;
      }
      .also {
        margin: 2px 0 0;
        color: var(--wf-text2);
        line-height: 1.45;
        overflow-wrap: anywhere;
      }
      .also-k {
        color: var(--wf-text);
      }
      .actions {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin-top: 4px;
      }
      /* Saved, Undo and Save stay together on the right (on a phone, under All settings). */
      .act-end {
        display: inline-flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: flex-end;
        gap: 8px;
        margin-inline-start: auto;
      }
      .saved {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: var(--wf-fs-s);
        color: color-mix(in srgb, var(--wf-ok) 55%, var(--wf-text));
      }
      .saved:empty {
        display: none;
      }
      .saved .icon {
        width: 16px;
        height: 16px;
      }
      .why {
        display: flex;
        align-items: flex-start;
        gap: 8px;
        margin: 0 0 12px;
        padding: 10px 12px;
        border-radius: 10px;
        background: color-mix(in srgb, var(--wf-text) 5%, transparent);
        font-size: var(--wf-fs-s);
        line-height: 1.45;
      }
      .why .icon {
        width: 16px;
        height: 16px;
        margin-top: 1px;
        color: var(--wf-text2);
      }
      .ro {
        display: grid;
        gap: 10px;
        margin: 0;
      }
      .ro div {
        display: grid;
        grid-template-columns: minmax(120px, 38%) 1fr;
        gap: 12px;
        font-size: var(--wf-fs-s);
      }
      .ro dt {
        color: var(--wf-text2);
      }
      .ro dd {
        margin: 0;
        color: var(--wf-text);
        overflow-wrap: anywhere;
      }
      @media (max-width: 540px) {
        .ro div {
          grid-template-columns: 1fr;
          gap: 2px;
        }
      }
    `,
  ];
}
