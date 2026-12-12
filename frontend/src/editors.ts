/* Visual editors built on HA's own <ha-form> + selectors (native look, theming and a11y for free). */

import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { ALL_KINDS, ALL_SECTIONS } from "./config";
import { PANEL_PARTS, type PanelConfig } from "./panel-card";
import { statusSource, type SourceSnapshot } from "./data";
import { fire, languageOf } from "./ha";
import { strings, type Strings } from "./i18n";
import { knownTags } from "./model";
import type { HomeAssistant, MonitorCardConfig, StatusCardConfig, StrategyConfig } from "./types";

type Schema = Record<string, unknown>;

abstract class WfFormEditor<C extends object> extends LitElement {
  static override properties = {
    hass: { attribute: false },
    _config: { state: true },
    _snap: { state: true },
  };
  declare hass: HomeAssistant | undefined;
  declare _config: C | undefined;
  declare _snap: SourceSnapshot | undefined;
  private _unsub: (() => void) | undefined;

  static override styles = css`
    .hint {
      margin: 0 0 12px;
      color: var(--secondary-text-color);
      font-size: var(--ha-font-size-s, 12px);
      line-height: 1.4;
    }
  `;

  setConfig(config: C): void {
    this._config = { ...config };
  }

  override connectedCallback(): void {
    super.connectedCallback();
    this._sub();
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._unsub?.();
    this._unsub = undefined;
  }

  protected override updated(): void {
    this._sub();
  }

  private _sub(): void {
    if (this._unsub || !this.hass || !this.isConnected) return;
    this._unsub = statusSource(this.hass).add((s) => {
      this._snap = s;
    });
  }

  protected get t(): Strings {
    return strings(languageOf(this.hass));
  }

  protected abstract schema(): Schema[];

  protected hint(): TemplateResult | typeof nothing {
    return nothing;
  }

  protected entryOptions(): { value: string; label: string }[] {
    return (this._snap?.data?.entries ?? []).map((e) => ({
      value: e.entry_id,
      label: e.organization?.name || e.entry_id,
    }));
  }

  protected formData(): Record<string, unknown> {
    return { ...(this._config as Record<string, unknown>) };
  }

  protected toConfig(value: Record<string, unknown>): C {
    const next: Record<string, unknown> = { ...(this._config as Record<string, unknown>), ...value };
    for (const [k, v] of Object.entries(next)) {
      if (v === undefined || v === null || v === "" || (Array.isArray(v) && v.length === 0)) delete next[k];
    }
    return next as C;
  }

  private _computeLabel = (s: { name: string }): string => this.t.editor[s.name] ?? s.name;

  private _computeHelper = (s: { name: string }): string | undefined => this.t.editor[`${s.name}_helper`];

  private _changed(ev: CustomEvent<{ value: Record<string, unknown> }>): void {
    ev.stopPropagation();
    const config = this.toConfig(ev.detail.value);
    this._config = config;
    fire(this, "config-changed", { config });
  }

  protected override render(): TemplateResult | typeof nothing {
    if (!this.hass || !this._config) return nothing;
    if (!customElements.get("ha-form")) {
      return html`<p class="hint">YAML: ${JSON.stringify(this._config)}</p>`;
    }
    return html`${this.hint()}
      <ha-form
        .hass=${this.hass}
        .data=${this.formData()}
        .schema=${this.schema()}
        .computeLabel=${this._computeLabel}
        .computeHelper=${this._computeHelper}
        @value-changed=${this._changed}
      ></ha-form>`;
  }
}

function opts(t: Strings, field: string, values: readonly string[]) {
  return values.map((v) => ({ value: v, label: t.editor[`${field}.${v}`] ?? v }));
}

/* ------------------------------------------------------------------ */

export class WatchforStatusCardEditor extends WfFormEditor<StatusCardConfig> {
  protected override formData(): Record<string, unknown> {
    const c = (this._config ?? {}) as StatusCardConfig;
    return {
      ...c,
      show: c.show?.length ? c.show : [...ALL_KINDS],
      status_filter: c.status_filter ?? "all",
      layout: c.layout ?? "list",
      sort: c.sort ?? "problems_first",
      tap_action: typeof c.tap_action === "string" ? c.tap_action : (c.tap_action?.action ?? "more-info"),
      show_response_time: c.show_response_time !== false,
      show_uptime: c.show_uptime !== false,
      show_sparklines: c.show_sparklines === true,
      show_header: c.show_header !== false,
      show_search: c.show_search === true,
      max_rows: c.max_rows ?? 12,
    };
  }

