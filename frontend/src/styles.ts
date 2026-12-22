import { css } from "lit";

/** Tokens + primitives shared by every WatchFor card. Everything derives from HA theme variables. */
export const baseStyles = css`
  :host {
    /* 0.7.4: one width for every wide dialog (Batteries, the settings: Device health, Watches, Add a watch); a phone's
       own rules make them full width. */
    --wf-dialog-wide: min(920px, calc(100vw - 32px));
    --wf-ok: var(--success-color, #43a047);
    --wf-error: var(--error-color, #db4437);
    --wf-warn: var(--warning-color, #ffa600);
    /* Acknowledged: someone is on it (WatchFor's blue). */
    --wf-work: var(--wf-work-color, #3b82f6);
    --wf-neutral: var(--secondary-text-color, #727272);
    --wf-paused: var(--disabled-text-color, #9e9e9e);
    --wf-text: var(--primary-text-color, #141414);
    --wf-text2: var(--secondary-text-color, #5e5e5e);
    --wf-divider: var(--divider-color, rgba(0, 0, 0, 0.12));
    --wf-primary: var(--primary-color, #009ac7);
    --wf-hover: color-mix(in srgb, var(--wf-text) 5%, transparent);
    --wf-radius: var(--ha-border-radius-lg, 12px);
    --wf-radius-sm: var(--ha-border-radius-md, 8px);
    --wf-fs-xs: var(--ha-font-size-xs, 11px);
    --wf-fs-s: var(--ha-font-size-s, 12px);
    --wf-fs-m: var(--ha-font-size-m, 14px);
    --wf-fs-l: var(--ha-font-size-l, 16px);
    --wf-fw-medium: var(--ha-font-weight-medium, 500);
    display: block;
    /* 0.7.1: every count, level, percentage and time in figures of one width (columns and updates stay put). */
    font-variant-numeric: tabular-nums;
  }
  .tone-success { --tone: var(--wf-ok); }
  /* 0.7.1: a good state's check mark, green, beside its word ("✓ All OK"). */
  .okmark {
    width: 1em;
    height: 1em;
    flex: none;
    vertical-align: -0.125em;
    margin-inline-end: 0.25em;
    fill: currentColor;
    color: color-mix(in srgb, var(--wf-ok) 85%, var(--wf-text));
  }
  .tone-error { --tone: var(--wf-error); }
  .tone-warning { --tone: var(--wf-warn); }
  .tone-neutral { --tone: var(--wf-neutral); }
  .tone-paused { --tone: var(--wf-paused); }
  .tone-work { --tone: var(--wf-work); }
  /* 0.7.5 (owner): everything in Needs attention acknowledged: calm, WatchFor's blue (an acknowledged row's edge). */
  .tone-acked { --tone: var(--wf-primary); }

  .icon {
    width: 24px;
    height: 24px;
    fill: currentColor;
    flex: none;
    display: block;
  }
  .status-icon {
    width: 36px;
    height: 36px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    flex: none;
    color: var(--tone);
    background: color-mix(in srgb, var(--tone) 16%, transparent);
  }
  .status-icon .icon {
    width: 20px;
    height: 20px;
  }
  ha-icon.icon {
    --mdc-icon-size: 100%;
    display: inline-flex;
    color: inherit;
  }
  .chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    border-radius: 999px;
    padding: 2px 8px;
    font-size: var(--wf-fs-xs);
    font-weight: var(--wf-fw-medium);
    line-height: 16px;
    white-space: nowrap;
    color: color-mix(in srgb, var(--tone, var(--wf-neutral)) 55%, var(--wf-text));
    background: color-mix(in srgb, var(--tone, var(--wf-neutral)) 14%, transparent);
  }
  /* Amber is light: less of it in the text keeps small chip labels readable (WCAG AA). */
  .chip.tone-warning {
    color: color-mix(in srgb, var(--tone) 42%, var(--wf-text));
  }
  .chip .icon {
    width: 14px;
    height: 14px;
  }
  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    min-height: 32px;
    padding: 0 14px;
    border-radius: 999px;
    border: 0;
    font: inherit;
    font-size: var(--wf-fs-s);
    font-weight: var(--wf-fw-medium);
    cursor: pointer;
    white-space: nowrap;
    /* Slightly deeper than --primary-color so 12 px white text meets WCAG AA (4.5:1) in every theme. */
    background: color-mix(in srgb, var(--wf-primary) 80%, #000);
    color: var(--text-primary-color, #fff);
    text-decoration: none;
  }
  .btn.outline {
    background: transparent;
    color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
    box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--wf-primary) 55%, transparent);
  }
  /* Secondary action next to a primary one (e.g. Resolve beside Acknowledge). */
  .btn.text {
    background: transparent;
    color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
    padding-inline: 8px;
  }
  .btn.text:hover {
    background: color-mix(in srgb, var(--wf-primary) 10%, transparent);
  }
  .btn[disabled] {
    opacity: 0.6;
    cursor: progress;
  }
  .btn .icon {
    width: 16px;
    height: 16px;
  }
  .icon-btn {
    width: 32px;
    height: 32px;
    display: grid;
    place-items: center;
    border-radius: 50%;
    border: 0;
    padding: 0;
    background: none;
    color: var(--wf-text2);
    cursor: pointer;
    flex: none;
    text-decoration: none;
  }
  .icon-btn .icon {
    width: 18px;
    height: 18px;
  }
  .icon-btn:hover {
    background: var(--wf-hover);
    color: var(--wf-text);
  }
  button:focus-visible,
  a:focus-visible,
  [tabindex]:focus-visible {
    outline: 2px solid var(--wf-primary);
    outline-offset: 2px;
  }
  button:focus:not(:focus-visible),
  a:focus:not(:focus-visible) {
    outline: none;
  }
  .num {
    font-variant-numeric: tabular-nums;
  }
  .visually-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }
  .spark {
    display: block;
    overflow: visible;
  }
  .spark-line {
    fill: none;
    stroke: var(--spark-color, var(--wf-primary));
    stroke-width: 1.5;
    stroke-linejoin: round;
    stroke-linecap: round;
  }
  .spark-area {
    fill: color-mix(in srgb, var(--spark-color, var(--wf-primary)) 14%, transparent);
    stroke: none;
  }
  .uptime-bar {
    display: block;
    width: 100%;
    height: 24px;
  }
  .day-ok { fill: var(--wf-ok); }
  .day-minor { fill: var(--wf-warn); }
  .day-major { fill: var(--wf-error); }
  .day-none { fill: color-mix(in srgb, var(--wf-text) 12%, transparent); }
  @media (prefers-reduced-motion: reduce) {
    *,
    *::before,
    *::after {
      transition: none !important;
      animation: none !important;
    }
  }
`;

