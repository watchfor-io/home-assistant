import { css } from "lit";

/*
 * 0.7.5 (owner, final mockup): Needs attention, one block with its open incidents in it. Each row is a framed card
 * with a coloured left edge: an incident nobody acknowledged on an amber (red: critical) wash, an acknowledged one
 * calm with WatchFor's blue edge, a problem with no incident calm with an amber edge. Its buttons sit at the right;
 * on a narrow card (a phone) they go under its words: Acknowledge · Resolve · ⋯.
 */
export const attentionStyles = css`
  /* The count right after the title, the summary at the far right. */
  .na-ph h2 {
    flex: 0 1 auto;
  }
  .na-ph .ph-x {
    flex: 1 1 auto;
  }
  .na-sum {
    white-space: nowrap;
  }
  .na {
    display: grid;
    gap: 10px;
  }
  .na > li {
    min-width: 0;
  }
  /* Every row of the block (the can't-check line, the host and the slot rows too) in the same frame. */
  .na > .na-row,
  .na > .att-row {
    --edge: var(--tone, var(--wf-warn));
    border: 1px solid var(--wf-divider);
    border-inline-start: 4px solid var(--edge);
    border-radius: 12px;
    background: transparent;
    padding: 12px 14px;
    box-sizing: border-box;
  }
  .na > .att-row {
    padding: 4px 6px;
  }
  .na > .att-row + .att-row {
    border-top: 1px solid var(--wf-divider);
  }
  /* An incident nobody acknowledged: on its colour's wash. */
  .na > .na-row.inc:not(.acked) {
    background: color-mix(in srgb, var(--tone) 9%, transparent);
    border-color: color-mix(in srgb, var(--tone) 32%, var(--wf-divider));
    border-inline-start-color: var(--edge);
  }
  /* Someone is on it: calm, WatchFor's blue edge. */
  .na > .na-row.acked {
    --edge: var(--wf-primary);
  }
  .na > .na-row.healed {
    --edge: var(--wf-ok);
  }
  .na > .na-row:focus-visible {
    outline: 2px solid var(--wf-primary);
    outline-offset: 2px;
  }
  .na-main {
    display: flex;
    align-items: center;
    gap: 16px;
  }
  .na-hit {
    flex: 1 1 auto;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 14px;
    margin: -6px;
    padding: 6px;
    border: 0;
    border-radius: 10px;
    background: none;
    color: inherit;
    font: inherit;
    text-align: start;
  }
  button.na-hit {
    cursor: pointer;
  }
  button.na-hit:hover {
    background: var(--wf-hover);
  }
  .na-text {
    min-width: 0;
    display: grid;
    gap: 6px;
  }
  .na-title {
    font-size: var(--wf-fs-l);
    font-weight: var(--wf-fw-medium);
    line-height: 1.3;
    overflow-wrap: anywhere;
  }
  /* What is wrong, in the row's colour (amber's text darker for contrast, as the chips'). */
  .na-status {
    color: color-mix(in srgb, var(--tone) 62%, var(--wf-text));
  }
  .na-row.tone-warning .na-status {
    color: color-mix(in srgb, var(--wf-warn) 55%, var(--wf-text));
  }
  .na-status.ok {
    color: color-mix(in srgb, var(--wf-ok) 70%, var(--wf-text));
  }
  .na-status.pend {
    color: var(--wf-text2);
  }
  .na-ctx {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 10px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .na-src {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .na-src .since {
    white-space: nowrap;
  }
  .na-held {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    overflow-wrap: anywhere;
  }
  /* "INCIDENT · WARNING" filled; once acknowledged, and a problem's "WARNING", outlined. */
  .pill {
    display: inline-flex;
    align-items: center;
    height: 22px;
    padding: 0 10px;
    border-radius: 11px;
    box-sizing: border-box;
    font-size: var(--wf-fs-xs);
    font-weight: 600;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    white-space: nowrap;
    color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
    box-shadow: inset 0 0 0 1px var(--tone);
  }
  .pill.tone-warning {
    color: color-mix(in srgb, var(--tone) 50%, var(--wf-text));
  }
  .pill.fill {
    box-shadow: none;
    background: var(--tone);
    color: #2b1a00;
  }
  .pill.fill.tone-error {
    background: color-mix(in srgb, var(--tone) 88%, #000);
    color: #fff;
  }
  .na-acts {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: 8px;
    flex: none;
    margin-inline-start: auto;
  }
  .na-acts > .btn {
    min-height: 36px;
    padding: 0 16px;
    font-size: var(--wf-fs-m);
  }
  .na-acts > .btn.text {
    padding: 0 12px;
  }
  .na-acts > .btn .icon {
    width: 18px;
    height: 18px;
  }
  .na-acts > .btn.done {
    cursor: default;
  }
  .na-acts > .na-more {
    color: var(--wf-text2);
  }
  .na-acts > .narrow {
    display: none;
  }
  /* Its lines (devices, batteries) under its words, from the title's start; Ignore at the right. */
  .na-row > .na-lines {
    margin: 12px 0 0 50px;
    padding: 4px 0 0;
    border-radius: 0;
    border-top: 1px solid var(--wf-divider);
    background: none;
    max-height: none;
    overflow: visible;
  }
  .na-lines > li.na-line {
    grid-template-columns: 20px minmax(0, 1fr) auto auto;
    gap: 12px;
    padding: 6px 8px;
    border-radius: 8px;
    font-size: var(--wf-fs-m);
  }
  .na-lines > li + li {
    border-top: 0;
  }
  .na-lines > li.na-line:hover {
    background: var(--wf-hover);
  }
  .na-lines > li.na-line > .icon {
    width: 18px;
    height: 18px;
  }
  .na-lines .ds {
    min-width: 96px;
    text-align: end;
    font-weight: var(--wf-fw-medium);
    color: color-mix(in srgb, var(--wf-warn) 55%, var(--wf-text));
  }
  .na-row.tone-error .na-lines .ds {
    color: color-mix(in srgb, var(--wf-error) 70%, var(--wf-text));
  }
  .na-lines > li.ghost,
  .na-lines > li.said,
  .na-lines > li.grp,
  .na-lines > li.ent {
    padding-inline: 8px;
  }
  .na-lines > .more-note {
    padding: 4px 0 0;
  }
  .na-row > .dev-gone {
    margin: 10px 0 0 50px;
  }
  .na-row > .att-fold {
    margin: 8px 0 0 50px;
  }
  .na-row > .still,
  .na-row > .alerts-off {
    margin-inline-start: 50px;
  }
  /* All clear: one small calm line. */
  .na-clear {
    padding: 2px;
  }
  .na-clear .status-icon {
    width: 28px;
    height: 28px;
  }
  .na-clear .status-icon .icon {
    width: 18px;
    height: 18px;
  }

  /* A mid-width block (a tablet, a narrow column): the buttons under the words, from the row's icon, where beside them
     the words would keep less than about 260 px (an incident's four buttons below 900 px, a problem's below 720). */
  @container (max-width: 900px) {
    .na-row.inc .na-main {
      flex-wrap: wrap;
      row-gap: 10px;
    }
    .na-row.inc .na-hit {
      flex: 1 1 100%;
    }
    .na-row.inc .na-acts {
      width: 100%;
      justify-content: flex-start;
      margin-inline-start: 0;
    }
  }
  @container (max-width: 720px) {
    .na-row.prob .na-main {
      flex-wrap: wrap;
      row-gap: 10px;
    }
    .na-row.prob .na-hit {
      flex: 1 1 100%;
    }
    .na-row.prob .na-acts {
      width: 100%;
      justify-content: flex-start;
      margin-inline-start: 0;
    }
  }

  /* A narrow card (a phone): the buttons under the words, Acknowledge · Resolve · ⋯ (Ignore and Open in WatchFor in
     it); the row's words open its details (no ›). A device's line: its name, its value under it, Ignore at the right. */
  @container (max-width: 540px) {
    .na-ph .ph-x {
      display: none;
    }
    .na > .na-row {
      padding: 12px;
    }
    .na-main {
      flex-wrap: wrap;
      align-items: flex-start;
      row-gap: 10px;
    }
    .na-hit {
      flex: 1 1 100%;
      align-items: flex-start;
      gap: 12px;
    }
    .na-acts {
      width: 100%;
      justify-content: flex-start;
      gap: 4px;
      margin-inline-start: 0;
    }
    .na-acts.no-narrow {
      display: none;
    }
    /* A problem's only button on a phone (⋯ with its one device's Ignore): at the end of its first line, not a row of
       its own under the words. */
    .na-row.prob .na-hit {
      flex: 1 1 0;
      min-width: 0;
    }
    .na-row.prob .na-acts {
      width: auto;
      margin-inline-start: auto;
    }
    .na-acts > .wide {
      display: none;
    }
    .na-acts > .narrow {
      display: inline-flex;
    }
    .na-row > .na-lines,
    .na-row > .dev-gone,
    .na-row > .att-fold {
      margin-inline-start: 0;
    }
    .na-row > .still,
    .na-row > .alerts-off {
      margin-inline-start: 0;
    }
    /* The can't-check row in its frame: as wide as 0.7.4's. Its news ("… can't check") never cut: up to three lines;
       each watch's "since …" under its name, its buttons under that (never squeezing the time). */
    .na > .att-row.cant-row {
      padding-inline: 2px;
    }
    .na .cant-row .att-name {
      -webkit-line-clamp: 3;
    }
    .na .cant-list > li:not(.ghost) > .acts {
      grid-column: 2 / span 2;
      grid-row: 3;
      justify-self: start;
    }
    .na-lines > li.na-line {
      grid-template-columns: 20px minmax(0, 1fr) auto;
      grid-template-areas: "ic nm ig" "ic val ig";
      row-gap: 2px;
      padding: 8px 4px;
    }
    .na-lines > li.na-line > .icon {
      grid-area: ic;
      align-self: start;
      margin-top: 2px;
    }
    .na-lines > li.na-line > .dn {
      grid-area: nm;
    }
    .na-lines > li.na-line > .ds {
      grid-area: val;
      min-width: 0;
      text-align: start;
      font-size: var(--wf-fs-s);
    }
    .na-lines > li.na-line > watchfor-ignore {
      grid-area: ig;
      align-self: center;
    }
  }

  /* 0.7.5 (owner): Needs attention full width, Home health under it, in a row card made before 0.7.5 too. */
  @container (min-width: 900px) {
    .row.n2.stack {
      grid-template-columns: minmax(0, 1fr);
    }
  }
  /* Home health on a phone: one column. */
  @container wf-card (max-width: 540px) {
    .wgrid:not(.one) {
      --wmin: 300px;
    }
  }
`;
