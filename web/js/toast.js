// Small, non-blocking confirmations ("Saved", "Cleared 3 roles. Undo"). One live region, announced politely.
// Never used for anything the reader must act on: those stay on the page.
import { h } from "./dom.js";

let host;
function ensure() {
  if (host) return host;
  host = h("div", { class: "toasts", id: "toasts", role: "status", "aria-live": "polite", "aria-atomic": "false" });
  document.body.append(host);
  return host;
}

/**
 * @param message  plain text
 * @param action   optional { label, onClick } or { label, href }
 * @param ms       how long it stays (it stays while hovered or focused)
 */
export function toast(message, { action = null, ms = 5500 } = {}) {
  const box = ensure();
  let timer;
  const close = () => { clearTimeout(timer); el.remove(); };
  const arm = () => { clearTimeout(timer); timer = setTimeout(close, ms); };
  const el = h("div", { class: "toast", onmouseenter: () => clearTimeout(timer), onmouseleave: arm, onfocusin: () => clearTimeout(timer), onfocusout: arm },
    h("span", null, message),
    action && (action.href
      ? h("a", { class: "toast-action", href: action.href, onclick: close }, action.label)
      : h("button", { class: "toast-action", type: "button", onclick: () => { action.onClick?.(); close(); } }, action.label)),
    h("button", { class: "toast-x", type: "button", "aria-label": "Dismiss", onclick: close }, "×"));
  while (box.children.length >= 3) box.firstElementChild.remove();       // never a stack of old messages
  box.append(el);
  arm();
  return close;
}
