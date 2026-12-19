/*
 * A small confirmation dialog in Home Assistant's look (native <dialog>, so it stacks above the
 * detail dialog and traps focus). Cancel has the initial focus; Esc or a click outside cancels.
 */

import { css, html, LitElement, nothing, type TemplateResult } from "lit";
import { baseStyles } from "./styles";
import { showDialog } from "./open-dialogs";

export interface ConfirmOptions {
  title: string;
  body: string;
  note?: string | null;
  confirm: string;
  cancel: string;
}

export class WatchforConfirm extends LitElement {
  static override properties = { _o: { state: true } };
  declare _o: ConfirmOptions | null;
  private _resolve: ((ok: boolean) => void) | null = null;

  constructor() {
    super();
    this._o = null;
  }

  /** Opens the dialog; resolves true on confirm, false on cancel/Esc/outside click. */
  ask(o: ConfirmOptions): Promise<boolean> {
    this._resolve?.(false);
    this._o = o;
    return new Promise<boolean>((resolve) => {
      this._resolve = resolve;
      void this.updateComplete.then(() => {
        const d = this.renderRoot.querySelector("dialog");
        showDialog(d);
        this.renderRoot.querySelector<HTMLButtonElement>("button.cancel")?.focus();
      });
    });
  }

  get isOpen(): boolean {
    return !!this.renderRoot?.querySelector("dialog")?.open;
  }

  /** Close as a cancel (e.g. the incident it asked about is gone). */
  cancel(): void {
    if (this._resolve) this._done(false);
  }

  private _done(ok: boolean): void {
    const r = this._resolve;
    this._resolve = null;
    this.renderRoot.querySelector("dialog")?.close();
    r?.(ok);
    this.dispatchEvent(new CustomEvent("watchfor-confirm-closed", { bubbles: true, composed: true }));
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    // Removed while asking: that is a cancel, never a promise left hanging.
    this.cancel();
  }

  private _closed = (): void => {
    // Esc closes the native dialog without a button: that is a cancel.
    if (this._resolve) this._done(false);
  };

  private _backdrop = (ev: MouseEvent): void => {
    if (ev.target === ev.currentTarget) this._done(false);
  };

  protected override render(): TemplateResult {
    const o = this._o;
    return html`<dialog @close=${this._closed} @click=${this._backdrop} aria-labelledby="wf-c-title" aria-describedby="wf-c-body">
      ${o
        ? html`<div class="wrap">
            <h2 id="wf-c-title">${o.title}</h2>
            <p id="wf-c-body">${o.body}</p>
            ${o.note ? html`<p class="note">${o.note}</p>` : nothing}
            <div class="actions">
              <button class="btn outline cancel" @click=${() => this._done(false)}>${o.cancel}</button>
              <button class="btn ok" @click=${() => this._done(true)}>${o.confirm}</button>
            </div>
          </div>`
        : nothing}
    </dialog>`;
  }

  static override styles = [
    baseStyles,
    css`
      dialog {
        width: min(420px, calc(100vw - 32px));
        padding: 0;
        border: 0;
        border-radius: var(--ha-dialog-border-radius, 24px);
        background: var(--ha-dialog-surface-background, var(--card-background-color, #fff));
        color: var(--wf-text);
        box-shadow: 0 24px 64px rgba(0, 0, 0, 0.35);
      }
      dialog::backdrop {
        background: rgba(0, 0, 0, 0.45);
      }
      .wrap {
        padding: 24px 24px 16px;
      }
      h2 {
        margin: 0 0 12px;
        font-size: 20px;
        font-weight: var(--wf-fw-regular, 400);
        line-height: 1.3;
      }
      p {
        margin: 0 0 12px;
        font-size: var(--wf-fs-m, 14px);
        line-height: 1.45;
        color: var(--wf-text2);
      }
      p.note {
        color: var(--wf-text);
      }
      .actions {
        display: flex;
        justify-content: flex-end;
        gap: 8px;
        margin-top: 20px;
      }
    `,
  ];
}

/** Finds or makes the confirm element inside `root` and asks. */
export function confirmIn(root: DocumentFragment | HTMLElement, o: ConfirmOptions): Promise<boolean> {
  let el = root.querySelector("watchfor-confirm") as WatchforConfirm | null;
  if (!el) {
    el = document.createElement("watchfor-confirm") as WatchforConfirm;
    root.appendChild(el);
  }
  return el.ask(o);
}