  protected override schema(): Schema[] {
    const t = this.t;
    const entries = this.entryOptions();
    const tags = knownTags(this._snap?.data);
    const selected = (this._config?.tags ?? []).filter((x) => !tags.includes(x));
    return [
      { name: "title", selector: { text: {} } },
      ...(entries.length > 1
        ? [{ name: "entry_id", selector: { select: { mode: "dropdown", options: entries } } }]
        : []),
      {
        name: "show",
        selector: {
          select: { multiple: true, mode: "list", options: ALL_KINDS.map((k) => ({ value: k, label: t.editor[k] ?? k })) },
        },
      },
      { name: "tags", selector: { select: { multiple: true, custom_value: true, options: [...tags, ...selected] } } },
      {
        type: "grid",
        name: "",
        schema: [
          { name: "status_filter", selector: { select: { mode: "dropdown", options: opts(t, "status_filter", ["all", "problems", "incidents"]) } } },
          { name: "layout", selector: { select: { mode: "dropdown", options: opts(t, "layout", ["list", "grid", "compact"]) } } },
          { name: "sort", selector: { select: { mode: "dropdown", options: opts(t, "sort", ["problems_first", "name"]) } } },
          { name: "tap_action", selector: { select: { mode: "dropdown", options: opts(t, "tap_action", ["more-info", "open-watchfor", "none"]) } } },
        ],
      },
      {
        type: "expandable",
        name: "",
        title: t.editor.display,
        schema: [
          {
            type: "grid",
            name: "",
            schema: [
              { name: "show_response_time", selector: { boolean: {} } },
              { name: "show_uptime", selector: { boolean: {} } },
              { name: "show_sparklines", selector: { boolean: {} } },
              { name: "show_header", selector: { boolean: {} } },
              { name: "show_search", selector: { boolean: {} } },
            ],
          },
          { name: "max_rows", selector: { number: { min: 0, max: 200, mode: "box" } } },
        ],
      },
    ];
  }

  protected override toConfig(value: Record<string, unknown>): StatusCardConfig {
    const c = super.toConfig(value) as StatusCardConfig & Record<string, unknown>;
    // Keep YAML tidy: drop values equal to the defaults.
    if (Array.isArray(c.show) && ALL_KINDS.every((k) => c.show?.includes(k))) delete c.show;
    if (c.status_filter === "all") delete c.status_filter;
    if (c.layout === "list") delete c.layout;
    if (c.sort === "problems_first") delete c.sort;
    if (c.tap_action === "more-info") delete c.tap_action;
    if (c.show_response_time === true) delete c.show_response_time;
    if (c.show_uptime === true) delete c.show_uptime;
    if (c.show_sparklines === false) delete c.show_sparklines;
    if (c.show_header === true) delete c.show_header;
    if (c.show_search === false) delete c.show_search;
    if (c.max_rows === 12) delete c.max_rows;
    return c;
  }
}

/* ------------------------------------------------------------------ */

export class WatchforMonitorCardEditor extends WfFormEditor<MonitorCardConfig> {
  protected override formData(): Record<string, unknown> {
    const c = (this._config ?? {}) as MonitorCardConfig;
    return {
      ...c,
      show_sparkline: c.show_sparkline !== false,
      show_uptime_bar: c.show_uptime_bar !== false,
      tap_action: typeof c.tap_action === "string" ? c.tap_action : (c.tap_action?.action ?? "more-info"),
    };
  }

