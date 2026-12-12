// Stand-in for Home Assistant's <ha-icon> (HA draws mdi icons itself; the card ships only names).
import icons from "./mdi.js";

if (!customElements.get("ha-icon")) {
  customElements.define(
    "ha-icon",
    class extends HTMLElement {
      set icon(v) {
        this._icon = v;
        this.render();
      }
      get icon() {
        return this._icon;
      }
      connectedCallback() {
        this.render();
      }
      render() {
        const d = icons[this._icon] ?? icons["mdi:help-circle"];
        this.innerHTML = `<svg viewBox="0 0 24 24" style="width:var(--mdc-icon-size,24px);height:var(--mdc-icon-size,24px);fill:currentColor;display:block" aria-hidden="true"><path d="${d}"/></svg>`;
      }
    },
  );
}