export const statusCardStyles = css`
  ha-card {
    container-type: inline-size;
    overflow: hidden;
    height: 100%;
    box-sizing: border-box;
  }
  .header {
    padding: 16px 16px 4px;
  }
  .title-row {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 12px;
  }
  .title {
    flex: 1;
    min-width: 0;
    margin: 0;
    font-size: var(--ha-card-header-font-size, var(--ha-font-size-xl, 20px));
    font-weight: var(--ha-font-weight-normal, 400);
    letter-spacing: -0.012em;
    line-height: 1.2;
    color: var(--ha-card-header-color, var(--wf-text));
    overflow-wrap: anywhere;
  }
  .brand .logomark {
    width: 20px;
    height: 20px;
  }
  .summary {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    padding: 12px;
    border-radius: var(--wf-radius);
    background: color-mix(in srgb, var(--tone) 10%, transparent);
  }
  .summary .status-icon {
    width: 40px;
    height: 40px;
    background: color-mix(in srgb, var(--tone) 20%, transparent);
  }
  .summary .status-icon .icon {
    width: 24px;
    height: 24px;
  }
  .summary-text {
    min-width: 0;
    flex: 1;
    align-self: center;
  }
  .headline {
    font-size: var(--wf-fs-l);
    font-weight: var(--wf-fw-medium);
    line-height: 1.3;
    color: var(--wf-text);
  }
  .subline {
    margin-top: 2px;
    font-size: var(--wf-fs-m);
    line-height: 1.35;
    color: var(--wf-text);
    opacity: 0.86;
  }
  .meta {
    margin-top: 4px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .stale {
    display: flex;
    gap: 6px;
    align-items: center;
    margin-top: 8px;
    font-size: var(--wf-fs-s);
    color: color-mix(in srgb, var(--wf-warn) 55%, var(--wf-text));
  }
  .stale .icon {
    width: 16px;
    height: 16px;
  }
  /* 0.7: a limited connection says once why Acknowledge is missing. */
  .access-note {
    display: flex;
    gap: 6px;
    align-items: center;
    margin-top: 8px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .access-note .icon {
    width: 16px;
    height: 16px;
    flex: none;
  }
  .sections {
    padding: 4px 0 8px;
  }
  .local-search {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 4px 16px 4px;
    padding: 0 12px;
    height: 38px;
    border-radius: 19px;
    border: 1px solid var(--wf-divider);
    background: color-mix(in srgb, var(--wf-text) 4%, transparent);
  }
  .local-search:focus-within {
    border-color: var(--wf-primary);
  }
  .local-search .icon {
    width: 18px;
    height: 18px;
    color: var(--wf-text2);
  }
  .local-search input {
    flex: 1;
    min-width: 0;
    border: 0;
    outline: none;
    background: transparent;
    color: var(--wf-text);
    font: inherit;
    font-size: var(--wf-fs-m);
  }
  mark {
    background: color-mix(in srgb, var(--warning-color, #ffa600) 38%, transparent);
    color: inherit;
    border-radius: 3px;
  }
  .section + .section {
    margin-top: 4px;
  }
  .section-title {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 0;
    padding: 12px 16px 4px;
    font-size: var(--wf-fs-s);
    font-weight: var(--wf-fw-medium);
    color: var(--wf-text2);
  }
  .count {
    font-weight: 400;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }

  /* ---------- list layout ---------- */
  .row {
    position: relative;
  }
  .row-head {
    display: flex;
    align-items: center;
    padding-right: 8px;
  }
  .row-main {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 8px 8px 8px 16px;
    min-height: 52px;
    box-sizing: border-box;
    background: none;
    border: 0;
    border-radius: var(--wf-radius-sm);
    color: inherit;
    font: inherit;
    text-align: start;
  }
  button.row-main {
    cursor: pointer;
  }
  button.row-main:hover {
    background: var(--wf-hover);
  }
  button.row-main:focus-visible {
    outline-offset: -2px;
  }
  .row-text {
    flex: 1;
    min-width: 0;
  }
  .name {
    font-size: var(--wf-fs-m);
    font-weight: var(--wf-fw-medium);
    color: var(--wf-text);
    overflow-wrap: anywhere;
    line-height: 1.35;
  }
  .secondary {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    overflow-wrap: anywhere;
    line-height: 1.4;
  }
  .secondary .lead {
    color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
    font-weight: var(--wf-fw-medium);
  }
  .reason {
    white-space: normal;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }
  .metrics {
    display: flex;
    align-items: center;
    gap: 14px;
    flex: none;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    text-align: end;
  }
  .metric {
    display: grid;
    justify-items: end;
    line-height: 1.25;
  }
  .metric .v {
    font-size: var(--wf-fs-m);
    color: var(--wf-text);
    font-variant-numeric: tabular-nums;
  }
  .metric .k {
    font-size: var(--wf-fs-xs);
  }
  .metric.warn .v {
    color: color-mix(in srgb, var(--wf-warn) 55%, var(--wf-text));
  }
  .metric.err .v {
    color: color-mix(in srgb, var(--wf-error) 60%, var(--wf-text));
  }
  .bars {
    display: flex;
    gap: 10px;
  }
  .bar {
    width: 50px;
    display: grid;
    gap: 3px;
    font-size: var(--wf-fs-xs);
    color: var(--wf-text2);
  }
  .bar-label {
    display: flex;
    justify-content: space-between;
    gap: 4px;
  }
  .bar-label .v {
    color: var(--wf-text);
    font-variant-numeric: tabular-nums;
  }
  .bar-track {
    height: 4px;
    border-radius: 2px;
    background: color-mix(in srgb, var(--wf-text) 12%, transparent);
    overflow: hidden;
  }
  .bar-fill {
    height: 100%;
    border-radius: 2px;
    background: var(--wf-ok);
  }
  .bar.warn .bar-fill { background: var(--wf-warn); }
  .bar.err .bar-fill { background: var(--wf-error); }
  .bar.warn .bar-label .v { color: color-mix(in srgb, var(--wf-warn) 55%, var(--wf-text)); font-weight: var(--wf-fw-medium); }
  .bar.err .bar-label .v { color: color-mix(in srgb, var(--wf-error) 60%, var(--wf-text)); font-weight: var(--wf-fw-medium); }
  .spark-slot {
    width: 72px;
    height: 24px;
    flex: none;
  }
  .open {
    opacity: 0.7;
  }
  .row:hover .open,
  .open:focus-visible {
    opacity: 1;
  }
  .incident {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px 8px;
    margin: -2px 16px 8px 64px;
    padding: 6px 6px 6px 10px;
    border-radius: var(--wf-radius-sm);
    background: color-mix(in srgb, var(--tone) 10%, transparent);
    font-size: var(--wf-fs-s);
    color: var(--wf-text);
  }
  .incident > .icon {
    width: 16px;
    height: 16px;
    color: color-mix(in srgb, var(--tone) 75%, var(--wf-text));
  }
  .incident .itext {
    flex: 1;
    min-width: 120px;
    overflow-wrap: anywhere;
  }
  .incident .since {
    color: var(--wf-text2);
  }
  .incident .chip {
    --tone: var(--wf-ok);
  }

  /* ---------- fold + paging ---------- */
  .fold {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    padding: 8px 16px;
    min-height: 52px;
    box-sizing: border-box;
    background: none;
    border: 0;
    color: var(--wf-text);
    font: inherit;
    font-size: var(--wf-fs-m);
    cursor: pointer;
    text-align: start;
    border-radius: var(--wf-radius-sm);
  }
  .fold:hover {
    background: var(--wf-hover);
  }
  .fold:focus-visible {
    outline-offset: -2px;
  }
  .fold .label {
    flex: 1;
    min-width: 0;
  }
  .fold .label .extra {
    color: var(--wf-text2);
  }
  .fold .action {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    color: var(--wf-primary);
    font-weight: var(--wf-fw-medium);
    font-size: var(--wf-fs-s);
  }
  .fold .action .icon {
    width: 18px;
    height: 18px;
  }
  .more {
    margin: 4px 16px 4px 64px;
  }
  .note {
    margin: 4px 16px 8px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .note a {
    color: var(--wf-primary);
    text-decoration: none;
    font-weight: var(--wf-fw-medium);
  }

  /* ---------- grid layout ---------- */
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(156px, 1fr));
    gap: 8px;
    padding: 4px 12px 8px;
  }
  .tile {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 12px;
    border-radius: var(--wf-radius);
    box-shadow: inset 0 0 0 1px var(--wf-divider);
    background: transparent;
    border: 0;
    color: inherit;
    font: inherit;
    text-align: start;
    min-width: 0;
  }
  .tile.att {
    background: color-mix(in srgb, var(--tone) 8%, transparent);
    box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--tone) 40%, transparent);
  }
  .tile-body {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-width: 0;
  }
  .tile-hit {
    position: absolute;
    inset: 0;
    width: 100%;
    padding: 0;
    border: 0;
    border-radius: inherit;
    background: none;
    cursor: pointer;
  }
  .tile-hit:hover {
    background: var(--wf-hover);
  }
  .tile-hit:focus-visible {
    outline-offset: -2px;
  }
  .tile .tile-ack {
    position: relative;
    z-index: 1;
    align-self: flex-start;
  }
  .tile-top {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }
  .tile .status-icon {
    width: 32px;
    height: 32px;
  }
  .tile .name {
    white-space: normal;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }
  .tile-state {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 6px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .tile-state .lead {
    color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
    font-weight: var(--wf-fw-medium);
  }
  .grid-fold {
    grid-column: 1 / -1;
  }

  /* ---------- compact layout ---------- */
  .layout-compact .row-main {
    min-height: 36px;
    padding-top: 4px;
    padding-bottom: 4px;
    gap: 10px;
  }
  .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    flex: none;
    background: var(--tone);
  }
  .layout-compact .name {
    font-weight: 400;
  }
  .layout-compact .fold {
    min-height: 36px;
    gap: 10px;
  }
  .layout-compact .more {
    margin-left: 36px;
  }
  .compact-right {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }

  /* ---------- states ---------- */
  .state {
    display: grid;
    justify-items: center;
    text-align: center;
    gap: 8px;
    padding: 24px 24px 28px;
  }
  .state .status-icon {
    width: 48px;
    height: 48px;
  }
  .state .status-icon .icon {
    width: 28px;
    height: 28px;
  }
  .state-title {
    font-size: var(--wf-fs-l);
    font-weight: var(--wf-fw-medium);
    color: var(--wf-text);
  }
  .state-body {
    max-width: 44ch;
    font-size: var(--wf-fs-m);
    color: var(--wf-text2);
    line-height: 1.45;
  }
  .state .btn {
    margin-top: 6px;
  }
  .state.small {
    padding: 12px 16px 16px;
    grid-auto-flow: column;
    justify-content: start;
    text-align: start;
    align-items: center;
  }
  .state.small .status-icon {
    width: 36px;
    height: 36px;
  }
  .state.small .status-icon .icon {
    width: 20px;
    height: 20px;
  }
  .skeleton {
    display: grid;
    gap: 12px;
    padding: 8px 16px 20px;
  }
  .sk {
    height: 14px;
    border-radius: 7px;
    background: color-mix(in srgb, var(--wf-text) 9%, transparent);
  }

  /* ---------- narrow cards (phones, 1/3-width columns) ---------- */
  @container (max-width: 380px) {
    .row-main {
      flex-wrap: wrap;
      row-gap: 6px;
    }
    .layout-list .row-main .row-text {
      flex-basis: calc(100% - 60px);
    }
    .layout-list .metrics {
      width: 100%;
      padding-left: 48px;
      justify-content: flex-start;
      text-align: start;
    }
    .layout-list .metric {
      justify-items: start;
    }
    .layout-list .metrics.only-chips {
      width: auto;
      padding-left: 0;
    }
    .incident {
      margin-left: 16px;
    }
    .more {
      margin-left: 16px;
    }
    .spark-slot {
      display: none;
    }
    .grid {
      grid-template-columns: repeat(auto-fill, minmax(132px, 1fr));
    }
  }
`;