  protected override schema(): Schema[] {
    const t = this.t;
    const monitors: { value: string; label: string }[] = [];
    for (const e of this._snap?.data?.entries ?? []) {
      const multi = (this._snap?.data?.entries.length ?? 0) > 1;
      for (const m of e.monitors ?? []) {
        if (!m?.id) continue;
        monitors.push({ value: m.id, label: `${m.name}${multi && e.organization?.name ? ` (${e.organization.name})` : ""}` });
      }
    }
    monitors.sort((a, b) => a.label.localeCompare(b.label));
    return [
      { name: "monitor_id", selector: { select: { mode: "dropdown", options: monitors } } },
      {
        type: "grid",
        name: "",
        schema: [
          { name: "name", selector: { text: {} } },
          { name: "icon", selector: { icon: {} } },
        ],
      },
      { name: "image", selector: { text: {} } },
      { name: "image_entity", selector: { entity: { filter: [{ domain: "image" }] } } },
      {
        type: "grid",
        name: "",
        schema: [
          { name: "show_sparkline", selector: { boolean: {} } },
          { name: "show_uptime_bar", selector: { boolean: {} } },
        ],
      },
      { name: "tap_action", selector: { select: { mode: "dropdown", options: opts(t, "tap_action", ["more-info", "open-watchfor", "none"]) } } },
    ];
  }

  protected override toConfig(value: Record<string, unknown>): MonitorCardConfig {
    const c = super.toConfig(value) as MonitorCardConfig & Record<string, unknown>;
    if (c.monitor_id && c.entity) delete c.entity;
    if (c.show_sparkline === true) delete c.show_sparkline;
    if (c.show_uptime_bar === true) delete c.show_uptime_bar;
    if (c.tap_action === "more-info") delete c.tap_action;
    return c;
  }
}

/* ------------------------------------------------------------------ */

export class WatchforStrategyEditor extends WfFormEditor<StrategyConfig> {
  protected override formData(): Record<string, unknown> {
    const c = (this._config ?? {}) as StrategyConfig;
    return { ...c, strategy_tags: c.tags ?? [], sections: c.sections?.length ? c.sections : [...ALL_SECTIONS] };
  }

  protected override schema(): Schema[] {
    const t = this.t;
    const entries = this.entryOptions();
    const tags = knownTags(this._snap?.data);
    return [
      {
        name: "sections",
        selector: { select: { multiple: true, mode: "list", options: opts(t, "sections", ALL_SECTIONS) } },
      },
      { name: "strategy_tags", selector: { select: { multiple: true, custom_value: true, options: tags } } },
      ...(entries.length > 1 ? [{ name: "entry_id", selector: { select: { mode: "dropdown", options: entries } } }] : []),
    ];
  }

  protected override toConfig(value: Record<string, unknown>): StrategyConfig {
    const v = { ...value };
    if ("strategy_tags" in v) {
      v.tags = v.strategy_tags;
      delete v.strategy_tags;
    }
    const c = super.toConfig(v) as StrategyConfig & Record<string, unknown>;
    if (Array.isArray(c.sections) && ALL_SECTIONS.every((s) => c.sections?.includes(s))) delete c.sections;
    return c;
  }
}

/* ------------------------------------------------------------------ */

export class WatchforPanelCardEditor extends WfFormEditor<PanelConfig> {
  protected override formData(): Record<string, unknown> {
    const c = (this._config ?? {}) as PanelConfig;
    return { ...c, part: c.part ?? "hero", show_search: c.show_search !== false, limit: c.limit ?? 0 };
  }

  protected override schema(): Schema[] {
    const t = this.t;
    const part = (this._config as PanelConfig | undefined)?.part ?? "hero";
    const entries = this.entryOptions();
    return [
      { name: "part", selector: { select: { mode: "dropdown", options: opts(t, "part", PANEL_PARTS) } } },
      { name: "title", selector: { text: {} } },
      { name: "tags", selector: { select: { multiple: true, custom_value: true, options: knownTags(this._snap?.data) } } },
      ...(entries.length > 1 ? [{ name: "entry_id", selector: { select: { mode: "dropdown", options: entries } } }] : []),
      ...(part === "hero" ? [{ name: "show_search", selector: { boolean: {} } }] : []),
      ...(part === "certificates" ? [{ name: "limit", selector: { number: { min: 0, max: 100, mode: "box" } } }] : []),
    ];
  }

  protected override toConfig(value: Record<string, unknown>): PanelConfig {
    const c = super.toConfig(value) as PanelConfig & Record<string, unknown>;
    if (c.show_search === true) delete c.show_search;
    if (c.limit === 0) delete c.limit;
    return c;
  }
}
